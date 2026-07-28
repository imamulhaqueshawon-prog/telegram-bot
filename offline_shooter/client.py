import pygame
import socket
import threading
import json
import math
import sys
import os
import time

# Set dummy video driver if running headlessly (for syntax/import validation)
if os.environ.get("HEADLESS_TEST") == "true":
    os.environ["SDL_VIDEODRIVER"] = "dummy"

# Screen Configuration
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 700

# Colors
COLOR_GRASS = (34, 139, 34)
COLOR_GRID = (46, 125, 50)
COLOR_STORM_OUTSIDE = (150, 0, 0, 100) # Semi-transparent red
COLOR_STORM_BORDER = (0, 0, 255)       # Blue circle border
COLOR_STORM_NEXT = (255, 140, 0)        # Orange dashed next storm border
COLOR_TEXT_WHITE = (255, 255, 255)
COLOR_TEXT_GOLD = (255, 215, 0)
COLOR_HUD_BG = (30, 30, 30, 180)
COLOR_OBSTACLE_TREE = (20, 100, 20)
COLOR_OBSTACLE_TRUNK = (101, 67, 33)
COLOR_OBSTACLE_ROCK = (120, 120, 120)

class GameClient:
    def __init__(self):
        pygame.init()
        pygame.font.init()

        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Free Fire - Offline Multi-Player (Pygame)")
        self.clock = pygame.time.Clock()

        self.font_large = pygame.font.SysFont("Arial", 40, bold=True)
        self.font_medium = pygame.font.SysFont("Arial", 24, bold=True)
        self.font_small = pygame.font.SysFont("Arial", 16)
        self.font_bold_small = pygame.font.SysFont("Arial", 16, bold=True)

        # Connection state
        self.sock = None
        self.client_id = None
        self.connected = False
        self.connecting = False
        self.error_message = ""

        # User details
        self.nickname = "Player"
        self.server_ip = "127.0.0.1"
        self.server_port = 5555
        self.player_color = [random_color_val(), random_color_val(), random_color_val()]

        # Game State received from Server
        self.map_size = 2500
        self.obstacles = []
        self.game_state_data = {
            "game_state": "LOBBY",
            "players": {},
            "bullets": [],
            "items": [],
            "storm": {
                "x": 1250, "y": 1250, "radius": 1750,
                "target_x": 1250, "target_y": 1250, "target_radius": 1750,
                "timer": 0, "state": "waiting", "phase": 1
            },
            "kill_feed": [],
            "winner_name": "",
            "game_over_timer": 0
        }
        self.running = True
        self.input_active_field = "name" # "name" or "ip"

    def connect_to_server(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(5.0)
            self.sock.connect((self.server_ip, self.server_port))
            self.connected = True
            self.error_message = ""

            # Start background thread to receive data
            threading.Thread(target=self.receive_data, daemon=True).start()

            # Send join packet
            join_msg = {
                "type": "join",
                "name": self.nickname,
                "color": self.player_color
            }
            self.send_message(join_msg)
        except Exception as e:
            self.connected = False
            self.error_message = f"কনকশন ব্যর্থ হয়েছে: {e}"
            print(f"[-] Connection failed: {e}")

    def receive_data(self):
        data_buffer = ""
        try:
            while self.running:
                chunk = self.sock.recv(4096)
                if not chunk:
                    break

                data_buffer += chunk.decode('utf-8')
                while "\n" in data_buffer:
                    line, data_buffer = data_buffer.split("\n", 1)
                    if not line.strip():
                        continue
                    try:
                        message = json.loads(line)
                        self.process_server_message(message)
                    except json.JSONDecodeError:
                        pass
        except Exception as e:
            print(f"[-] Connection lost: {e}")
            self.connected = False
            self.error_message = "সার্ভারের সাথে সংযোগ বিচ্ছিন্ন হয়েছে।"

    def send_message(self, data):
        if self.connected and self.sock:
            try:
                self.sock.sendall((json.dumps(data) + "\n").encode('utf-8'))
            except Exception:
                self.connected = False

    def process_server_message(self, message):
        msg_type = message.get("type")
        if msg_type == "welcome":
            self.client_id = message.get("client_id")
            self.map_size = message.get("map_size", 2500)
            self.obstacles = message.get("obstacles", [])
        elif msg_type == "state":
            self.game_state_data = message

    def run(self):
        while self.running:
            if not self.connected:
                self.draw_lobby_login()
            else:
                self.handle_game_inputs()
                self.draw_game_world()

            self.clock.tick(60)

        pygame.quit()
        if self.sock:
            self.sock.close()

    def draw_lobby_login(self):
        self.screen.fill((20, 20, 30))

        # Main Title (Free Fire Offline)
        title_surf = self.font_large.render("FREE FIRE - OFFLINE BR", True, COLOR_TEXT_GOLD)
        self.screen.blit(title_surf, (SCREEN_WIDTH//2 - title_surf.get_width()//2, 80))

        subtitle_surf = self.font_medium.render("হটস্পট মাল্টিপ্লেয়ার 2D গেম", True, COLOR_TEXT_WHITE)
        self.screen.blit(subtitle_surf, (SCREEN_WIDTH//2 - subtitle_surf.get_width()//2, 140))

        # Drawing input forms
        # Nickname field
        name_lbl = self.font_medium.render("নিকনেম (Nickname):", True, COLOR_TEXT_WHITE)
        self.screen.blit(name_lbl, (300, 230))

        name_rect = pygame.Rect(300, 270, 400, 45)
        bg_col = (50, 50, 70) if self.input_active_field == "name" else (35, 35, 50)
        border_col = COLOR_TEXT_GOLD if self.input_active_field == "name" else (100, 100, 100)
        pygame.draw.rect(self.screen, bg_col, name_rect, border_radius=8)
        pygame.draw.rect(self.screen, border_col, name_rect, 2, border_radius=8)

        name_val = self.font_medium.render(self.nickname, True, COLOR_TEXT_WHITE)
        self.screen.blit(name_val, (315, 278))

        # Server IP field
        ip_lbl = self.font_medium.render("সার্ভার আইপি (Host IP):", True, COLOR_TEXT_WHITE)
        self.screen.blit(ip_lbl, (300, 340))

        ip_rect = pygame.Rect(300, 380, 400, 45)
        bg_col = (50, 50, 70) if self.input_active_field == "ip" else (35, 35, 50)
        border_col = COLOR_TEXT_GOLD if self.input_active_field == "ip" else (100, 100, 100)
        pygame.draw.rect(self.screen, bg_col, ip_rect, border_radius=8)
        pygame.draw.rect(self.screen, border_col, ip_rect, 2, border_radius=8)

        ip_val = self.font_medium.render(self.server_ip, True, COLOR_TEXT_WHITE)
        self.screen.blit(ip_val, (315, 388))

        # Instructions for Hotspot play
        instructions = [
            "খেলার নিয়ম:",
            "১. একজন মোবাইলের 'ওয়াইফাই হটস্পট' (Hotspot) চালু করবেন এবং সার্ভার কম্পিউটার সেই হটস্পটে যুক্ত হবে।",
            "২. অন্য প্লেয়াররা তাদের ওয়াইফাই দিয়ে একই হটস্পটে যুক্ত হবে।",
            "৩. সার্ভার চালুকারী কম্পিউটার তার লোকাল আইপি (যেমন: 192.168.x.x বা 10.x.x.x) দিয়ে server.py রান করবে।",
            "৪. বাকি প্লেয়াররা সার্ভার পিসির সেই আইপি অ্যাড্রেস টাইপ করে 'কানেক্ট' বাটনে ক্লিক করবে।"
        ]

        iy = 450
        for inst in instructions:
            inst_surf = self.font_small.render(inst, True, (180, 180, 200))
            self.screen.blit(inst_surf, (300, iy))
            iy += 22

        # Connect Button
        btn_rect = pygame.Rect(350, 580, 300, 55)
        mouse_pos = pygame.mouse.get_pos()
        hover = btn_rect.collidepoint(mouse_pos)
        btn_col = (230, 90, 10) if hover else (200, 70, 5)
        pygame.draw.rect(self.screen, btn_col, btn_rect, border_radius=10)

        btn_txt = self.font_medium.render("কানেক্ট (CONNECT)", True, COLOR_TEXT_WHITE)
        self.screen.blit(btn_txt, (btn_rect.centerx - btn_txt.get_width()//2, btn_rect.centery - btn_txt.get_height()//2))

        # Error / Status Message
        if self.error_message:
            err_surf = self.font_bold_small.render(self.error_message, True, (255, 50, 50))
            self.screen.blit(err_surf, (SCREEN_WIDTH//2 - err_surf.get_width()//2, 545))

        # Events processing
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                pygame.quit()
                sys.exit()

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if name_rect.collidepoint(event.pos):
                    self.input_active_field = "name"
                elif ip_rect.collidepoint(event.pos):
                    self.input_active_field = "ip"
                elif btn_rect.collidepoint(event.pos):
                    self.connect_to_server()

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    self.connect_to_server()
                elif event.key == pygame.K_TAB:
                    self.input_active_field = "ip" if self.input_active_field == "name" else "name"
                elif event.key == pygame.K_BACKSPACE:
                    if self.input_active_field == "name":
                        self.nickname = self.nickname[:-1]
                    else:
                        self.server_ip = self.server_ip[:-1]
                else:
                    char = event.unicode
                    if char:
                        if self.input_active_field == "name" and len(self.nickname) < 12:
                            self.nickname += char
                        elif self.input_active_field == "ip" and len(self.server_ip) < 20:
                            self.server_ip += char

        pygame.display.flip()

    def handle_game_inputs(self):
        # Read keys pressed
        keys = pygame.key.get_pressed()

        # Check active movement axes
        dx, dy = 0, 0
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy += 1
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx += 1

        # Normalize vector
        if dx != 0 or dy != 0:
            length = math.hypot(dx, dy)
            dx /= length
            dy /= length

        # Get aim angle (towards mouse cursor)
        mouse_pos = pygame.mouse.get_pos()

        # Calculate viewport offset (camera)
        my_id = self.client_id
        players = self.game_state_data.get("players", {})

        p_x, p_y = self.map_size // 2, self.map_size // 2
        if my_id in players:
            p_x = players[my_id].get("x", p_x)
            p_y = players[my_id].get("y", p_y)

        camera_x = p_x - SCREEN_WIDTH // 2
        camera_y = p_y - SCREEN_HEIGHT // 2
        camera_x = max(0, min(self.map_size - SCREEN_WIDTH, camera_x))
        camera_y = max(0, min(self.map_size - SCREEN_HEIGHT, camera_y))

        # World aiming coordinate
        world_mouse_x = mouse_pos[0] + camera_x
        world_mouse_y = mouse_pos[1] + camera_y

        angle = math.atan2(world_mouse_y - p_y, world_mouse_x - p_x)

        # Send input updates to server
        if self.connected:
            input_pkt = {
                "type": "input",
                "dx": dx,
                "dy": dy,
                "angle": angle
            }
            self.send_message(input_pkt)

        # Pygame Event Listener
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1: # Left Click to shoot
                    shoot_pkt = {"type": "shoot"}
                    self.send_message(shoot_pkt)

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_h or event.key == pygame.K_q or event.key == pygame.K_e:
                    # Use medkit
                    heal_pkt = {"type": "use_medkit"}
                    self.send_message(heal_pkt)
                elif event.key == pygame.K_g or event.key == pygame.K_RETURN:
                    # Force start lobby match
                    start_pkt = {"type": "start_game"}
                    self.send_message(start_pkt)

    def draw_game_world(self):
        # 1. Compute Camera offsets
        my_id = self.client_id
        players = self.game_state_data.get("players", {})

        p_x, p_y = self.map_size // 2, self.map_size // 2
        my_player = None
        if my_id in players:
            my_player = players[my_id]
            p_x = my_player.get("x", p_x)
            p_y = my_player.get("y", p_y)

        camera_x = p_x - SCREEN_WIDTH // 2
        camera_y = p_y - SCREEN_HEIGHT // 2
        camera_x = max(0, min(self.map_size - SCREEN_WIDTH, camera_x))
        camera_y = max(0, min(self.map_size - SCREEN_HEIGHT, camera_y))

        # 2. Render Grass Background with Nice Grid floor
        self.screen.fill(COLOR_GRASS)

        # Grid lines
        grid_spacing = 100
        start_x = int(-camera_x % grid_spacing)
        start_y = int(-camera_y % grid_spacing)

        for gx in range(start_x, SCREEN_WIDTH, grid_spacing):
            pygame.draw.line(self.screen, COLOR_GRID, (gx, 0), (gx, SCREEN_HEIGHT), 1)
        for gy in range(start_y, SCREEN_HEIGHT, grid_spacing):
            pygame.draw.line(self.screen, COLOR_GRID, (0, gy), (SCREEN_WIDTH, gy), 1)

        # Draw Map Boundaries
        bx_left = -camera_x
        bx_right = self.map_size - camera_x
        by_top = -camera_y
        by_bottom = self.map_size - camera_y
        pygame.draw.line(self.screen, (220, 50, 50), (bx_left, by_top), (bx_right, by_top), 4)
        pygame.draw.line(self.screen, (220, 50, 50), (bx_left, by_bottom), (bx_right, by_bottom), 4)
        pygame.draw.line(self.screen, (220, 50, 50), (bx_left, by_top), (bx_left, by_bottom), 4)
        pygame.draw.line(self.screen, (220, 50, 50), (bx_right, by_top), (bx_right, by_bottom), 4)

        # 3. Draw items (loot) on ground
        items = self.game_state_data.get("items", [])
        for item in items:
            if not item.get("active", True):
                continue

            ix = item["x"] - camera_x
            iy = item["y"] - camera_y
            itype = item["type"]

            if 0 <= ix <= SCREEN_WIDTH and 0 <= iy <= SCREEN_HEIGHT:
                # Render item based on type
                if itype == "Medkit":
                    # Red cross medic kit box
                    pygame.draw.rect(self.screen, (255, 255, 255), (ix - 10, iy - 10, 20, 20), border_radius=3)
                    pygame.draw.line(self.screen, (255, 0, 0), (ix - 7, iy), (ix + 7, iy), 3)
                    pygame.draw.line(self.screen, (255, 0, 0), (ix, iy - 7), (ix, iy + 7), 3)
                elif itype == "Ammo":
                    # Yellow ammo box
                    pygame.draw.rect(self.screen, (218, 165, 32), (ix - 10, iy - 7, 20, 14), border_radius=2)
                    # draw small lines representing bullets
                    pygame.draw.line(self.screen, (0, 0, 0), (ix - 6, iy - 2), (ix - 6, iy + 2), 2)
                    pygame.draw.line(self.screen, (0, 0, 0), (ix, iy - 2), (ix, iy + 2), 2)
                    pygame.draw.line(self.screen, (0, 0, 0), (ix + 6, iy - 2), (ix + 6, iy + 2), 2)
                else:
                    # Weapons (Pistol, Rifle, Shotgun, Sniper)
                    draw_gun_loot(self.screen, itype, ix, iy)

        # 4. Draw Bullets
        bullets = self.game_state_data.get("bullets", [])
        for b in bullets:
            bx = b["x"] - camera_x
            by = b["y"] - camera_y
            if 0 <= bx <= SCREEN_WIDTH and 0 <= by <= SCREEN_HEIGHT:
                pygame.draw.circle(self.screen, (255, 215, 0), (int(bx), int(by)), 4)
                pygame.draw.circle(self.screen, (255, 69, 0), (int(bx), int(by)), 2)

        # 5. Draw Obstacles (Trees & Rocks)
        for obs in self.obstacles:
            ox = obs["x"] - camera_x
            oy = obs["y"] - camera_y
            rad = obs["radius"]

            # Simple frustum culling
            if -rad <= ox <= SCREEN_WIDTH + rad and -rad <= oy <= SCREEN_HEIGHT + rad:
                if obs["type"] == "tree":
                    # Draw trunk
                    pygame.draw.circle(self.screen, COLOR_OBSTACLE_TRUNK, (int(ox), int(oy)), int(rad * 0.35))
                    # Draw green leafy circle
                    pygame.draw.circle(self.screen, COLOR_OBSTACLE_TREE, (int(ox), int(oy)), int(rad))
                    pygame.draw.circle(self.screen, (34, 150, 34), (int(ox), int(oy)), int(rad * 0.85))
                    pygame.draw.circle(self.screen, (60, 180, 60), (int(ox), int(oy)), int(rad * 0.6))
                else:
                    # Draw rock (as layered circles or polygon)
                    pygame.draw.circle(self.screen, (90, 90, 90), (int(ox), int(oy)), int(rad))
                    pygame.draw.circle(self.screen, COLOR_OBSTACLE_ROCK, (int(ox), int(oy)), int(rad * 0.8))
                    pygame.draw.circle(self.screen, (150, 150, 150), (int(ox - rad*0.2), int(oy - rad*0.2)), int(rad * 0.4))

        # 6. Draw Storm Border (Blue circle)
        storm = self.game_state_data.get("storm", {})
        sx = storm["x"] - camera_x
        sy = storm["y"] - camera_y
        srad = storm["radius"]

        # Blue main storm outline
        pygame.draw.circle(self.screen, COLOR_STORM_BORDER, (int(sx), int(sy)), int(srad), 4)

        # Orange target next storm outline (if waiting)
        if storm["state"] == "waiting" and storm["radius"] > storm["target_radius"]:
            tx = storm["target_x"] - camera_x
            ty = storm["target_y"] - camera_y
            trad = storm["target_radius"]
            draw_dashed_circle(self.screen, COLOR_STORM_NEXT, (int(tx), int(ty)), int(trad), width=2)

        # Render red overlay for outside map zone (Optional performance impact, let's keep simple)

        # 7. Draw Players (Living and Dead)
        for p_id, p in players.items():
            px = p["x"] - camera_x
            py = p["y"] - camera_y
            is_alive = p["is_alive"]
            color = p["color"]

            if -40 <= px <= SCREEN_WIDTH + 40 and -40 <= py <= SCREEN_HEIGHT + 40:
                if is_alive:
                    # Draw living player circle
                    pygame.draw.circle(self.screen, color, (int(px), int(py)), 18)
                    pygame.draw.circle(self.screen, (0, 0, 0), (int(px), int(py)), 18, 2)

                    # Draw aiming gun direction pointer
                    gun_len = 28
                    gx = px + math.cos(p["angle"]) * gun_len
                    gy = py + math.sin(p["angle"]) * gun_len
                    pygame.draw.line(self.screen, (40, 40, 40), (px, py), (gx, gy), 6)

                    # Draw a nice helmet/visor
                    vx = px + math.cos(p["angle"]) * 11
                    vy = py + math.sin(p["angle"]) * 11
                    pygame.draw.circle(self.screen, (20, 20, 20), (int(vx), int(vy)), 6)

                    # Draw nickname above head
                    name_lbl = self.font_bold_small.render(p["name"], True, COLOR_TEXT_WHITE)
                    self.screen.blit(name_lbl, (px - name_lbl.get_width()//2, py - 38))

                    # Draw health bar above head
                    self.draw_health_bar(px, py - 22, p["health"])
                else:
                    # Draw a beautiful wooden crate/tombstone for eliminated players (Lootbox)
                    pygame.draw.rect(self.screen, (139, 69, 19), (px - 14, py - 14, 28, 28), border_radius=2)
                    pygame.draw.rect(self.screen, (205, 133, 63), (px - 11, py - 11, 22, 22))
                    pygame.draw.line(self.screen, (100, 50, 10), (px - 11, py - 11), (px + 11, py + 11), 2)
                    pygame.draw.line(self.screen, (100, 50, 10), (px + 11, py - 11), (px - 11, py + 11), 2)

                    skull_lbl = self.font_bold_small.render("LOOT", True, (0, 0, 0))
                    self.screen.blit(skull_lbl, (px - skull_lbl.get_width()//2, py - 8))

                    name_lbl = self.font_small.render(f"RIP {p['name']}", True, (200, 200, 200))
                    self.screen.blit(name_lbl, (px - name_lbl.get_width()//2, py - 30))

        # 8. HUD & Overlays
        self.draw_hud_ui(my_player)

    def draw_health_bar(self, x, y, hp):
        bar_w = 40
        bar_h = 5
        # Red background
        pygame.draw.rect(self.screen, (200, 0, 0), (x - bar_w//2, y, bar_w, bar_h))
        # Green foreground
        green_w = int(bar_w * (hp / 100.0))
        if green_w > 0:
            pygame.draw.rect(self.screen, (0, 220, 0), (x - bar_w//2, y, green_w, bar_h))
        # Border
        pygame.draw.rect(self.screen, (0, 0, 0), (x - bar_w//2, y, bar_w, bar_h), 1)

    def draw_hud_ui(self, my_p):
        g_state = self.game_state_data.get("game_state", "LOBBY")
        players = self.game_state_data.get("players", {})

        alive_players = [p for p in players.values() if p["is_alive"]]
        num_alive = len(alive_players)

        # Semi-transparent top bar for battle details
        hud_top_rect = pygame.Rect(10, 10, 320, 130)
        draw_rounded_rect_with_alpha(self.screen, COLOR_HUD_BG, hud_top_rect, 10)

        # Show alive player counts
        lbl_alive = self.font_medium.render(f"Alive: {num_alive} | Lobby: {len(players)}", True, COLOR_TEXT_GOLD)
        self.screen.blit(lbl_alive, (20, 18))

        # Display my own stats (kills, health, weapon, ammo)
        if my_p:
            kills_lbl = self.font_medium.render(f"Kills: {my_p.get('kills', 0)} 💀", True, COLOR_TEXT_WHITE)
            self.screen.blit(kills_lbl, (20, 50))

            # Big HUD in bottom corner for health
            hud_bottom_rect = pygame.Rect(10, SCREEN_HEIGHT - 90, 360, 80)
            draw_rounded_rect_with_alpha(self.screen, COLOR_HUD_BG, hud_bottom_rect, 12)

            # Health
            hp = my_p.get("health", 0)
            hp_lbl = self.font_bold_small.render(f"HP: {hp}/100", True, COLOR_TEXT_WHITE)
            self.screen.blit(hp_lbl, (25, SCREEN_HEIGHT - 78))

            hp_bar_w = 330
            hp_bar_h = 16
            pygame.draw.rect(self.screen, (100, 20, 20), (25, SCREEN_HEIGHT - 58, hp_bar_w, hp_bar_h), border_radius=4)
            val_w = int(hp_bar_w * (hp / 100.0))
            if val_w > 0:
                hp_color = (0, 230, 0) if hp > 35 else (255, 30, 30)
                pygame.draw.rect(self.screen, hp_color, (25, SCREEN_HEIGHT - 58, val_w, hp_bar_h), border_radius=4)
            pygame.draw.rect(self.screen, (0, 0, 0), (25, SCREEN_HEIGHT - 58, hp_bar_w, hp_bar_h), 1, border_radius=4)

            # Weapon and Ammo Panel (Bottom Right)
            w_rect = pygame.Rect(SCREEN_WIDTH - 240, SCREEN_HEIGHT - 110, 230, 100)
            draw_rounded_rect_with_alpha(self.screen, COLOR_HUD_BG, w_rect, 12)

            curr_w = my_p.get("weapon", "Fist")
            w_lbl = self.font_medium.render(curr_w, True, COLOR_TEXT_GOLD)
            self.screen.blit(w_lbl, (SCREEN_WIDTH - 220, SCREEN_HEIGHT - 98))

            ammo = my_p.get("ammo", 0)
            ammo_str = f"Ammo: {ammo}" if curr_w != "Fist" else "Inf"
            ammo_lbl = self.font_bold_small.render(ammo_str, True, COLOR_TEXT_WHITE)
            self.screen.blit(ammo_lbl, (SCREEN_WIDTH - 220, SCREEN_HEIGHT - 65))

            meds = my_p.get("medkits", 0)
            med_lbl = self.font_bold_small.render(f"Medkits: {meds} (Q/E/H)", True, (100, 255, 100))
            self.screen.blit(med_lbl, (SCREEN_WIDTH - 220, SCREEN_HEIGHT - 42))

        # 9. Draw Mini-Map (Top Right)
        self.draw_mini_map(players)

        # 10. Display Kill Feed (Bottom Left above health bar)
        kill_feed = self.game_state_data.get("kill_feed", [])
        kf_y = SCREEN_HEIGHT - 130
        for feed in reversed(kill_feed):
            kf_surf = self.font_bold_small.render(feed, True, (255, 255, 255))
            # draw transparent bg for kill feed
            kf_bg = pygame.Rect(10, kf_y, kf_surf.get_width() + 10, 20)
            draw_rounded_rect_with_alpha(self.screen, (0,0,0,150), kf_bg, 4)
            self.screen.blit(kf_surf, (15, kf_y + 2))
            kf_y -= 24

        # 11. State Machine Rendering (LOBBY, GAMEOVER, PLAYING instructions)
        if g_state == "LOBBY":
            # Overlay instructions
            overlay_rect = pygame.Rect(150, 150, SCREEN_WIDTH - 300, 300)
            draw_rounded_rect_with_alpha(self.screen, (20, 20, 20, 220), overlay_rect, 15)

            lobby_t = self.font_large.render("গেম লবি (GAME LOBBY)", True, COLOR_TEXT_GOLD)
            self.screen.blit(lobby_t, (SCREEN_WIDTH//2 - lobby_t.get_width()//2, 170))

            # Start Instructions
            start_instr = self.font_medium.render("ম্যাচ শুরু করতে 'ENTER' বা 'G' চাপুন", True, (50, 255, 50))
            self.screen.blit(start_instr, (SCREEN_WIDTH//2 - start_instr.get_width()//2, 230))

            # List joined players
            p_y = 290
            p_list_title = self.font_bold_small.render("সংযুক্ত খেলোয়াড়বৃন্দ:", True, COLOR_TEXT_WHITE)
            self.screen.blit(p_list_title, (200, p_y))
            p_y += 25

            for pid, player_entry in players.items():
                name_entry = player_entry["name"]
                color_entry = player_entry["color"]
                is_me = "(আপনি)" if pid == self.client_id else ""

                p_lbl = self.font_small.render(f"• {name_entry} {is_me}", True, COLOR_TEXT_WHITE)

                # Draw player color indicator
                pygame.draw.circle(self.screen, color_entry, (185, p_y + 8), 6)
                self.screen.blit(p_lbl, (200, p_y))
                p_y += 20
                if p_y > 420: # Prevent overflowing window
                    break

        elif g_state == "GAMEOVER":
            # Display Win Screen
            overlay_rect = pygame.Rect(150, 150, SCREEN_WIDTH - 300, 320)
            draw_rounded_rect_with_alpha(self.screen, (10, 10, 15, 230), overlay_rect, 15)

            winner_name = self.game_state_data.get("winner_name", "Nobody")

            booyah_title = self.font_large.render("BOOYAH! 🏆", True, COLOR_TEXT_GOLD)
            self.screen.blit(booyah_title, (SCREEN_WIDTH//2 - booyah_title.get_width()//2, 180))

            win_msg = self.font_medium.render(f"বিজেতা: {winner_name}", True, COLOR_TEXT_WHITE)
            self.screen.blit(win_msg, (SCREEN_WIDTH//2 - win_msg.get_width()//2, 250))

            countdown = int(self.game_state_data.get("game_over_timer", 0))
            countdown_lbl = self.font_medium.render(f"পরবর্তী ম্যাচ শুরু হবে: {countdown} সেকেন্ডে", True, (200, 200, 220))
            self.screen.blit(countdown_lbl, (SCREEN_WIDTH//2 - countdown_lbl.get_width()//2, 310))

        elif g_state == "PLAYING":
            # Storm countdown alerts
            storm = self.game_state_data.get("storm", {})
            stimer = int(max(0, storm.get("timer", 0)))
            sstate = storm.get("state", "waiting")
            sphase = storm.get("phase", 1)

            # Warning text at top center
            if sstate == "waiting":
                msg = f"ঝড় (Storm) সঙ্কুচিত হবে: {stimer}s"
                col = COLOR_TEXT_GOLD if stimer > 10 else (255, 100, 100)
            else:
                msg = "ঝড় সঙ্কুচিত হচ্ছে! জোনের ভেতর যান!"
                col = (255, 50, 50)

            storm_lbl = self.font_medium.render(msg, True, col)
            self.screen.blit(storm_lbl, (SCREEN_WIDTH//2 - storm_lbl.get_width()//2, 20))

            phase_lbl = self.font_bold_small.render(f"জোন ফেজ: {sphase}", True, COLOR_TEXT_WHITE)
            self.screen.blit(phase_lbl, (SCREEN_WIDTH//2 - phase_lbl.get_width()//2, 55))

            # Warning if player outside storm
            if my_p and my_p["is_alive"]:
                # Check distance from storm center
                scx = storm["x"]
                scy = storm["y"]
                srad = storm["radius"]
                dist = math.hypot(my_p["x"] - scx, my_p["y"] - scy)
                if dist > srad:
                    warn_lbl = self.font_large.render("জোন ড্যামেজ! জোনের ভেতর যান!", True, (255, 30, 30))
                    # blinking effect
                    if int(time.time() * 3) % 2 == 0:
                        self.screen.blit(warn_lbl, (SCREEN_WIDTH//2 - warn_lbl.get_width()//2, 120))

            # If spectating (dead but match is ongoing)
            if my_p and not my_p["is_alive"]:
                spec_lbl = self.font_large.render("আপনি এলিমিনেটেড (SPECTATING)", True, (200, 50, 50))
                self.screen.blit(spec_lbl, (SCREEN_WIDTH//2 - spec_lbl.get_width()//2, 200))

                instr_lbl = self.font_small.render("অন্যান্য খেলোয়াড়দের লড়াই দেখুন...", True, COLOR_TEXT_WHITE)
                self.screen.blit(instr_lbl, (SCREEN_WIDTH//2 - instr_lbl.get_width()//2, 255))

        pygame.display.flip()

    def draw_mini_map(self, players):
        mm_size = 140
        mm_x = SCREEN_WIDTH - mm_size - 10
        mm_y = 10

        # Border and Background
        pygame.draw.rect(self.screen, (0, 0, 0), (mm_x - 2, mm_y - 2, mm_size + 4, mm_size + 4), 2, border_radius=4)
        mm_surf = pygame.Surface((mm_size, mm_size))
        mm_surf.fill((20, 60, 20)) # Dark green radar background

        # Draw Mini grid lines
        for offset in range(0, mm_size, 35):
            pygame.draw.line(mm_surf, (30, 80, 30), (offset, 0), (offset, mm_size))
            pygame.draw.line(mm_surf, (30, 80, 30), (0, offset), (mm_size, offset))

        # Draw storm safe zones on minimap
        storm = self.game_state_data.get("storm", {})
        ratio = mm_size / float(self.map_size)

        # Outer blue storm
        sm_cx = int(storm["x"] * ratio)
        sm_cy = int(storm["y"] * ratio)
        sm_rad = int(storm["radius"] * ratio)
        if sm_rad > 0:
            pygame.draw.circle(mm_surf, (0, 0, 255), (sm_cx, sm_cy), sm_rad, 1)

        # Next inner storm circle
        if storm["state"] == "waiting":
            sm_tx = int(storm["target_x"] * ratio)
            sm_ty = int(storm["target_y"] * ratio)
            sm_trad = int(storm["target_radius"] * ratio)
            if sm_trad > 0:
                pygame.draw.circle(mm_surf, COLOR_STORM_NEXT, (sm_tx, sm_ty), sm_trad, 1)

        # Draw players on mini-map
        for p_id, p in players.items():
            if not p["is_alive"]:
                continue

            mpx = int(p["x"] * ratio)
            mpy = int(p["y"] * ratio)

            # color representation
            color = p["color"]
            if p_id == self.client_id:
                # Local player has a blinking yellow outline or represents as a bright yellow dot
                pygame.draw.circle(mm_surf, (255, 255, 0), (mpx, mpy), 4)
                pygame.draw.circle(mm_surf, color, (mpx, mpy), 2)
            else:
                pygame.draw.circle(mm_surf, color, (mpx, mpy), 2)

        self.screen.blit(mm_surf, (mm_x, mm_y))

def random_color_val():
    import random
    return random.randint(50, 255)

def draw_rounded_rect_with_alpha(surface, color, rect, border_radius=0):
    # Overcome Pygame lack of transparent draw.rect on general surfaces
    # creates dummy surface for alpha drawing
    if len(color) < 4:
        color = (color[0], color[1], color[2], 255)
    shape_surf = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(shape_surf, color, (0, 0, rect.width, rect.height), border_radius=border_radius)
    surface.blit(shape_surf, rect.topleft)

def draw_dashed_circle(surface, color, center, radius, width=1, dash_len=8, space_len=6):
    # Draws a dashed circle outline
    cx, cy = center
    circumference = 2 * math.pi * radius
    num_dashes = int(circumference / (dash_len + space_len))
    if num_dashes == 0:
        return

    for i in range(num_dashes):
        start_angle = i * (dash_len + space_len) / radius
        end_angle = (i * (dash_len + space_len) + dash_len) / radius

        sx = cx + math.cos(start_angle) * radius
        sy = cy + math.sin(start_angle) * radius
        ex = cx + math.cos(end_angle) * radius
        ey = cy + math.sin(end_angle) * radius

        pygame.draw.line(surface, color, (sx, sy), (ex, ey), width)

def draw_gun_loot(surface, gun_type, x, y):
    # Render neat vector graphics based on gun types
    if gun_type == "Pistol":
        # Draw a small gray L-shape
        pygame.draw.rect(surface, (50, 50, 50), (x - 7, y - 4, 14, 5))
        pygame.draw.rect(surface, (50, 50, 50), (x - 7, y - 4, 5, 10))
    elif gun_type == "Rifle":
        # Draw an automatic rifle look (longer shape)
        pygame.draw.rect(surface, (40, 45, 50), (x - 14, y - 3, 28, 6))
        pygame.draw.rect(surface, (139, 69, 19), (x - 14, y - 1, 8, 4)) # Wooden stock
        pygame.draw.rect(surface, (40, 45, 50), (x, y - 1, 4, 8))       # Magazine handle
    elif gun_type == "Shotgun":
        # Thick wooden/black barrel shotgun
        pygame.draw.rect(surface, (139, 69, 19), (x - 12, y - 3, 10, 6)) # Wood grip
        pygame.draw.rect(surface, (30, 30, 30), (x - 2, y - 2, 16, 4))   # Double barrel
    elif gun_type == "Sniper":
        # Very long blue/black rifle with scope
        pygame.draw.rect(surface, (20, 35, 50), (x - 18, y - 2, 36, 4))  # Long barrel
        pygame.draw.rect(surface, (50, 70, 90), (x - 5, y - 6, 10, 3))   # Scope top
        pygame.draw.line(surface, (0, 0, 0), (x - 2, y - 3), (x - 2, y - 6), 1) # scope attachment
        pygame.draw.line(surface, (0, 0, 0), (x + 2, y - 3), (x + 2, y - 6), 1)

if __name__ == "__main__":
    client = GameClient()
    client.run()
