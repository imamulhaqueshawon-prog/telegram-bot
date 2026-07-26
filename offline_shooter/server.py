import socket
import json
import threading
import time
import random
import math

PORT = 5555
MAP_SIZE = 1200

# Game State
players = {}       # player_id -> {x, y, angle, hp, score, name, color, is_alive, respawn_time, last_shot}
bullets = []       # list of {id, owner_id, x, y, dx, dy}
obstacles = [
    {"x": 150, "y": 150, "w": 120, "h": 120},
    {"x": 150, "y": 930, "w": 120, "h": 120},
    {"x": 930, "y": 150, "w": 120, "h": 120},
    {"x": 930, "y": 930, "w": 120, "h": 120},
    {"x": 500, "y": 500, "w": 200, "h": 200},  # Center large crate
    {"x": 200, "y": 540, "w": 160, "h": 60},
    {"x": 840, "y": 540, "w": 160, "h": 60},
    {"x": 570, "y": 200, "w": 60, "h": 160},
    {"x": 570, "y": 840, "w": 60, "h": 160},
]
kill_feed = []     # List of strings
safe_zone = {
    "x": 600.0,
    "y": 600.0,
    "radius": 800.0,
}

state_lock = threading.Lock()
clients = {}       # player_id -> socket
running = True

# Helper to check collision with obstacles
def check_collision(x, y, r, rect):
    # rect: {x, y, w, h}
    # Find closest point on rect to circle center
    closest_x = max(rect["x"], min(x, rect["x"] + rect["w"]))
    closest_y = max(rect["y"], min(y, rect["y"] + rect["h"]))
    dist_x = x - closest_x
    dist_y = y - closest_y
    return (dist_x * dist_x + dist_y * dist_y) < (r * r)

# Get a random spawn point not inside obstacles
def get_random_spawn_point():
    while True:
        x = random.randint(50, MAP_SIZE - 50)
        y = random.randint(50, MAP_SIZE - 50)
        collides = False
        for obs in obstacles:
            if check_collision(x, y, 25, obs):
                collides = True
                break
        if not collides:
            return x, y

def broadcast(message_dict):
    msg_str = json.dumps(message_dict) + "\n"
    msg_bytes = msg_str.encode('utf-8')
    with state_lock:
        disconnected = []
        for pid, sock in clients.items():
            try:
                sock.sendall(msg_bytes)
            except Exception:
                disconnected.append(pid)
        for pid in disconnected:
            remove_player(pid)

def remove_player(player_id):
    if player_id in clients:
        try:
            clients[player_id].close()
        except Exception:
            pass
        del clients[player_id]
    if player_id in players:
        name = players[player_id]["name"]
        del players[player_id]
        kill_feed.append(f"{name} left the game.")
        if len(kill_feed) > 8:
            kill_feed.pop(0)

def handle_client(player_id, conn):
    global kill_feed
    buffer = b""
    try:
        # Expect first message to be join
        while b'\n' not in buffer:
            data = conn.recv(1024)
            if not data:
                return
            buffer += data
        line, buffer = buffer.split(b'\n', 1)
        join_data = json.loads(line.decode('utf-8'))

        name = join_data.get("name", f"Player_{player_id}")[:12]
        color = join_data.get("color", [random.randint(50, 255) for _ in range(3)])

        sx, sy = get_random_spawn_point()

        with state_lock:
            players[player_id] = {
                "id": player_id,
                "name": name,
                "color": color,
                "x": sx,
                "y": sy,
                "angle": 0,
                "hp": 100,
                "score": 0,
                "is_alive": True,
                "respawn_time": 0,
                "last_shot": 0
            }
            clients[player_id] = conn

        # Send welcome message
        welcome = {
            "type": "welcome",
            "id": player_id,
            "obstacles": obstacles,
            "map_size": MAP_SIZE
        }
        conn.sendall((json.dumps(welcome) + "\n").encode('utf-8'))

        kill_feed.append(f"{name} joined the battle!")
        if len(kill_feed) > 8:
            kill_feed.pop(0)

        # Main communication loop
        while running:
            while b'\n' not in buffer:
                data = conn.recv(4096)
                if not data:
                    return
                buffer += data
            line, buffer = buffer.split(b'\n', 1)
            msg = json.loads(line.decode('utf-8'))

            msg_type = msg.get("type")
            if msg_type == "update":
                with state_lock:
                    if player_id in players and players[player_id]["is_alive"]:
                        players[player_id]["x"] = msg.get("x", players[player_id]["x"])
                        players[player_id]["y"] = msg.get("y", players[player_id]["y"])
                        players[player_id]["angle"] = msg.get("angle", players[player_id]["angle"])

            elif msg_type == "shoot":
                with state_lock:
                    if player_id in players and players[player_id]["is_alive"]:
                        now = time.time()
                        p = players[player_id]
                        if now - p["last_shot"] >= 0.25:  # Rate limit: 250ms
                            p["last_shot"] = now
                            angle = msg.get("angle", 0)
                            # Spawn bullet
                            spawn_dist = 22
                            bx = p["x"] + math.cos(angle) * spawn_dist
                            by = p["y"] + math.sin(angle) * spawn_dist
                            dx = math.cos(angle) * 16
                            dy = math.sin(angle) * 16
                            bullets.append({
                                "id": random.randint(100000, 999999),
                                "owner_id": player_id,
                                "x": bx,
                                "y": by,
                                "dx": dx,
                                "dy": dy
                            })
    except Exception as e:
        print(f"Connection error with client {player_id}: {e}")
    finally:
        remove_player(player_id)

