import socket
import threading
import json
import time
import math
import random
import uuid

# Server configuration
HOST = '0.0.0.0'
PORT = 5555
TICK_RATE = 30  # FPS of the server simulation
MAP_SIZE = 1600

# Game state variables (protected by lock)
state_lock = threading.Lock()
players = {}      # id -> {name, x, y, angle, health, kills, alive, last_seen}
bullets = {}      # id -> {id, x, y, vx, vy, owner_id, damage, dist_traveled}
obstacles = []    # list of {x, y, radius, type} (type: 'rock' or 'bush')

# Safe zone configurations
safe_zone_x = MAP_SIZE / 2
safe_zone_y = MAP_SIZE / 2
safe_zone_radius = MAP_SIZE / 2
safe_zone_min_radius = 60
safe_zone_shrink_rate = 1.5  # units per second

game_winner = None
game_over = False

# Initialize deterministic/procedural obstacles
random.seed(42)  # ensures same layout for server and clients
for _ in range(25):
    # Rock obstacles (solid)
    obstacles.append({
        'x': random.randint(100, MAP_SIZE - 100),
        'y': random.randint(100, MAP_SIZE - 100),
        'radius': random.randint(30, 60),
        'type': 'rock'
    })
for _ in range(20):
    # Bush obstacles (hiding spots)
    obstacles.append({
        'x': random.randint(100, MAP_SIZE - 100),
        'y': random.randint(100, MAP_SIZE - 100),
        'radius': random.randint(40, 70),
        'type': 'bush'
    })

def check_circle_collision(x1, y1, r1, x2, y2, r2):
    dist = math.hypot(x1 - x2, y1 - y2)
    return dist < (r1 + r2)

def reset_game():
    global safe_zone_radius, safe_zone_x, safe_zone_y, game_winner, game_over, bullets
    safe_zone_radius = MAP_SIZE / 2
    safe_zone_x = MAP_SIZE / 2
    safe_zone_y = MAP_SIZE / 2
    game_winner = None
    game_over = False
    bullets.clear()
    for pid in players:
        players[pid]['health'] = 100
        players[pid]['kills'] = 0
        players[pid]['alive'] = True
        # spawn at a random position away from edges
        players[pid]['x'] = random.randint(200, MAP_SIZE - 200)
        players[pid]['y'] = random.randint(200, MAP_SIZE - 200)
        players[pid]['angle'] = 0.0

def handle_client(conn, addr):
    print(f"[NEW CONNECTION] {addr} connected.")
    client_id = str(uuid.uuid4())
    player_name = "Player"

    # Send initialization info
    init_msg = {
        "type": "init",
        "id": client_id,
        "map_size": MAP_SIZE,
        "obstacles": obstacles
    }
    try:
        conn.sendall((json.dumps(init_msg) + "\n").encode('utf-8'))
    except Exception as e:
        print(f"[ERROR] Failed to send init message: {e}")
        conn.close()
        return

    buffer = ""
    while True:
        try:
            data = conn.recv(4096)
            if not data:
                break
            buffer += data.decode('utf-8')
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                if not line.strip():
                    continue
                msg = json.loads(line)

                with state_lock:
                    if msg["type"] == "connect":
                        player_name = msg.get("name", "Player")[:12]
                        players[client_id] = {
                            "name": player_name,
                            "x": random.randint(200, MAP_SIZE - 200),
                            "y": random.randint(200, MAP_SIZE - 200),
                            "angle": 0.0,
                            "health": 100,
                            "kills": 0,
                            "alive": True,
                            "last_seen": time.time()
                        }
                        print(f"[CONNECTED] Player {player_name} ({client_id}) entered the battleground.")

                    elif msg["type"] == "update":
                        if client_id in players and players[client_id]["alive"]:
                            # Validate or update position, angle
                            px = msg.get("x", players[client_id]["x"])
                            py = msg.get("y", players[client_id]["y"])

                            # Server-side validation of solid obstacles
                            player_radius = 20
                            collision = False
                            for obs in obstacles:
                                if obs['type'] == 'rock':
                                    if check_circle_collision(px, py, player_radius, obs['x'], obs['y'], obs['radius']):
                                        collision = True
                                        break
                            if not collision:
                                players[client_id]["x"] = max(20, min(MAP_SIZE - 20, px))
                                players[client_id]["y"] = max(20, min(MAP_SIZE - 20, py))

                            players[client_id]["angle"] = msg.get("angle", players[client_id]["angle"])
                            players[client_id]["last_seen"] = time.time()

                    elif msg["type"] == "shoot":
                        if client_id in players and players[client_id]["alive"]:
                            bullet_id = str(uuid.uuid4())
                            bullets[bullet_id] = {
                                "id": bullet_id,
                                "x": msg.get("x"),
                                "y": msg.get("y"),
                                "vx": msg.get("vx"),
                                "vy": msg.get("vy"),
                                "owner_id": client_id,
                                "dist_traveled": 0
                            }

                    elif msg["type"] == "restart":
                        reset_game()

        except Exception as e:
            print(f"[EXCEPTION] Connection error with client {player_name}: {e}")
            break

    # Cleanup client
    with state_lock:
        if client_id in players:
            print(f"[DISCONNECTED] Player {players[client_id]['name']} left.")
            del players[client_id]
        if conn in client_connections:
            client_connections.remove(conn)
    conn.close()

