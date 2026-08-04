import pygame
import socket
import threading
import json
import math
import sys
import time

# Initialize pygame
pygame.init()
pygame.font.init()

# Screen dimensions
SCREEN_WIDTH = 900
SCREEN_HEIGHT = 600
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Free Fire Offline 2D - Multi-player Shooter")

# Fonts
try:
    FONT_LARGE = pygame.font.SysFont("Comic Sans MS", 36, bold=True)
    FONT_MEDIUM = pygame.font.SysFont("Comic Sans MS", 22)
    FONT_SMALL = pygame.font.SysFont("Comic Sans MS", 16)
except Exception:
    FONT_LARGE = pygame.font.Font(None, 48)
    FONT_MEDIUM = pygame.font.Font(None, 28)
    FONT_SMALL = pygame.font.Font(None, 20)

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRAY = (50, 50, 50)
DARK_GRAY = (30, 30, 30)
LIGHT_GRAY = (200, 200, 200)
RED = (230, 50, 50)
GREEN = (50, 220, 50)
BLUE = (50, 100, 255)
YELLOW = (255, 220, 50)
ORANGE = (255, 140, 0)
CYAN = (0, 255, 255)

# Game & Connection Variables
client_socket = None
connected = False
my_id = None
game_state = None
state_lock = threading.Lock()
running = True
map_width = 2500
map_height = 2500

# Sound generator helpers
def play_sound_beep(freq, duration):
    try:
        sample_rate = 22050
        n_samples = int(sample_rate * duration)
        buf = bytearray()
        for i in range(n_samples):
            t = float(i) / sample_rate
            val = int(127.0 * math.sin(2.0 * math.pi * freq * t)) + 128
            buf.append(val)
        sound = pygame.mixer.Sound(buffer=buf)
        sound.set_volume(0.1)
        sound.play()
    except Exception:
        pass

def play_shoot_sound():
    threading.Thread(target=play_sound_beep, args=(600, 0.08), daemon=True).start()

def play_hit_sound():
    threading.Thread(target=play_sound_beep, args=(200, 0.15), daemon=True).start()

def play_kill_sound():
    threading.Thread(target=play_sound_beep, args=(800, 0.3), daemon=True).start()

# Local IP detection for hotspot connection
def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 1))
        IP = s.getsockname()[0]
        s.close()
        return IP
    except Exception:
        return '127.0.0.1'

# Network Receiver Thread
def receive_messages():
    global game_state, connected, my_id, map_width, map_height, running
    buffer = ""
    try:
        while running:
            data = client_socket.recv(8192).decode('utf-8')
            if not data:
                break
            buffer += data
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                if not line.strip():
                    continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue

                mtype = msg.get("type")
                if mtype == "init":
                    my_id = msg.get("id")
                    map_width = msg.get("map_width", 2500)
                    map_height = msg.get("map_height", 2500)
                    connected = True
                elif mtype == "state":
                    with state_lock:
                        # Detect if kill/death stats changed for sound feedback
                        if game_state and my_id:
                            old_players = game_state.get("state", {}).get("players", {})
                            new_players = msg.get("state", {}).get("players", {})
                            if str(my_id) in old_players and str(my_id) in new_players:
                                old_p = old_players[str(my_id)]
                                new_p = new_players[str(my_id)]
                                if new_p["kills"] > old_p["kills"]:
                                    play_kill_sound()
                                elif new_p["health"] < old_p["health"]:
                                    play_hit_sound()
                        game_state = msg
    except Exception as e:
        print(f"Connection lost: {e}")
    finally:
        connected = False

def start_local_server():
    try:
        from offline_shooter.server import run_server
    except ImportError:
        try:
            from server import run_server
        except ImportError:
            # Fallback inline or error out
            print("Could not import run_server")
            return
    server_thread = threading.Thread(target=run_server, args=("0.0.0.0", 5555), daemon=True)
    server_thread.start()
    time.sleep(1) # wait for server to bind

