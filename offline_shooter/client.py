import pygame
import socket
import json
import threading
import math
import sys
import random

# Initialize Pygame
pygame.init()
pygame.font.init()

# Game Constants
WINDOW_WIDTH = 900
WINDOW_HEIGHT = 700
pygame.display.set_caption("Free Fire Offline 2D - Local Multiplayer")
screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
clock = pygame.time.Clock()

FONT_LARGE = pygame.font.SysFont("Arial", 36, bold=True)
FONT_MEDIUM = pygame.font.SysFont("Arial", 22, bold=True)
FONT_SMALL = pygame.font.SysFont("Arial", 14, bold=True)
FONT_CHAT = pygame.font.SysFont("Courier New", 14)

# Network State
server_ip = "127.0.0.1"
PORT = 5555
client_socket = None
my_id = None
my_name = "Player"
my_color = [random.randint(50, 255) for _ in range(3)]

# Game State
obstacles = []
map_size = 1200
game_state = {
    "players": {},
    "bullets": [],
    "safe_zone": {"x": 600, "y": 600, "radius": 800},
    "kill_feed": []
}
running = True
connected = False

def check_obstacle_collision(x, y, r, rect):
    closest_x = max(rect["x"], min(x, rect["x"] + rect["w"]))
    closest_y = max(rect["y"], min(y, rect["y"] + rect["h"]))
    dist_x = x - closest_x
    dist_y = y - closest_y
    return (dist_x * dist_x + dist_y * dist_y) < (r * r)

def check_boundaries_and_obstacles(x, y, radius):
    # Boundary check
    if x < radius:
        x = radius
    elif x > map_size - radius:
        x = map_size - radius
    if y < radius:
        y = radius
    elif y > map_size - radius:
        y = map_size - radius

    # Obstacles collision resolution (simple sliding)
    for obs in obstacles:
        if check_obstacle_collision(x, y, radius, obs):
            # Resolve position slightly away from obstacle edge
            closest_x = max(obs["x"], min(x, obs["x"] + obs["w"]))
            closest_y = max(obs["y"], min(y, obs["y"] + obs["h"]))
            dist_x = x - closest_x
            dist_y = y - closest_y
            dist = math.sqrt(dist_x * dist_x + dist_y * dist_y)
            if dist > 0:
                overlap = radius - dist
                x += (dist_x / dist) * overlap
                y += (dist_y / dist) * overlap
            else:
                # Inside block completely, push outside towards nearest edge
                left_dist = x - obs["x"]
                right_dist = (obs["x"] + obs["w"]) - x
                top_dist = y - obs["y"]
                bottom_dist = (obs["y"] + obs["h"]) - y
                min_dist = min(left_dist, right_dist, top_dist, bottom_dist)
                if min_dist == left_dist:
                    x = obs["x"] - radius
                elif min_dist == right_dist:
                    x = obs["x"] + obs["w"] + radius
                elif min_dist == top_dist:
                    y = obs["y"] - radius
                else:
                    y = obs["y"] + obs["h"] + radius
    return x, y

def receive_messages():
    global my_id, obstacles, map_size, game_state, connected, running
    buffer = b""
    try:
        while running:
            try:
                data = client_socket.recv(4096)
                if not data:
                    print("Disconnected from server.")
                    connected = False
                    break
                buffer += data
            except socket.error:
                break

            while b'\n' in buffer:
                line, buffer = buffer.split(b'\n', 1)
                msg = json.loads(line.decode('utf-8'))

                if msg.get("type") == "welcome":
                    my_id = str(msg["id"])
                    obstacles = msg["obstacles"]
                    map_size = msg["map_size"]
                    connected = True
                elif msg.get("type") == "state":
                    # Convert player keys to string to ensure matching
                    game_state["players"] = {str(k): v for k, v in msg["players"].items()}
                    game_state["bullets"] = msg["bullets"]
                    game_state["safe_zone"] = msg["safe_zone"]
                    game_state["kill_feed"] = msg["kill_feed"]
    except Exception as e:
        print(f"Receiver error: {e}")
    finally:
        connected = False

