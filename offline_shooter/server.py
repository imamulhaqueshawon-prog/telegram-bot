import socket
import threading
import json
import time
import random
import math

# Game Constants
MAP_WIDTH = 2500
MAP_HEIGHT = 2500
PORT = 5555
TICK_RATE = 30  # Update/Broadcast rate
SAFE_ZONE_SHRINK_SPEED = 2.0  # Pixels per second
MIN_SAFE_ZONE_RADIUS = 150
MAX_ITEMS = 25
HEALTH_KIT_HEAL_AMOUNT = 40
BULLET_SPEED = 12.0  # Pixels per tick
BULLET_DAMAGE = 20
PLAYER_RADIUS = 20
ITEM_RADIUS = 15

# Global Game State
game_state = {
    "players": {},       # player_id -> dict
    "bullets": [],       # list of bullet dicts
    "items": [],         # list of item dicts
    "safe_zone": {
        "x": MAP_WIDTH // 2,
        "y": MAP_HEIGHT // 2,
        "radius": 1500.0,
        "target_radius": 1500.0
    },
    "safe_zone_timer": 180.0  # seconds until complete shrink
}

clients = {}  # player_id -> socket
state_lock = threading.Lock()
player_id_counter = 1

def spawn_health_kits():
    while len(game_state["items"]) < MAX_ITEMS:
        item = {
            "id": random.randint(1000, 999999),
            "x": random.randint(100, MAP_WIDTH - 100),
            "y": random.randint(100, MAP_HEIGHT - 100),
            "type": "health"
        }
        game_state["items"].append(item)

