import socket
import threading
import json
import time
import math
import random

# Game Configuration
WIDTH, HEIGHT = 1600, 1600  # Map size (larger than screen for scrolling)
PLAYER_SPEED = 5
BULLET_SPEED = 12
PLAYER_RADIUS = 20
BULLET_RADIUS = 5
OBSTACLE_RADIUS = 40
SAFE_ZONE_SHRINK_RATE = 0.5  # safe zone shrinks by 0.5 units per tick
SAFE_ZONE_DAMAGE = 1  # damage taken outside safe zone per tick
TICK_RATE = 30  # ticks per second

# State Lock
state_lock = threading.Lock()

# Game State
game_state = {
    "players": {},       # id -> {name, x, y, angle, health, kills, is_alive}
    "bullets": [],       # list of {id, x, y, dx, dy, owner_id}
    "obstacles": [],     # list of {x, y, radius}
    "safe_zone": {       # Shrinking circle (Free Fire zone style)
        "x": WIDTH // 2,
        "y": HEIGHT // 2,
        "radius": 700.0,
        "target_radius": 700.0
    },
    "kill_feed": []      # list of strings
}

# Generate random obstacles
random.seed(42)  # For consistent obstacle layout
for _ in range(25):
    obs_x = random.randint(100, WIDTH - 100)
    obs_y = random.randint(100, HEIGHT - 100)
    # Ensure they are not right in the middle
    if math.hypot(obs_x - WIDTH//2, obs_y - HEIGHT//2) > 150:
        game_state["obstacles"].append({"x": obs_x, "y": obs_y, "radius": OBSTACLE_RADIUS})

# Clients map
clients = {}  # id -> socket
next_client_id = 1
bullet_id_counter = 1

def get_local_ip():
    """Attempts to find the local IP of the host machine to display to the user."""
    try:
        # Create a dummy socket to find the default route IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def handle_client(client_socket, client_id):
    global next_client_id, bullet_id_counter
    print(f"[SERVER] Player {client_id} connected.")

    player_name = f"Player {client_id}"

    # Send initial data to client
    with state_lock:
        # Set starting position away from obstacles if possible, or random
        start_x = random.randint(200, WIDTH - 200)
        start_y = random.randint(200, HEIGHT - 200)

        game_state["players"][client_id] = {
            "name": player_name,
            "x": start_x,
            "y": start_y,
            "angle": 0,
            "health": 100,
            "kills": 0,
            "is_alive": True
        }

        init_data = {
            "type": "init",
            "id": client_id,
            "player_state": game_state["players"][client_id],
            "obstacles": game_state["obstacles"],
            "map_width": WIDTH,
            "map_height": HEIGHT
        }
        try:
            client_socket.sendall((json.dumps(init_data) + "\n").encode('utf-8'))
        except Exception as e:
            print(f"[SERVER] Error initializing client {client_id}: {e}")
            cleanup_client(client_id)
            return

    # Buffer for incomplete socket messages
    buffer = ""
    while True:
        try:
            data = client_socket.recv(4096)
            if not data:
                break
            buffer += data.decode('utf-8')
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                if not line.strip():
                    continue
                try:
                    message = json.loads(line)
                    process_message(client_id, message)
                except json.JSONDecodeError:
                    continue
        except Exception as e:
            print(f"[SERVER] Client {client_id} disconnected with error: {e}")
            break

    cleanup_client(client_id)

def cleanup_client(client_id):
    with state_lock:
        if client_id in game_state["players"]:
            name = game_state["players"][client_id]["name"]
            print(f"[SERVER] Player {name} (ID: {client_id}) disconnected.")
            game_state["kill_feed"].append(f"{name} left the game.")
            del game_state["players"][client_id]
        if client_id in clients:
            try:
                clients[client_id].close()
            except:
                pass
            del clients[client_id]

def process_message(client_id, message):
    global bullet_id_counter
    msg_type = message.get("type")

    with state_lock:
        if client_id not in game_state["players"]:
            return

        player = game_state["players"][client_id]
        if not player["is_alive"]:
            # If dead, only accept join (respawn) or skip movement
            if msg_type == "respawn":
                player["x"] = random.randint(200, WIDTH - 200)
                player["y"] = random.randint(200, HEIGHT - 200)
                player["health"] = 100
                player["is_alive"] = True
                game_state["kill_feed"].append(f"{player['name']} respawned!")
            return

        if msg_type == "join":
            player["name"] = message.get("name", player["name"])[:12]  # Limit name to 12 chars
            game_state["kill_feed"].append(f"{player['name']} joined the match!")

        elif msg_type == "update":
            # Update player movement and heading angle
            px = message.get("x", player["x"])
            py = message.get("y", player["y"])

            # Simple server-side boundary validation
            px = max(PLAYER_RADIUS, min(WIDTH - PLAYER_RADIUS, px))
            py = max(PLAYER_RADIUS, min(HEIGHT - PLAYER_RADIUS, py))

            # Simple obstacle collision check
            collision = False
            for obs in game_state["obstacles"]:
                if math.hypot(px - obs["x"], py - obs["y"]) < (PLAYER_RADIUS + obs["radius"]):
                    collision = True
                    break

            if not collision:
                player["x"] = px
                player["y"] = py

            player["angle"] = message.get("angle", player["angle"])

        elif msg_type == "shoot":
            # Fire bullet from player's location in direction of angle
            bx = message.get("x", player["x"])
            by = message.get("y", player["y"])
            b_angle = message.get("angle", player["angle"])

            dx = math.cos(b_angle)
            dy = math.sin(b_angle)

            # Start bullet slightly outside the player radius
            start_dist = PLAYER_RADIUS + 5
            bullet_x = bx + dx * start_dist
            bullet_y = by + dy * start_dist

            game_state["bullets"].append({
                "id": bullet_id_counter,
                "x": bullet_x,
                "y": bullet_y,
                "dx": dx * BULLET_SPEED,
                "dy": dy * BULLET_SPEED,
                "owner_id": client_id
            })
            bullet_id_counter += 1

def update_game_physics():
    """Updates bullets, safe zone, and handles collision detection."""
    global game_state

    with state_lock:
        # 1. Update Safe Zone Shrinking
        sz = game_state["safe_zone"]
        if sz["radius"] > sz["target_radius"]:
            sz["radius"] = max(sz["target_radius"], sz["radius"] - SAFE_ZONE_SHRINK_RATE / TICK_RATE)

        # Trigger zone shrinking progression
        # Let's periodically reduce target radius if matches are ongoing
        current_time = time.time()
        # Every 30 seconds, reduce target radius
        if not hasattr(update_game_physics, "last_shrink_time"):
            update_game_physics.last_shrink_time = current_time

        if current_time - update_game_physics.last_shrink_time > 20:
            sz["target_radius"] = max(50.0, sz["target_radius"] - 100.0)
            update_game_physics.last_shrink_time = current_time
            game_state["kill_feed"].append("Safe zone is shrinking!")

        # 2. Check Safe Zone damage for players
        for pid, player in game_state["players"].items():
            if player["is_alive"]:
                dist_to_center = math.hypot(player["x"] - sz["x"], player["y"] - sz["y"])
                if dist_to_center > sz["radius"]:
                    player["health"] -= SAFE_ZONE_DAMAGE
                    if player["health"] <= 0:
                        player["health"] = 0
                        player["is_alive"] = False
                        game_state["kill_feed"].append(f"{player['name']} died in the Safe Zone.")

        # 3. Update Bullets
        remaining_bullets = []
        for bullet in game_state["bullets"]:
            bullet["x"] += bullet["dx"]
            bullet["y"] += bullet["dy"]

            # Check map boundary
            if not (0 <= bullet["x"] <= WIDTH and 0 <= bullet["y"] <= HEIGHT):
                continue

            # Check obstacle collisions
            hit_obstacle = False
            for obs in game_state["obstacles"]:
                if math.hypot(bullet["x"] - obs["x"], bullet["y"] - obs["y"]) < (BULLET_RADIUS + obs["radius"]):
                    hit_obstacle = True
                    break
            if hit_obstacle:
                continue

            # Check player collisions
            hit_player = False
            for pid, player in game_state["players"].items():
                if pid == bullet["owner_id"] or not player["is_alive"]:
                    continue
                # Collision distance
                dist = math.hypot(bullet["x"] - player["x"], bullet["y"] - player["y"])
                if dist < (BULLET_RADIUS + PLAYER_RADIUS):
                    # Hit!
                    hit_player = True
                    player["health"] -= 20  # standard bullet damage
                    if player["health"] <= 0:
                        player["health"] = 0
                        player["is_alive"] = False

                        # Award kill
                        owner_id = bullet["owner_id"]
                        killer_name = "Someone"
                        if owner_id in game_state["players"]:
                            game_state["players"][owner_id]["kills"] += 1
                            killer_name = game_state["players"][owner_id]["name"]

                        game_state["kill_feed"].append(f"{killer_name} knocked out {player['name']}!")

                    break  # bullet hit a player, destroy it

            if not hit_player:
                remaining_bullets.append(bullet)

        game_state["bullets"] = remaining_bullets

        # Keep kill feed size manageable
        if len(game_state["kill_feed"]) > 5:
            game_state["kill_feed"] = game_state["kill_feed"][-5:]

def game_loop():
    """Main tick loop of the server to run physics and broadcast state."""
    while True:
        start_time = time.time()

        update_game_physics()
        broadcast_state()

        # Maintain Tick Rate
        elapsed = time.time() - start_time
        sleep_time = (1.0 / TICK_RATE) - elapsed
        if sleep_time > 0:
            time.sleep(sleep_time)

def broadcast_state():
    """Broadcasts current game state to all connected clients."""
    with state_lock:
        if not clients:
            return

        state_msg = {
            "type": "state",
            "players": game_state["players"],
            "bullets": game_state["bullets"],
            "safe_zone": game_state["safe_zone"],
            "kill_feed": game_state["kill_feed"]
        }

        data_to_send = (json.dumps(state_msg) + "\n").encode('utf-8')

        for pid, client_socket in list(clients.items()):
            try:
                client_socket.sendall(data_to_send)
            except Exception:
                # Disconnection handled in receive loop, but cleanup just in case
                pass

def main():
    global next_client_id
    host_ip = get_local_ip()
    port = 5555

    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Allow port re-use immediately
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        server_socket.bind(("0.0.0.0", port))
        server_socket.listen()
    except Exception as e:
        print(f"[SERVER ERROR] Could not start server on port {port}: {e}")
        return

    print("=================================================================")
    print("🎮 FREE FIRE OFFLINE MULTIPLAYER SERVER STARTED 🎮")
    print(f"🌍 Local IP Address: {host_ip}")
    print(f"🔌 Port: {port}")
    print("-----------------------------------------------------------------")
    print("💡 To connect, make sure other players are connected to your ")
    print("   Hotspot or Wi-Fi network, and use the IP address shown above!")
    print("=================================================================")

    # Start the game loop thread
    game_thread = threading.Thread(target=game_loop, daemon=True)
    game_thread.start()

    try:
        while True:
            client_socket, client_address = server_socket.accept()
            with state_lock:
                client_id = next_client_id
                clients[client_id] = client_socket
                next_client_id += 1

            # Handle client in a new thread
            t = threading.Thread(target=handle_client, args=(client_socket, client_id), daemon=True)
            t.start()
    except KeyboardInterrupt:
        print("\n[SERVER] Shutting down...")
    finally:
        server_socket.close()

if __name__ == "__main__":
    main()
