import socket
import threading
import json
import time
import random
import math

# Game Configuration
MAP_SIZE = 2500
TICK_RATE = 30 # Server tick rate
BROADCAST_RATE = 20 # State broadcast rate

# Weapon configurations: (damage, bullet_speed, cooldown_seconds, ammo_capacity, bullet_range, spread)
WEAPONS = {
    "Fist": {"damage": 15, "speed": 12, "cooldown": 0.5, "ammo": 0, "range": 50, "spread": 0},
    "Pistol": {"damage": 22, "speed": 22, "cooldown": 0.3, "ammo": 12, "range": 400, "spread": 0.05},
    "Rifle": {"damage": 30, "speed": 28, "cooldown": 0.15, "ammo": 30, "range": 600, "spread": 0.1},
    "Shotgun": {"damage": 18, "speed": 18, "cooldown": 0.8, "ammo": 5, "range": 250, "spread": 0.3}, # fires multiple pellets
    "Sniper": {"damage": 75, "speed": 40, "cooldown": 1.5, "ammo": 5, "range": 1000, "spread": 0.01}
}

class GameServer:
    def __init__(self, host="0.0.0.0", port=5555):
        self.host = host
        self.port = port
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        self.clients = {}  # client_id: socket
        self.players = {}  # player_id: dict of properties
        self.bullets = []  # list of dicts
        self.items = []    # list of dicts
        self.obstacles = [] # list of dicts (trees/rocks)
        self.kill_feed = [] # list of strings

        # Storm State
        self.storm_x = MAP_SIZE / 2
        self.storm_y = MAP_SIZE / 2
        self.storm_radius = MAP_SIZE * 0.7  # Start quite large
        self.storm_target_x = self.storm_x
        self.storm_target_y = self.storm_y
        self.storm_target_radius = self.storm_radius
        self.storm_timer = 45.0  # seconds in current phase
        self.storm_state = "waiting" # "waiting" or "shrinking"
        self.storm_phase = 1

        # Game State Machine
        self.game_state = "LOBBY"  # "LOBBY", "PLAYING", "GAMEOVER"
        self.lobby_countdown = 0
        self.winner_name = ""
        self.game_over_timer = 0

        self.lock = threading.Lock()
        self.running = True
        self.item_id_counter = 0

        self.init_map()

    def init_map(self):
        # Generate stationary obstacles (Trees and Rocks)
        random.seed(time.time())
        self.obstacles = []
        for i in range(40):
            obs_type = random.choice(["tree", "rock"])
            radius = random.randint(25, 45) if obs_type == "tree" else random.randint(20, 35)
            self.obstacles.append({
                "id": i,
                "type": obs_type,
                "x": random.randint(100, MAP_SIZE - 100),
                "y": random.randint(100, MAP_SIZE - 100),
                "radius": radius
            })

        # Generate Loot Items
        self.items = []
        self.item_id_counter = 0
        self.spawn_loot(50)

    def spawn_loot(self, count):
        item_types = ["Pistol", "Rifle", "Shotgun", "Sniper", "Medkit", "Ammo"]
        for _ in range(count):
            itype = random.choice(item_types)
            weapon_type = ""
            ammo_count = 0
            medkit_count = 0

            if itype in ["Pistol", "Rifle", "Shotgun", "Sniper"]:
                weapon_type = itype
                ammo_count = WEAPONS[itype]["ammo"] * 2
            elif itype == "Medkit":
                medkit_count = 1
            elif itype == "Ammo":
                ammo_count = random.randint(15, 40)

            self.items.append({
                "id": self.item_id_counter,
                "x": random.randint(100, MAP_SIZE - 100),
                "y": random.randint(100, MAP_SIZE - 100),
                "type": itype,
                "weapon_type": weapon_type,
                "ammo_count": ammo_count,
                "medkit_count": medkit_count,
                "active": True
            })
            self.item_id_counter += 1

    def spawn_bots(self, count):
        bot_names = ["Kalu_YTR", "ProKiller", "FreeFireBoss", "NoobSlayer", "HeadshotKing", "Bot_Milon", "Alpha_Romeo", "Viper_07", "Drakula", "Phantom"]
        colors = [
            [255, 100, 100], [100, 255, 100], [100, 100, 255],
            [255, 255, 100], [255, 100, 255], [100, 255, 255],
            [200, 100, 50], [150, 50, 150], [50, 150, 150], [220, 220, 220]
        ]

        for i in range(min(count, len(bot_names))):
            bot_id = f"bot_{i}"
            if bot_id in self.players:
                continue

            rx = random.randint(200, MAP_SIZE - 200)
            ry = random.randint(200, MAP_SIZE - 200)

            self.players[bot_id] = {
                "id": bot_id,
                "name": bot_names[i],
                "x": rx,
                "y": ry,
                "angle": random.uniform(0, math.pi * 2),
                "health": 100,
                "is_bot": True,
                "is_alive": True,
                "weapon": random.choice(["Fist", "Pistol"]),
                "ammo": 12,
                "medkits": random.randint(0, 2),
                "kills": 0,
                "color": colors[i % len(colors)],
                "target_x": rx,
                "target_y": ry,
                "bot_action_timer": 0,
                "shoot_cooldown": 0,
                "state": "patrol" # patrol, fleeing_storm, chase
            }

    def start(self):
        try:
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen()
            print(f"[*] Server listening on {self.host}:{self.port}")

            # Start game engine loop thread
            threading.Thread(target=self.game_loop, daemon=True).start()
            # Start broadcaster thread
            threading.Thread(target=self.broadcast_loop, daemon=True).start()

            while self.running:
                client_sock, client_addr = self.server_socket.accept()
                client_id = f"{client_addr[0]}:{client_addr[1]}"
                print(f"[+] Connection accepted from {client_id}")

                threading.Thread(target=self.handle_client, args=(client_sock, client_id), daemon=True).start()
        except Exception as e:
            print(f"[-] Server error: {e}")
        finally:
            self.server_socket.close()

    def handle_client(self, client_sock, client_id):
        self.clients[client_id] = client_sock

        # Send initial lobby greeting or map parameters
        welcome_msg = {
            "type": "welcome",
            "client_id": client_id,
            "map_size": MAP_SIZE,
            "obstacles": self.obstacles
        }
        self.send_to_client(client_sock, welcome_msg)

        # Buffer to accumulate incoming data and split by newline
        data_buffer = ""

        try:
            while self.running:
                data = client_sock.recv(4096)
                if not data:
                    break

                data_buffer += data.decode('utf-8')
                while "\n" in data_buffer:
                    line, data_buffer = data_buffer.split("\n", 1)
                    if not line.strip():
                        continue
                    try:
                        message = json.loads(line)
                        self.process_client_message(client_id, message)
                    except json.JSONDecodeError:
                        print(f"[-] JSON decode error from {client_id}")

        except Exception as e:
            print(f"[-] Error handling client {client_id}: {e}")
        finally:
            print(f"[-] Client {client_id} disconnected")
            with self.lock:
                if client_id in self.players:
                    p = self.players[client_id]
                    self.kill_feed.append(f"{p['name']} left the battlefield.")
                    if len(self.kill_feed) > 8:
                        self.kill_feed.pop(0)
                    del self.players[client_id]
                if client_id in self.clients:
                    del self.clients[client_id]
            client_sock.close()

    def send_to_client(self, sock, data):
        try:
            sock.sendall((json.dumps(data) + "\n").encode('utf-8'))
        except Exception:
            pass

    def process_client_message(self, client_id, message):
        msg_type = message.get("type")

        with self.lock:
            if msg_type == "join":
                # Add player to lobby
                name = message.get("name", "Player")[:12]
                color = message.get("color", [255, 255, 255])

                rx = random.randint(100, MAP_SIZE - 100)
                ry = random.randint(100, MAP_SIZE - 100)

                self.players[client_id] = {
                    "id": client_id,
                    "name": name,
                    "x": rx,
                    "y": ry,
                    "angle": 0,
                    "health": 100,
                    "is_bot": False,
                    "is_alive": True,
                    "weapon": "Fist",
                    "ammo": 0,
                    "medkits": 1,
                    "kills": 0,
                    "color": color
                }
                self.kill_feed.append(f"{name} joined the lobby.")
                if len(self.kill_feed) > 8:
                    self.kill_feed.pop(0)

            elif msg_type == "input":
                # Handle active movement and aim angles from playing clients
                if client_id in self.players and self.players[client_id]["is_alive"]:
                    player = self.players[client_id]

                    dx = message.get("dx", 0)
                    dy = message.get("dy", 0)
                    angle = message.get("angle", 0)

                    # Update angle
                    player["angle"] = angle

                    # Compute tentative movement
                    speed = 6.5
                    if player["weapon"] == "Sniper":
                        speed = 4.5
                    elif player["weapon"] == "Fist":
                        speed = 8.0

                    new_x = player["x"] + dx * speed
                    new_y = player["y"] + dy * speed

                    # Collide with map edges
                    new_x = max(20, min(MAP_SIZE - 20, new_x))
                    new_y = max(20, min(MAP_SIZE - 20, new_y))

                    # Collide with stationary obstacles
                    collision = False
                    for obs in self.obstacles:
                        dist = math.hypot(new_x - obs["x"], new_y - obs["y"])
                        if dist < (obs["radius"] + 15):
                            collision = True
                            break

                    if not collision:
                        player["x"] = new_x
                        player["y"] = new_y

            elif msg_type == "shoot":
                if client_id in self.players and self.players[client_id]["is_alive"]:
                    self.shoot_weapon(client_id)

            elif msg_type == "use_medkit":
                if client_id in self.players and self.players[client_id]["is_alive"]:
                    p = self.players[client_id]
                    if p["medkits"] > 0 and p["health"] < 100:
                        p["medkits"] -= 1
                        p["health"] = min(100, p["health"] + 50)

            elif msg_type == "start_game":
                # Manually start the game if in LOBBY mode
                if self.game_state == "LOBBY":
                    self.start_battle_royale()

    def shoot_weapon(self, player_id):
        player = self.players[player_id]
        w_type = player["weapon"]
        w_cfg = WEAPONS[w_type]

        # Check Ammo (except Fist)
        if w_type != "Fist" and player["ammo"] <= 0:
            return

        if w_type != "Fist":
            player["ammo"] -= 1

        # Get aiming angles
        base_angle = player["angle"]

        # Generate bullets
        bullets_to_spawn = []
        if w_type == "Shotgun":
            # Shotgun fires 5 spreading pellets
            for i in range(5):
                spread_angle = base_angle + random.uniform(-w_cfg["spread"], w_cfg["spread"])
                bullets_to_spawn.append(spread_angle)
        else:
            spread_angle = base_angle + random.uniform(-w_cfg["spread"], w_cfg["spread"])
            bullets_to_spawn.append(spread_angle)

        for angle in bullets_to_spawn:
            vx = math.cos(angle) * w_cfg["speed"]
            vy = math.sin(angle) * w_cfg["speed"]

            # Bullet spawns slightly in front of player
            bx = player["x"] + math.cos(base_angle) * 25
            by = player["y"] + math.sin(base_angle) * 25

            self.bullets.append({
                "owner_id": player_id,
                "x": bx,
                "y": by,
                "vx": vx,
                "vy": vy,
                "damage": w_cfg["damage"],
                "range_left": w_cfg["range"]
            })

    def start_battle_royale(self):
        self.game_state = "PLAYING"
        self.kill_feed.append("BATTLE ROYALE STARTED! SURVIVE!")

        # Reset players
        for p in self.players.values():
            p["health"] = 100
            p["is_alive"] = True
            p["weapon"] = "Fist"
            p["ammo"] = 0
            p["medkits"] = 1
            p["kills"] = 0
            # Put them in random locations
            p["x"] = random.randint(200, MAP_SIZE - 200)
            p["y"] = random.randint(200, MAP_SIZE - 200)

        # Spawn some smart bots to make the game fun!
        # Always fill the game with bots so there is constant action
        num_human_players = sum(1 for p in self.players.values() if not p["is_bot"])
        bots_to_spawn = max(5, 12 - num_human_players)
        self.spawn_bots(bots_to_spawn)

        # Re-initialize Map and Loot
        self.init_map()

        # Storm reset
        self.storm_x = MAP_SIZE / 2
        self.storm_y = MAP_SIZE / 2
        self.storm_radius = MAP_SIZE * 0.7
        self.storm_target_x = self.storm_x
        self.storm_target_y = self.storm_y
        self.storm_target_radius = self.storm_radius
        self.storm_timer = 30.0
        self.storm_state = "waiting"
        self.storm_phase = 1

    def update_bots(self, dt):
        for bot_id, bot in list(self.players.items()):
            if not bot.get("is_bot") or not bot["is_alive"]:
                continue

            # De-escalate cooldowns
            if bot.get("shoot_cooldown", 0) > 0:
                bot["shoot_cooldown"] -= dt

            bot["bot_action_timer"] -= dt

            # Action planning
            if bot["bot_action_timer"] <= 0:
                bot["bot_action_timer"] = random.uniform(1.0, 2.5)

                # Check health & storm
                dist_to_storm_center = math.hypot(bot["x"] - self.storm_x, bot["y"] - self.storm_y)
                outside_storm = dist_to_storm_center > self.storm_radius

                if outside_storm:
                    bot["state"] = "fleeing_storm"
                    # Head directly to center of storm
                    bot["target_x"] = self.storm_x + random.uniform(-100, 100)
                    bot["target_y"] = self.storm_y + random.uniform(-100, 100)
                elif bot["health"] < 40 and bot["medkits"] > 0:
                    # Heal up!
                    bot["medkits"] -= 1
                    bot["health"] = min(100, bot["health"] + 50)
                    bot["state"] = "patrol"
                else:
                    # Normal: Search for targets or loot
                    bot["state"] = "patrol"

                    # Try to locate near item
                    closest_item = None
                    min_dist = 400
                    for item in self.items:
                        if not item["active"]:
                            continue
                        dist = math.hypot(bot["x"] - item["x"], bot["y"] - item["y"])
                        if dist < min_dist:
                            min_dist = dist
                            closest_item = item

                    if closest_item:
                        bot["target_x"] = closest_item["x"]
                        bot["target_y"] = closest_item["y"]
                    else:
                        # Pick a random spot inside storm
                        angle = random.uniform(0, math.pi * 2)
                        r = random.uniform(0, max(50, self.storm_radius - 100))
                        bot["target_x"] = self.storm_x + math.cos(angle) * r
                        bot["target_y"] = self.storm_y + math.sin(angle) * r

            # Check if any enemy is nearby to chase/shoot
            closest_enemy = None
            min_enemy_dist = 500
            for enemy_id, enemy in self.players.items():
                if enemy_id == bot_id or not enemy["is_alive"]:
                    continue
                dist = math.hypot(bot["x"] - enemy["x"], bot["y"] - enemy["y"])
                if dist < min_enemy_dist:
                    min_enemy_dist = dist
                    closest_enemy = enemy

            if closest_enemy:
                # Face target
                dx = closest_enemy["x"] - bot["x"]
                dy = closest_enemy["y"] - bot["y"]
                bot["angle"] = math.atan2(dy, dx)

                # Shoot!
                if bot.get("shoot_cooldown", 0) <= 0:
                    self.shoot_weapon(bot_id)
                    w_type = bot["weapon"]
                    cooldown = WEAPONS[w_type]["cooldown"]
                    bot["shoot_cooldown"] = cooldown + random.uniform(0.1, 0.4)

                # If bot has low health/fists, maybe flee. Otherwise patrol/chase
                if bot["weapon"] != "Fist" and min_enemy_dist > 150:
                    bot["state"] = "chase"
                    bot["target_x"] = closest_enemy["x"]
                    bot["target_y"] = closest_enemy["y"]

            # Handle bot movement towards targets
            tx, ty = bot["target_x"], bot["target_y"]
            dist_to_tgt = math.hypot(tx - bot["x"], ty - bot["y"])

            if dist_to_tgt > 15:
                # Calculate movement vector
                mdx = (tx - bot["x"]) / dist_to_tgt
                mdy = (ty - bot["y"]) / dist_to_tgt

                # Move
                speed = 4.5
                if bot["weapon"] == "Fist":
                    speed = 6.0
                elif bot["weapon"] == "Sniper":
                    speed = 3.0

                new_x = bot["x"] + mdx * speed
                new_y = bot["y"] + mdy * speed

                # Obstacle check
                collision = False
                for obs in self.obstacles:
                    dist = math.hypot(new_x - obs["x"], new_y - obs["y"])
                    if dist < (obs["radius"] + 15):
                        collision = True
                        break

                if not collision:
                    bot["x"] = new_x
                    bot["y"] = new_y
                    bot["angle"] = math.atan2(mdy, mdx)
                else:
                    # Randomize target if stuck
                    bot["bot_action_timer"] = 0

    def game_loop(self):
        last_time = time.time()
        storm_damage_timer = 0.0

        while self.running:
            now = time.time()
            dt = now - last_time
            last_time = now

            with self.lock:
                if self.game_state == "LOBBY":
                    # If players are present, we can auto-start
                    active_humans = sum(1 for p in self.players.values() if not p["is_bot"])
                    if active_humans >= 1:
                        # Auto starts when at least one human wants to start or force starts.
                        # For ease of play, we'll let players start by clicking buttons.
                        pass

                elif self.game_state == "PLAYING":
                    # Update active storm mechanics
                    self.update_storm(dt)

                    # Update Bullets
                    self.update_bullets()

                    # Update Bots AI
                    self.update_bots(dt)

                    # Check Item Looting
                    self.update_item_loot()

                    # Periodic Storm Damage
                    storm_damage_timer += dt
                    if storm_damage_timer >= 1.0:
                        self.apply_storm_damage()
                        storm_damage_timer = 0.0

                    # Verify Win / Lose condition
                    self.check_victory_condition()

                elif self.game_state == "GAMEOVER":
                    self.game_over_timer -= dt
                    if self.game_over_timer <= 0:
                        self.game_state = "LOBBY"
                        self.kill_feed = []
                        # Clear bullets
                        self.bullets = []
                        # Reset remaining bot structures
                        for p_id in list(self.players.keys()):
                            if self.players[p_id]["is_bot"]:
                                del self.players[p_id]
                            else:
                                self.players[p_id]["is_alive"] = True
                                self.players[p_id]["health"] = 100
                                self.players[p_id]["weapon"] = "Fist"
                                self.players[p_id]["ammo"] = 0
                                self.players[p_id]["medkits"] = 1
                                self.players[p_id]["kills"] = 0

            # Maintain tick frequency
            sleep_time = (1.0 / TICK_RATE) - (time.time() - now)
            if sleep_time > 0:
                time.sleep(sleep_time)

    def update_storm(self, dt):
        self.storm_timer -= dt

        if self.storm_state == "waiting":
            if self.storm_timer <= 0:
                # Enter shrinking state
                self.storm_state = "shrinking"
                self.storm_timer = 15.0 # shrinking takes 15 seconds

                # Pick new target circle nested within existing storm circle
                if self.storm_phase < 5:
                    self.storm_target_radius = self.storm_radius * 0.55

                    # Random nested position
                    max_offset = self.storm_radius - self.storm_target_radius
                    if max_offset > 0:
                        angle = random.uniform(0, math.pi * 2)
                        dist = random.uniform(0, max_offset)
                        self.storm_target_x = self.storm_x + math.cos(angle) * dist
                        self.storm_target_y = self.storm_y + math.sin(angle) * dist
                else:
                    self.storm_target_radius = 0 # Shrink completely at phase 5
                    self.storm_target_x = self.storm_x
                    self.storm_target_y = self.storm_y

        elif self.storm_state == "shrinking":
            # Linear interpolation of center and radius
            step_rate = dt / (self.storm_timer + dt) if self.storm_timer > 0 else 1.0

            self.storm_x += (self.storm_target_x - self.storm_x) * step_rate
            self.storm_y += (self.storm_target_y - self.storm_y) * step_rate
            self.storm_radius += (self.storm_target_radius - self.storm_radius) * step_rate

            if self.storm_timer <= 0:
                # Finished shrinking, wait again
                self.storm_state = "waiting"
                self.storm_phase += 1
                self.storm_timer = 30.0 # wait 30 seconds before next shrink

    def update_bullets(self):
        active_bullets = []
        for b in self.bullets:
            # Move bullet
            b["x"] += b["vx"]
            b["y"] += b["vy"]
            b["range_left"] -= math.hypot(b["vx"], b["vy"])

            if b["range_left"] <= 0:
                continue # despawn

            # Collide map edge
            if b["x"] < 0 or b["x"] > MAP_SIZE or b["y"] < 0 or b["y"] > MAP_SIZE:
                continue

            # Collision with trees/rocks
            collided_obstacle = False
            for obs in self.obstacles:
                # Tree trunk collision is small, leaves can't block bullets, let's treat rocks and tree trunk
                coll_rad = obs["radius"] * 0.8
                if math.hypot(b["x"] - obs["x"], b["y"] - obs["y"]) < coll_rad:
                    collided_obstacle = True
                    break
            if collided_obstacle:
                continue

            # Collision with players
            hit_player = None
            for p_id, p in self.players.items():
                if not p["is_alive"] or p_id == b["owner_id"]:
                    continue
                dist = math.hypot(b["x"] - p["x"], b["y"] - p["y"])
                if dist < 22: # Player hit circle
                    hit_player = p
                    break

            if hit_player:
                # Damage player
                hit_player["health"] -= b["damage"]

                # Check for kill
                if hit_player["health"] <= 0:
                    hit_player["health"] = 0
                    hit_player["is_alive"] = False

                    # Grant kill count to owner
                    owner_id = b["owner_id"]
                    killer_name = "The Storm"
                    if owner_id in self.players:
                        self.players[owner_id]["kills"] += 1
                        killer_name = self.players[owner_id]["name"]

                    self.kill_feed.append(f"💀 {killer_name} killed {hit_player['name']}")
                    if len(self.kill_feed) > 8:
                        self.kill_feed.pop(0)

                    # Drop dead player's loot
                    if hit_player["weapon"] != "Fist":
                        self.items.append({
                            "id": self.item_id_counter,
                            "x": hit_player["x"],
                            "y": hit_player["y"],
                            "type": hit_player["weapon"],
                            "weapon_type": hit_player["weapon"],
                            "ammo_count": hit_player["ammo"],
                            "medkit_count": hit_player["medkits"],
                            "active": True
                        })
                        self.item_id_counter += 1
                continue # bullet consumed

            active_bullets.append(b)
        self.bullets = active_bullets

    def update_item_loot(self):
        for p_id, p in self.players.items():
            if not p["is_alive"]:
                continue

            for item in self.items:
                if not item["active"]:
                    continue

                dist = math.hypot(p["x"] - item["x"], p["y"] - item["y"])
                if dist < 30: # Loot pickup range
                    # Process Pickup
                    if item["type"] in ["Pistol", "Rifle", "Shotgun", "Sniper"]:
                        # If player doesn't have a weapon or has fists, pick up directly.
                        # If has different weapon, drop old weapon and pick up new one.
                        old_weapon = p["weapon"]
                        old_ammo = p["ammo"]

                        p["weapon"] = item["weapon_type"]
                        p["ammo"] = item["ammo_count"]

                        if old_weapon != "Fist":
                            # Drop old weapon
                            item["type"] = old_weapon
                            item["weapon_type"] = old_weapon
                            item["ammo_count"] = old_ammo
                            item["medkit_count"] = 0
                        else:
                            item["active"] = False

                    elif item["type"] == "Medkit":
                        p["medkits"] += item["medkit_count"]
                        item["active"] = False
                    elif item["type"] == "Ammo":
                        p["ammo"] += item["ammo_count"]
                        item["active"] = False

    def apply_storm_damage(self):
        for p_id, p in self.players.items():
            if not p["is_alive"]:
                continue

            dist = math.hypot(p["x"] - self.storm_x, p["y"] - self.storm_y)
            if dist > self.storm_radius:
                # Outside storm, deal dynamic phase damage
                damage = int(1.5 * self.storm_phase)
                p["health"] -= damage
                if p["health"] <= 0:
                    p["health"] = 0
                    p["is_alive"] = False
                    self.kill_feed.append(f"⚡ {p['name']} died in the Storm.")
                    if len(self.kill_feed) > 8:
                        self.kill_feed.pop(0)

    def check_victory_condition(self):
        # Count living players
        living_players = [p for p in self.players.values() if p["is_alive"]]

        if len(self.players) > 0 and len(living_players) <= 1:
            # End Game
            self.game_state = "GAMEOVER"
            self.game_over_timer = 10.0 # 10 seconds before returning to lobby

            if len(living_players) == 1:
                winner = living_players[0]
                self.winner_name = winner["name"]
                self.kill_feed.append(f"🏆 BOOYAH! {self.winner_name} WON THE MATCH!")
            else:
                self.winner_name = "Nobody"
                self.kill_feed.append("💀 Game Over! No survivors.")

            if len(self.kill_feed) > 8:
                self.kill_feed.pop(0)

    def broadcast_loop(self):
        while self.running:
            time.sleep(1.0 / BROADCAST_RATE)

            # Form game state packet
            with self.lock:
                serialized_players = {}
                for p_id, p in self.players.items():
                    serialized_players[p_id] = {
                        "name": p["name"],
                        "x": p["x"],
                        "y": p["y"],
                        "angle": p["angle"],
                        "health": p["health"],
                        "is_alive": p["is_alive"],
                        "is_bot": p.get("is_bot", False),
                        "weapon": p["weapon"],
                        "ammo": p["ammo"],
                        "medkits": p["medkits"],
                        "kills": p["kills"],
                        "color": p["color"]
                    }

                state_packet = {
                    "type": "state",
                    "game_state": self.game_state,
                    "players": serialized_players,
                    "bullets": [{"x": b["x"], "y": b["y"]} for b in self.bullets],
                    "items": [{"id": item["id"], "x": item["x"], "y": item["y"], "type": item["type"], "active": item["active"]} for item in self.items if item["active"]],
                    "storm": {
                        "x": self.storm_x,
                        "y": self.storm_y,
                        "radius": self.storm_radius,
                        "target_x": self.storm_target_x,
                        "target_y": self.storm_target_y,
                        "target_radius": self.storm_target_radius,
                        "timer": self.storm_timer,
                        "state": self.storm_state,
                        "phase": self.storm_phase
                    },
                    "kill_feed": self.kill_feed,
                    "winner_name": self.winner_name,
                    "game_over_timer": self.game_over_timer
                }

            # Broadcast state
            serialized_packet = json.dumps(state_packet) + "\n"
            data_bytes = serialized_packet.encode('utf-8')

            for client_sock in list(self.clients.values()):
                try:
                    client_sock.sendall(data_bytes)
                except Exception:
                    pass

if __name__ == "__main__":
    # Create and run the server
    server = GameServer(host="0.0.0.0", port=5555)
    server.start()
