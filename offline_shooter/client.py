import pygame
import socket
import threading
import json
import math
import sys
import random
import time

# Client Window Settings
WINDOW_WIDTH = 1024
WINDOW_HEIGHT = 768
FPS = 60

# Colors
BG_COLOR = (34, 139, 34)       # Forest Green map background
DARK_GREY = (50, 50, 50)
LIGHT_GREY = (180, 180, 180)
WHITE = (255, 255, 255)
RED = (220, 20, 60)
BLUE = (30, 144, 255)
YELLOW = (255, 223, 0)
BLACK = (0, 0, 0)
OBSTACLE_COLOR = (139, 69, 19)  # Brown crates/obstacles
ZONE_COLOR = (0, 0, 255, 80)     # Translucent Blue (we will use drawing tricks)

class GameClient:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Offline Battle Royale - Free Fire Style")
        self.clock = pygame.time.Clock()
        self.font_large = pygame.font.SysFont("Arial", 48, bold=True)
        self.font_medium = pygame.font.SysFont("Arial", 24, bold=True)
        self.font_small = pygame.font.SysFont("Arial", 16)

        # Connection attributes
        self.socket = None
        self.connected = False
        self.nickname = f"Player_{random.randint(100, 999)}"
        self.server_ip = "127.0.0.1"
        self.server_port = 5555
        self.color = (random.randint(50, 240), random.randint(50, 240), random.randint(50, 240))

        # Received game state
        self.my_id = None
        self.game_phase = "LOBBY"
        self.winner_name = ""
        self.countdown = 10
        self.players = {}
        self.bullets = []
        self.obstacles = []
        self.zone = {"x": 1000, "y": 1000, "r": 1000, "is_shrinking": False}
        self.map_size = 2000

        # Local input prediction/tracking
        self.local_x = 1000
        self.local_y = 1000
        self.player_speed = 6
        self.angle = 0.0

    def show_menu(self):
        input_box_ip = pygame.Rect(WINDOW_WIDTH // 2 - 150, WINDOW_HEIGHT // 2 - 60, 300, 40)
        input_box_name = pygame.Rect(WINDOW_WIDTH // 2 - 150, WINDOW_HEIGHT // 2 + 30, 300, 40)
        btn_connect = pygame.Rect(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 110, 200, 50)

        active_box = None

        while True:
            self.screen.fill((20, 20, 30))

            # Title
            title_surf = self.font_large.render("FREE FIRE - OFFLINE", True, YELLOW)
            self.screen.blit(title_surf, (WINDOW_WIDTH // 2 - title_surf.get_width() // 2, 80))

            sub_surf = self.font_small.render("Host a hotspot and let others join your IP!", True, LIGHT_GREY)
            self.screen.blit(sub_surf, (WINDOW_WIDTH // 2 - sub_surf.get_width() // 2, 140))

            # Draw Labels & Input Boxes
            lbl_ip = self.font_small.render("Server/Host IP Address:", True, WHITE)
            self.screen.blit(lbl_ip, (input_box_ip.x, input_box_ip.y - 20))
            pygame.draw.rect(self.screen, LIGHT_GREY if active_box == "ip" else DARK_GREY, input_box_ip, border_radius=5)
            ip_text_surf = self.font_medium.render(self.server_ip, True, WHITE)
            self.screen.blit(ip_text_surf, (input_box_ip.x + 10, input_box_ip.y + 7))

            lbl_name = self.font_small.render("Your Nickname:", True, WHITE)
            self.screen.blit(lbl_name, (input_box_name.x, input_box_name.y - 20))
            pygame.draw.rect(self.screen, LIGHT_GREY if active_box == "name" else DARK_GREY, input_box_name, border_radius=5)
            name_text_surf = self.font_medium.render(self.nickname, True, WHITE)
            self.screen.blit(name_text_surf, (input_box_name.x + 10, input_box_name.y + 7))

            # Connect Button
            pygame.draw.rect(self.screen, BLUE, btn_connect, border_radius=8)
            btn_text = self.font_medium.render("JOIN GAME", True, WHITE)
            self.screen.blit(btn_text, (btn_connect.x + (btn_connect.width - btn_text.get_width()) // 2, btn_connect.y + 12))

            pygame.display.flip()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if input_box_ip.collidepoint(event.pos):
                        active_box = "ip"
                    elif input_box_name.collidepoint(event.pos):
                        active_box = "name"
                    elif btn_connect.collidepoint(event.pos):
                        if self.connect_to_server():
                            return
                    else:
                        active_box = None
                elif event.type == pygame.KEYDOWN:
                    if active_box == "ip":
                        if event.key == pygame.K_BACKSPACE:
                            self.server_ip = self.server_ip[:-1]
                        elif event.unicode:
                            self.server_ip += event.unicode
                    elif active_box == "name":
                        if event.key == pygame.K_BACKSPACE:
                            self.nickname = self.nickname[:-1]
                        elif event.unicode and len(self.nickname) < 15:
                            self.nickname += event.unicode
            self.clock.tick(30)

    def connect_to_server(self):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.server_ip, self.server_port))
            self.connected = True

            # Send initial join packet
            join_msg = {
                "action": "join",
                "name": self.nickname,
                "color": self.color
            }
            self.socket.sendall((json.dumps(join_msg) + "\n").encode('utf-8'))

            # Start background thread to listen for server updates
            threading.Thread(target=self.receive_server_updates, daemon=True).start()
            return True
        except Exception as e:
            print(f"Failed to connect: {e}")
            return False

    def receive_server_updates(self):
        buffer = ""
        try:
            while self.connected:
                data = self.socket.recv(8192)
                if not data:
                    break
                buffer += data.decode('utf-8')
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    if not line:
                        continue
                    try:
                        state = json.loads(line)
                        self.my_id = str(state.get("your_id"))
                        self.game_phase = state.get("game_phase")
                        self.winner_name = state.get("winner_name")
                        self.countdown = state.get("countdown")
                        self.zone = state.get("zone")
                        self.players = state.get("players")
                        self.bullets = state.get("bullets")
                        self.obstacles = state.get("obstacles")
                        self.map_size = state.get("map_size")

                        # Sync local player positions initially or on respawn/start
                        if self.my_id in self.players:
                            me = self.players[self.my_id]
                            # Soft-correct local position
                            if abs(self.local_x - me["x"]) > 50 or abs(self.local_y - me["y"]) > 50:
                                self.local_x = me["x"]
                                self.local_y = me["y"]
                    except Exception as e:
                        print(f"Error parsing state: {e}")
        except Exception as e:
            print(f"Connection lost: {e}")
        finally:
            self.connected = False
            self.socket.close()

    def handle_local_movement(self):
        # We handle movement locally first to avoid network lag jittering, then push updates.
        keys = pygame.key.get_pressed()
        dx, dy = 0, 0
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy += 1
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx += 1

        # Normalize diagonal speed
        if dx != 0 or dy != 0:
            length = math.hypot(dx, dy)
            dx = (dx / length) * self.player_speed
            dy = (dy / length) * self.player_speed

            # Predict new position
            next_x = self.local_x + dx
            next_y = self.local_y + dy

            # Obstacle collision detection
            collision_x = False
            collision_y = False
            player_radius = 20

            # Check collisions with each obstacle box
            for obs in self.obstacles:
                # X collision
                if (next_x + player_radius > obs["x"] and next_x - player_radius < obs["x"] + obs["w"] and
                    self.local_y + player_radius > obs["y"] and self.local_y - player_radius < obs["y"] + obs["h"]):
                    collision_x = True
                # Y collision
                if (self.local_x + player_radius > obs["x"] and self.local_x - player_radius < obs["x"] + obs["w"] and
                    next_y + player_radius > obs["y"] and next_y - player_radius < obs["y"] + obs["h"]):
                    collision_y = True

            if not collision_x:
                self.local_x = max(player_radius, min(self.map_size - player_radius, next_x))
            if not collision_y:
                self.local_y = max(player_radius, min(self.map_size - player_radius, next_y))

        # Rotate player toward mouse
        mouse_x, mouse_y = pygame.mouse.get_pos()
        screen_center_x, screen_center_y = WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2
        self.angle = math.atan2(mouse_y - screen_center_y, mouse_x - screen_center_x)

    def send_update_or_heartbeat(self):
        if not self.connected:
            return

        # Determine whether player is alive and currently in the game
        alive = False
        if self.my_id in self.players:
            alive = self.players[self.my_id]["alive"]

        if alive:
            # Active movement and update packet
            msg = {
                "action": "update",
                "x": self.local_x,
                "y": self.local_y,
                "angle": self.angle
            }
        else:
            # Heartbeat to poll newest state without moving/sending coordinates
            msg = {
                "action": "heartbeat"
            }

        try:
            self.socket.sendall((json.dumps(msg) + "\n").encode('utf-8'))
        except Exception as e:
            print(f"Error sending update/heartbeat: {e}")

    def run(self):
        self.show_menu()

        running = True
        last_net_tick = 0

        while running:
            self.clock.tick(FPS)
            current_time = pygame.time.get_ticks()

            # Event check
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:  # Left Click to shoot
                        if self.connected and self.my_id in self.players and self.players[self.my_id]["alive"]:
                            shoot_msg = {
                                "action": "shoot",
                                "angle": self.angle
                            }
                            try:
                                self.socket.sendall((json.dumps(shoot_msg) + "\n").encode('utf-8'))
                            except Exception as e:
                                print(f"Error sending shoot command: {e}")

            # Movement computation if alive
            if self.my_id in self.players and self.players[self.my_id]["alive"]:
                self.handle_local_movement()

            # Network tick: send periodic update/heartbeat at ~30Hz (every 33ms)
            if current_time - last_net_tick >= 33:
                self.send_update_or_heartbeat()
                last_net_tick = current_time

            # Render Game Frame
            self.draw_frame()

        pygame.quit()
        sys.exit()

    def draw_frame(self):
        # 1. Camera coordinate setup
        # Camera is centered around local player position
        cam_x = self.local_x - WINDOW_WIDTH // 2
        cam_y = self.local_y - WINDOW_HEIGHT // 2

        # 2. Draw map background
        self.screen.fill((50, 40, 30))  # Out of bounds dark grid / ground

        # Playable field
        map_rect = pygame.Rect(-cam_x, -cam_y, self.map_size, self.map_size)
        pygame.draw.rect(self.screen, BG_COLOR, map_rect)

        # Draw some grid lines on the map to show motion clearly
        grid_spacing = 100
        for x in range(0, self.map_size + 1, grid_spacing):
            pygame.draw.line(self.screen, (40, 150, 40), (x - cam_x, 0 - cam_y), (x - cam_x, self.map_size - cam_y), 1)
        for y in range(0, self.map_size + 1, grid_spacing):
            pygame.draw.line(self.screen, (40, 150, 40), (0 - cam_x, y - cam_y), (self.map_size - cam_x, y - cam_y), 1)

        # 3. Draw map boundary walls
        pygame.draw.rect(self.screen, RED, map_rect, 10)  # Map boundary warning

        # 4. Draw obstacles (crates)
        for obs in self.obstacles:
            obs_rect = pygame.Rect(obs["x"] - cam_x, obs["y"] - cam_y, obs["w"], obs["h"])
            pygame.draw.rect(self.screen, OBSTACLE_COLOR, obs_rect)
            pygame.draw.rect(self.screen, BLACK, obs_rect, 3)  # Border
            # Draw an X in the crate for detail
            pygame.draw.line(self.screen, BLACK, (obs_rect.left, obs_rect.top), (obs_rect.right, obs_rect.bottom), 2)
            pygame.draw.line(self.screen, BLACK, (obs_rect.left, obs_rect.bottom), (obs_rect.right, obs_rect.top), 2)

        # 5. Draw the Safe Zone (Shrinking Zone)
        if self.zone:
            zx, zy, zr = self.zone["x"], self.zone["y"], self.zone["r"]
            # Draw zone outline
            pygame.draw.circle(self.screen, BLUE, (int(zx - cam_x), int(zy - cam_y)), int(zr), 4)

            if self.zone.get("is_shrinking"):
                zone_msg = "ZONE IS SHRINKING!"
                color_msg = RED
            else:
                zone_msg = "SAFE ZONE STABLE"
                color_msg = BLUE

            zone_surf = self.font_small.render(zone_msg, True, color_msg)
            self.screen.blit(zone_surf, (WINDOW_WIDTH // 2 - zone_surf.get_width() // 2, 50))

        # 6. Draw Bullets
        for b in self.bullets:
            bx, by = b["x"] - cam_x, b["y"] - cam_y
            pygame.draw.circle(self.screen, YELLOW, (int(bx), int(by)), 5)
            # Outer glow
            pygame.draw.circle(self.screen, BLACK, (int(bx), int(by)), 6, 1)

        # 7. Draw Players
        for p_id, p in self.players.items():
            if not p["alive"]:
                continue

            px, py = p["x"] - cam_x, p["y"] - cam_y
            color = p.get("color", BLUE)

            # Base Player Circle
            pygame.draw.circle(self.screen, color, (int(px), int(py)), 20)
            pygame.draw.circle(self.screen, BLACK, (int(px), int(py)), 20, 2)  # Outer border

            # Draw aiming barrel / gun
            barrel_len = 28
            bx = px + math.cos(p["angle"]) * barrel_len
            by = py + math.sin(p["angle"]) * barrel_len
            pygame.draw.line(self.screen, BLACK, (px, py), (bx, by), 6)
            pygame.draw.circle(self.screen, DARK_GREY, (int(bx), int(by)), 5)

            # Draw Nickname
            name_surf = self.font_small.render(f"{p['name']} ({p.get('kills', 0)} Kills)", True, WHITE)
            self.screen.blit(name_surf, (px - name_surf.get_width() // 2, py - 40))

            # Draw Health Bar
            hp = p["hp"]
            hp_w = 40
            hp_h = 6
            hp_x = px - hp_w // 2
            hp_y = py - 25
            # Background red
            pygame.draw.rect(self.screen, RED, (hp_x, hp_y, hp_w, hp_h))
            # Foreground green
            green_w = int(hp_w * (hp / 100.0))
            pygame.draw.rect(self.screen, (0, 255, 0), (hp_x, hp_y, green_w, hp_h))
            # Border
            pygame.draw.rect(self.screen, BLACK, (hp_x, hp_y, hp_w, hp_h), 1)

        # 8. Draw Overlay HUD / Game Phase Indicators
        if self.game_phase == "LOBBY":
            lobby_text = self.font_large.render("WAITING IN LOBBY...", True, WHITE)
            countdown_text = self.font_medium.render(f"Game starts in: {self.countdown}s", True, YELLOW)

            self.screen.blit(lobby_text, (WINDOW_WIDTH // 2 - lobby_text.get_width() // 2, WINDOW_HEIGHT // 2 - 100))
            self.screen.blit(countdown_text, (WINDOW_WIDTH // 2 - countdown_text.get_width() // 2, WINDOW_HEIGHT // 2 - 40))

            # List joined players
            y_offset = WINDOW_HEIGHT // 2 + 20
            players_lbl = self.font_small.render("Joined Players:", True, LIGHT_GREY)
            self.screen.blit(players_lbl, (WINDOW_WIDTH // 2 - players_lbl.get_width() // 2, y_offset))
            for p in self.players.values():
                y_offset += 20
                p_surf = self.font_medium.render(p["name"], True, p.get("color", WHITE))
                self.screen.blit(p_surf, (WINDOW_WIDTH // 2 - p_surf.get_width() // 2, y_offset))

        elif self.game_phase == "ENDED":
            end_text = self.font_large.render("BOOYAH! VICTORY ROYALE", True, YELLOW)
            winner_text = self.font_medium.render(f"Winner: {self.winner_name}", True, WHITE)
            restart_text = self.font_small.render(f"Returning to lobby in {self.countdown}s", True, LIGHT_GREY)

            self.screen.blit(end_text, (WINDOW_WIDTH // 2 - end_text.get_width() // 2, WINDOW_HEIGHT // 2 - 80))
            self.screen.blit(winner_text, (WINDOW_WIDTH // 2 - winner_text.get_width() // 2, WINDOW_HEIGHT // 2 - 20))
            self.screen.blit(restart_text, (WINDOW_WIDTH // 2 - restart_text.get_width() // 2, WINDOW_HEIGHT // 2 + 20))

        elif self.game_phase == "RUNNING":
            # Local player health bar HUD at bottom
            if self.my_id in self.players:
                me = self.players[self.my_id]
                if not me["alive"]:
                    spectate_text = self.font_large.render("ELIMINATED", True, RED)
                    self.screen.blit(spectate_text, (WINDOW_WIDTH // 2 - spectate_text.get_width() // 2, WINDOW_HEIGHT // 2 - 50))

                    p_sub = self.font_small.render("Spectating...", True, LIGHT_GREY)
                    self.screen.blit(p_sub, (WINDOW_WIDTH // 2 - p_sub.get_width() // 2, WINDOW_HEIGHT // 2 + 10))

                # Bottom Left HUD
                hud_x = 30
                hud_y = WINDOW_HEIGHT - 100

                # Player Name
                name_surf = self.font_medium.render(me["name"], True, WHITE)
                self.screen.blit(name_surf, (hud_x, hud_y))

                # HP Bar
                pygame.draw.rect(self.screen, RED, (hud_x, hud_y + 30, 200, 20), border_radius=4)
                pygame.draw.rect(self.screen, (0, 255, 0), (hud_x, hud_y + 30, int(200 * (me["hp"] / 100.0)), 20), border_radius=4)
                pygame.draw.rect(self.screen, BLACK, (hud_x, hud_y + 30, 200, 20), 2, border_radius=4)

                hp_txt = self.font_small.render(f"HP: {me['hp']}/100", True, BLACK)
                self.screen.blit(hp_txt, (hud_x + 60, hud_y + 31))

                # Bottom Right HUD - Stats
                stat_x = WINDOW_WIDTH - 200
                stat_y = WINDOW_HEIGHT - 80
                kills_surf = self.font_medium.render(f"KILLS: {me.get('kills', 0)}", True, YELLOW)
                self.screen.blit(kills_surf, (stat_x, stat_y))

                # Alive players count
                alive_count = sum(1 for p in self.players.values() if p["alive"])
                alive_surf = self.font_medium.render(f"ALIVE: {alive_count}", True, WHITE)
                self.screen.blit(alive_surf, (stat_x, stat_y + 30))

        pygame.display.flip()

if __name__ == "__main__":
    client = GameClient()
    client.run()
