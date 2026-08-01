import socket
import threading
import json
import time
import random
import math

# Game Constants
MAP_SIZE = 2000
MAX_PLAYERS = 20
PORT = 5555

# Lock for state updates
state_lock = threading.Lock()

class GameServer:
    def __init__(self):
        self.players = {} # id -> dict
        self.bullets = [] # list of dicts
        self.items = []   # list of dicts
        self.zone = {
            "x": MAP_SIZE / 2,
            "y": MAP_SIZE / 2,
            "r": MAP_SIZE * 0.7, # initial radius
            "target_x": MAP_SIZE / 2,
            "target_y": MAP_SIZE / 2,
            "target_r": MAP_SIZE * 0.7,
            "shrink_speed": 1.0,
            "damage_timer": 0
        }
        self.next_player_id = 1
        self.running = True

        # Spawn initial loot items
        self.spawn_loot()

    def spawn_loot(self):
        # Spawn medkits, shield potions, and weapon upgrades
        item_types = ["medkit", "shield", "weapon"]
        for _ in range(40):
            self.items.append({
                "id": random.randint(1000, 99999),
                "type": random.choice(item_types),
                "x": random.randint(50, MAP_SIZE - 50),
                "y": random.randint(50, MAP_SIZE - 50)
            })

    def update_zone(self, dt):
        # Zone shrinking logic
        # Free Fire zone shrinks in stages
        # If target radius is reached, set a new smaller target after some time
        zone = self.zone
        if zone["r"] > zone["target_r"]:
            # Shrink towards target
            dx = zone["target_x"] - zone["x"]
            dy = zone["target_y"] - zone["y"]
            dist = math.hypot(dx, dy)

            # Move center
            if dist > 1:
                zone["x"] += (dx / dist) * zone["shrink_speed"] * dt * 5
                zone["y"] += (dy / dist) * zone["shrink_speed"] * dt * 5

            # Shrink radius
            zone["r"] -= zone["shrink_speed"] * dt * 10
            if zone["r"] < zone["target_r"]:
                zone["r"] = zone["target_r"]
        else:
            # If target reached, wait and plan next shrink
            # Let's check randomly or on a timer. For simplicity, let's keep planning new targets
            # as long as current radius is > 100.
            if zone["r"] > 150 and random.random() < 0.005: # occasional shrinking trigger
                zone["target_r"] = zone["r"] * 0.6
                # Target center should be somewhere inside the current zone so players aren't forced too far
                max_offset = zone["r"] - zone["target_r"]
                angle = random.uniform(0, 2 * math.pi)
                offset = random.uniform(0, max_offset)
                zone["target_x"] = zone["x"] + math.cos(angle) * offset
                zone["target_y"] = zone["y"] + math.sin(angle) * offset
                zone["shrink_speed"] = random.uniform(1.0, 2.5)

        # Apply outside-zone damage to players
        zone["damage_timer"] += dt
        if zone["damage_timer"] >= 1.0: # Every second
            zone["damage_timer"] = 0
            for pid, p in list(self.players.items()):
                if p["alive"]:
                    dx = p["x"] - zone["x"]
                    dy = p["y"] - zone["y"]
                    dist = math.hypot(dx, dy)
                    if dist > zone["r"]:
                        # Outside zone damage depends on how small the zone is
                        dmg = int(5 * (MAP_SIZE / (zone["r"] + 100)))
                        dmg = max(2, min(dmg, 20)) # Clamp damage between 2 and 20
                        p["health"] -= dmg
                        if p["health"] <= 0:
                            p["health"] = 0
                            p["alive"] = False
                            p["killer"] = "Safe Zone"

    def update_bullets(self, dt):
        # Move bullets and detect collision
        active_bullets = []
        for b in self.bullets:
            b["x"] += b["dx"] * dt * 600
            b["y"] += b["dy"] * dt * 600

            # Check map bounds
            if b["x"] < 0 or b["x"] > MAP_SIZE or b["y"] < 0 or b["y"] > MAP_SIZE:
                continue

            # Check collision with players
            hit_player = False
            for pid, p in list(self.players.items()):
                if p["alive"] and pid != b["owner_id"]:
                    dx = p["x"] - b["x"]
                    dy = p["y"] - b["y"]
                    if math.hypot(dx, dy) < 20: # player radius 20
                        # Calculate damage based on bullet power / weapon level
                        dmg = 15 * b["level"]
                        # Shield absorbs 50% damage
                        if p["shield"] > 0:
                            shield_dmg = min(p["shield"], dmg // 2)
                            p["shield"] -= shield_dmg
                            p["health"] -= (dmg - shield_dmg)
                        else:
                            p["health"] -= dmg

                        if p["health"] <= 0:
                            p["health"] = 0
                            p["alive"] = False
                            p["killer"] = self.players.get(b["owner_id"], {}).get("name", "Someone")
                            # Reward killer
                            if b["owner_id"] in self.players:
                                self.players[b["owner_id"]]["kills"] += 1

                        hit_player = True
                        break

            if not hit_player:
                active_bullets.append(b)
        self.bullets = active_bullets

    def check_item_pickups(self):
        # Auto pickup when player is close to item
        for pid, p in list(self.players.items()):
            if not p["alive"]:
                continue
            active_items = []
            for item in self.items:
                dx = p["x"] - item["x"]
                dy = p["y"] - item["y"]
                if math.hypot(dx, dy) < 25: # pickup range
                    if item["type"] == "medkit":
                        p["medkits"] += 1
                    elif item["type"] == "shield":
                        p["shield"] = min(100, p["shield"] + 50)
                    elif item["type"] == "weapon":
                        p["weapon_level"] = min(3, p["weapon_level"] + 1)
                else:
                    active_items.append(item)
            self.items = active_items

    def game_loop(self):
        last_time = time.time()
        while self.running:
            now = time.time()
            dt = now - last_time
            last_time = now

            with state_lock:
                self.update_zone(dt)
                self.update_bullets(dt)
                self.check_item_pickups()

            time.sleep(0.015) # ~60 ticks per second

    def handle_client(self, conn, player_id):
        # Send initial registration info
        try:
            conn.sendall(json.dumps({"type": "init", "id": player_id, "map_size": MAP_SIZE}).encode() + b"\n")
        except Exception as e:
            print(f"Error initiating client {player_id}: {e}")
            conn.close()
            return

        rfile = conn.makefile('r', encoding='utf-8')
        while self.running:
            try:
                line = rfile.readline()
                if not line:
                    break
                data = json.loads(line)

                with state_lock:
                    if player_id in self.players:
                        p = self.players[player_id]
                        if p["alive"]:
                            # Handle movement update
                            p["x"] = max(10, min(MAP_SIZE - 10, data.get("x", p["x"])))
                            p["y"] = max(10, min(MAP_SIZE - 10, data.get("y", p["y"])))
                            p["angle"] = data.get("angle", p["angle"])
                            p["name"] = data.get("name", p["name"])

                            # Handle medkit usage
                            if data.get("use_medkit", False) and p["medkits"] > 0 and p["health"] < 100:
                                p["medkits"] -= 1
                                p["health"] = min(100, p["health"] + 40)

                            # Handle shooting
                            if data.get("shoot", False):
                                # Determine bullet speed / spacing based on weapon level
                                level = p["weapon_level"]
                                # spawn bullet in the direction of the angle
                                angle = p["angle"]
                                dx = math.cos(angle)
                                dy = math.sin(angle)
                                # Start bullet slightly in front of the player
                                bx = p["x"] + dx * 25
                                by = p["y"] + dy * 25
                                self.bullets.append({
                                    "owner_id": player_id,
                                    "x": bx,
                                    "y": by,
                                    "dx": dx,
                                    "dy": dy,
                                    "level": level
                                })
                        else:
                            # If dead and player sent a respawn request
                            if data.get("respawn", False):
                                p["health"] = 100
                                p["shield"] = 0
                                p["weapon_level"] = 1
                                p["medkits"] = 0
                                p["kills"] = 0
                                p["alive"] = True
                                p["x"] = random.randint(100, MAP_SIZE - 100)
                                p["y"] = random.randint(100, MAP_SIZE - 100)
                                if "killer" in p:
                                    p.pop("killer")

                # Send current state back to client
                with state_lock:
                    state = {
                        "type": "state",
                        "players": list(self.players.values()),
                        "bullets": self.bullets,
                        "items": self.items,
                        "zone": {
                            "x": self.zone["x"],
                            "y": self.zone["y"],
                            "r": self.zone["r"]
                        }
                    }
                conn.sendall(json.dumps(state).encode() + b"\n")

            except Exception as e:
                print(f"Error serving client {player_id}: {e}")
                break

        # Cleanup client
        with state_lock:
            if player_id in self.players:
                del self.players[player_id]
        conn.close()
        print(f"Player {player_id} disconnected.")

    def run(self):
        # Start game logic thread
        threading.Thread(target=self.game_loop, daemon=True).start()

        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            server_socket.bind(("0.0.0.0", PORT))
            server_socket.listen(MAX_PLAYERS)
            print(f"Server is listening on 0.0.0.0:{PORT} (Local Hotspot / WiFi Mode)")
            print("To connect, run client.py and enter this server's IP address.")
        except Exception as e:
            print(f"Could not start server: {e}")
            self.running = False
            return

        while self.running:
            try:
                conn, addr = server_socket.accept()
                player_id = self.next_player_id
                self.next_player_id += 1
                print(f"New player connected from {addr}, assigned ID: {player_id}")

                # Add default player structure
                with state_lock:
                    self.players[player_id] = {
                        "id": player_id,
                        "name": f"Player {player_id}",
                        "x": random.randint(100, MAP_SIZE - 100),
                        "y": random.randint(100, MAP_SIZE - 100),
                        "angle": 0.0,
                        "health": 100,
                        "shield": 0,
                        "weapon_level": 1,
                        "medkits": 0,
                        "kills": 0,
                        "alive": True
                    }

                threading.Thread(target=self.handle_client, args=(conn, player_id), daemon=True).start()
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Accept socket error: {e}")
                break

        self.running = False
        server_socket.close()

if __name__ == "__main__":
    server = GameServer()
    server.run()