def game_loop():
    global bullets, safe_zone, kill_feed
    last_tick = time.time()
    last_zone_damage = time.time()

    while running:
        now = time.time()
        dt = now - last_tick
        last_tick = now

        with state_lock:
            # 1. Update Safe Zone
            # Start shrinking after a delay, let's keep shrinking continuously
            if safe_zone["radius"] > 100:
                safe_zone["radius"] -= 3.0 * dt # Shrinks at 3 px/sec

            # 2. Update Bullets
            new_bullets = []
            for b in bullets:
                # Move
                b["x"] += b["dx"]
                b["y"] += b["dy"]

                # Check bounds
                if b["x"] < 0 or b["x"] > MAP_SIZE or b["y"] < 0 or b["y"] > MAP_SIZE:
                    continue

                # Check obstacle collision
                hit_obstacle = False
                for obs in obstacles:
                    if check_collision(b["x"], b["y"], 4, obs):
                        hit_obstacle = True
                        break
                if hit_obstacle:
                    continue

                # Check player hit
                hit_player = False
                for pid, p in players.items():
                    if p["is_alive"] and pid != b["owner_id"]:
                        dx = p["x"] - b["x"]
                        dy = p["y"] - b["y"]
                        dist_sq = dx*dx + dy*dy
                        if dist_sq < 20*20:  # player radius is 20
                            hit_player = True
                            p["hp"] -= 20
                            if p["hp"] <= 0:
                                p["hp"] = 0
                                p["is_alive"] = False
                                p["respawn_time"] = time.time() + 3.0
                                # Add score to shooter
                                if b["owner_id"] in players:
                                    players[b["owner_id"]]["score"] += 1
                                    killer_name = players[b["owner_id"]]["name"]
                                else:
                                    killer_name = "Someone"
                                kill_feed.append(f"💥 {killer_name} killed {p['name']}")
                                if len(kill_feed) > 8:
                                    kill_feed.pop(0)
                            break
                if hit_player:
                    continue

                new_bullets.append(b)
            bullets = new_bullets

            # 3. Handle Respawning and Zone Damage
            for pid, p in players.items():
                if not p["is_alive"]:
                    if time.time() >= p["respawn_time"]:
                        sx, sy = get_random_spawn_point()
                        p["x"] = sx
                        p["y"] = sy
                        p["hp"] = 100
                        p["is_alive"] = True
                else:
                    # Zone damage check (every 1 second)
                    if now - last_zone_damage >= 1.0:
                        zx = safe_zone["x"]
                        zy = safe_zone["y"]
                        dist_x = p["x"] - zx
                        dist_y = p["y"] - zy
                        dist_from_center = math.sqrt(dist_x*dist_x + dist_y*dist_y)
                        if dist_from_center > safe_zone["radius"]:
                            p["hp"] -= 5
                            if p["hp"] <= 0:
                                p["hp"] = 0
                                p["is_alive"] = False
                                p["respawn_time"] = time.time() + 3.0
                                kill_feed.append(f"💀 {p['name']} died in the playzone")
                                if len(kill_feed) > 8:
                                    kill_feed.pop(0)

            if now - last_zone_damage >= 1.0:
                last_zone_damage = now

        # 4. Broadcast state
        state = {
            "type": "state",
            "players": {pid: {
                "id": p["id"],
                "name": p["name"],
                "color": p["color"],
                "x": p["x"],
                "y": p["y"],
                "angle": p["angle"],
                "hp": p["hp"],
                "score": p["score"],
                "is_alive": p["is_alive"]
            } for pid, p in players.items()},
            "bullets": [{"x": b["x"], "y": b["y"]} for b in bullets],
            "safe_zone": safe_zone,
            "kill_feed": kill_feed
        }
        broadcast(state)

        # Keep tick rate around 30 FPS
        time.sleep(0.033)

def start_server():
    global running
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server_sock.bind(("0.0.0.0", PORT))
        server_sock.listen()
        print(f"Server successfully started on port {PORT}...")
        print("Waiting for player connections...")
    except Exception as e:
        print(f"Could not start server: {e}")
        return

    # Start main game logic thread
    game_thread = threading.Thread(target=game_loop, daemon=True)
    game_thread.start()

    player_count = 0
    try:
        while running:
            conn, addr = server_sock.accept()
            print(f"Connection from local IP: {addr}")
            player_count += 1
            client_thread = threading.Thread(target=handle_client, args=(player_count, conn), daemon=True)
            client_thread.start()
    except KeyboardInterrupt:
        print("Shutting down server...")
    finally:
        running = False
        server_sock.close()

if __name__ == "__main__":
    start_server()
