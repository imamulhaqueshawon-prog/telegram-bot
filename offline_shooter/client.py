import pygame
import socket
import threading
import json
import math
import sys

# Game settings
MAP_WIDTH = 2000
MAP_HEIGHT = 2000
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 700
PLAYER_RADIUS = 20
BULLET_RADIUS = 5

class GameClient:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Offline 2D Free Fire (Multiplayer)")
        self.clock = pygame.time.Clock()

        self.my_id = None
        self.players = {}
        self.bullets = []
        self.safe_zone = {"x": MAP_WIDTH // 2, "y": MAP_HEIGHT // 2, "radius": 1200.0, "timer": 0}

        self.socket = None
        self.connected = False
        self.running = True

        self.player_name = "Player"

    def connect_to_server(self, ip, port=5555):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((ip, port))
            self.connected = True

            # Start receiver thread
            receiver_thread = threading.Thread(target=self.receive_data, daemon=True)
            receiver_thread.start()
            return True
        except Exception as e:
            print(f"Error connecting to server: {e}")
            return False

    def receive_data(self):
        buffer = ""
        while self.running:
            try:
                data = self.socket.recv(4096)
                if not data:
                    print("Disconnected from server.")
                    self.connected = False
                    break

                buffer += data.decode('utf-8')
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    if not line:
                        continue
                    try:
                        msg = json.loads(line)
                        self.process_message(msg)
                    except json.JSONDecodeError:
                        continue
            except Exception as e:
                print(f"Connection closed/error: {e}")
                self.connected = False
                break

    def process_message(self, msg):
        m_type = msg.get("type")
        if m_type == "init":
            self.my_id = msg.get("id")
            print(f"Registered on server with Player ID: {self.my_id}")
            # Send name update
            self.send_message({"type": "update", "name": self.player_name})
        elif m_type == "state":
            self.players = msg.get("players", {})
            self.bullets = msg.get("bullets", [])
            self.safe_zone = msg.get("safe_zone", self.safe_zone)

    def send_message(self, msg):
        if self.connected and self.socket:
            try:
                self.socket.sendall((json.dumps(msg) + "\n").encode('utf-8'))
            except Exception as e:
                print(f"Failed to send message: {e}")

    def show_lobby_screen(self):
        # Input screen for Server IP & Player Name
        font = pygame.font.SysFont("Arial", 28)
        input_ip = "127.0.0.1"
        input_name = "Pro_Player"
        active_field = "name" # or "ip"

        status_message = "Enter Server IP & Player Name"

        while True:
            self.screen.fill((30, 30, 40))

            # Draw titles
            title_text = font.render("OFFLINE 2D FREE FIRE", True, (255, 100, 50))
            self.screen.blit(title_text, (SCREEN_WIDTH // 2 - title_text.get_width() // 2, 80))

            # Draw player name input field
            name_color = (255, 255, 255) if active_field == "name" else (150, 150, 150)
            name_lbl = font.render("Player Name: " + input_name, True, name_color)
            self.screen.blit(name_lbl, (SCREEN_WIDTH // 2 - name_lbl.get_width() // 2, 200))

            # Draw IP input field
            ip_color = (255, 255, 255) if active_field == "ip" else (150, 150, 150)
            ip_lbl = font.render("Server IP: " + input_ip, True, ip_color)
            self.screen.blit(ip_lbl, (SCREEN_WIDTH // 2 - ip_lbl.get_width() // 2, 280))

            # Instructions
            inst_text1 = font.render("Press TAB to switch fields | Press ENTER to connect", True, (180, 180, 180))
            self.screen.blit(inst_text1, (SCREEN_WIDTH // 2 - inst_text1.get_width() // 2, 400))

            # Status
            status_color = (100, 255, 100) if "Success" in status_message else (255, 100, 100)
            status_text = font.render(status_message, True, status_color)
            self.screen.blit(status_text, (SCREEN_WIDTH // 2 - status_text.get_width() // 2, 480))

            pygame.display.flip()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_TAB:
                        active_field = "ip" if active_field == "name" else "name"
                    elif event.key == pygame.K_RETURN:
                        status_message = "Connecting..."
                        self.player_name = input_name
                        if self.connect_to_server(input_ip):
                            status_message = "Success! Connected."
                            return
                        else:
                            status_message = "Connection Failed! Check Server IP."
                    elif event.key == pygame.K_BACKSPACE:
                        if active_field == "name":
                            input_name = input_name[:-1]
                        else:
                            input_ip = input_ip[:-1]
                    else:
                        if len(event.unicode) > 0:
                            if active_field == "name":
                                if len(input_name) < 15:
                                    input_name += event.unicode
                            else:
                                if len(input_ip) < 15:
                                    input_ip += event.unicode

    def run(self):
        self.show_lobby_screen()

        font = pygame.font.SysFont("Arial", 18)
        big_font = pygame.font.SysFont("Arial", 40)

        while self.running:
            self.clock.tick(60) # 60 FPS client rendering

            # 1. Handle user inputs
            events = pygame.event.get()
            for event in events:
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1: # Left click to shoot
                        if self.my_id in self.players:
                            me = self.players[self.my_id]
                            if me["alive"]:
                                # Calculate firing angle towards mouse position
                                mpos = pygame.mouse.get_pos()
                                # Convert mouse screen space to game world space
                                world_mx = mpos[0] - SCREEN_WIDTH//2 + me["x"]
                                world_my = mpos[1] - SCREEN_HEIGHT//2 + me["y"]

                                angle = math.atan2(world_my - me["y"], world_mx - me["x"])
                                self.send_message({
                                    "type": "shoot",
                                    "x": me["x"],
                                    "y": me["y"],
                                    "angle": angle
                                })
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r: # Respawn
                        self.send_message({"type": "respawn"})
                    elif event.key == pygame.K_o: # Reset/Restart whole match (Admin shortcut)
                        self.send_message({"type": "reset"})

            # Handle player movement
            keys = pygame.key.get_pressed()
            dx, dy = 0, 0
            speed = 5.0
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                dx = -speed
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                dx = speed
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                dy = -speed
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                dy = speed

            # Update local player position (prediction/instant movement check)
            if self.my_id in self.players:
                me = self.players[self.my_id]
                if me["alive"]:
                    new_x = me["x"] + dx
                    new_y = me["y"] + dy

                    # Point direction to mouse
                    mpos = pygame.mouse.get_pos()
                    world_mx = mpos[0] - SCREEN_WIDTH//2 + me["x"]
                    world_my = mpos[1] - SCREEN_HEIGHT//2 + me["y"]
                    angle = math.atan2(world_my - me["y"], world_mx - me["x"])

                    # Inform server of updated details
                    self.send_message({
                        "type": "update",
                        "x": new_x,
                        "y": new_y,
                        "angle": angle,
                        "name": self.player_name
                    })

            # 2. Rendering / Drawing Everything (Camera relative to local player)
            if self.my_id in self.players:
                me = self.players[self.my_id]
                cam_x = me["x"] - SCREEN_WIDTH // 2
                cam_y = me["y"] - SCREEN_HEIGHT // 2
            else:
                cam_x = MAP_WIDTH // 2 - SCREEN_WIDTH // 2
                cam_y = MAP_HEIGHT // 2 - SCREEN_HEIGHT // 2

            # Fill screen with green grass background (outside play area: grey)
            self.screen.fill((50, 50, 50)) # Deep grey map background

            # Draw game world boundary
            world_rect = pygame.Rect(-cam_x, -cam_y, MAP_WIDTH, MAP_HEIGHT)
            pygame.draw.rect(self.screen, (34, 139, 34), world_rect) # Forest green playable arena

            # Grid lines
            grid_size = 100
            for x in range(0, MAP_WIDTH, grid_size):
                pygame.draw.line(self.screen, (40, 120, 40), (x - cam_x, 0 - cam_y), (x - cam_x, MAP_HEIGHT - cam_y))
            for y in range(0, MAP_HEIGHT, grid_size):
                pygame.draw.line(self.screen, (40, 120, 40), (0 - cam_x, y - cam_y), (MAP_WIDTH - cam_x, y - cam_y))

            # Draw safe zone (Free fire blue zone boundary)
            sz_x = self.safe_zone["x"] - cam_x
            sz_y = self.safe_zone["y"] - cam_y
            sz_radius = int(self.safe_zone["radius"])
            # Draw shrinking safe zone border
            if sz_radius > 0:
                pygame.draw.circle(self.screen, (0, 191, 255), (int(sz_x), int(sz_y)), sz_radius, 4)

            # Draw bullets
            for bullet in self.bullets:
                bx = bullet["x"] - cam_x
                by = bullet["y"] - cam_y
                pygame.draw.circle(self.screen, (255, 215, 0), (int(bx), int(by)), BULLET_RADIUS) # Golden bullets

            # Draw players
            for pid, player in self.players.items():
                if not player["alive"]:
                    # Draw tombstone or dead indicator
                    px = player["x"] - cam_x
                    py = player["y"] - cam_y
                    pygame.draw.rect(self.screen, (100, 100, 100), (int(px) - 15, int(py) - 15, 30, 30))
                    lbl = font.render("RIP", True, (255, 255, 255))
                    self.screen.blit(lbl, (int(px) - lbl.get_width() // 2, int(py) - 10))
                    continue

                px = player["x"] - cam_x
                py = player["y"] - cam_y
                p_color = tuple(player.get("color", [0, 0, 255]))

                # Draw local vs enemy distinction
                pygame.draw.circle(self.screen, p_color, (int(px), int(py)), PLAYER_RADIUS)

                # Draw facing direction line
                p_angle = player.get("angle", 0)
                end_x = px + math.cos(p_angle) * (PLAYER_RADIUS + 10)
                end_y = py + math.sin(p_angle) * (PLAYER_RADIUS + 10)
                pygame.draw.line(self.screen, (255, 255, 255), (px, py), (end_x, end_y), 3)

                # Health Bar background
                hb_w = 40
                hb_h = 6
                pygame.draw.rect(self.screen, (200, 0, 0), (px - hb_w//2, py - PLAYER_RADIUS - 15, hb_w, hb_h))
                # Health Bar fill
                p_health = player.get("health", 100.0)
                fill_w = int(hb_w * (p_health / 100.0))
                if fill_w > 0:
                    pygame.draw.rect(self.screen, (0, 255, 0), (px - hb_w//2, py - PLAYER_RADIUS - 15, fill_w, hb_h))

                # Player Name
                name_tag = font.render(player.get("name", "Player"), True, (255, 255, 255))
                self.screen.blit(name_tag, (px - name_tag.get_width() // 2, py - PLAYER_RADIUS - 35))

            # Render HUD details (Kills, Timer, Zone shrinking notifications)
            if self.my_id in self.players:
                me = self.players[self.my_id]
                kill_tag = big_font.render(f"KILLS: {me['kills']}", True, (255, 215, 0))
                self.screen.blit(kill_tag, (20, 20))

                health_lbl = big_font.render(f"HP: {int(me['health'])}", True, (0, 255, 100) if me['health'] > 30 else (255, 50, 50))
                self.screen.blit(health_lbl, (20, SCREEN_HEIGHT - 60))

                if not me["alive"]:
                    game_over_lbl = big_font.render("Wasted! Press 'R' to Respawn", True, (255, 50, 50))
                    self.screen.blit(game_over_lbl, (SCREEN_WIDTH // 2 - game_over_lbl.get_width() // 2, SCREEN_HEIGHT // 2 - 20))

            # Draw Safe Zone Status
            timer_secs = self.safe_zone["timer"] // 30
            zone_info = font.render(f"Zone Timer: {timer_secs}s | Radius: {int(self.safe_zone['radius'])}m", True, (0, 191, 255))
            self.screen.blit(zone_info, (SCREEN_WIDTH - zone_info.get_width() - 20, 20))

            # Mini instruction box
            inst_info = font.render("Move: WASD/Arrows | Shoot: Mouse Left Click | Match Restart: O", True, (220, 220, 220))
            self.screen.blit(inst_info, (SCREEN_WIDTH - inst_info.get_width() - 20, SCREEN_HEIGHT - 30))

            pygame.display.flip()

        pygame.quit()
        sys.exit()

if __name__ == "__main__":
    client = GameClient()
    client.run()
