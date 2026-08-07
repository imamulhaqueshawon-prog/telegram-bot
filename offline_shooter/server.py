import socket
import threading
import time
import json
import random
import math

# Game Configuration
HOST = '0.0.0.0'
PORT = 5555
MAP_SIZE = 2000
MAX_HP = 100
PLAYER_RADIUS = 20
BULLET_SPEED = 12
BULLET_DAMAGE = 15
SAFE_ZONE_SHRINK_INTERVAL = 30  # seconds between shrinks
SAFE_ZONE_SHRINK_DURATION = 15  # seconds during which the zone shrinks
MIN_SAFE_ZONE_RADIUS = 100

class GameServer:
    def __init__(self):
        self.players = {}  # player_id -> dict(x, y, hp, angle, name, kills, alive, color)
        self.bullets = []  # list of dict(x, y, dx, dy, owner_id, id)
        self.obstacles = []  # list of dict(x, y, w, h)
        self.player_count = 0
        self.lock = threading.Lock()

        # Safe Zone State
        self.zone_center_x = MAP_SIZE / 2
        self.zone_center_y = MAP_SIZE / 2
        self.zone_radius = MAP_SIZE * 0.7  # Start with large safe zone
        self.target_zone_center_x = self.zone_center_x
        self.target_zone_center_y = self.zone_center_y
        self.target_zone_radius = self.zone_radius
        self.zone_timer = 0
        self.is_shrinking = False
        self.shrink_start_time = 0

        # Game Phase: "LOBBY", "RUNNING", "ENDED"
        self.game_phase = "LOBBY"
        self.winner_name = ""
        self.lobby_countdown = 0
        self.lobby_start_time = None

        self.generate_obstacles()

    def generate_obstacles(self):
        # Generate random rectangular obstacles (crates, rocks, walls)
        random.seed(42)  # Fixed seed so layout is deterministic or consistent if needed
        # We can spawn 40 obstacles
        for _ in range(40):
            w = random.randint(50, 120)
            h = random.randint(50, 120)
            x = random.randint(100, MAP_SIZE - 200)
            y = random.randint(100, MAP_SIZE - 200)
            # Avoid placing too close to center spawn
            if abs(x - MAP_SIZE/2) < 200 and abs(y - MAP_SIZE/2) < 200:
                continue
            self.obstacles.append({"x": x, "y": y, "w": w, "h": h})

    def reset_game(self):
        with self.lock:
            self.bullets.clear()
            self.zone_center_x = MAP_SIZE / 2
            self.zone_center_y = MAP_SIZE / 2
            self.zone_radius = MAP_SIZE * 0.7
            self.target_zone_center_x = self.zone_center_x
            self.target_zone_center_y = self.zone_center_y
            self.target_zone_radius = self.zone_radius
            self.zone_timer = time.time()
            self.is_shrinking = False
            self.game_phase = "RUNNING"
            self.winner_name = ""

            # Spawn players randomly in the map
            for p_id, player in self.players.items():
                player["hp"] = MAX_HP
                player["alive"] = True
                player["kills"] = 0
                # Find a safe spawn position away from obstacles
                spawn_ok = False
                while not spawn_ok:
                    px = random.randint(200, MAP_SIZE - 200)
                    py = random.randint(200, MAP_SIZE - 200)
                    # Check collision with obstacles
                    collision = False
                    for obs in self.obstacles:
                        if (px + PLAYER_RADIUS > obs["x"] and px - PLAYER_RADIUS < obs["x"] + obs["w"] and
                            py + PLAYER_RADIUS > obs["y"] and py - PLAYER_RADIUS < obs["y"] + obs["h"]):
                            collision = True
                            break
                    if not collision:
                        player["x"] = px
                        player["y"] = py
                        spawn_ok = True

    def start_lobby_countdown(self):
        if self.lobby_start_time is None:
            self.lobby_start_time = time.time()

    def update_game_state(self):
        while True:
            time.sleep(1 / 30.0)  # 30 ticks per second

            with self.lock:
                now = time.time()

                # 1. Manage Lobby & Transitions
                alive_players = [p for p in self.players.values() if p["alive"]]
                total_players = len(self.players)

                if self.game_phase == "LOBBY":
                    if total_players >= 1:  # Start countdown if at least 1 player is connected
                        if self.lobby_start_time is None:
                            self.lobby_start_time = now
                        elapsed = now - self.lobby_start_time
                        remaining = max(0, 10 - int(elapsed))  # 10 seconds lobby countdown
                        self.lobby_countdown = remaining
                        if elapsed >= 10:
                            self.reset_game()
                    else:
                        self.lobby_start_time = None
                        self.lobby_countdown = 10

                elif self.game_phase == "RUNNING":
                    # Update Safe Zone Shrinking
                    zone_elapsed = now - self.zone_timer
                    if not self.is_shrinking:
                        if zone_elapsed >= SAFE_ZONE_SHRINK_INTERVAL:
                            # Start shrinking to a smaller radius
                            self.is_shrinking = True
                            self.shrink_start_time = now
                            new_radius = max(MIN_SAFE_ZONE_RADIUS, self.zone_radius * 0.6)
                            # Calculate new center inside the current circle
                            max_offset = self.zone_radius - new_radius
                            angle = random.uniform(0, 2 * math.pi)
                            dist = random.uniform(0, max_offset) if max_offset > 0 else 0
                            self.target_zone_center_x = self.zone_center_x + dist * math.cos(angle)
                            self.target_zone_center_y = self.zone_center_y + dist * math.sin(angle)
                            self.target_zone_radius = new_radius
                    else:
                        shrink_elapsed = now - self.shrink_start_time
                        if shrink_elapsed >= SAFE_ZONE_SHRINK_DURATION:
                            self.zone_center_x = self.target_zone_center_x
                            self.zone_center_y = self.target_zone_center_y
                            self.zone_radius = self.target_zone_radius
                            self.is_shrinking = False
                            self.zone_timer = now
                        else:
                            # Interpolate size & position
                            t = shrink_elapsed / SAFE_ZONE_SHRINK_DURATION
                            self.zone_center_x = self.zone_center_x + (self.target_zone_center_x - self.zone_center_x) * (t - (t-1/30.0 if t-1/30.0 > 0 else 0)) # incremental step or clean formula:
                            # Let's do standard linear interpolation based on current step:
                            self.zone_center_x = self.zone_center_x + (self.target_zone_center_x - self.zone_center_x) / (SAFE_ZONE_SHRINK_DURATION * 30)
                            self.zone_center_y = self.zone_center_y + (self.target_zone_center_y - self.zone_center_y) / (SAFE_ZONE_SHRINK_DURATION * 30)
                            self.zone_radius = self.zone_radius + (self.target_zone_radius - self.zone_radius) / (SAFE_ZONE_SHRINK_DURATION * 30)

                    # 2. Apply Zone Damage to Players
                    # Damage applied once per second
                    if int(now * 10) % 10 == 0:  # approximately every second
                        for p_id, player in self.players.items():
                            if player["alive"]:
                                dist_to_center = math.hypot(player["x"] - self.zone_center_x, player["y"] - self.zone_center_y)
                                if dist_to_center > self.zone_radius:
                                    player["hp"] -= 3  # Safe zone damage
                                    if player["hp"] <= 0:
                                        player["hp"] = 0
                                        player["alive"] = False

                    # 3. Update Bullets
                    next_bullets = []
                    for b in self.bullets:
                        b["x"] += b["dx"]
                        b["y"] += b["dy"]

                        # Boundary check
                        if b["x"] < 0 or b["x"] > MAP_SIZE or b["y"] < 0 or b["y"] > MAP_SIZE:
                            continue

                        # Obstacle hit check
                        hit_obs = False
                        for obs in self.obstacles:
                            if obs["x"] <= b["x"] <= obs["x"] + obs["w"] and obs["y"] <= b["y"] <= obs["y"] + obs["h"]:
                                hit_obs = True
                                break
                        if hit_obs:
                            continue

                        # Player hit check
                        hit_player = False
                        for p_id, p in self.players.items():
                            if p_id != b["owner_id"] and p["alive"]:
                                dist = math.hypot(p["x"] - b["x"], p["y"] - b["y"])
                                if dist <= PLAYER_RADIUS:
                                    # Hit registered!
                                    p["hp"] -= BULLET_DAMAGE
                                    hit_player = True
                                    if p["hp"] <= 0:
                                        p["hp"] = 0
                                        p["alive"] = False
                                        # Award kill to bullet owner
                                        if b["owner_id"] in self.players:
                                            self.players[b["owner_id"]]["kills"] += 1
                                    break

                        if not hit_player:
                            next_bullets.append(b)
                    self.bullets = next_bullets

                    # 4. Check for Winner (Battle Royale condition)
                    # Show winner when 1 player survives out of >=2 players, or when only 1 is left and game was running
                    if total_players >= 1:
                        if len(alive_players) == 1 and total_players > 1:
                            self.game_phase = "ENDED"
                            self.winner_name = alive_players[0]["name"]
                            self.lobby_start_time = now
                        elif len(alive_players) == 0:
                            self.game_phase = "ENDED"
                            self.winner_name = "No one (Draw)"
                            self.lobby_start_time = now

                elif self.game_phase == "ENDED":
                    elapsed = now - self.lobby_start_time
                    self.lobby_countdown = max(0, 10 - int(elapsed))
                    if elapsed >= 10:
                        self.reset_game()

    def handle_client(self, conn, addr, player_id):
        print(f"[NEW CONNECTION] {addr} connected.")
        conn.settimeout(10.0)

        # Initial default player info
        nickname = f"Player {player_id}"
        color = (random.randint(50, 255), random.randint(50, 255), random.randint(50, 255))

        with self.lock:
            self.players[player_id] = {
                "id": player_id,
                "x": MAP_SIZE / 2,
                "y": MAP_SIZE / 2,
                "hp": MAX_HP,
                "angle": 0.0,
                "name": nickname,
                "kills": 0,
                "alive": False,  # Starts as dead/lobby until game starts
                "color": color
            }
            self.player_count += 1

        buffer = ""
        try:
            while True:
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
                    except json.JSONDecodeError:
                        continue

                    action = msg.get("action")

                    if action == "join":
                        with self.lock:
                            name = msg.get("name", f"Player {player_id}").strip()
                            if name:
                                self.players[player_id]["name"] = name[:15]
                            # Let them have their color
                            self.players[player_id]["color"] = msg.get("color", color)

                    elif action == "update" or action == "heartbeat":
                        with self.lock:
                            # Receive updated position and angle if player is alive
                            if self.players[player_id]["alive"]:
                                next_x = msg.get("x", self.players[player_id]["x"])
                                next_y = msg.get("y", self.players[player_id]["y"])

                                # Validate movement and prevent wall clipping
                                self.players[player_id]["x"] = max(PLAYER_RADIUS, min(MAP_SIZE - PLAYER_RADIUS, next_x))
                                self.players[player_id]["y"] = max(PLAYER_RADIUS, min(MAP_SIZE - PLAYER_RADIUS, next_y))
                                self.players[player_id]["angle"] = msg.get("angle", self.players[player_id]["angle"])
                            else:
                                # When not alive, player can still send heartbeats to keep the state sync moving
                                pass

                    elif action == "shoot":
                        with self.lock:
                            if self.players[player_id]["alive"] and self.game_phase == "RUNNING":
                                # Bullet starting from player's center heading in dynamic angle direction
                                angle = msg.get("angle", 0.0)
                                dx = math.cos(angle) * BULLET_SPEED
                                dy = math.sin(angle) * BULLET_SPEED

                                bullet = {
                                    "id": random.randint(0, 1000000),
                                    "x": self.players[player_id]["x"] + math.cos(angle) * (PLAYER_RADIUS + 5),
                                    "y": self.players[player_id]["y"] + math.sin(angle) * (PLAYER_RADIUS + 5),
                                    "dx": dx,
                                    "dy": dy,
                                    "owner_id": player_id
                                }
                                self.bullets.append(bullet)

                    # Prepare state response
                    with self.lock:
                        state = {
                            "your_id": player_id,
                            "game_phase": self.game_phase,
                            "winner_name": self.winner_name,
                            "countdown": self.lobby_countdown,
                            "zone": {
                                "x": self.zone_center_x,
                                "y": self.zone_center_y,
                                "r": self.zone_radius,
                                "is_shrinking": self.is_shrinking
                            },
                            "players": self.players,
                            "bullets": self.bullets,
                            "obstacles": self.obstacles,
                            "map_size": MAP_SIZE
                        }

                    response_str = json.dumps(state) + "\n"
                    conn.sendall(response_str.encode('utf-8'))

        except Exception as e:
            print(f"[ERROR] Client connection exception: {e}")
        finally:
            with self.lock:
                if player_id in self.players:
                    del self.players[player_id]
            conn.close()
            print(f"[DISCONNECT] Player {player_id} disconnected.")

    def run(self):
        # Start game logic update thread
        update_thread = threading.Thread(target=self.update_game_state, daemon=True)
        update_thread.start()

        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            server_socket.bind((HOST, PORT))
        except Exception as e:
            print(f"[ERROR] Could not bind server to port {PORT}: {e}")
            return

        server_socket.listen()
        print(f"[SERVER STARTED] Listening on {HOST}:{PORT}")

        next_id = 1
        try:
            while True:
                conn, addr = server_socket.accept()
                client_thread = threading.Thread(target=self.handle_client, args=(conn, addr, next_id), daemon=True)
                client_thread.start()
                next_id += 1
        except KeyboardInterrupt:
            print("[SERVER SHUTTING DOWN]")
        finally:
            server_socket.close()

if __name__ == "__main__":
    server = GameServer()
    server.run()
