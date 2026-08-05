import socket
import threading
import json
import time
import math
import random

# Game constants
MAP_WIDTH = 2000
MAP_HEIGHT = 2000
TICK_RATE = 30
TICK_TIME = 1.0 / TICK_RATE

# Port and IP
HOST = "0.0.0.0"
PORT = 5555

class GameServer:
    def __init__(self):
        self.players = {}  # id -> dict of player properties
        self.bullets = []   # list of bullet dicts
        self.bullets_counter = 0

        # Safe zone parameters
        self.safe_zone_x = MAP_WIDTH // 2
        self.safe_zone_y = MAP_HEIGHT // 2
        self.safe_zone_radius = 1200.0
        self.target_safe_zone_radius = 1200.0
        self.safe_zone_shrink_speed = 0.5 # units per tick
        self.safe_zone_timer = 0
        self.safe_zone_phase = 0 # phases of shrinking

        self.clients = {}  # id -> socket
        self.lock = threading.Lock()

        self.running = True

    def reset_game(self):
        with self.lock:
            # Reset player healths, positions, kills
            for pid, player in self.players.items():
                player["x"] = random.randint(100, MAP_WIDTH - 100)
                player["y"] = random.randint(100, MAP_HEIGHT - 100)
                player["health"] = 100.0
                player["alive"] = True
                player["kills"] = 0
            self.bullets = []
            self.safe_zone_x = MAP_WIDTH // 2
            self.safe_zone_y = MAP_HEIGHT // 2
            self.safe_zone_radius = 1200.0
            self.target_safe_zone_radius = 1200.0
            self.safe_zone_phase = 0
            self.safe_zone_timer = 0

    def start(self):
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            server_socket.bind((HOST, PORT))
            server_socket.listen()
            print(f"Server successfully started on port {PORT}. Waiting for connections...")
        except Exception as e:
            print(f"Failed to bind/listen: {e}")
            return

        # Start game update loop thread
        game_loop_thread = threading.Thread(target=self.game_update_loop, daemon=True)
        game_loop_thread.start()

        client_id_counter = 1
        while self.running:
            try:
                conn, addr = server_socket.accept()
                print(f"New client connected from {addr}")
                pid = str(client_id_counter)
                client_id_counter += 1

                # Start individual client handling thread
                client_thread = threading.Thread(target=self.handle_client, args=(conn, pid), daemon=True)
                client_thread.start()
            except Exception as e:
                print(f"Exception in accepting connection: {e}")
                break

    def handle_client(self, conn, pid):
        # Initial handshake or setup
        with self.lock:
            self.clients[pid] = conn
            # Create a default player profile
            self.players[pid] = {
                "id": pid,
                "name": f"Player {pid}",
                "x": random.randint(100, MAP_WIDTH - 100),
                "y": random.randint(100, MAP_HEIGHT - 100),
                "angle": 0.0,
                "health": 100.0,
                "kills": 0,
                "alive": True,
                "color": (random.randint(50, 255), random.randint(50, 255), random.randint(50, 255))
            }

        # Send initial registration info
        try:
            init_msg = json.dumps({"type": "init", "id": pid}) + "\n"
            conn.sendall(init_msg.encode('utf-8'))
        except Exception as e:
            print(f"Failed to send init handshake to player {pid}: {e}")
            self.disconnect_player(pid)
            return

        buffer = ""
        while self.running:
            try:
                data = conn.recv(4096)
                if not data:
                    break
                buffer += data.decode('utf-8')
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    if not line:
                        continue
                    try:
                        msg = json.loads(line)
                        self.process_client_message(pid, msg)
                    except json.JSONDecodeError:
                        continue
            except Exception as e:
                print(f"Connection error with player {pid}: {e}")
                break

        self.disconnect_player(pid)

    def disconnect_player(self, pid):
        print(f"Player {pid} disconnected.")
        with self.lock:
            if pid in self.clients:
                try:
                    self.clients[pid].close()
                except:
                    pass
                del self.clients[pid]
            if pid in self.players:
                del self.players[pid]

    def process_client_message(self, pid, msg):
        m_type = msg.get("type")
        with self.lock:
            if pid not in self.players:
                return

            player = self.players[pid]

            if m_type == "update":
                if player["alive"]:
                    # Update position if valid
                    px = msg.get("x", player["x"])
                    py = msg.get("y", player["y"])
                    # Clamp position to map limits
                    player["x"] = max(10, min(MAP_WIDTH - 10, px))
                    player["y"] = max(10, min(MAP_HEIGHT - 10, py))
                    player["angle"] = msg.get("angle", player["angle"])

                # Client-reported name change
                if "name" in msg:
                    player["name"] = msg["name"]

            elif m_type == "shoot":
                if player["alive"]:
                    # Spawn bullet
                    bx = msg.get("x", player["x"])
                    by = msg.get("y", player["y"])
                    b_angle = msg.get("angle", player["angle"])

                    # Compute bullet velocity
                    speed = 20.0
                    vx = math.cos(b_angle) * speed
                    vy = math.sin(b_angle) * speed

                    self.bullets_counter += 1
                    bullet = {
                        "id": self.bullets_counter,
                        "x": bx,
                        "y": by,
                        "vx": vx,
                        "vy": vy,
                        "owner": pid
                    }
                    self.bullets.append(bullet)

            elif m_type == "respawn":
                if not player["alive"]:
                    player["x"] = random.randint(100, MAP_WIDTH - 100)
                    player["y"] = random.randint(100, MAP_HEIGHT - 100)
                    player["health"] = 100.0
                    player["alive"] = True
                    player["kills"] = 0

            elif m_type == "reset":
                # Admin/Request to reset game
                self.reset_game()

    def game_update_loop(self):
        while self.running:
            start_time = time.time()
            self.update_game_state()
            self.broadcast_game_state()

            elapsed = time.time() - start_time
            sleep_time = TICK_TIME - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

    def update_game_state(self):
        with self.lock:
            # 1. Update safe zone shrinking dynamics
            self.safe_zone_timer += 1
            # Shrink safe zone in phases
            # Phase 0: 0-30s static, then shrink
            # Phase 1: Shrink to 800
            # Phase 2: Shrink to 400
            # Phase 3: Shrink to 150
            # Phase 4: Shrink to 50

            # 30 seconds = 900 ticks at 30 FPS
            if self.safe_zone_timer == 300: # 10s wait initially
                self.target_safe_zone_radius = 800.0
                self.safe_zone_phase = 1
            elif self.safe_zone_timer == 900: # 30s
                self.target_safe_zone_radius = 400.0
                self.safe_zone_phase = 2
            elif self.safe_zone_timer == 1500: # 50s
                self.target_safe_zone_radius = 150.0
                self.safe_zone_phase = 3
            elif self.safe_zone_timer == 2100: # 70s
                self.target_safe_zone_radius = 50.0
                self.safe_zone_phase = 4

            # Perform gradual safe zone shrink
            if self.safe_zone_radius > self.target_safe_zone_radius:
                self.safe_zone_radius -= self.safe_zone_shrink_speed
                if self.safe_zone_radius < self.target_safe_zone_radius:
                    self.safe_zone_radius = self.target_safe_zone_radius

            # 2. Apply Zone damage to players outside safe zone
            # Every 1 second (30 ticks), check and deal damage
            if self.safe_zone_timer % 30 == 0:
                for player in self.players.values():
                    if player["alive"]:
                        dx = player["x"] - self.safe_zone_x
                        dy = player["y"] - self.safe_zone_y
                        dist = math.sqrt(dx*dx + dy*dy)
                        if dist > self.safe_zone_radius:
                            # Outside safe zone, apply damage proportional to the phase
                            damage = 2.0 + self.safe_zone_phase * 2.0
                            player["health"] -= damage
                            if player["health"] <= 0:
                                player["health"] = 0
                                player["alive"] = False

            # 3. Update bullets and check collisions
            remaining_bullets = []
            player_radius = 20.0
            bullet_radius = 5.0

            for bullet in self.bullets:
                # Move bullet
                bullet["x"] += bullet["vx"]
                bullet["y"] += bullet["vy"]

                # Check bounds
                if not (0 <= bullet["x"] <= MAP_WIDTH and 0 <= bullet["y"] <= MAP_HEIGHT):
                    continue # Bullets out of map are discarded

                # Check collision with players
                hit_player = None
                for pid, player in self.players.items():
                    if not player["alive"] or pid == bullet["owner"]:
                        continue

                    dx = bullet["x"] - player["x"]
                    dy = bullet["y"] - player["y"]
                    dist = math.sqrt(dx*dx + dy*dy)
                    if dist < (player_radius + bullet_radius):
                        hit_player = player
                        break

                if hit_player:
                    # Apply damage
                    hit_player["health"] -= 15.0 # Bullet deals 15 damage
                    if hit_player["health"] <= 0:
                        hit_player["health"] = 0
                        hit_player["alive"] = False
                        # Reward killer
                        killer_id = bullet["owner"]
                        if killer_id in self.players:
                            self.players[killer_id]["kills"] += 1
                else:
                    remaining_bullets.append(bullet)

            self.bullets = remaining_bullets

    def broadcast_game_state(self):
        with self.lock:
            state_msg = {
                "type": "state",
                "players": self.players,
                "bullets": [
                    {"x": b["x"], "y": b["y"], "id": b["id"]} for b in self.bullets
                ],
                "safe_zone": {
                    "x": self.safe_zone_x,
                    "y": self.safe_zone_y,
                    "radius": self.safe_zone_radius,
                    "timer": self.safe_zone_timer
                }
            }
            encoded_state = (json.dumps(state_msg) + "\n").encode('utf-8')
            client_conns = list(self.clients.values())

        for conn in client_conns:
            try:
                conn.sendall(encoded_state)
            except Exception:
                # Socket errors handled individually by client receive loop
                pass

if __name__ == "__main__":
    server = GameServer()
    try:
        server.start()
    except KeyboardInterrupt:
        print("Server shutting down...")
        server.running = False