# UI text input box class
class TextBox:
    def __init__(self, x, y, w, h, text='', placeholder='', is_numeric=False):
        self.rect = pygame.Rect(x, y, w, h)
        self.color = LIGHT_GRAY
        self.text = text
        self.placeholder = placeholder
        self.active = False
        self.is_numeric = is_numeric

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            if self.rect.collidepoint(event.pos):
                self.active = True
                self.color = CYAN
            else:
                self.active = False
                self.color = LIGHT_GRAY
        if event.type == pygame.KEYDOWN:
            if self.active:
                if event.key == pygame.K_BACKSPACE:
                    self.text = self.text[:-1]
                elif event.key == pygame.K_RETURN:
                    self.active = False
                    self.color = LIGHT_GRAY
                else:
                    char = event.unicode
                    if self.is_numeric:
                        if char.isdigit() or char == '.':
                            self.text += char
                    else:
                        if len(self.text) < 15:
                            self.text += char

    def draw(self, screen):
        pygame.draw.rect(screen, self.color, self.rect, 2, border_radius=5)
        if self.text == '' and not self.active:
            txt_surface = FONT_MEDIUM.render(self.placeholder, True, (120, 120, 120))
        else:
            txt_surface = FONT_MEDIUM.render(self.text, True, WHITE)
        screen.blit(txt_surface, (self.rect.x + 10, self.rect.y + (self.rect.h - txt_surface.get_height()) // 2))

# Main Menu screen logic
def main_menu():
    global client_socket, connected, running

    local_ip = get_local_ip()
    tb_username = TextBox(SCREEN_WIDTH // 2 - 150, 180, 300, 40, "Player1", "আপনার নাম লিখুন")
    tb_ip = TextBox(SCREEN_WIDTH // 2 - 150, 260, 300, 40, local_ip, "সার্ভার IP লিখুন")

    btn_host = pygame.Rect(SCREEN_WIDTH // 2 - 160, 340, 150, 50)
    btn_join = pygame.Rect(SCREEN_WIDTH // 2 + 10, 340, 150, 50)

    status_msg = ""
    status_color = WHITE
    clock = pygame.time.Clock()

    while True:
        screen.fill(BLACK)

        # Draw dynamic top-down background grid (for effect)
        for x in range(0, SCREEN_WIDTH, 40):
            pygame.draw.line(screen, (15, 15, 15), (x, 0), (x, SCREEN_HEIGHT))
        for y in range(0, SCREEN_HEIGHT, 40):
            pygame.draw.line(screen, (15, 15, 15), (0, y), (SCREEN_WIDTH, y))

        title_surf = FONT_LARGE.render("FREE FIRE - OFFLINE 2D", True, ORANGE)
        screen.blit(title_surf, (SCREEN_WIDTH // 2 - title_surf.get_width() // 2, 40))

        desc_surf = FONT_MEDIUM.render("হটস্পট কানেক্ট করে বন্ধুদের সাথে অফলাইনে খেলুন!", True, WHITE)
        screen.blit(desc_surf, (SCREEN_WIDTH // 2 - desc_surf.get_width() // 2, 100))

        lbl_user = FONT_SMALL.render("খেলোয়াড়ের নাম (Name):", True, LIGHT_GRAY)
        screen.blit(lbl_user, (SCREEN_WIDTH // 2 - 150, 160))

        lbl_ip = FONT_SMALL.render("সার্ভার IP (Host/Join IP):", True, LIGHT_GRAY)
        screen.blit(lbl_ip, (SCREEN_WIDTH // 2 - 150, 240))

        tb_username.draw(screen)
        tb_ip.draw(screen)

        pygame.draw.rect(screen, GREEN, btn_host, border_radius=8)
        host_txt = FONT_MEDIUM.render("হোস্ট (Host)", True, BLACK)
        screen.blit(host_txt, (btn_host.x + (btn_host.w - host_txt.get_width()) // 2, btn_host.y + (btn_host.h - host_txt.get_height()) // 2))

        pygame.draw.rect(screen, BLUE, btn_join, border_radius=8)
        join_txt = FONT_MEDIUM.render("জয়েন (Join)", True, WHITE)
        screen.blit(join_txt, (btn_join.x + (btn_join.w - join_txt.get_width()) // 2, btn_join.y + (btn_join.h - join_txt.get_height()) // 2))

        if status_msg:
            status_surf = FONT_MEDIUM.render(status_msg, True, status_color)
            screen.blit(status_surf, (SCREEN_WIDTH // 2 - status_surf.get_width() // 2, 410))

        inst1 = FONT_SMALL.render("১. হোস্ট করতে চাইলে 'হোস্ট (Host)' বাটনে চাপুন।", True, YELLOW)
        inst2 = FONT_SMALL.render("২. অন্য ডিভাইস থেকে জয়েন করতে হলে হোস্টের হটস্পটে কানেক্ট হোন,", True, YELLOW)
        inst3 = FONT_SMALL.render("   এবং হোস্টের স্ক্রিনে দেখানো IP এড্রেসটি দিয়ে 'জয়েন (Join)' বাটনে ক্লিক করুন।", True, YELLOW)
        screen.blit(inst1, (100, 480))
        screen.blit(inst2, (100, 505))
        screen.blit(inst3, (100, 530))

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            tb_username.handle_event(event)
            tb_ip.handle_event(event)

            if event.type == pygame.MOUSEBUTTONDOWN:
                pos = event.pos
                nickname = tb_username.text.strip() or "Player"
                target_ip = tb_ip.text.strip()

                if btn_host.collidepoint(pos):
                    status_msg = "সার্ভার চালু হচ্ছে..."
                    status_color = YELLOW
                    screen.fill(BLACK)
                    screen.blit(FONT_MEDIUM.render(status_msg, True, status_color), (SCREEN_WIDTH // 2 - 100, 300))
                    pygame.display.flip()

                    try:
                        start_local_server()
                        target_ip = "127.0.0.1" # local connection
                        tb_ip.text = "127.0.0.1"
                        status_msg = "সার্ভার হোস্ট হয়েছে! কানেক্ট করা হচ্ছে..."
                    except Exception as e:
                        status_msg = f"হোস্ট করতে ব্যর্থ: {e}"
                        status_color = RED
                        continue

                if btn_host.collidepoint(pos) or btn_join.collidepoint(pos):
                    try:
                        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        client_socket.connect((target_ip, 5555))

                        join_packet = json.dumps({"type": "join", "nickname": nickname}) + "\n"
                        client_socket.sendall(join_packet.encode('utf-8'))

                        threading.Thread(target=receive_messages, daemon=True).start()

                        timeout = time.time() + 3.0
                        while time.time() < timeout and not connected:
                            time.sleep(0.05)

                        if connected:
                            return nickname
                        else:
                            status_msg = "সার্ভার থেকে রেসপন্স পাওয়া যায়নি!"
                            status_color = RED
                    except Exception as e:
                        status_msg = f"কানেক্ট হতে সমস্যা হয়েছে! {e}"
                        status_color = RED

        clock.tick(30)

# Main Game Loop
def main_game(nickname):
    global running, game_state, client_socket
    clock = pygame.time.Clock()
    local_player_pos = [map_width // 2, map_height // 2]
    local_angle = 0.0

    shoot_cooldown = 0
    COOLDOWN_TICK = 10  # roughly ~3 shots per second

    # Track host's IP for display in-game
    host_ip_str = get_local_ip()

    while running:
        clock.tick(45)  # client framerate

        # Process user inputs
        keys = pygame.key.get_pressed()
        dx, dy = 0, 0
        speed = 5.0

        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy = -speed
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy = speed
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx = -speed
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx = speed

        # Prevent diagonal movement from being faster
        if dx != 0 and dy != 0:
            dx *= 0.7071
            dy *= 0.7071

        # Get mouse pos and calc player rotation angle
        mouse_x, mouse_y = pygame.mouse.get_pos()

        # Find player's position in server state to center camera
        curr_player = None
        with state_lock:
            if game_state and my_id:
                players = game_state.get("state", {}).get("players", {})
                curr_player = players.get(str(my_id))

        if curr_player:
            local_player_pos[0] = curr_player["x"]
            local_player_pos[1] = curr_player["y"]

        # Camera offset calculations
        cam_x = local_player_pos[0] - SCREEN_WIDTH // 2
        cam_y = local_player_pos[1] - SCREEN_HEIGHT // 2

        # Clamp camera to map bounds
        cam_x = max(0, min(map_width - SCREEN_WIDTH, cam_x))
        cam_y = max(0, min(map_height - SCREEN_HEIGHT, cam_y))

        # Compute mouse direction relative to screen center
        screen_player_x = local_player_pos[0] - cam_x
        screen_player_y = local_player_pos[1] - cam_y

        angle_rad = math.atan2(mouse_y - screen_player_y, mouse_x - screen_player_x)
        local_angle = math.degrees(angle_rad)

        # Handle Movement Update to Server
        if dx != 0 or dy != 0 or curr_player:
            new_x = local_player_pos[0] + dx
            new_y = local_player_pos[1] + dy
            # send update
            try:
                up_msg = json.dumps({
                    "type": "update",
                    "x": new_x,
                    "y": new_y,
                    "angle": local_angle
                }) + "\n"
                client_socket.sendall(up_msg.encode('utf-8'))
            except Exception:
                pass

        # Handle Shooting Input
        if shoot_cooldown > 0:
            shoot_cooldown -= 1

        mouse_buttons = pygame.mouse.get_pressed()
        if mouse_buttons[0] and shoot_cooldown == 0 and curr_player and curr_player["is_alive"]:
            play_shoot_sound()
            shoot_cooldown = COOLDOWN_TICK
            # Calculate bullet velocity vector
            vx = math.cos(angle_rad)
            vy = math.sin(angle_rad)
            try:
                shoot_msg = json.dumps({
                    "type": "shoot",
                    "x": local_player_pos[0],
                    "y": local_player_pos[1],
                    "vx": vx,
                    "vy": vy
                }) + "\n"
                client_socket.sendall(shoot_msg.encode('utf-8'))
            except Exception:
                pass

        # Event Queue
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r: # Respawn shortcut key
                    try:
                        respawn_msg = json.dumps({"type": "respawn_now"}) + "\n"
                        client_socket.sendall(respawn_msg.encode('utf-8'))
                    except Exception:
                        pass
                if event.key == pygame.K_ESCAPE:
                    # Return to main menu / quit
                    running = False
                    break

        # DRAWING
        screen.fill(DARK_GRAY)

        # 1. Draw Map Grid with viewport scrolling
        grid_size = 80
        start_x = int(cam_x) - (int(cam_x) % grid_size)
        start_y = int(cam_y) - (int(cam_y) % grid_size)

        for x in range(start_x, int(cam_x) + SCREEN_WIDTH + grid_size, grid_size):
            pygame.draw.line(screen, (50, 50, 50), (x - cam_x, 0), (x - cam_x, SCREEN_HEIGHT))
        for y in range(start_y, int(cam_y) + SCREEN_HEIGHT + grid_size, grid_size):
            pygame.draw.line(screen, (50, 50, 50), (0, y - cam_y), (SCREEN_WIDTH, y - cam_y))

        # Draw Map Borders
        pygame.draw.rect(screen, RED, (-cam_x, -cam_y, map_width, map_height), 5)

        # Lock and read current state
        state_snap = None
        with state_lock:
            if game_state:
                state_snap = json.loads(json.dumps(game_state.get("state", {}))) # deepcopy snapshot

        if state_snap:
            # 2. Draw Health Kit Items
            for item in state_snap.get("items", []):
                ix = item["x"] - cam_x
                iy = item["y"] - cam_y
                if 0 <= ix <= SCREEN_WIDTH and 0 <= iy <= SCREEN_HEIGHT:
                    # Draw glowing cross medic item
                    pygame.draw.circle(screen, GREEN, (int(ix), int(iy)), 15)
                    pygame.draw.rect(screen, WHITE, (int(ix) - 3, int(iy) - 10, 6, 20))
                    pygame.draw.rect(screen, WHITE, (int(ix) - 10, int(iy) - 3, 20, 6))

            # 3. Draw Safe Zone Ring (Free Fire style shrinking safe zone)
            sz = state_snap.get("safe_zone", {})
            if sz:
                sz_x = sz["x"] - cam_x
                sz_y = sz["y"] - cam_y
                sz_r = sz["radius"]
                # Outer damage danger zone representation
                pygame.draw.circle(screen, CYAN, (int(sz_x), int(sz_y)), int(sz_r), 4)

            # 4. Draw Bullets
            for b in state_snap.get("bullets", []):
                bx = b["x"] - cam_x
                by = b["y"] - cam_y
                if 0 <= bx <= SCREEN_WIDTH and 0 <= by <= SCREEN_HEIGHT:
                    # Glow tracer bullet
                    pygame.draw.circle(screen, YELLOW, (int(bx), int(by)), 4)

            # 5. Draw Players
            players = state_snap.get("players", {})
            for pid, p in players.items():
                px = p["x"] - cam_x
                py = p["y"] - cam_y

                # Render only visible players on screen
                if -50 <= px <= SCREEN_WIDTH + 50 and -50 <= py <= SCREEN_HEIGHT + 50:
                    if p["is_alive"]:
                        # Rotate & Draw Player body
                        player_surf = pygame.Surface((44, 44), pygame.SRCALPHA)

                        # Body Circle
                        color_theme = ORANGE if pid == str(my_id) else BLUE
                        pygame.draw.circle(player_surf, color_theme, (22, 22), 20)

                        # Aim Direction line indicator
                        pygame.draw.line(player_surf, YELLOW, (22, 22), (40, 22), 4)

                        # Rotate the complete surface
                        rotated_surf = pygame.transform.rotate(player_surf, -p["angle"])
                        rot_rect = rotated_surf.get_rect(center=(int(px), int(py)))
                        screen.blit(rotated_surf, rot_rect.topleft)

                        # Draw Health bar
                        hp = p["health"]
                        hp_color = GREEN if hp > 50 else (YELLOW if hp > 25 else RED)
                        pygame.draw.rect(screen, BLACK, (int(px) - 25, int(py) - 35, 50, 6))
                        pygame.draw.rect(screen, hp_color, (int(px) - 25, int(py) - 35, int(50 * (hp / 100.0)), 6))

                        # Draw Nickname
                        name_surf = FONT_SMALL.render(p["nickname"], True, WHITE)
                        screen.blit(name_surf, (int(px) - name_surf.get_width() // 2, int(py) - 55))
                    else:
                        # Draw Tombstone for dead players
                        pygame.draw.rect(screen, GRAY, (int(px) - 15, int(py) - 20, 30, 40), border_radius=5)
                        pygame.draw.line(screen, WHITE, (int(px) - 8, int(py) - 10), (int(px) + 8, int(py) - 10), 3)
                        pygame.draw.line(screen, WHITE, (int(px), int(py) - 18), (int(px), int(py) + 5), 3)
                        dead_txt = FONT_SMALL.render("RIP", True, WHITE)
                        screen.blit(dead_txt, (int(px) - dead_txt.get_width() // 2, int(py) + 12))

            # 6. Draw HUD & Scoreboard
            # Health info
            me = players.get(str(my_id)) if my_id else None
            if me:
                my_hp = me["health"]
                # HUD Banner
                hud_bg = pygame.Surface((250, 95), pygame.SRCALPHA)
                hud_bg.fill((0, 0, 0, 180))
                screen.blit(hud_bg, (10, 10))

                screen.blit(FONT_MEDIUM.render(f"HP: {my_hp}/100", True, GREEN if my_hp > 50 else RED), (20, 15))
                screen.blit(FONT_SMALL.render(f"কিল (Kills): {me['kills']} | মৃত্যু (Deaths): {me['deaths']}", True, WHITE), (20, 45))

                # Active/Dead Indicator
                if me["is_alive"]:
                    screen.blit(FONT_SMALL.render("অবস্থা: লড়াই চলছে! (ALIVE)", True, CYAN), (20, 70))
                else:
                    screen.blit(FONT_MEDIUM.render("আপনি নিহত! (DEAD)", True, RED), (SCREEN_WIDTH // 2 - 100, SCREEN_HEIGHT // 2 - 50))
                    screen.blit(FONT_SMALL.render("রিস্পন হতে অপেক্ষা করুন অথবা 'R' চাপুন।", True, YELLOW), (SCREEN_WIDTH // 2 - 130, SCREEN_HEIGHT // 2))

            # Safe zone timer & Info
            timer = state_snap.get("safe_zone_timer", 0)
            minutes = int(timer // 60)
            seconds = int(timer % 60)
            timer_str = f"সেফ জোন সঙ্কোচন: {minutes:02d}:{seconds:02d}"

            # Map top bar
            top_bar = pygame.Surface((320, 35), pygame.SRCALPHA)
            top_bar.fill((0, 0, 0, 180))
            screen.blit(top_bar, (SCREEN_WIDTH // 2 - 160, 10))
            screen.blit(FONT_SMALL.render(timer_str, True, ORANGE), (SCREEN_WIDTH // 2 - 140, 18))

            # Leaderboard (Top 3)
            sorted_players = sorted(players.values(), key=lambda x: x["kills"], reverse=True)
            lead_bg = pygame.Surface((220, 120), pygame.SRCALPHA)
            lead_bg.fill((0, 0, 0, 180))
            screen.blit(lead_bg, (SCREEN_WIDTH - 230, 10))

            screen.blit(FONT_SMALL.render("সেরা যোদ্ধা (Leaderboard):", True, YELLOW), (SCREEN_WIDTH - 220, 15))
            row_y = 40
            for rank, p in enumerate(sorted_players[:3]):
                rank_str = f"{rank+1}. {p['nickname']}: {p['kills']} কিল"
                screen.blit(FONT_SMALL.render(rank_str, True, WHITE), (SCREEN_WIDTH - 220, row_y))
                row_y += 22

            # Alive player count
            alive_count = sum(1 for p in players.values() if p["is_alive"])
            screen.blit(FONT_SMALL.render(f"জীবিত যোদ্ধা (Alive): {alive_count}", True, GREEN), (SCREEN_WIDTH - 220, 100))

            # 7. Hotspot IP Address display helper
            ip_bg = pygame.Surface((300, 30), pygame.SRCALPHA)
            ip_bg.fill((0, 0, 0, 180))
            screen.blit(ip_bg, (10, SCREEN_HEIGHT - 40))
            screen.blit(FONT_SMALL.render(f"হোস্ট IP (অন্যদের কানেক্ট করুন): {host_ip_str}", True, YELLOW), (15, SCREEN_HEIGHT - 35))

            # 8. Draw Minimap in top-right
            minimap_size = 100
            minimap_surf = pygame.Surface((minimap_size, minimap_size), pygame.SRCALPHA)
            minimap_surf.fill((0, 0, 0, 140))
            pygame.draw.rect(minimap_surf, WHITE, (0, 0, minimap_size, minimap_size), 1)

            # Draw safe zone in minimap
            if sz:
                msz_x = (sz["x"] / map_width) * minimap_size
                msz_y = (sz["y"] / map_height) * minimap_size
                msz_r = (sz["radius"] / map_width) * minimap_size
                pygame.draw.circle(minimap_surf, CYAN, (int(msz_x), int(msz_y)), max(2, int(msz_r)), 1)

            # Draw players in minimap
            for pid, p in players.items():
                m_px = (p["x"] / map_width) * minimap_size
                m_py = (p["y"] / map_height) * minimap_size
                m_color = GREEN if pid == str(my_id) else RED
                if p["is_alive"]:
                    pygame.draw.circle(minimap_surf, m_color, (int(m_px), int(m_py)), 2)

            screen.blit(minimap_surf, (SCREEN_WIDTH - 110, SCREEN_HEIGHT - 110))

        else:
            # Loading screen
            screen.fill(BLACK)
            load_surf = FONT_MEDIUM.render("সার্ভার থেকে গেম ডেটা লোড হচ্ছে...", True, YELLOW)
            screen.blit(load_surf, (SCREEN_WIDTH // 2 - load_surf.get_width() // 2, SCREEN_HEIGHT // 2))

        pygame.display.flip()

    # Clean up socket on quit
    try:
        if client_socket:
            client_socket.close()
    except Exception:
        pass
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    nickname = main_menu()
    if nickname:
        main_game(nickname)