def game_loop_thread():
    global safe_zone_radius, game_winner, game_over
    last_tick = time.time()
    last_safe_zone_damage = time.time()

    while True:
        # Prevent 100% CPU utilization
        time.sleep(1.0 / TICK_RATE)

        now = time.time()
        dt = now - last_tick
        last_tick = now

        with state_lock:
            # 1. Update Safe Zone size
            if safe_zone_radius > safe_zone_min_radius:
                safe_zone_radius -= safe_zone_shrink_rate * dt
                if safe_zone_radius < safe_zone_min_radius:
                    safe_zone_radius = safe_zone_min_radius

            # 2. Safe zone damage (every 1 second)
            apply_damage = False
            if now - last_safe_zone_damage >= 1.0:
                apply_damage = True
                last_safe_zone_damage = now

            # 3. Update bullets
            bullets_to_remove = []
            bullet_speed = 400  # pixels per second
            for bid, b in bullets.items():
                dx = b["vx"] * bullet_speed * dt
                dy = b["vy"] * bullet_speed * dt
                b["x"] += dx
                b["y"] += dy
                b["dist_traveled"] += math.hypot(dx, dy)

                # Check bounds or max range
                if b["x"] < 0 or b["x"] > MAP_SIZE or b["y"] < 0 or b["y"] > MAP_SIZE or b["dist_traveled"] > 800:
                    bullets_to_remove.append(bid)
                    continue

                # Check collision with solid rock obstacles
                collision_with_rock = False
                for obs in obstacles:
                    if obs['type'] == 'rock':
                        # Bullet is small, radius = 4
                        if check_circle_collision(b["x"], b["y"], 4, obs['x'], obs['y'], obs['radius']):
                            collision_with_rock = True
                            break
                if collision_with_rock:
                    bullets_to_remove.append(bid)
                    continue

                # Check bullet collision with players
                hit_player_id = None
                for pid, p in players.items():
                    if p["alive"] and pid != b["owner_id"]:
                        if check_circle_collision(b["x"], b["y"], 4, p["x"], p["y"], 20):
                            hit_player_id = pid
                            break

                if hit_player_id:
                    players[hit_player_id]["health"] -= 15
                    if players[hit_player_id]["health"] <= 0:
                        players[hit_player_id]["health"] = 0
                        players[hit_player_id]["alive"] = False
                        # reward kill to owner
                        owner_id = b["owner_id"]
                        if owner_id in players:
                            players[owner_id]["kills"] += 1
                            print(f"[KILL] {players[owner_id]['name']} killed {players[hit_player_id]['name']}")
                    bullets_to_remove.append(bid)

            for bid in bullets_to_remove:
                if bid in bullets:
                    del bullets[bid]

            # 4. Check safe zone damage for alive players
            for pid, p in players.items():
                if p["alive"]:
                    dist_from_center = math.hypot(p["x"] - safe_zone_x, p["y"] - safe_zone_y)
                    if dist_from_center > safe_zone_radius:
                        if apply_damage:
                            p["health"] -= 5  # 5 damage per second
                            if p["health"] <= 0:
                                p["health"] = 0
                                p["alive"] = False
                                print(f"[ELIMINATED] {p['name']} died in the playzone")

            # 5. Check victory conditions (Free Fire Battle Royale)
            alive_players = [pid for pid, p in players.items() if p["alive"]]
            total_players = len(players)

            if total_players > 1:
                if len(alive_players) == 1:
                    game_winner = players[alive_players[0]]["name"]
                    game_over = True
                elif len(alive_players) == 0:
                    game_winner = "Nobody (Draw)"
                    game_over = True
            elif total_players == 1:
                # Solo practice mode
                if not players[alive_players[0]]["alive"]:
                    game_winner = "Zone (You died!)"
                    game_over = True

def broadcast_state():
    global game_winner, game_over
    while True:
        time.sleep(1.0 / TICK_RATE)
        with state_lock:
            # 1. Prepare State JSON
            serialized_players = {}
            for pid, p in players.items():
                serialized_players[pid] = {
                    "name": p["name"],
                    "x": p["x"],
                    "y": p["y"],
                    "angle": p["angle"],
                    "health": p["health"],
                    "kills": p["kills"],
                    "alive": p["alive"]
                }

            serialized_bullets = []
            for b in bullets.values():
                serialized_bullets.append({
                    "x": b["x"],
                    "y": b["y"]
                })

            state_msg = {
                "type": "state",
                "players": serialized_players,
                "bullets": serialized_bullets,
                "safe_zone": {
                    "x": safe_zone_x,
                    "y": safe_zone_y,
                    "radius": safe_zone_radius
                },
                "winner": game_winner,
                "game_over": game_over
            }

            payload = (json.dumps(state_msg) + "\n").encode('utf-8')

            # Send payload to all active client connections
            for conn in client_connections.copy():
                try:
                    conn.sendall(payload)
                except Exception:
                    # Connection is dead, will be cleaned up by handler thread or broadcast cleanup
                    pass

client_connections = []

def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server.bind((HOST, PORT))
    except Exception as e:
        print(f"[ERROR] Failed to bind to {HOST}:{PORT}: {e}")
        return

    server.listen()
    print(f"[STARTING] Server is listening on {HOST}:{PORT}...")

    # Start game engine thread
    game_thread = threading.Thread(target=game_loop_thread, daemon=True)
    game_thread.start()

    # Start broadcast thread
    broadcast_thread = threading.Thread(target=broadcast_state, daemon=True)
    broadcast_thread.start()

    while True:
        try:
            conn, addr = server.accept()
            with state_lock:
                client_connections.append(conn)

            # Start client handler thread
            client_thread = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            client_thread.start()

        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[SERVER ERROR] accept loop exception: {e}")
            break

if __name__ == "__main__":
    start_server()
