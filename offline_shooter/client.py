import pygame
import socket
import json
import math
import sys
import threading
import time

# Initialize pygame
pygame.init()
pygame.font.init()

# Window Configuration
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 700
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Free Fire Offline 2D local Multiplayer")

# Colors
COLOR_BG = (34, 139, 34)       # Grass green background
COLOR_ZONE = (0, 0, 139)       # Dark Blue for outside safe zone bounds
COLOR_PLAYER_SELF = (0, 255, 0)# Green
COLOR_PLAYER_ENEMY = (255, 0, 0) # Red
COLOR_BULLET = (255, 215, 0)   # Gold
COLOR_TEXT = (255, 255, 255)
COLOR_UI_BG = (50, 50, 50, 200)

# Loot color/appearance definitions
LOOT_COLORS = {
    "Pistol": (192, 192, 192), # Silver
    "SMG": (255, 140, 0),      # Orange
    "Shotgun": (139, 69, 19),  # Brown
    "Sniper": (128, 0, 128),   # Purple
    "Medkit": (255, 20, 147),   # Deep Pink / Cross
}

# Fonts
font_small = pygame.font.SysFont("comicsansms", 16)
font_medium = pygame.font.SysFont("comicsansms", 24)
font_large = pygame.font.SysFont("comicsansms", 48)

# Input Box helper class for Login screen
class InputBox:
    def __init__(self, x, y, w, h, text='', placeholder=''):
        self.rect = pygame.Rect(x, y, w, h)
        self.color = pygame.Color('lightskyblue3')
        self.text = text
        self.placeholder = placeholder
        self.txt_surface = font_medium.render(text if text else placeholder, True, self.color if text else (120, 120, 120))
        self.active = False

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            if self.rect.collidepoint(event.pos):
                self.active = not self.active
            else:
                self.active = False
            self.color = pygame.Color('dodgerblue2') if self.active else pygame.Color('lightskyblue3')
        if event.type == pygame.KEYDOWN:
            if self.active:
                if event.key == pygame.K_RETURN:
                    pass
                elif event.key == pygame.K_BACKSPACE:
                    self.text = self.text[:-1]
                else:
                    if len(self.text) < 20: # Limit length
                        self.text += event.unicode
                self.txt_surface = font_medium.render(self.text if self.text else self.placeholder, True, self.color if self.text else (120, 120, 120))

    def draw(self, screen):
        # Draw border
        pygame.draw.rect(screen, self.color, self.rect, 2)
        # Draw text
        screen.blit(self.txt_surface, (self.rect.x+10, self.rect.y+10))

