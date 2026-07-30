import pygame
import socket
import threading
import json
import math
import sys

# Screen Setup
SCREEN_WIDTH, SCREEN_HEIGHT = 1000, 750
FPS = 60

# Colors
COLOR_BG = (28, 28, 30)
COLOR_PLAYER = (52, 199, 89)      # Green for active player
COLOR_ENEMY = (255, 59, 48)       # Red for enemy players
COLOR_OBSTACLE = (142, 142, 147)  # Grey for cover/obstacles
COLOR_BULLET = (255, 204, 0)      # Yellow/Gold for bullets
COLOR_ZONE = (0, 122, 255)        # Blue for shrinking Safe Zone border
COLOR_ZONE_DEAD = (255, 59, 48, 50) # Light red overlay for outside safe zone (using alpha or patterns)
COLOR_TEXT = (255, 255, 255)
COLOR_UI_BG = (44, 44, 46)

# Key/Input mappings
pygame.init()
pygame.font.init()
font_large = pygame.font.SysFont("Arial", 40, bold=True)
font_medium = pygame.font.SysFont("Arial", 24, bold=True)
font_small = pygame.font.SysFont("Arial", 16)

class TextInput:
    def __init__(self, x, y, width, height, placeholder="", default_val=""):
        self.rect = pygame.Rect(x, y, width, height)
        self.color = (100, 100, 100)
        self.text = default_val
        self.placeholder = placeholder
        self.active = False

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            if self.rect.collidepoint(event.pos):
                self.active = True
                self.color = (255, 255, 255)
            else:
                self.active = False
                self.color = (100, 100, 100)
        if event.type == pygame.KEYDOWN and self.active:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.key == pygame.K_RETURN:
                self.active = False
                self.color = (100, 100, 100)
            else:
                if len(self.text) < 20:  # limit input length
                    self.text += event.unicode

    def draw(self, screen):
        pygame.draw.rect(screen, (30, 30, 30), self.rect)
        pygame.draw.rect(screen, self.color, self.rect, 2)

        display_text = self.text if self.text else self.placeholder
        text_color = COLOR_TEXT if self.text else (150, 150, 150)
        txt_surface = font_medium.render(display_text, True, text_color)
        screen.blit(txt_surface, (self.rect.x + 10, self.rect.y + (self.rect.height - txt_surface.get_height()) // 2))

def menu_screen():
    """Renders menu to get server IP and Player Name."""
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("Free Fire Offline - Menu")

    clock = pygame.time.Clock()

    # Defaults
    name_input = TextInput(350, 280, 300, 45, "Player Name", "Survivor")
    ip_input = TextInput(350, 380, 300, 45, "Server IP Address", "127.0.0.1")

    join_button = pygame.Rect(400, 480, 200, 50)

    error_msg = ""

    running = True
    while running:
        screen.fill(COLOR_BG)

        # Title
        title_txt = font_large.render("FREE FIRE OFFLINE", True, (255, 69, 0))
        subtitle_txt = font_medium.render("Local Multiplayer Shooter via Hotspot", True, (200, 200, 200))
        screen.blit(title_txt, (SCREEN_WIDTH // 2 - title_txt.get_width() // 2, 100))
        screen.blit(subtitle_txt, (SCREEN_WIDTH // 2 - subtitle_txt.get_width() // 2, 160))

        # Labels
        name_lbl = font_small.render("ENTER NAME:", True, (200, 200, 200))
        ip_lbl = font_small.render("ENTER SERVER IP (Hotspot Owner's IP):", True, (200, 200, 200))
        screen.blit(name_lbl, (350, 255))
        screen.blit(ip_lbl, (350, 355))

        name_input.draw(screen)
        ip_input.draw(screen)

        # Join button
        mouse_pos = pygame.mouse.get_pos()
        btn_color = (255, 69, 0) if join_button.collidepoint(mouse_pos) else (200, 50, 0)
        pygame.draw.rect(screen, btn_color, join_button, border_radius=10)
        btn_txt = font_medium.render("CONNECT & PLAY", True, COLOR_TEXT)
        screen.blit(btn_txt, (join_button.x + (join_button.width - btn_txt.get_width()) // 2, join_button.y + (join_button.height - btn_txt.get_height()) // 2))

        # Error Message
        if error_msg:
            err_txt = font_small.render(error_msg, True, COLOR_ENEMY)
            screen.blit(err_txt, (SCREEN_WIDTH // 2 - err_txt.get_width() // 2, 550))

        instructions_txt1 = font_small.render("How to play: One player starts the server (server.py) and acts as the Hotspot Host.", True, (150, 150, 150))
        instructions_txt2 = font_small.render("Other players connect to the Host's hotspot, enter their IP, and click Connect!", True, (150, 150, 150))
        screen.blit(instructions_txt1, (SCREEN_WIDTH // 2 - instructions_txt1.get_width() // 2, 630))
        screen.blit(instructions_txt2, (SCREEN_WIDTH // 2 - instructions_txt2.get_width() // 2, 655))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            name_input.handle_event(event)
            ip_input.handle_event(event)

            if event.type == pygame.MOUSEBUTTONDOWN:
                if join_button.collidepoint(event.pos):
                    if not name_input.text.strip():
                        error_msg = "Please enter a valid nickname!"
                    elif not ip_input.text.strip():
                        error_msg = "Please enter a valid Server IP!"
                    else:
                        # Attempt Connection
                        return name_input.text.strip(), ip_input.text.strip()

        pygame.display.flip()
        clock.tick(FPS)

def main_game(player_name, server_ip):
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption(f"Free Fire Offline - {player_name}")
    clock = pygame.time.Clock()

    # Establish Socket Connection
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        client_socket.connect((server_ip, 5555))
    except Exception as e:
        print(f"Connection failed: {e}")
        return False

    state_lock = threading.Lock()
    game_data = {
        "id": None,
        "player_state": {},
        "obstacles": [],
        "players": {},
        "bullets": [],
        "safe_zone": {},
        "kill_feed": [],
        "map_width": 1600,
        "map_height": 1600
    }

    # Thread safety flag
    running = True

    # Receive Initial Config
    try:
        # We need to read until \n to decode JSON
        buffer = ""
        while "\n" not in buffer:
            chunk = client_socket.recv(1024).decode('utf-8')
            if not chunk:
                raise ConnectionError()
            buffer += chunk
        line, _ = buffer.split("\n", 1)
        init_msg = json.loads(line)
        if init_msg.get("type") == "init":
            game_data["id"] = init_msg["id"]
            game_data["player_state"] = init_msg["player_state"]
            game_data["obstacles"] = init_msg["obstacles"]
            game_data["map_width"] = init_msg.get("map_width", 1600)
            game_data["map_height"] = init_msg.get("map_height", 1600)
    except Exception as e:
        print(f"Failed initialization: {e}")
        return False

    # Send Join Message with Player Nickname
    join_msg = {"type": "join", "name": player_name}
    client_socket.sendall((json.dumps(join_msg) + "\n").encode('utf-8'))

    # Background Networking Thread
    def receive_loop():
        nonlocal running
        buffer = ""
        while running:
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
                        msg = json.loads(line)
                        if msg.get("type") == "state":
                            with state_lock:
                                game_data["players"] = msg["players"]
                                game_data["bullets"] = msg["bullets"]
                                game_data["safe_zone"] = msg["safe_zone"]
                                game_data["kill_feed"] = msg["kill_feed"]
                                # Update client side player state copy
                                my_id_str = str(game_data["id"])
                                if my_id_str in msg["players"]:
                                    game_data["player_state"] = msg["players"][my_id_str]
                    except json.JSONDecodeError:
                        continue
            except Exception as e:
                print(f"Network error: {e}")
                break
        running = False

    t = threading.Thread(target=receive_loop, daemon=True)
    t.start()

    # Weapon cooldown
    last_shot_time = 0
    SHOOT_COOLDOWN = 250  # milliseconds (0.25 seconds)

    while running:
        # Event Loop
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # Handle Shooting
                with state_lock:
                    my_state = game_data["player_state"]
                    is_alive = my_state.get("is_alive", False)

                if is_alive:
                    now = pygame.time.get_ticks()
                    if now - last_shot_time > SHOOT_COOLDOWN:
                        # Calculate angle from player to mouse
                        mouse_x, mouse_y = pygame.mouse.get_pos()

                        # We need to account for screen scrolling
                        # Camera offset
                        cam_x = my_state["x"] - SCREEN_WIDTH // 2
                        cam_y = my_state["y"] - SCREEN_HEIGHT // 2

                        # Map relative mouse position
                        world_mouse_x = mouse_x + cam_x
                        world_mouse_y = mouse_y + cam_y

                        dx = world_mouse_x - my_state["x"]
                        dy = world_mouse_y - my_state["y"]
                        angle = math.atan2(dy, dx)

                        shoot_msg = {
                            "type": "shoot",
                            "x": my_state["x"],
                            "y": my_state["y"],
                            "angle": angle
                        }
                        try:
                            client_socket.sendall((json.dumps(shoot_msg) + "\n").encode('utf-8'))
                            last_shot_time = now
                        except Exception:
                            pass

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    # Respawn key
                    with state_lock:
                        my_state = game_data["player_state"]
                        is_alive = my_state.get("is_alive", False)
                    if not is_alive:
                        try:
                            client_socket.sendall((json.dumps({"type": "respawn"}) + "\n").encode('utf-8'))
                        except Exception:
                            pass

        # Handle Local Movement (Predictive and sent to server)
        keys = pygame.key.get_pressed()
        dx, dy = 0, 0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx += 1
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy += 1

        with state_lock:
            my_state = game_data["player_state"]
            is_alive = my_state.get("is_alive", False)

        if is_alive and (dx != 0 or dy != 0):
            # Normalize vector
            length = math.hypot(dx, dy)
            dx = (dx / length) * 5  # Speed is 5
            dy = (dy / length) * 5

            # Predict position and send to server
            new_x = my_state["x"] + dx
            new_y = my_state["y"] + dy

            # Calculate heading towards mouse
            mouse_x, mouse_y = pygame.mouse.get_pos()
            cam_x = my_state["x"] - SCREEN_WIDTH // 2
            cam_y = my_state["y"] - SCREEN_HEIGHT // 2
            world_mouse_x = mouse_x + cam_x
            world_mouse_y = mouse_y + cam_y
            angle = math.atan2(world_mouse_y - my_state["y"], world_mouse_x - my_state["x"])

            update_msg = {
                "type": "update",
                "x": new_x,
                "y": new_y,
                "angle": angle
            }
            try:
                client_socket.sendall((json.dumps(update_msg) + "\n").encode('utf-8'))
            except Exception:
                pass
        elif is_alive:
            # Just update rotation if standing still
            mouse_x, mouse_y = pygame.mouse.get_pos()
            cam_x = my_state["x"] - SCREEN_WIDTH // 2
            cam_y = my_state["y"] - SCREEN_HEIGHT // 2
            world_mouse_x = mouse_x + cam_x
            world_mouse_y = mouse_y + cam_y
            angle = math.atan2(world_mouse_y - my_state["y"], world_mouse_x - my_state["x"])

            update_msg = {
                "type": "update",
                "x": my_state["x"],
                "y": my_state["y"],
                "angle": angle
            }
            try:
                client_socket.sendall((json.dumps(update_msg) + "\n").encode('utf-8'))
            except Exception:
                pass

        # Camera Rendering Calculations
        # We scroll the map relative to the player's position
        screen.fill(COLOR_BG)

        with state_lock:
            my_x = my_state.get("x", game_data["map_width"] // 2)
            my_y = my_state.get("y", game_data["map_height"] // 2)

            # Offsets to translate game world coordinates to screen space
            offset_x = SCREEN_WIDTH // 2 - my_x
            offset_y = SCREEN_HEIGHT // 2 - my_y

            # 1. Draw Map Grid/Floor bounds
            grid_size = 50
            # Draw boundary rect
            world_rect = pygame.Rect(offset_x, offset_y, game_data["map_width"], game_data["map_height"])
            pygame.draw.rect(screen, (35, 35, 38), world_rect)

            # Draw grids inside world boundaries
            for x_line in range(0, game_data["map_width"], grid_size):
                pygame.draw.line(screen, (50, 50, 50), (x_line + offset_x, offset_y), (x_line + offset_x, game_data["map_height"] + offset_y))
            for y_line in range(0, game_data["map_height"], grid_size):
                pygame.draw.line(screen, (50, 50, 50), (offset_x, y_line + offset_y), (game_data["map_width"] + offset_x, y_line + offset_y))

            # Outer dark space
            pygame.draw.rect(screen, (15, 15, 15), world_rect, 5)

            # 2. Draw Safe Zone Ring
            sz = game_data["safe_zone"]
            if sz:
                sz_x = sz["x"] + offset_x
                sz_y = sz["y"] + offset_y
                sz_r = int(sz["radius"])
                if sz_r > 0:
                    pygame.draw.circle(screen, COLOR_ZONE, (int(sz_x), int(sz_y)), sz_r, 4)

            # 3. Draw Obstacles
            for obs in game_data["obstacles"]:
                obs_screen_x = int(obs["x"] + offset_x)
                obs_screen_y = int(obs["y"] + offset_y)
                # Outer shadow
                pygame.draw.circle(screen, (100, 100, 105), (obs_screen_x, obs_screen_y), obs["radius"])
                # Inner fill
                pygame.draw.circle(screen, COLOR_OBSTACLE, (obs_screen_x, obs_screen_y), obs["radius"] - 3)

            # 4. Draw Bullets
            for bullet in game_data["bullets"]:
                b_screen_x = int(bullet["x"] + offset_x)
                b_screen_y = int(bullet["y"] + offset_y)
                pygame.draw.circle(screen, COLOR_BULLET, (b_screen_x, b_screen_y), 5)
                # Add light trail
                pygame.draw.line(screen, (255, 150, 0), (b_screen_x, b_screen_y), (b_screen_x - int(bullet["dx"]*0.5), b_screen_y - int(bullet["dy"]*0.5)), 2)

            # 5. Draw Players
            my_id_str = str(game_data["id"])
            for pid_str, p in game_data["players"].items():
                if not p["is_alive"]:
                    # Draw a skull or gravestone if dead
                    p_screen_x = int(p["x"] + offset_x)
                    p_screen_y = int(p["y"] + offset_y)
                    # Simple grave shape
                    pygame.draw.rect(screen, (80, 80, 80), (p_screen_x - 10, p_screen_y - 15, 20, 25), border_radius=4)
                    pygame.draw.line(screen, (40, 40, 40), (p_screen_x - 5, p_screen_y - 5), (p_screen_x + 5, p_screen_y - 5), 2)
                    pygame.draw.line(screen, (40, 40, 40), (p_screen_x, p_screen_y - 10), (p_screen_x, p_screen_y), 2)

                    # Draw name
                    lbl = font_small.render(p["name"], True, (150, 150, 150))
                    screen.blit(lbl, (p_screen_x - lbl.get_width() // 2, p_screen_y - 35))
                    continue

                p_screen_x = int(p["x"] + offset_x)
                p_screen_y = int(p["y"] + offset_y)

                # Active local player vs other players color
                body_color = COLOR_PLAYER if pid_str == my_id_str else COLOR_ENEMY

                # Draw looking angle direction pointer
                p_angle = p["angle"]
                pointer_x = p_screen_x + math.cos(p_angle) * 28
                pointer_y = p_screen_y + math.sin(p_angle) * 28
                pygame.draw.line(screen, (255, 255, 255), (p_screen_x, p_screen_y), (pointer_x, pointer_y), 3)

                # Draw Player Body Circle
                pygame.draw.circle(screen, body_color, (p_screen_x, p_screen_y), 20)
                pygame.draw.circle(screen, (255, 255, 255), (p_screen_x, p_screen_y), 20, 2)

                # Health Bar above Player
                hb_width = 40
                hb_height = 6
                hb_x = p_screen_x - hb_width // 2
                hb_y = p_screen_y - 32
                pygame.draw.rect(screen, (100, 100, 100), (hb_x, hb_y, hb_width, hb_height))
                health_pct = p["health"] / 100.0
                green_w = int(hb_width * health_pct)
                if green_w > 0:
                    pygame.draw.rect(screen, (0, 255, 0), (hb_x, hb_y, green_w, hb_height))

                # Name Label
                lbl = font_small.render(p["name"], True, COLOR_TEXT)
                screen.blit(lbl, (p_screen_x - lbl.get_width() // 2, p_screen_y - 50))

            # 6. UI: Overlay Leaderboard / Health
            # Draw personal HUD info
            if is_alive:
                hud_bg = pygame.Rect(20, SCREEN_HEIGHT - 90, 250, 70)
                pygame.draw.rect(screen, COLOR_UI_BG, hud_bg, border_radius=10)
                pygame.draw.rect(screen, (80, 80, 80), hud_bg, 2, border_radius=10)

                # Health details
                hp_txt = font_medium.render(f"HP: {my_state['health']}/100", True, (0, 255, 0) if my_state['health'] > 30 else COLOR_ENEMY)
                screen.blit(hp_txt, (35, SCREEN_HEIGHT - 80))

                # Kills
                kills_txt = font_small.render(f"Kills: {my_state.get('kills', 0)}", True, (255, 215, 0))
                screen.blit(kills_txt, (35, SCREEN_HEIGHT - 50))
            else:
                # Dead Screen overlay
                overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 180))
                screen.blit(overlay, (0, 0))

                dead_txt = font_large.render("ELIMINATED", True, COLOR_ENEMY)
                respawn_txt = font_medium.render("Press 'R' to Respawn and Drop In again!", True, COLOR_TEXT)
                screen.blit(dead_txt, (SCREEN_WIDTH // 2 - dead_txt.get_width() // 2, SCREEN_HEIGHT // 2 - 50))
                screen.blit(respawn_txt, (SCREEN_WIDTH // 2 - respawn_txt.get_width() // 2, SCREEN_HEIGHT // 2 + 10))

            # 7. Kill Feed Top Right
            feed_y = 20
            for feed in game_data["kill_feed"]:
                feed_surface = font_small.render(f"📢 {feed}", True, (255, 140, 0))
                # Right aligned
                screen.blit(feed_surface, (SCREEN_WIDTH - feed_surface.get_width() - 20, feed_y))
                feed_y += 24

            # 8. Leaderboard Top Left
            leaderboard_x = 20
            leaderboard_y = 20
            lb_title = font_medium.render("LEADERBOARD", True, COLOR_TEXT)
            screen.blit(lb_title, (leaderboard_x, leaderboard_y))

            # Sort players by kills
            sorted_players = sorted(game_data["players"].values(), key=lambda p: p.get("kills", 0), reverse=True)
            for idx, p in enumerate(sorted_players[:5]):
                status_symbol = "🟢" if p["is_alive"] else "💀"
                lb_line = font_small.render(f"{idx+1}. {p['name']} - {p.get('kills', 0)} Kills {status_symbol}", True, (220, 220, 220))
                screen.blit(lb_line, (leaderboard_x, leaderboard_y + 30 + idx * 22))

            # 9. Zone timer / Shrink info
            if sz:
                sz_info = font_small.render(f"Zone Radius: {int(sz['radius'])} | Center: {int(sz['x'])}, {int(sz['y'])}", True, COLOR_ZONE)
                screen.blit(sz_info, (SCREEN_WIDTH // 2 - sz_info.get_width() // 2, SCREEN_HEIGHT - 35))

        pygame.display.flip()
        clock.tick(FPS)

    client_socket.close()
    return True

if __name__ == "__main__":
    # Load Main Menu first
    player, host_ip = menu_screen()
    if player and host_ip:
        success = main_game(player, host_ip)
        if not success:
            print("[ERROR] Could not connect to the server. Make sure server.py is running on the host, and you are connected to the hotspot!")
