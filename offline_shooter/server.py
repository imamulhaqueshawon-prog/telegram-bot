import socket
import threading
import json
import time
import random
import math

# Game Configuration
MAP_WIDTH = 2500
MAP_HEIGHT = 2500
MAX_PLAYERS = 10
PORT = 5555

# Safe Zone (Zone Shrinking)
zone = {
    "x": MAP_WIDTH // 2,
    "y": MAP_HEIGHT // 2,
    "radius": 1500.0,
    "target_radius": 1500.0,
    "shrink_stage": 0,
}

# State variables
players = {}       # player_id -> dict
bullets = []       # list of dicts
loot = {}          # loot_id -> dict
lock = threading.Lock()
game_running = True

# Loot template
LOOT_TYPES = ["Pistol", "SMG", "Shotgun", "Sniper", "Medkit"]
WEAPONS_STATS = {
    "Pistol": {"damage": 15, "speed": 15, "range": 400},
    "SMG": {"damage": 10, "speed": 22, "range": 300},
    "Shotgun": {"damage": 35, "speed": 12, "range": 150},
    "Sniper": {"damage": 60, "speed": 30, "range": 800},
}

def spawn_loot(count=50):
    for i in range(count):
        loot_id = f"loot_{random.randint(100000, 999999)}"
        loot[loot_id] = {
            "id": loot_id,
            "type": random.choice(LOOT_TYPES),
            "x": random.randint(100, MAP_WIDTH - 100),
            "y": random.randint(100, MAP_HEIGHT - 100),
        }

def update_game_logic():
    global bullets, zone, game_running
    last_time = time.time()
    stage_timer = time.time()

    # Initial spawn of items
    spawn_loot(60)

    while game_running:
        now = time.time()
        dt = now - last_time
        last_time = now

        with lock:
            # 1. Update safe zone stage and shrinking
            # Stage transitions every 45 seconds
            elapsed = now - stage_timer
            if elapsed > 45:
                stage_timer = now
                zone["shrink_stage"] += 1
                if zone["shrink_stage"] == 1:
                    zone["target_radius"] = 1000.0
                elif zone["shrink_stage"] == 2:
                    zone["target_radius"] = 600.0
                elif zone["shrink_stage"] == 3:
                    zone["target_radius"] = 300.0
                elif zone["shrink_stage"] == 4:
                    zone["target_radius"] = 100.0
                elif zone["shrink_stage"] >= 5:
                    zone["target_radius"] = 0.0

            # Shrink current zone radius gradually towards target_radius
            if zone["radius"] > zone["target_radius"]:
                zone["radius"] -= dt * 25.0  # Shrink speed
                if zone["radius"] < zone["target_radius"]:
                    zone["radius"] = zone["target_radius"]

            # 2. Update and check outside-zone player damage
            for pid, player in players.items():
                if not player["is_alive"]:
                    continue
                # Calculate distance from zone center
                dx = player["x"] - zone["x"]
                dy = player["y"] - zone["y"]
                dist = math.sqrt(dx*dx + dy*dy)
                if dist > zone["radius"]:
                    # Player is outside safe zone -> take periodic damage
                    # Damage increases with stages
                    damage_rate = 2 + zone["shrink_stage"] * 2
                    player["health"] -= damage_rate * dt
                    if player["health"] <= 0:
                        player["health"] = 0
                        player["is_alive"] = False
                        player["death_msg"] = "Eliminated by Play Zone"

            # 3. Update active bullets
            remaining_bullets = []
            for bullet in bullets:
                # Move bullet
                bullet["x"] += bullet["vx"] * dt * 60.0
                bullet["y"] += bullet["vy"] * dt * 60.0
                bullet["range_left"] -= math.sqrt((bullet["vx"] * dt * 60.0)**2 + (bullet["vy"] * dt * 60.0)**2)

                hit_detected = False
                # Check collision with other players
                for pid, player in players.items():
                    if not player["is_alive"] or pid == bullet["owner_id"]:
                        continue

                    # Distance check (player radius approx 20 pixels)
                    p_dx = bullet["x"] - player["x"]
                    p_dy = bullet["y"] - player["y"]
                    p_dist = math.sqrt(p_dx*p_dx + p_dy*p_dy)
                    if p_dist <= 22:
                        # Bullet hit!
                        player["health"] -= bullet["damage"]
                        hit_detected = True
                        if player["health"] <= 0:
                            player["health"] = 0
                            player["is_alive"] = False
                            player["death_msg"] = f"Killed by {players[bullet['owner_id']]['nickname']}"
                            players[bullet['owner_id']]["kills"] += 1
                        break

                # Keep bullet if it didn't hit and has remaining range and inside map limits
                if not hit_detected and bullet["range_left"] > 0 and (0 <= bullet["x"] <= MAP_WIDTH) and (0 <= bullet["y"] <= MAP_HEIGHT):
                    remaining_bullets.append(bullet)

            bullets = remaining_bullets

        time.sleep(0.015)  # Run tick at roughly ~60 FPS