def show_login_screen():
    box_ip = InputBox(350, 250, 300, 50, "127.0.0.1", "Server IP (e.g. 192.168.43.1)")
    box_nick = InputBox(350, 350, 300, 50, "ProPlayer", "Enter Nickname")

    clock = pygame.time.Clock()
    running = True
    error_msg = ""

    while running:
        screen.fill((30, 30, 30))

        # Titles
        title_surf = font_large.render("FREE FIRE - OFFLINE", True, (255, 69, 0))
        subtitle_surf = font_medium.render("Local Hotspot Multiplayer Shooter", True, (200, 200, 200))
        screen.blit(title_surf, (SCREEN_WIDTH//2 - title_surf.get_width()//2, 80))
        screen.blit(subtitle_surf, (SCREEN_WIDTH//2 - subtitle_surf.get_width()//2, 150))

        # Box labels
        lbl_ip = font_small.render("Server IP Address:", True, (180, 180, 180))
        lbl_nick = font_small.render("Nickname:", True, (180, 180, 180))
        screen.blit(lbl_ip, (350, 225))
        screen.blit(lbl_nick, (350, 325))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            box_ip.handle_event(event)
            box_nick.handle_event(event)

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    if box_ip.text.strip() and box_nick.text.strip():
                        return box_ip.text.strip(), box_nick.text.strip()
                    else:
                        error_msg = "Please fill in all fields."

            if event.type == pygame.MOUSEBUTTONDOWN:
                # Let's check click on "JOIN GAME" button
                join_btn_rect = pygame.Rect(400, 460, 200, 50)
                if join_btn_rect.collidepoint(event.pos):
                    if box_ip.text.strip() and box_nick.text.strip():
                        return box_ip.text.strip(), box_nick.text.strip()
                    else:
                        error_msg = "Please fill in all fields."

        box_ip.draw(screen)
        box_nick.draw(screen)

        # Draw "JOIN GAME" button
        btn_rect = pygame.Rect(400, 460, 200, 50)
        pygame.draw.rect(screen, (255, 69, 0), btn_rect, border_radius=10)
        btn_text = font_medium.render("JOIN GAME", True, (255, 255, 255))
        screen.blit(btn_text, (btn_rect.x + (btn_rect.width - btn_text.get_width())//2, btn_rect.y + 10))

        # Instructions / Help
        help_txt1 = font_small.render("How to play: One player hosts the server.py.", True, (150, 150, 150))
        help_txt2 = font_small.render("Others connect to host's Hotspot / Wi-Fi IP address.", True, (150, 150, 150))
        screen.blit(help_txt1, (SCREEN_WIDTH//2 - help_txt1.get_width()//2, 550))
        screen.blit(help_txt2, (SCREEN_WIDTH//2 - help_txt2.get_width()//2, 575))

        if error_msg:
            err_surf = font_small.render(error_msg, True, (255, 0, 0))
            screen.blit(err_surf, (SCREEN_WIDTH//2 - err_surf.get_width()//2, 425))

        pygame.display.flip()
        clock.tick(30)

def main():
    server_ip, nickname = show_login_screen()

    # Setup Socket connection
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        client_socket.connect((server_ip, 5555))
    except Exception as e:
        print(f"Error connecting to server {server_ip}: {e}")
        # Run standard pygame loop showing connection error screen
        show_error_loop(f"Failed to connect to server: {e}")
        return

    # Send Join Information
    join_data = {"type": "join", "nickname": nickname}
    client_socket.sendall((json.dumps(join_data) + "\n").encode("utf-8"))

    # Initial state receive
    try:
        initial_response = client_socket.recv(16384).decode("utf-8").split("\n")[0]
        game_state = json.loads(initial_response)
    except Exception as e:
        print(f"Connection lost during initialization: {e}")
        show_error_loop("Lost connection immediately after joining.")
        return

    clock = pygame.time.Clock()
    running = True

    # Find self player ID
    # The server adds us. We don't have our player_id directly, but we can infer it
    # or the server will match us. In our protocol, the first update we send will link us.
    # We will look for the player that matches our nickname or has default state.
    # To be extremely accurate, we can just find any player not taken, or wait for server's initial response.
    # Let's figure out our player_id by checking which player key was just added.
    # Since we are the only newly connected client at this exact millisecond:
    all_player_ids = list(game_state.get("players", {}).keys())
    my_id = all_player_ids[-1] if all_player_ids else "p_unknown"

    # Client side variables
    player_x = game_state["players"][my_id]["x"] if my_id in game_state["players"] else 500
    player_y = game_state["players"][my_id]["y"] if my_id in game_state["players"] else 500
    speed = 5.0
    last_shoot_time = 0

    while running:
        dt = clock.tick(60) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break

            # Handle shooting
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                # Left click shoots
                if my_id in game_state.get("players", {}):
                    self_player = game_state["players"][my_id]
                    if self_player.get("is_alive", True):
                        # Calculate gun fire rate limit based on weapon
                        current_weapon = self_player.get("weapon", "Pistol")
                        cooldowns = {"Pistol": 0.4, "SMG": 0.12, "Shotgun": 0.8, "Sniper": 1.5}
                        now_time = time.time()
                        if now_time - last_shoot_time >= cooldowns.get(current_weapon, 0.4):
                            last_shoot_time = now_time

                            # Calculate aim angle
                            mouse_x, mouse_y = pygame.mouse.get_pos()
                            # Convert mouse position to world coordinates based on camera scroll
                            cam_x = player_x - SCREEN_WIDTH // 2
                            cam_y = player_y - SCREEN_HEIGHT // 2
                            world_mouse_x = mouse_x + cam_x
                            world_mouse_y = mouse_y + cam_y

                            angle = math.atan2(world_mouse_y - player_y, world_mouse_x - player_x)
                            shoot_msg = {"type": "shoot", "angle": angle}
                            try:
                                client_socket.sendall((json.dumps(shoot_msg) + "\n").encode("utf-8"))
                            except Exception as e:
                                print(f"Failed to send shoot command: {e}")

            # Check for keys (e.g., F to pick up items, R to respawn)
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_f:
                    # Pick up nearest item
                    # Find closest loot
                    closest_loot_id = None
                    closest_dist = 50.0
                    for loot_id, loot_item in game_state.get("loot", {}).items():
                        dist = math.sqrt((player_x - loot_item["x"])**2 + (player_y - loot_item["y"])**2)
                        if dist < closest_dist:
                            closest_dist = dist
                            closest_loot_id = loot_id

                    if closest_loot_id:
                        pickup_msg = {"type": "pickup", "loot_id": closest_loot_id}
                        try:
                            client_socket.sendall((json.dumps(pickup_msg) + "\n").encode("utf-8"))
                        except Exception as e:
                            print(f"Failed to send pickup: {e}")

                elif event.key == pygame.K_r:
                    # Respawn key if dead
                    if my_id in game_state.get("players", {}):
                        if not game_state["players"][my_id].get("is_alive", True):
                            respawn_msg = {"type": "respawn"}
                            try:
                                client_socket.sendall((json.dumps(respawn_msg) + "\n").encode("utf-8"))
                            except:
                                pass

        # Smooth local prediction/movement input handling
        keys = pygame.key.get_pressed()
        moved = False
        dx, dy = 0, 0

        if my_id in game_state.get("players", {}):
            is_alive = game_state["players"][my_id].get("is_alive", True)
        else:
            is_alive = False

        if is_alive:
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                dx = -1
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                dx = 1
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                dy = -1
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                dy = 1

            if dx != 0 or dy != 0:
                # Normalize diagonal movement speed
                length = math.sqrt(dx*dx + dy*dy)
                player_x += (dx / length) * speed
                player_y += (dy / length) * speed
                moved = True

        # Keep client inside map boundaries locally to prevent glitching out of range
        map_w = game_state.get("map_size", {}).get("width", 2500)
        map_h = game_state.get("map_size", {}).get("height", 2500)
        player_x = max(20, min(map_w - 20, player_x))
        player_y = max(20, min(map_h - 20, player_y))

        # Send state update to server
        mouse_x, mouse_y = pygame.mouse.get_pos()
        cam_x = player_x - SCREEN_WIDTH // 2
        cam_y = player_y - SCREEN_HEIGHT // 2
        world_mouse_x = mouse_x + cam_x
        world_mouse_y = mouse_y + cam_y
        my_angle = math.atan2(world_mouse_y - player_y, world_mouse_x - player_x)

        update_msg = {
            "type": "update",
            "x": player_x,
            "y": player_y,
            "angle": my_angle
        }

        # Buffer to accumulate incoming TCP data
        client_buffer = ""

        try:
            client_socket.sendall((json.dumps(update_msg) + "\n").encode("utf-8"))

            # Receive updated state response
            data = client_socket.recv(16384 * 4)
            if not data:
                print("Server disconnected.")
                show_error_loop("Connection lost to server.")
                return

            client_buffer += data.decode("utf-8")
            # Read all complete JSON lines from client_buffer
            state_updated = False
            while "\n" in client_buffer:
                line, client_buffer = client_buffer.split("\n", 1)
                if line.strip():
                    try:
                        temp_state = json.loads(line)
                        game_state = temp_state
                        state_updated = True
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            print(f"Network error: {e}")
            show_error_loop("Lost network connection to the server.")
            return

        # Update client coords to match server-validated coords to prevent drift
        if my_id in game_state.get("players", {}):
            server_p = game_state["players"][my_id]
            # Interpolate slightly to smooth out jumps
            player_x += (server_p["x"] - player_x) * 0.4
            player_y += (server_p["y"] - player_y) * 0.4

        # --- RENDERING ---
        # 1. Background Grass/Grid
        screen.fill(COLOR_BG)
        # Draw dotted lines or small grid relative to camera to give speed feedback
        cam_offset_x = player_x - SCREEN_WIDTH // 2
        cam_offset_y = player_y - SCREEN_HEIGHT // 2

        # Grid dimensions
        grid_size = 100
        start_x = int(cam_offset_x // grid_size) * grid_size
        start_y = int(cam_offset_y // grid_size) * grid_size
        for x in range(start_x, start_x + SCREEN_WIDTH + grid_size, grid_size):
            pygame.draw.line(screen, (46, 125, 50), (x - cam_offset_x, 0), (x - cam_offset_x, SCREEN_HEIGHT), 1)
        for y in range(start_y, start_y + SCREEN_HEIGHT + grid_size, grid_size):
            pygame.draw.line(screen, (46, 125, 50), (0, y - cam_offset_y), (SCREEN_WIDTH, y - cam_offset_y), 1)

        # Draw Map Boundaries
        map_rect = pygame.Rect(-cam_offset_x, -cam_offset_y, map_w, map_h)
        pygame.draw.rect(screen, (139, 69, 19), map_rect, 5) # Brown border

        # 2. Draw Loot Items on ground
        for loot_id, item in game_state.get("loot", {}).items():
            screen_loot_x = item["x"] - cam_offset_x
            screen_loot_y = item["y"] - cam_offset_y

            # Check if onscreen
            if -50 < screen_loot_x < SCREEN_WIDTH + 50 and -50 < screen_loot_y < SCREEN_HEIGHT + 50:
                color = LOOT_COLORS.get(item["type"], (255, 255, 255))
                # Draw rounded drop circle
                pygame.draw.circle(screen, color, (int(screen_loot_x), int(screen_loot_y)), 12)
                pygame.draw.circle(screen, (0, 0, 0), (int(screen_loot_x), int(screen_loot_y)), 12, 1)

                # Render item label
                txt_item = font_small.render(item["type"], True, (255, 255, 255))
                screen.blit(txt_item, (screen_loot_x - txt_item.get_width()//2, screen_loot_y - 30))

        # 3. Draw Bullets
        for bullet in game_state.get("bullets", []):
            b_scr_x = bullet["x"] - cam_offset_x
            b_scr_y = bullet["y"] - cam_offset_y
            if 0 <= b_scr_x <= SCREEN_WIDTH and 0 <= b_scr_y <= SCREEN_HEIGHT:
                pygame.draw.circle(screen, COLOR_BULLET, (int(b_scr_x), int(b_scr_y)), 4)

        # 4. Draw Safe Zone shrinking outline and dark zone overlay
        zone_info = game_state.get("zone", {})
        if zone_info:
            z_cx = zone_info["x"] - cam_offset_x
            z_cy = zone_info["y"] - cam_offset_y
            z_r = int(zone_info["radius"])

            # Draw Safe Zone border (Red circle to highlight play area boundary)
            pygame.draw.circle(screen, (255, 0, 0), (int(z_cx), int(z_cy)), z_r, 3)

            # Visual warning if player is currently outside the safe zone
            if my_id in game_state.get("players", {}):
                p_current = game_state["players"][my_id]
                if p_current.get("is_alive", True):
                    p_dx = p_current["x"] - zone_info["x"]
                    p_dy = p_current["y"] - zone_info["y"]
                    if math.sqrt(p_dx*p_dx + p_dy*p_dy) > zone_info["radius"]:
                        # Show Warning banner
                        warn_surf = font_medium.render("⚠️ WARNING: OUTSIDE SAFE ZONE! TAKE COVER!", True, (255, 0, 0))
                        screen.blit(warn_surf, (SCREEN_WIDTH//2 - warn_surf.get_width()//2, 100))

        # 5. Draw Players
        for pid, player in game_state.get("players", {}).items():
            if not player.get("is_alive", True):
                continue

            p_scr_x = player["x"] - cam_offset_x
            p_scr_y = player["y"] - cam_offset_y

            # Onscreen Check
            if -40 < p_scr_x < SCREEN_WIDTH + 40 and -40 < p_scr_y < SCREEN_HEIGHT + 40:
                color = COLOR_PLAYER_SELF if pid == my_id else COLOR_PLAYER_ENEMY

                # Draw main player circle (radius 20)
                pygame.draw.circle(screen, color, (int(p_scr_x), int(p_scr_y)), 20)
                pygame.draw.circle(screen, (0, 0, 0), (int(p_scr_x), int(p_scr_y)), 20, 2)

                # Draw pointing gun direction
                p_angle = player.get("angle", 0.0)
                gun_end_x = p_scr_x + math.cos(p_angle) * 30
                gun_end_y = p_scr_y + math.sin(p_angle) * 30
                pygame.draw.line(screen, (0, 0, 0), (int(p_scr_x), int(p_scr_y)), (int(gun_end_x), int(gun_end_y)), 5)

                # Draw HP Bar above player
                hp = player.get("health", 100.0)
                # Max width 50 pixels
                hp_bar_w = 40
                hp_bar_h = 5
                hp_pct = max(0.0, min(1.0, hp / 100.0))

                # Background red bar
                pygame.draw.rect(screen, (255, 0, 0), (p_scr_x - hp_bar_w//2, p_scr_y - 32, hp_bar_w, hp_bar_h))
                # Green healthy portion
                pygame.draw.rect(screen, (0, 255, 0), (p_scr_x - hp_bar_w//2, p_scr_y - 32, int(hp_bar_w * hp_pct), hp_bar_h))

                # Draw Nickname and current weapon label
                p_nick = player.get("nickname", "Player")
                wpn = player.get("weapon", "Pistol")
                lbl_text = f"{p_nick} [{wpn}]"
                txt_surf = font_small.render(lbl_text, True, (255, 255, 255))
                screen.blit(txt_surf, (p_scr_x - txt_surf.get_width()//2, p_scr_y - 50))

        # 6. DRAW HUD UI (Fixed relative to screen)
        # Background panel for stats at the top left
        hud_bg = pygame.Surface((280, 110), pygame.SRCALPHA)
        hud_bg.fill(COLOR_UI_BG)
        screen.blit(hud_bg, (15, 15))

        if my_id in game_state.get("players", {}):
            my_p = game_state["players"][my_id]
            is_alive = my_p.get("is_alive", True)

            # Health UI
            hp = int(my_p.get("health", 100))
            kills = my_p.get("kills", 0)
            wpn = my_p.get("weapon", "Pistol")

            # Texts
            t_hp = font_medium.render(f"❤️ HEALTH: {hp} HP", True, (0, 255, 0) if hp > 30 else (255, 0, 0))
            t_wpn = font_small.render(f"🔫 WEAPON: {wpn}", True, (255, 215, 0))
            t_kills = font_small.render(f"💀 KILLS: {kills}", True, (255, 99, 71))

            screen.blit(t_hp, (25, 20))
            screen.blit(t_wpn, (25, 55))
            screen.blit(t_kills, (25, 80))

            # Dead Overlay Screen
            if not is_alive:
                death_overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                death_overlay.fill((0, 0, 0, 200))
                screen.blit(death_overlay, (0, 0))

                d_msg = my_p.get("death_msg", "You Died")
                txt_elim = font_large.render("ELIMINATED", True, (255, 0, 0))
                txt_msg = font_medium.render(d_msg, True, (255, 255, 255))
                txt_respawn = font_medium.render("Press 'R' to Respawn and Drop Again!", True, (0, 255, 0))

                screen.blit(txt_elim, (SCREEN_WIDTH//2 - txt_elim.get_width()//2, SCREEN_HEIGHT//3))
                screen.blit(txt_msg, (SCREEN_WIDTH//2 - txt_msg.get_width()//2, SCREEN_HEIGHT//3 + 70))
                screen.blit(txt_respawn, (SCREEN_WIDTH//2 - txt_respawn.get_width()//2, SCREEN_HEIGHT//3 + 140))

        # Safe Zone Info top center UI
        if zone_info:
            timer_val = max(0, 45 - int((time.time() - float(zone_info.get("shrink_stage", 0) * 45)) % 45))
            stage_num = zone_info.get("shrink_stage", 0)

            zone_bg = pygame.Surface((300, 70), pygame.SRCALPHA)
            zone_bg.fill(COLOR_UI_BG)
            screen.blit(zone_bg, (SCREEN_WIDTH//2 - 150, 15))

            txt_zone_title = font_small.render(f"PLAY ZONE - STAGE {stage_num}", True, (255, 165, 0))
            txt_zone_timer = font_medium.render(f"Shrinking in: {timer_val}s", True, (255, 255, 255))

            screen.blit(txt_zone_title, (SCREEN_WIDTH//2 - txt_zone_title.get_width()//2, 20))
            screen.blit(txt_zone_timer, (SCREEN_WIDTH//2 - txt_zone_timer.get_width()//2, 40))

        # Alive Players count / Leaderboard UI (top right)
        alive_count = sum(1 for p in game_state.get("players", {}).values() if p.get("is_alive", True))
        lb_bg = pygame.Surface((200, 50), pygame.SRCALPHA)
        lb_bg.fill(COLOR_UI_BG)
        screen.blit(lb_bg, (SCREEN_WIDTH - 215, 15))

        txt_alive = font_medium.render(f"👤 ALIVE: {alive_count}", True, (0, 255, 255))
        screen.blit(txt_alive, (SCREEN_WIDTH - 200, 25))

        # Quick Control Instructions at the bottom
        ctl_bg = pygame.Surface((600, 40), pygame.SRCALPHA)
        ctl_bg.fill(COLOR_UI_BG)
        screen.blit(ctl_bg, (SCREEN_WIDTH//2 - 300, SCREEN_HEIGHT - 55))
        txt_ctl = font_small.render("[WASD/Arrows] Move | [Mouse Click] Aim/Shoot | [F] Pick up Weapons & Medkits", True, (200, 200, 200))
        screen.blit(txt_ctl, (SCREEN_WIDTH//2 - txt_ctl.get_width()//2, SCREEN_HEIGHT - 45))

        pygame.display.flip()

    pygame.quit()
    sys.exit()

def show_error_loop(msg):
    clock = pygame.time.Clock()
    running = True
    while running:
        screen.fill((30, 30, 30))

        err_title = font_large.render("CONNECTION ERROR", True, (255, 0, 0))
        err_body = font_small.render(msg, True, (255, 255, 255))
        err_instr = font_medium.render("Press ANY KEY to Exit", True, (150, 150, 150))

        screen.blit(err_title, (SCREEN_WIDTH//2 - err_title.get_width()//2, SCREEN_HEIGHT//3))
        screen.blit(err_body, (SCREEN_WIDTH//2 - err_body.get_width()//2, SCREEN_HEIGHT//3 + 80))
        screen.blit(err_instr, (SCREEN_WIDTH//2 - err_instr.get_width()//2, SCREEN_HEIGHT//3 + 160))

        for event in pygame.event.get():
            if event.type == pygame.QUIT or event.type == pygame.KEYDOWN or event.type == pygame.MOUSEBUTTONDOWN:
                running = False
                break

        pygame.display.flip()
        clock.tick(30)
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
