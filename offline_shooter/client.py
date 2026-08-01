import pygame
import socket
import json
import math
import sys
import threading
import time

# Pygame Setup
pygame.init()
pygame.font.init()

# Screen dimensions
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 700
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Free Fire Offline 2D Shooter (Local Hotspot / LAN)")

# Clock and Fonts
clock = pygame.time.Clock()
FONT_S = pygame.font.SysFont("comicsans", 16)
FONT_M = pygame.font.SysFont("comicsans", 24)
FONT_L = pygame.font.SysFont("comicsans", 36, bold=True)

# Colors
COLOR_BG = (34, 139, 34)       # Forest Green map background
COLOR_ROAD = (80, 80, 80)      # Road/City structures
COLOR_SAFE_ZONE = (0, 191, 255)# Light Blue for safe zone
COLOR_DANGER_ZONE = (220, 20, 60) # Crimson for outside safe zone
COLOR_HP = (50, 205, 50)       # Lime Green for HP
COLOR_SHIELD = (30, 144, 255)  # Dodger Blue for Shield
COLOR_TEXT = (255, 255, 255)
COLOR_PLAYER = (255, 140, 0)   # Orange for player
COLOR_ENEMY = (255, 0, 0)      # Red for enemies

class GameClient:
    def __init__(self):
        self.sock = None
        self.player_id = None
        self.map_size = 2000
        self.state = {
            "players": [],
            "bullets": [],
            "items": [],
            "zone": {"x": 1000, "y": 1000, "r": 1000}
        }
        self.running = True
        self.connected = False

        # Local Player variables
        self.name = "Survivor"
        self.x = 1000
        self.y = 1000
        self.angle = 0.0
        self.speed = 4
        self.shoot_cooldown = 0.2
        self.last_shot_time = 0
        self.use_medkit_request = False
        self.shoot_request = False
        self.respawn_request = False
        self.server_ip = "127.0.0.1"

    def connect(self, ip, name):
        self.server_ip = ip
        self.name = name if name else "Survivor"
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((self.server_ip, 5555))

            # Setup receive thread
            threading.Thread(target=self.receive_loop, daemon=True).start()
            self.connected = True
            return True
        except Exception as e:
            print(f"Connection failed: {e}")
            return False

    def receive_loop(self):
        try:
            rfile = self.sock.makefile('r', encoding='utf-8')
            # First line is registration
            line = rfile.readline()
            if line:
                data = json.loads(line)
                if data.get("type") == "init":
                    self.player_id = data["id"]
                    self.map_size = data["map_size"]

            while self.running:
                line = rfile.readline()
                if not line:
                    break
                data = json.loads(line)
                if data.get("type") == "state":
                    self.state = data
                    # Update local player coordinates from server state to keep in sync
                    for p in data["players"]:
                        if p["id"] == self.player_id:
                            self.x = p["x"]
                            self.y = p["y"]
                            break
        except Exception as e:
            print(f"Disconnected or network error: {e}")
        finally:
            self.connected = False
            self.running = False

    def send_update(self):
        if not self.connected:
            return
        try:
            update = {
                "x": self.x,
                "y": self.y,
                "angle": self.angle,
                "name": self.name,
                "shoot": self.shoot_request,
                "use_medkit": self.use_medkit_request,
                "respawn": self.respawn_request
            }
            # Reset requests after sending
            self.shoot_request = False
            self.use_medkit_request = False
            self.respawn_request = False

            self.sock.sendall(json.dumps(update).encode() + b"\n")
        except Exception as e:
            print(f"Send error: {e}")

    def render_lobby(self):
        # Draw interactive connection menu
        screen.fill((20, 20, 30))

        # Draw background elements
        pygame.draw.circle(screen, (30, 40, 50), (SCREEN_WIDTH//2, SCREEN_HEIGHT//2), 300, 5)

        title_text = FONT_L.render("FREE FIRE - OFFLINE 2D SHOOTER", True, (255, 69, 0))
        screen.blit(title_text, (SCREEN_WIDTH//2 - title_text.get_width()//2, 100))

        sub_text = FONT_M.render("Connect to Local Hotspot / Wi-Fi Room", True, COLOR_TEXT)
        screen.blit(sub_text, (SCREEN_WIDTH//2 - sub_text.get_width()//2, 160))

        # Inputs labels & help
        ip_label = FONT_M.render("Server IP Address: " + self.server_ip, True, (200, 200, 255))
        screen.blit(ip_label, (250, 260))

        name_label = FONT_M.render("Your Name: " + self.name, True, (200, 200, 255))
        screen.blit(name_label, (250, 320))

        inst_1 = FONT_S.render("Press [I] to input Server IP address", True, (150, 150, 150))
        screen.blit(inst_1, (250, 290))

        inst_2 = FONT_S.render("Press [N] to change Nickname", True, (150, 150, 150))
        screen.blit(inst_2, (250, 350))

        prompt_text = FONT_L.render("Press [ENTER] to CONNECT & JOIN GAME", True, (0, 255, 127))
        screen.blit(prompt_text, (SCREEN_WIDTH//2 - prompt_text.get_width()//2, 450))

        # Instructions list
        inst_box_y = 520
        pygame.draw.rect(screen, (40, 40, 60), (100, inst_box_y, SCREEN_WIDTH - 200, 130), border_radius=10)
        pygame.draw.rect(screen, (255, 69, 0), (100, inst_box_y, SCREEN_WIDTH - 200, 130), 2, border_radius=10)

        inst_title = FONT_M.render("How to play with friends locally:", True, (255, 215, 0))
        screen.blit(inst_title, (120, inst_box_y + 10))

        line1 = FONT_S.render("1. Turn on Wi-Fi hotspot on one mobile phone. Connect other devices to this hotspot.", True, COLOR_TEXT)
        screen.blit(line1, (120, inst_box_y + 35))
        line2 = FONT_S.render("2. Run server.py on the host computer/device to start the lobby. Note its local IP address.", True, COLOR_TEXT)
        screen.blit(line2, (120, inst_box_y + 55))
        line3 = FONT_S.render("3. Run client.py on all devices, input the Server IP, choose names, and start playing offline!", True, COLOR_TEXT)
        screen.blit(line3, (120, inst_box_y + 75))
        line4 = FONT_S.render("Controls: [W][A][S][D] or [Arrows] to Move, MOUSE to Aim & SHOOT, [H] to use Medkit.", True, (100, 240, 255))
        screen.blit(line4, (120, inst_box_y + 98))

        pygame.display.flip()

    def get_user_text_input(self, prompt):
        # A simple visual text input prompt within pygame loop
        input_str = ""
        entering = True
        while entering:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        entering = False
                    elif event.key == pygame.K_BACKSPACE:
                        input_str = input_str[:-1]
                    else:
                        input_str += event.unicode

            # Draw input box modal over screen
            modal_rect = pygame.Rect(SCREEN_WIDTH//2 - 250, SCREEN_HEIGHT//2 - 75, 500, 150)
            pygame.draw.rect(screen, (30, 30, 45), modal_rect, border_radius=12)
            pygame.draw.rect(screen, (255, 140, 0), modal_rect, 3, border_radius=12)

            p_text = FONT_M.render(prompt, True, COLOR_TEXT)
            screen.blit(p_text, (SCREEN_WIDTH//2 - p_text.get_width()//2, SCREEN_HEIGHT//2 - 50))

            val_text = FONT_M.render(input_str + "|", True, (255, 215, 0))
            screen.blit(val_text, (SCREEN_WIDTH//2 - val_text.get_width()//2, SCREEN_HEIGHT//2))

            inst_text = FONT_S.render("Press Enter to Confirm", True, (180, 180, 180))
            screen.blit(inst_text, (SCREEN_WIDTH//2 - inst_text.get_width()//2, SCREEN_HEIGHT//2 + 35))

            pygame.display.flip()
            clock.tick(60)

        return input_str.strip()

    def play(self):
        # Main game loop after connection
        while self.running and self.connected:
            # Camera offset to keep player centered
            camera_x = self.x - SCREEN_WIDTH // 2
            camera_y = self.y - SCREEN_HEIGHT // 2

            # Clamp camera within map bounds
            camera_x = max(0, min(self.map_size - SCREEN_WIDTH, camera_x))
            camera_y = max(0, min(self.map_size - SCREEN_HEIGHT, camera_y))

            # Input polling
            keys = pygame.key.get_pressed()
            dx, dy = 0, 0
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                dx = -self.speed
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                dx = self.speed
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                dy = -self.speed
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                dy = self.speed

            # Normalize diagonal movement speed
            if dx != 0 and dy != 0:
                dx *= 0.7071
                dy *= 0.7071

            # Move locally
            # We move locally but sync with server. Server will bound the final coordinates.
            self.x += dx
            self.y += dy
            self.x = max(10, min(self.map_size - 10, self.x))
            self.y = max(10, min(self.map_size - 10, self.y))

            # Angle pointing to mouse pointer
            mx, my = pygame.mouse.get_pos()
            world_mx = mx + camera_x
            world_my = my + camera_y
            self.angle = math.atan2(world_my - self.y, world_mx - self.x)

            # Event loop
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1: # Left click shoot
                        current_time = time.time()
                        if current_time - self.last_shot_time >= self.shoot_cooldown:
                            self.shoot_request = True
                            self.last_shot_time = current_time
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_h: # healing / use medkit shortcut
                        self.use_medkit_request = True
                    elif event.key == pygame.K_r: # respawn key
                        self.respawn_request = True

            # Send position and updates to server
            self.send_update()

            # Render Game
            screen.fill((50, 100, 50)) # dark grass background fallback

            # Draw Ground Grid
            grid_size = 100
            start_x = int(camera_x // grid_size) * grid_size
            start_y = int(camera_y // grid_size) * grid_size
            for gx in range(start_x, start_x + SCREEN_WIDTH + grid_size, grid_size):
                pygame.draw.line(screen, (55, 110, 55), (gx - camera_x, 0), (gx - camera_x, SCREEN_HEIGHT), 1)
            for gy in range(start_y, start_y + SCREEN_HEIGHT + grid_size, grid_size):
                pygame.draw.line(screen, (55, 110, 55), (0, gy - camera_y), (SCREEN_WIDTH, gy - camera_y), 1)

            # Draw Map Boundary
            pygame.draw.rect(screen, (100, 0, 0), (-camera_x, -camera_y, self.map_size, self.map_size), 5)

            # Draw Items / Loot Drops
            for item in self.state.get("items", []):
                rx = item["x"] - camera_x
                ry = item["y"] - camera_y
                if 0 <= rx <= SCREEN_WIDTH and 0 <= ry <= SCREEN_HEIGHT:
                    # Choose color based on loot type
                    color = (255, 215, 0) # Gold
                    label = "L"
                    if item["type"] == "medkit":
                        color = (0, 255, 0)
                        label = "H"
                    elif item["type"] == "shield":
                        color = (0, 191, 255)
                        label = "S"
                    elif item["type"] == "weapon":
                        color = (255, 69, 0)
                        label = "W"

                    pygame.draw.circle(screen, color, (int(rx), int(ry)), 8)
                    pygame.draw.circle(screen, (255, 255, 255), (int(rx), int(ry)), 8, 1)
                    # Label text
                    lbl = FONT_S.render(label, True, (0, 0, 0))
                    screen.blit(lbl, (int(rx) - lbl.get_width()//2, int(ry) - lbl.get_height()//2))

            # Find local player in server list
            me = None
            for p in self.state.get("players", []):
                if p["id"] == self.player_id:
                    me = p
                    break

            # Draw Players
            for p in self.state.get("players", []):
                if not p["alive"]:
                    continue
                px = p["x"] - camera_x
                py = p["y"] - camera_y
                if 0 <= px <= SCREEN_WIDTH and 0 <= py <= SCREEN_HEIGHT:
                    # Player circle
                    color = COLOR_PLAYER if p["id"] == self.player_id else COLOR_ENEMY
                    pygame.draw.circle(screen, color, (int(px), int(py)), 20)

                    # Direction indicator / facing pointer
                    p_angle = p["angle"]
                    pdx = math.cos(p_angle) * 28
                    pdy = math.sin(p_angle) * 28
                    pygame.draw.line(screen, (255, 255, 255), (int(px), int(py)), (int(px + pdx), int(py + pdy)), 3)

                    # HP Bar
                    hp_pct = p["health"] / 100.0
                    pygame.draw.rect(screen, (200, 0, 0), (int(px) - 25, int(py) - 35, 50, 6))
                    pygame.draw.rect(screen, COLOR_HP, (int(px) - 25, int(py) - 35, int(50 * hp_pct), 6))

                    # Shield Bar
                    if p["shield"] > 0:
                        sh_pct = p["shield"] / 100.0
                        pygame.draw.rect(screen, COLOR_SHIELD, (int(px) - 25, int(py) - 42, int(50 * sh_pct), 4))

                    # Name text (with badge of weapon level)
                    name_badge = f"{p['name']} [Lv.{p['weapon_level']}]"
                    txt = FONT_S.render(name_badge, True, COLOR_TEXT)
                    screen.blit(txt, (int(px) - txt.get_width()//2, int(py) - 58))

            # Draw Bullets
            for b in self.state.get("bullets", []):
                bx = b["x"] - camera_x
                by = b["y"] - camera_y
                if 0 <= bx <= SCREEN_WIDTH and 0 <= by <= SCREEN_HEIGHT:
                    bullet_color = (255, 255, 50) # Light Yellow
                    if b.get("level", 1) == 2:
                        bullet_color = (255, 140, 0) # Orange
                    elif b.get("level", 1) >= 3:
                        bullet_color = (255, 0, 0) # Red
                    pygame.draw.circle(screen, bullet_color, (int(bx), int(by)), 4)

            # Draw Safe Zone (shrink border)
            zone = self.state.get("zone", {"x": 1000, "y": 1000, "r": 1000})
            zx = zone["x"] - camera_x
            zy = zone["y"] - camera_y
            zr = zone["r"]
            # Draw visual circle representing the safe boundary
            pygame.draw.circle(screen, COLOR_SAFE_ZONE, (int(zx), int(zy)), int(zr), 3)

            # Heads-Up Display (HUD) Info overlay
            if me:
                # Top Right: Alive player list & stats
                players_list = self.state.get("players", [])
                alive_count = sum(1 for p in players_list if p["alive"])

                stats_box_w = 220
                pygame.draw.rect(screen, (0, 0, 0, 150), (SCREEN_WIDTH - stats_box_w - 10, 10, stats_box_w, 150), border_radius=8)

                title_hud = FONT_M.render("MATCH STATUS", True, (255, 215, 0))
                screen.blit(title_hud, (SCREEN_WIDTH - stats_box_w + 5, 15))

                alive_txt = FONT_S.render(f"Players Alive: {alive_count} / {len(players_list)}", True, COLOR_TEXT)
                screen.blit(alive_txt, (SCREEN_WIDTH - stats_box_w + 5, 45))

                kills_txt = FONT_S.render(f"Your Kills: {me['kills']}", True, (255, 69, 0))
                screen.blit(kills_txt, (SCREEN_WIDTH - stats_box_w + 5, 70))

                med_txt = FONT_S.render(f"Medkits [H]: {me['medkits']}", True, (50, 205, 50))
                screen.blit(med_txt, (SCREEN_WIDTH - stats_box_w + 5, 95))

                wpn_txt = FONT_S.render(f"Weapon Power: Level {me['weapon_level']}", True, (0, 191, 255))
                screen.blit(wpn_txt, (SCREEN_WIDTH - stats_box_w + 5, 120))

                # HUD Bottom Status Indicators (Health & Shield representation)
                hud_bottom_y = SCREEN_HEIGHT - 90
                pygame.draw.rect(screen, (20, 20, 20), (30, hud_bottom_y, 400, 70), border_radius=10)
                pygame.draw.rect(screen, (100, 100, 100), (30, hud_bottom_y, 400, 70), 2, border_radius=10)

                # HP Bar in HUD
                pygame.draw.rect(screen, (120, 0, 0), (50, hud_bottom_y + 15, 300, 15))
                pygame.draw.rect(screen, COLOR_HP, (50, hud_bottom_y + 15, int(300 * (me['health'] / 100.0)), 15))
                hp_val = FONT_S.render(f"HP: {me['health']}/100", True, COLOR_TEXT)
                screen.blit(hp_val, (360, hud_bottom_y + 12))

                # Shield Bar in HUD
                pygame.draw.rect(screen, (0, 50, 120), (50, hud_bottom_y + 40, 300, 10))
                pygame.draw.rect(screen, COLOR_SHIELD, (50, hud_bottom_y + 40, int(300 * (me['shield'] / 100.0)), 10))
                sh_val = FONT_S.render(f"EP: {me['shield']}/100", True, COLOR_TEXT)
                screen.blit(sh_val, (360, hud_bottom_y + 36))

                # Safe Zone shrink status / threat indicator
                dx = me["x"] - zone["x"]
                dy = me["y"] - zone["y"]
                dist = math.hypot(dx, dy)
                if dist > zone["r"]:
                    danger_warn = FONT_M.render("⚠️ WARNING: OUTSIDE SAFE ZONE!", True, (255, 0, 0))
                    # Flashing warning effect
                    if int(time.time() * 2) % 2 == 0:
                        screen.blit(danger_warn, (SCREEN_WIDTH//2 - danger_warn.get_width()//2, 100))

                # If dead overlay
                if not me["alive"]:
                    overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                    overlay.fill((0, 0, 0, 180))
                    screen.blit(overlay, (0, 0))

                    killed_by = me.get("killer", "Safe Zone")
                    elim_text = FONT_L.render("ELIMINATED", True, (220, 20, 60))
                    screen.blit(elim_text, (SCREEN_WIDTH//2 - elim_text.get_width()//2, SCREEN_HEIGHT//2 - 60))

                    info_text = FONT_M.render(f"Killed by: {killed_by}", True, COLOR_TEXT)
                    screen.blit(info_text, (SCREEN_WIDTH//2 - info_text.get_width()//2, SCREEN_HEIGHT//2))

                    resp_text = FONT_M.render("Press [R] to Respawn and Drop Back In!", True, (0, 255, 127))
                    screen.blit(resp_text, (SCREEN_WIDTH//2 - resp_text.get_width()//2, SCREEN_HEIGHT//2 + 50))

            # Draw Minimap in Top Left Corner
            mini_size = 120
            pygame.draw.rect(screen, (30, 30, 30), (10, 10, mini_size, mini_size))
            pygame.draw.rect(screen, (255, 255, 255), (10, 10, mini_size, mini_size), 2)
            # scale multiplier
            scale = mini_size / self.map_size

            # draw safe zone in mini map
            m_zx = 10 + zone["x"] * scale
            m_zy = 10 + zone["y"] * scale
            m_zr = zone["r"] * scale
            pygame.draw.circle(screen, COLOR_SAFE_ZONE, (int(m_zx), int(m_zy)), int(m_zr), 1)

            # draw local player in mini map
            m_px = 10 + self.x * scale
            m_py = 10 + self.y * scale
            pygame.draw.circle(screen, COLOR_PLAYER, (int(m_px), int(m_py)), 3)

            # draw other players in mini map
            for p in self.state.get("players", []):
                if p["id"] != self.player_id and p["alive"]:
                    m_ex = 10 + p["x"] * scale
                    m_ey = 10 + p["y"] * scale
                    pygame.draw.circle(screen, COLOR_ENEMY, (int(m_ex), int(m_ey)), 2)

            pygame.display.flip()
            clock.tick(60)

        pygame.quit()
        sys.exit()

def main():
    client = GameClient()

    # Enter local lobby to configure Server IP and Nickname before connecting
    in_lobby = True
    while in_lobby:
        client.render_lobby()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_i:
                    ip = client.get_user_text_input("Enter Server Host IP address:")
                    if ip:
                        client.server_ip = ip
                elif event.key == pygame.K_n:
                    name = client.get_user_text_input("Enter your Nickname:")
                    if name:
                        client.name = name
                elif event.key == pygame.K_RETURN:
                    if client.connect(client.server_ip, client.name):
                        in_lobby = False
                    else:
                        # Inform connection failed
                        popup_start = time.time()
                        while time.time() - popup_start < 2:
                            screen.fill((20, 20, 30))
                            err_txt = FONT_M.render("Failed to connect! Verify the Server IP & Host status.", True, (255, 50, 50))
                            screen.blit(err_txt, (SCREEN_WIDTH//2 - err_txt.get_width()//2, SCREEN_HEIGHT//2))
                            pygame.display.flip()
                            clock.tick(30)

        clock.tick(30)

    # Start main game loop
    client.play()

if __name__ == "__main__":
    main()