def handle_client(conn, addr, player_id):
    global bullets, players
    print(f"[NEW CONNECTION] {addr} connected with Player ID: {player_id}.")

    # Initialize player
    with lock:
        players[player_id] = {
            "id": player_id,
            "nickname": f"Player_{player_id[:4]}",
            "x": random.randint(200, MAP_WIDTH - 200),
            "y": random.randint(200, MAP_HEIGHT - 200),
            "angle": 0.0,
            "health": 100.0,
            "kills": 0,
            "is_alive": True,
            "weapon": "Pistol",
            "death_msg": ""
        }

    buffer = ""
    try:
        while True:
            data = conn.recv(4096)
            if not data:
                break

            buffer += data.decode("utf-8")
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                if not line.strip():
                    continue

                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue

                msg_type = msg.get("type")
                if msg_type == "join":
                    with lock:
                        players[player_id]["nickname"] = msg.get("nickname", players[player_id]["nickname"])[:12]

                elif msg_type == "update":
                    with lock:
                        if players[player_id]["is_alive"]:
                            players[player_id]["x"] = max(0, min(MAP_WIDTH, msg.get("x", players[player_id]["x"])))
                            players[player_id]["y"] = max(0, min(MAP_HEIGHT, msg.get("y", players[player_id]["y"])))
                            players[player_id]["angle"] = msg.get("angle", players[player_id]["angle"])

                elif msg_type == "shoot":
                    with lock:
                        if players[player_id]["is_alive"]:
                            # Bullet parameters depending on current weapon
                            wpn = players[player_id]["weapon"]
                            wpn_stat = WEAPONS_STATS.get(wpn, WEAPONS_STATS["Pistol"])

                            angle = msg.get("angle", 0)
                            vx = math.cos(angle) * wpn_stat["speed"]
                            vy = math.sin(angle) * wpn_stat["speed"]

                            bullet_id = f"b_{player_id}_{random.randint(100000, 999999)}"
                            bullets.append({
                                "id": bullet_id,
                                "owner_id": player_id,
                                "x": players[player_id]["x"] + math.cos(angle) * 25,
                                "y": players[player_id]["y"] + math.sin(angle) * 25,
                                "vx": vx,
                                "vy": vy,
                                "damage": wpn_stat["damage"],
                                "range_left": wpn_stat["range"]
                            })

                elif msg_type == "pickup":
                    with lock:
                        loot_id = msg.get("loot_id")
                        if loot_id in loot and players[player_id]["is_alive"]:
                            item = loot[loot_id]
                            # Check distance to item
                            item_dist = math.sqrt((players[player_id]["x"] - item["x"])**2 + (players[player_id]["y"] - item["y"])**2)
                            if item_dist < 50:
                                if item["type"] == "Medkit":
                                    # Heals 40 HP up to max 100
                                    players[player_id]["health"] = min(100.0, players[player_id]["health"] + 40)
                                else:
                                    # Equip weapon
                                    players[player_id]["weapon"] = item["type"]
                                del loot[loot_id]

                elif msg_type == "respawn":
                    with lock:
                        players[player_id]["health"] = 100.0
                        players[player_id]["is_alive"] = True
                        players[player_id]["x"] = random.randint(200, MAP_WIDTH - 200)
                        players[player_id]["y"] = random.randint(200, MAP_HEIGHT - 200)
                        players[player_id]["weapon"] = "Pistol"
                        players[player_id]["death_msg"] = ""

                # Always reply with game state
                with lock:
                    state_response = {
                        "players": players,
                        "bullets": bullets,
                        "loot": loot,
                        "zone": zone,
                        "map_size": {"width": MAP_WIDTH, "height": MAP_HEIGHT}
                    }
                conn.sendall((json.dumps(state_response) + "\n").encode("utf-8"))

    except Exception as e:
        print(f"[ERROR] Player {player_id} error: {e}")
    finally:
        with lock:
            if player_id in players:
                del players[player_id]
        conn.close()
        print(f"[DISCONNECTION] Player {player_id} disconnected.")

def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    # Try to bind to all interfaces so users on Hotspot can connect
    try:
        server.bind(("0.0.0.0", PORT))
    except Exception as e:
        print(f"[BIND ERROR] Unable to bind to port {PORT}: {e}")
        return

    server.listen(MAX_PLAYERS)
    print(f"[SERVER STARTED] Listening on port {PORT} (0.0.0.0)...")
    print("Instruct players to connect using your mobile hotspot IP or Local IP address.")

    # Start Game Logic update thread
    logic_thread = threading.Thread(target=update_game_logic, daemon=True)
    logic_thread.start()

    while True:
        try:
            conn, addr = server.accept()
            player_id = f"p_{random.randint(100000, 999999)}"
            client_thread = threading.Thread(target=handle_client, args=(conn, addr, player_id), daemon=True)
            client_thread.start()
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[ACCEPT ERROR] {e}")

if __name__ == "__main__":
    start_server()