def init_safe_zone():
    # Randomly position safe zone center within center region
    game_state["safe_zone"]["x"] = random.randint(MAP_WIDTH // 4, 3 * MAP_WIDTH // 4)
    game_state["safe_zone"]["y"] = random.randint(MAP_HEIGHT // 4, 3 * MAP_HEIGHT // 4)
    game_state["safe_zone"]["radius"] = 1600.0
    game_state["safe_zone"]["target_radius"] = MIN_SAFE_ZONE_RADIUS

def update_game():
    last_time = time.time()
    last_damage_time = time.time()

    while True:
        now = time.time()
        dt = now - last_time
        last_time = now

        with state_lock:
            # 1. Shrink Safe Zone
            sz = game_state["safe_zone"]
            if sz["radius"] > sz["target_radius"]:
                sz["radius"] -= SAFE_ZONE_SHRINK_SPEED * dt
                if sz["radius"] < sz["target_radius"]:
                    sz["radius"] = sz["target_radius"]

            # Decrease timer
            if game_state["safe_zone_timer"] > 0:
                game_state["safe_zone_timer"] -= dt
            else:
                game_state["safe_zone_timer"] = 0

            # 2. Damage players outside Safe Zone
            if now - last_damage_time >= 1.0:
                last_damage_time = now
                for pid, player in game_state["players"].items():
                    if player["is_alive"]:
                        dx = player["x"] - sz["x"]
                        dy = player["y"] - sz["y"]
                        dist = math.sqrt(dx*dx + dy*dy)
                        if dist > sz["radius"]:
                            player["health"] -= 5
                            if player["health"] <= 0:
                                player["health"] = 0
                                player["is_alive"] = False
                                player["deaths"] += 1
                                player["respawn_time"] = time.time() + 5.0  # 5s respawn delay

            # 3. Update Bullets and check collisions
            bullets_to_keep = []
            for b in game_state["bullets"]:
                # Move bullet
                b["x"] += b["vx"]
                b["y"] += b["vy"]
                b["life"] -= 1

                # Check collision with players
                hit = False
                if b["life"] > 0 and 0 <= b["x"] <= MAP_WIDTH and 0 <= b["y"] <= MAP_HEIGHT:
                    for pid, p in game_state["players"].items():
                        if pid == b["owner"] or not p["is_alive"]:
                            continue
                        # Distance check
                        dx = p["x"] - b["x"]
                        dy = p["y"] - b["y"]
                        dist = math.sqrt(dx*dx + dy*dy)
                        if dist < (PLAYER_RADIUS + 2):  # Bullet radius ~2
                            hit = True
                            p["health"] -= BULLET_DAMAGE
                            if p["health"] <= 0:
                                p["health"] = 0
                                p["is_alive"] = False
                                p["deaths"] += 1
                                p["respawn_time"] = time.time() + 5.0
                                # Credit kill to owner
                                if b["owner"] in game_state["players"]:
                                    game_state["players"][b["owner"]]["kills"] += 1
                            break
                    if not hit:
                        bullets_to_keep.append(b)
            game_state["bullets"] = bullets_to_keep

            # 4. Check Health Kit pickups
            items_to_keep = []
            for item in game_state["items"]:
                picked = False
                for pid, p in game_state["players"].items():
                    if p["is_alive"] and p["health"] < 100:
                        dx = p["x"] - item["x"]
                        dy = p["y"] - item["y"]
                        dist = math.sqrt(dx*dx + dy*dy)
                        if dist < (PLAYER_RADIUS + ITEM_RADIUS):
                            p["health"] = min(100, p["health"] + HEALTH_KIT_HEAL_AMOUNT)
                            picked = True
                            break
                if not picked:
                    items_to_keep.append(item)
            game_state["items"] = items_to_keep

            # Respawn health kits if needed
            spawn_health_kits()

            # 5. Handle dead players respawn timer
            for pid, p in game_state["players"].items():
                if not p["is_alive"] and p["respawn_time"] is not None:
                    if time.time() >= p["respawn_time"]:
                        p["x"] = random.randint(200, MAP_WIDTH - 200)
                        p["y"] = random.randint(200, MAP_HEIGHT - 200)
                        p["health"] = 100
                        p["is_alive"] = True
                        p["respawn_time"] = None

        time.sleep(1.0 / TICK_RATE)

def broadcast_state():
    while True:
        with state_lock:
            state_json = json.dumps({"type": "state", "state": game_state}) + "\n"
            # Send to all clients
            disconnected = []
            for pid, sock in clients.items():
                try:
                    sock.sendall(state_json.encode('utf-8'))
                except Exception:
                    disconnected.append(pid)

            for pid in disconnected:
                remove_player(pid)

        time.sleep(1.0 / TICK_RATE)

def remove_player(pid):
    if pid in clients:
        try:
            clients[pid].close()
        except Exception:
            pass
        del clients[pid]
    if pid in game_state["players"]:
        del game_state["players"][pid]
    print(f"Player {pid} disconnected.")

def handle_client(sock, pid):
    buffer = ""
    try:
        while True:
            data = sock.recv(4096).decode('utf-8')
            if not data:
                break
            buffer += data
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                if not line.strip():
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue

                # Process message
                mtype = msg.get("type")
                if mtype == "update":
                    with state_lock:
                        if pid in game_state["players"] and game_state["players"][pid]["is_alive"]:
                            p = game_state["players"][pid]
                            p["x"] = max(PLAYER_RADIUS, min(MAP_WIDTH - PLAYER_RADIUS, msg.get("x", p["x"])))
                            p["y"] = max(PLAYER_RADIUS, min(MAP_HEIGHT - PLAYER_RADIUS, msg.get("y", p["y"])))
                            p["angle"] = msg.get("angle", p["angle"])
                elif mtype == "shoot":
                    with state_lock:
                        if pid in game_state["players"] and game_state["players"][pid]["is_alive"]:
                            # Bullet direction
                            bx = msg.get("x")
                            by = msg.get("y")
                            bvx = msg.get("vx")
                            bvy = msg.get("vy")
                            # Normalize vx, vy and scale by BULLET_SPEED
                            mag = math.sqrt(bvx*bvx + bvy*bvy)
                            if mag > 0:
                                bvx = (bvx / mag) * BULLET_SPEED
                                bvy = (bvy / mag) * BULLET_SPEED
                                game_state["bullets"].append({
                                    "owner": pid,
                                    "x": bx,
                                    "y": by,
                                    "vx": bvx,
                                    "vy": bvy,
                                    "life": TICK_RATE * 2.0  # 2 seconds range
                                })
                elif mtype == "respawn_now":
                    # Instant respawn request
                    with state_lock:
                        if pid in game_state["players"] and not game_state["players"][pid]["is_alive"]:
                            p = game_state["players"][pid]
                            p["x"] = random.randint(200, MAP_WIDTH - 200)
                            p["y"] = random.randint(200, MAP_HEIGHT - 200)
                            p["health"] = 100
                            p["is_alive"] = True
                            p["respawn_time"] = None
    except Exception as e:
        print(f"Exception handling client {pid}: {e}")
    finally:
        with state_lock:
            remove_player(pid)

def run_server(host="0.0.0.0", port=PORT):
    global player_id_counter
    init_safe_zone()
    spawn_health_kits()

    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server_sock.bind((host, port))
        server_sock.listen()
        print(f"Server listening on {host}:{port}")
    except Exception as e:
        print(f"Failed to bind/listen: {e}")
        return

    # Start game state loop
    threading.Thread(target=update_game, daemon=True).start()
    # Start broadcast loop
    threading.Thread(target=broadcast_state, daemon=True).start()

    while True:
        try:
            sock, addr = server_sock.accept()
            print(f"Connection accepted from {addr}")

            # Read first line to join
            first_line = ""
            while "\n" not in first_line:
                chunk = sock.recv(1024).decode('utf-8')
                if not chunk:
                    break
                first_line += chunk
            if not first_line:
                sock.close()
                continue

            line, _ = first_line.split("\n", 1)
            try:
                join_msg = json.loads(line)
            except json.JSONDecodeError:
                sock.close()
                continue

            if join_msg.get("type") == "join":
                nickname = join_msg.get("nickname", "Unnamed Player")
                with state_lock:
                    pid = player_id_counter
                    player_id_counter += 1

                    # Add player
                    game_state["players"][pid] = {
                        "id": pid,
                        "nickname": nickname,
                        "x": random.randint(200, MAP_WIDTH - 200),
                        "y": random.randint(200, MAP_HEIGHT - 200),
                        "angle": 0.0,
                        "health": 100,
                        "kills": 0,
                        "deaths": 0,
                        "is_alive": True,
                        "respawn_time": None
                    }
                    clients[pid] = sock

                # Send init message
                init_msg = json.dumps({
                    "type": "init",
                    "id": pid,
                    "map_width": MAP_WIDTH,
                    "map_height": MAP_HEIGHT
                }) + "\n"
                sock.sendall(init_msg.encode('utf-8'))

                # Start handling client messages
                threading.Thread(target=handle_client, args=(sock, pid), daemon=True).start()
            else:
                sock.close()
        except Exception as e:
            print(f"Accept error: {e}")
            break

if __name__ == "__main__":
    run_server()