def show_connection_screen():
    global server_ip, my_name, running
    ip_text = "127.0.0.1"
    name_text = "Player"
    active_box = 0  # 0 for IP, 1 for Name, 2 for Play button

    while True:
        screen.fill((24, 28, 36))

        # Title
        title = FONT_LARGE.render("FREE FIRE - OFFLINE 2D", True, (255, 90, 0))
        screen.blit(title, (WINDOW_WIDTH // 2 - title.get_width() // 2, 80))

        subtitle = FONT_MEDIUM.render("Hotspot & LAN Multiplayer Shooter", True, (200, 200, 200))
        screen.blit(subtitle, (WINDOW_WIDTH // 2 - subtitle.get_width() // 2, 140))

        # IP Input Box
        pygame.draw.rect(screen, (40, 50, 65) if active_box == 0 else (30, 35, 45), (300, 240, 300, 45), border_radius=8)
        if active_box == 0:
            pygame.draw.rect(screen, (255, 90, 0), (300, 240, 300, 45), width=2, border_radius=8)
        ip_label = FONT_SMALL.render("Server IP (Host's Hotspot IP Address):", True, (150, 160, 175))
        screen.blit(ip_label, (300, 215))
        ip_val = FONT_MEDIUM.render(ip_text, True, (255, 255, 255))
        screen.blit(ip_val, (315, 250))

        # Name Input Box
        pygame.draw.rect(screen, (40, 50, 65) if active_box == 1 else (30, 35, 45), (300, 340, 300, 45), border_radius=8)
        if active_box == 1:
            pygame.draw.rect(screen, (255, 90, 0), (300, 340, 300, 45), width=2, border_radius=8)
        name_label = FONT_SMALL.render("Enter Nickname:", True, (150, 160, 175))
        screen.blit(name_label, (300, 315))
        name_val = FONT_MEDIUM.render(name_text, True, (255, 255, 255))
        screen.blit(name_val, (315, 350))

        # Join Button
        btn_hover = active_box == 2 or pygame.Rect(300, 440, 300, 50).collidepoint(pygame.mouse.get_pos())
        btn_color = (255, 110, 20) if btn_hover else (230, 80, 0)
        pygame.draw.rect(screen, btn_color, (300, 440, 300, 50), border_radius=8)
        btn_text = FONT_MEDIUM.render("START BATTLE", True, (255, 255, 255))
        screen.blit(btn_text, (300 + 150 - btn_text.get_width() // 2, 440 + 25 - btn_text.get_height() // 2))

        # Instructions
        inst_title = FONT_MEDIUM.render("How to Play Offline:", True, (255, 255, 255))
        screen.blit(inst_title, (100, 530))
        instructions = [
            "1. One player turns on mobile hotspot & starts 'server.py'.",
            "2. Other players connect to that hotspot and enter the Host's IP address.",
            "3. Controls: WASD to Move, Aim with Mouse, Left Click to Shoot.",
            "4. Stay inside the shrinking Safe Zone (White Circle). Out-of-zone players lose HP."
        ]
        for i, inst in enumerate(instructions):
            inst_surf = FONT_SMALL.render(inst, True, (170, 180, 195))
            screen.blit(inst_surf, (100, 565 + i * 22))

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = event.pos
                if 300 <= mx <= 600 and 240 <= my <= 285:
                    active_box = 0
                elif 300 <= mx <= 600 and 340 <= my <= 385:
                    active_box = 1
                elif 300 <= mx <= 600 and 440 <= my <= 490:
                    server_ip = ip_text
                    my_name = name_text
                    return True

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    if active_box == 0:
                        active_box = 1
                    elif active_box == 1:
                        active_box = 2
                    elif active_box == 2:
                        server_ip = ip_text
                        my_name = name_text
                        return True
                elif event.key == pygame.K_TAB:
                    active_box = (active_box + 1) % 3
                elif event.key == pygame.K_BACKSPACE:
                    if active_box == 0:
                        ip_text = ip_text[:-1]
                    elif active_box == 1:
                        name_text = name_text[:-1]
                else:
                    if len(event.unicode) > 0:
                        if active_box == 0:
                            if event.unicode in "0123456789.":
                                ip_text += event.unicode
                        elif active_box == 1:
                            if len(name_text) < 12:
                                name_text += event.unicode
        clock.tick(30)

def main_game():
    global client_socket, connected, running

    if not show_connection_screen():
        return

    print(f"Connecting to {server_ip}:{PORT}...")
    try:
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.connect((server_ip, PORT))
    except Exception as e:
        print(f"Failed to connect: {e}")
        # Show failure screen
        screen.fill((24, 28, 36))
        err_msg = FONT_MEDIUM.render(f"Connection Failed: {e}", True, (255, 50, 50))
        screen.blit(err_msg, (WINDOW_WIDTH // 2 - err_msg.get_width() // 2, WINDOW_HEIGHT // 2 - 20))
        pygame.display.flip()
        pygame.time.wait(3000)
        return

    # Send Join Message
    join_msg = {"type": "join", "name": my_name, "color": my_color}
    client_socket.sendall((json.dumps(join_msg) + "\n").encode('utf-8'))

    # Start network reader thread
    recv_thread = threading.Thread(target=receive_messages, daemon=True)
    recv_thread.start()

    # Wait to get ID and Map details
    time_out = pygame.time.get_ticks() + 5000
    while not connected:
        if pygame.time.get_ticks() > time_out:
            print("Connection timed out waiting for server details.")
            client_socket.close()
            return
        pygame.time.wait(100)

    print("Successfully joined the battle field!")

    local_x, local_y = 600, 600 # Fallback local position

    # Game loop
    while running:
        dt = clock.tick(60) / 1000.0  # limit to 60 FPS

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break

            # Check for shooting
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:  # Left click
                    # Calculate angle to mouse pointer relative to screen center
                    mx, my = event.pos
                    # Find angle relative to player screen position
                    # Since player is centered, screen center is:
                    cx, cy = WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2
                    angle = math.atan2(my - cy, mx - cx)

                    # Send shoot event
                    shoot_msg = {"type": "shoot", "angle": angle}
                    try:
                        client_socket.sendall((json.dumps(shoot_msg) + "\n").encode('utf-8'))
                    except socket.error:
                        pass

        # Update position locally first for smoother rendering
        keys = pygame.key.get_pressed()
        speed = 220 * dt # 220 pixels per second

        my_p_exists = my_id in game_state["players"]
        if my_p_exists and game_state["players"][my_id]["is_alive"]:
            local_x = game_state["players"][my_id]["x"]
            local_y = game_state["players"][my_id]["y"]

            dx, dy = 0, 0
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                dx = -1
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                dx = 1
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                dy = -1
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                dy = 1

            if dx != 0 or dy != 0:
                length = math.sqrt(dx*dx + dy*dy)
                local_x += (dx / length) * speed
                local_y += (dy / length) * speed
                local_x, local_y = check_boundaries_and_obstacles(local_x, local_y, 20)

                # Send update to server
                # Angle from screen center to mouse
                mx, my = pygame.mouse.get_pos()
                cx, cy = WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2
                angle = math.atan2(my - cy, mx - cx)

                update_msg = {"type": "update", "x": local_x, "y": local_y, "angle": angle}
                try:
                    client_socket.sendall((json.dumps(update_msg) + "\n").encode('utf-8'))
                except socket.error:
                    pass

        # Rendering
        # Map view is centered on the local player
        camera_x = local_x - WINDOW_WIDTH // 2
        camera_y = local_y - WINDOW_HEIGHT // 2

        # Draw ground (grasslands)
        screen.fill((34, 139, 34)) # Forest Green

        # Draw grid lines for context
        grid_size = 100
        start_gx = int(camera_x // grid_size * grid_size)
        start_gy = int(camera_y // grid_size * grid_size)
        for gx in range(start_gx, start_gx + WINDOW_WIDTH + grid_size * 2, grid_size):
            if 0 <= gx <= map_size:
                pygame.draw.line(screen, (46, 155, 46), (gx - camera_x, 0), (gx - camera_x, WINDOW_HEIGHT))
        for gy in range(start_gy, start_gy + WINDOW_HEIGHT + grid_size * 2, grid_size):
            if 0 <= gy <= map_size:
                pygame.draw.line(screen, (46, 155, 46), (0, gy - camera_y), (WINDOW_WIDTH, gy - camera_y))

        # Draw map boundaries
        # Left boundary
        if camera_x < 0:
            pygame.draw.rect(screen, (20, 20, 20), (0, 0, -camera_x, WINDOW_HEIGHT))
        # Top boundary
        if camera_y < 0:
            pygame.draw.rect(screen, (20, 20, 20), (0, 0, WINDOW_WIDTH, -camera_y))
        # Right boundary
        if camera_x + WINDOW_WIDTH > map_size:
            w = (camera_x + WINDOW_WIDTH) - map_size
            pygame.draw.rect(screen, (20, 20, 20), (WINDOW_WIDTH - w, 0, w, WINDOW_HEIGHT))
        # Bottom boundary
        if camera_y + WINDOW_HEIGHT > map_size:
            h = (camera_y + WINDOW_HEIGHT) - map_size
            pygame.draw.rect(screen, (20, 20, 20), (0, WINDOW_HEIGHT - h, WINDOW_WIDTH, h))

        # Draw obstacles
        for obs in obstacles:
            ox = obs["x"] - camera_x
            oy = obs["y"] - camera_y
            pygame.draw.rect(screen, (160, 82, 45), (ox, oy, obs["w"], obs["h"])) # Brown crate
            pygame.draw.rect(screen, (100, 50, 20), (ox, oy, obs["w"], obs["h"]), width=3) # Border
            # Cross on crate
            pygame.draw.line(screen, (100, 50, 20), (ox, oy), (ox + obs["w"], oy + obs["h"]), width=2)
            pygame.draw.line(screen, (100, 50, 20), (ox + obs["w"], oy), (ox, oy + obs["h"]), width=2)

        # Draw safe zone
        sz = game_state["safe_zone"]
        sz_cx = sz["x"] - camera_x
        sz_cy = sz["y"] - camera_y
        sz_r = int(sz["radius"])
        if sz_r > 0:
            # Draw white safe zone circle
            pygame.draw.circle(screen, (255, 255, 255), (int(sz_cx), int(sz_cy)), sz_r, width=3)
            # Safe zone warning effect (pulsing blue/red outline outside safe zone)
            # Create a semi-transparent screen overlay for out of zone
            # Pygame simple alpha surface
            # To keep it extremely performant, we only draw red/orange warning text if player is out of zone
            my_p = game_state["players"].get(my_id)
            if my_p and my_p["is_alive"]:
                dist_x = my_p["x"] - sz["x"]
                dist_y = my_p["y"] - sz["y"]
                if math.sqrt(dist_x*dist_x + dist_y*dist_y) > sz_r:
                    warn_text = FONT_MEDIUM.render("⚠️ WARNING: OUTSIDE SAFE ZONE! ⚠️", True, (255, 50, 50))
                    screen.blit(warn_text, (WINDOW_WIDTH // 2 - warn_text.get_width() // 2, 80))

        # Draw players
        for pid, p in game_state["players"].items():
            if not p["is_alive"]:
                continue

            px = p["x"] - camera_x
            py = p["y"] - camera_y

            # Draw player circle (body)
            color = tuple(p["color"])
            pygame.draw.circle(screen, color, (int(px), int(py)), 20)

            # Gun pointer
            gun_len = 25
            gun_x = px + math.cos(p["angle"]) * gun_len
            gun_y = py + math.sin(p["angle"]) * gun_len
            pygame.draw.line(screen, (40, 40, 40), (int(px), int(py)), (int(gun_x), int(gun_y)), width=5)

            # Health Bar
            bar_w = 40
            bar_h = 6
            bx = px - bar_w // 2
            by = py - 32
            # Draw health bar bg
            pygame.draw.rect(screen, (100, 0, 0), (bx, by, bar_w, bar_h))
            # Green overlay
            green_w = int(bar_w * (p["hp"] / 100.0))
            if green_w > 0:
                pygame.draw.rect(screen, (0, 255, 0), (bx, by, green_w, bar_h))

            # Name tag
            name_tag = FONT_SMALL.render(f"{p['name']} ({p['score']})", True, (255, 255, 255))
            screen.blit(name_tag, (px - name_tag.get_width() // 2, py - 48))

        # Draw bullets
        for b in game_state["bullets"]:
            bx = b["x"] - camera_x
            by = b["y"] - camera_y
            pygame.draw.circle(screen, (255, 220, 0), (int(bx), int(by)), 4)

        # Draw HUD overlays
        # 1. Self Stats overlay
        my_p = game_state["players"].get(my_id)
        if my_p:
            hud_bg = pygame.Surface((250, 90), pygame.SRCALPHA)
            hud_bg.fill((10, 15, 25, 180)) # Semi-transparent
            screen.blit(hud_bg, (15, WINDOW_HEIGHT - 105))

            hp_text = FONT_MEDIUM.render(f"HP: {my_p['hp']}/100", True, (0, 255, 0) if my_p["hp"] > 30 else (255, 50, 50))
            kills_text = FONT_MEDIUM.render(f"KILLS: {my_p['score']}", True, (255, 200, 0))
            name_text_hud = FONT_SMALL.render(f"NAME: {my_p['name']}", True, (255, 255, 255))

            screen.blit(name_text_hud, (25, WINDOW_HEIGHT - 95))
            screen.blit(hp_text, (25, WINDOW_HEIGHT - 75))
            screen.blit(kills_text, (25, WINDOW_HEIGHT - 50))

            if not my_p["is_alive"]:
                # Draw spectating / respawning screen overlay
                dead_overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
                dead_overlay.fill((0, 0, 0, 150))
                screen.blit(dead_overlay, (0, 0))

                respawn_txt = FONT_LARGE.render("YOU ARE ELIMINATED!", True, (255, 50, 50))
                sub_respawn_txt = FONT_MEDIUM.render("Respawning soon near active crates...", True, (200, 200, 200))
                screen.blit(respawn_txt, (WINDOW_WIDTH // 2 - respawn_txt.get_width() // 2, WINDOW_HEIGHT // 2 - 40))
                screen.blit(sub_respawn_txt, (WINDOW_WIDTH // 2 - sub_respawn_txt.get_width() // 2, WINDOW_HEIGHT // 2 + 10))

        # 2. Kill Feed Overlay (top-right)
        kf_x = WINDOW_WIDTH - 280
        kf_y = 15
        kf_bg = pygame.Surface((265, 180), pygame.SRCALPHA)
        kf_bg.fill((0, 0, 0, 100))
        screen.blit(kf_bg, (kf_x, kf_y))

        kf_title = FONT_SMALL.render("LIVE BATTLE NOTIFICATIONS:", True, (255, 150, 0))
        screen.blit(kf_title, (kf_x + 10, kf_y + 5))

        for idx, log in enumerate(game_state["kill_feed"][-7:]): # display last 7 events
            feed_txt = FONT_CHAT.render(log, True, (255, 255, 255))
            screen.blit(feed_txt, (kf_x + 10, kf_y + 25 + idx * 20))

        # 3. Leaderboard Overlay (top-left)
        lb_x = 15
        lb_y = 15
        lb_bg = pygame.Surface((200, 180), pygame.SRCALPHA)
        lb_bg.fill((0, 0, 0, 100))
        screen.blit(lb_bg, (lb_x, lb_y))

        lb_title = FONT_SMALL.render("LEADERBOARD:", True, (255, 200, 0))
        screen.blit(lb_title, (lb_x + 10, lb_y + 5))

        # Sort players by score
        sorted_players = sorted(game_state["players"].values(), key=lambda player: player["score"], reverse=True)
        for idx, pl in enumerate(sorted_players[:7]):
            lb_row = FONT_CHAT.render(f"{idx+1}. {pl['name'][:8]} - {pl['score']}", True, (255, 255, 255))
            screen.blit(lb_row, (lb_x + 10, lb_y + 25 + idx * 20))

        # Show disconnected status if server dies
        if not connected:
            dis_overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            dis_overlay.fill((50, 10, 10, 200))
            screen.blit(dis_overlay, (0, 0))
            dis_txt = FONT_LARGE.render("CONNECTION LOST TO HOST", True, (255, 50, 50))
            sub_dis_txt = FONT_MEDIUM.render("Check your hotspot connection or host server...", True, (200, 200, 200))
            screen.blit(dis_txt, (WINDOW_WIDTH // 2 - dis_txt.get_width() // 2, WINDOW_HEIGHT // 2 - 30))
            screen.blit(sub_dis_txt, (WINDOW_WIDTH // 2 - sub_dis_txt.get_width() // 2, WINDOW_HEIGHT // 2 + 15))
            pygame.display.flip()
            pygame.time.wait(2000)
            running = False

        pygame.display.flip()

    # Clean up
    if client_socket:
        client_socket.close()
    pygame.quit()

if __name__ == "__main__":
    main_game()
