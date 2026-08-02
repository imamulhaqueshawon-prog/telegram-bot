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

# Window dimensions
WINDOW_WIDTH = 900
WINDOW_HEIGHT = 650
screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
pygame.display.set_caption("Free Fire Offline - Battle Royale")
clock = pygame.time.Clock()

# Fonts
FONT_SMALL = pygame.font.SysFont("comicsansms", 18)
FONT_MEDIUM = pygame.font.SysFont("comicsansms", 28)
FONT_LARGE = pygame.font.SysFont("comicsansms", 48)

# Colors
COLOR_BG = (34, 139, 34)       # Grass Green
COLOR_PLAYER = (30, 144, 255)   # Dodger Blue
COLOR_ENEMY = (220, 20, 60)     # Crimson Red
COLOR_BULLET = (255, 215, 0)    # Gold
COLOR_ROCK = (105, 105, 105)    # Dim Gray
COLOR_BUSH = (0, 100, 0)        # Dark Green
COLOR_SAFE_ZONE = (255, 69, 0)  # Orange Red
COLOR_TEXT = (255, 255, 255)
COLOR_UI_BG = (50, 50, 50, 200)

# Networking and client state
client_socket = None
client_id = None
map_size = 1600
obstacles = []
game_state = {
    "players": {},
    "bullets": [],
    "safe_zone": {"x": 800, "y": 800, "radius": 800},
    "winner": None,
    "game_over": False
}
connected = False
connecting = False
connection_error = ""

# Local player prediction/coordinates
local_px = 400
local_py = 400
player_name = "Player"

def connect_to_server(ip, port, name):
    global client_socket, client_id, map_size, obstacles, connected, connecting, connection_error, game_state, local_px, local_py
    connecting = True
    connection_error = ""
    try:
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.settimeout(5.0)
        client_socket.connect((ip, port))

        # Read init packet
        init_data = ""
        while "\n" not in init_data:
            chunk = client_socket.recv(4096).decode('utf-8')
            if not chunk:
                raise Exception("Disconnected from server during handshake.")
            init_data += chunk

        line, remainder = init_data.split("\n", 1)
        init_msg = json.loads(line)

        if init_msg["type"] == "init":
            client_id = init_msg["id"]
            map_size = init_msg["map_size"]
            obstacles = init_msg["obstacles"]

        # Send connect info
        conn_msg = {"type": "connect", "name": name}
        client_socket.sendall((json.dumps(conn_msg) + "\n").encode('utf-8'))

        connected = True
        connecting = False

        # Start listening for state updates
        threading.Thread(target=receive_states, args=(remainder,), daemon=True).start()

    except Exception as e:
        connection_error = f"Error: {e}"
        connecting = False
        connected = False

def receive_states(initial_buffer):
    global game_state, connected, local_px, local_py
    buffer = initial_buffer
    client_socket.settimeout(None) # remove timeout for game loop

    while connected:
        try:
            data = client_socket.recv(4096)
            if not data:
                print("Server closed connection.")
                connected = False
                break
            buffer += data.decode('utf-8')
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                if not line.strip():
                    continue
                msg = json.loads(line)
                if msg["type"] == "state":
                    game_state = msg
                    # Sync local player coordinates when server says so
                    if client_id in game_state["players"]:
                        p = game_state["players"][client_id]
                        if p["alive"]:
                            # Prevent rubberbanding: Only update local position if server differs significantly
                            # e.g., due to lag or collision resolution
                            dist = math.hypot(p["x"] - local_px, p["y"] - local_py)
                            if dist > 15:
                                local_px = p["x"]
                                local_py = p["y"]
        except Exception as e:
            print(f"Receive state error: {e}")
            connected = False
            break

def send_update(x, y, angle):
    if connected:
        try:
            msg = {"type": "update", "x": x, "y": y, "angle": angle}
            client_socket.sendall((json.dumps(msg) + "\n").encode('utf-8'))
        except Exception:
            pass

def send_shoot(x, y, vx, vy):
    if connected:
        try:
            msg = {"type": "shoot", "x": x, "y": y, "vx": vx, "vy": vy}
            client_socket.sendall((json.dumps(msg) + "\n").encode('utf-8'))
        except Exception:
            pass

def send_restart():
    if connected:
        try:
            msg = {"type": "restart"}
            client_socket.sendall((json.dumps(msg) + "\n").encode('utf-8'))
        except Exception:
            pass

def draw_input_screen():
    global player_name
    ip_input = "127.0.0.1"
    port_input = "5555"
    name_input = "Survivor"

    active_field = 0 # 0: Name, 1: Server IP, 2: Port
    cursor_timer = 0
    show_cursor = True

    running_lobby = True
    while running_lobby:
        screen.fill((20, 20, 30))
        dt = clock.tick(30)

        cursor_timer += dt
        if cursor_timer >= 500:
            show_cursor = not show_cursor
            cursor_timer = 0

        # Draw background elements
        title_text = FONT_LARGE.render("FREE FIRE - OFFLINE", True, (255, 69, 0))
        screen.blit(title_text, (WINDOW_WIDTH//2 - title_text.get_width()//2, 50))

        subtitle_text = FONT_SMALL.render("Connect via local Mobile Hotspot with friends", True, (200, 200, 200))
        screen.blit(subtitle_text, (WINDOW_WIDTH//2 - subtitle_text.get_width()//2, 110))

        # Fields coordinates
        y_start = 180
        spacing = 80

        # Labels and values
        fields = [
            ("Your Name:", name_input, 0),
            ("Server IP:", ip_input, 1),
            ("Server Port:", port_input, 2)
        ]

        for label, val, fid in fields:
            # Box setup
            box_rect = pygame.Rect(WINDOW_WIDTH//2 - 150, y_start + fid * spacing, 300, 45)
            border_color = (255, 140, 0) if active_field == fid else (100, 100, 100)
            pygame.draw.rect(screen, (40, 40, 50), box_rect)
            pygame.draw.rect(screen, border_color, box_rect, 3)

            # Label
            lbl_surf = FONT_MEDIUM.render(label, True, COLOR_TEXT)
            screen.blit(lbl_surf, (WINDOW_WIDTH//2 - 320, y_start + fid * spacing + 5))

            # Value
            disp_val = val
            if active_field == fid and show_cursor:
                disp_val += "|"
            val_surf = FONT_MEDIUM.render(disp_val, True, (255, 255, 255))
            screen.blit(val_surf, (WINDOW_WIDTH//2 - 135, y_start + fid * spacing + 5))

        # Info & Connect Button
        btn_rect = pygame.Rect(WINDOW_WIDTH//2 - 150, y_start + 3 * spacing + 10, 300, 55)
        btn_color = (255, 69, 0) if not connecting else (128, 128, 128)
        pygame.draw.rect(screen, btn_color, btn_rect, 0, 10)

        btn_label = "CONNECT / JOIN" if not connecting else "CONNECTING..."
        btn_surf = FONT_MEDIUM.render(btn_label, True, COLOR_TEXT)
        screen.blit(btn_surf, (WINDOW_WIDTH//2 - btn_surf.get_width()//2, y_start + 3 * spacing + 20))

        if connection_error:
            err_surf = FONT_SMALL.render(connection_error, True, (220, 20, 20))
            screen.blit(err_surf, (WINDOW_WIDTH//2 - err_surf.get_width()//2, y_start + 3 * spacing + 80))

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = event.pos
                # Check field selection
                for fid in range(3):
                    rect = pygame.Rect(WINDOW_WIDTH//2 - 150, y_start + fid * spacing, 300, 45)
                    if rect.collidepoint(mx, my):
                        active_field = fid

                # Check button click
                if btn_rect.collidepoint(mx, my) and not connecting:
                    player_name = name_input.strip() or "Survivor"
                    threading.Thread(
                        target=connect_to_server,
                        args=(ip_input.strip(), int(port_input.strip()), player_name),
                        daemon=True
                    ).start()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_TAB:
                    active_field = (active_field + 1) % 3
                elif event.key == pygame.K_BACKSPACE:
                    if active_field == 0:
                        name_input = name_input[:-1]
                    elif active_field == 1:
                        ip_input = ip_input[:-1]
                    elif active_field == 2:
                        port_input = port_input[:-1]
                elif event.key == pygame.K_RETURN:
                    # Submit connection
                    if not connecting:
                        player_name = name_input.strip() or "Survivor"
                        threading.Thread(
                            target=connect_to_server,
                            args=(ip_input.strip(), int(port_input.strip()), player_name),
                            daemon=True
                        ).start()
                else:
                    if event.unicode.isprintable():
                        if active_field == 0 and len(name_input) < 12:
                            name_input += event.unicode
                        elif active_field == 1 and len(ip_input) < 20:
                            ip_input += event.unicode
                        elif active_field == 2 and len(port_input) < 6:
                            if event.unicode.isdigit():
                                port_input += event.unicode

        # Check if connected, then exit lobby
        if connected:
            running_lobby = False

def check_circle_collision(x1, y1, r1, x2, y2, r2):
    return math.hypot(x1 - x2, y1 - y2) < (r1 + r2)

def main_game():
    global local_px, local_py, connected

    # Game setup/variables
    player_speed = 5
    last_shot_time = 0
    shoot_cooldown = 0.3 # seconds

    running = True
    while running:
        screen.fill(COLOR_BG)
        dt = clock.tick(60) / 1000.0

        # Connection loss backup
        if not connected:
            print("Disconnected from the battlefield.")
            break

        # 1. Event Handling
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                connected = False
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1: # Left mouse click to shoot
                    # Restart button check if game is over
                    if game_state.get("game_over"):
                        btn_rect = pygame.Rect(WINDOW_WIDTH//2 - 100, WINDOW_HEIGHT//2 + 50, 200, 50)
                        if btn_rect.collidepoint(event.pos):
                            send_restart()
                            continue

                    # Normal shooting
                    me = game_state["players"].get(client_id)
                    if me and me["alive"]:
                        now = time.time()
                        if now - last_shot_time >= shoot_cooldown:
                            # Calculate bullet trajectory vector towards mouse
                            mx, my = event.pos
                            # convert screen mouse position to world coordinates
                            world_mx = mx - (WINDOW_WIDTH//2 - local_px)
                            world_my = my - (WINDOW_HEIGHT//2 - local_py)

                            angle = math.atan2(world_my - local_py, world_mx - local_px)
                            vx = math.cos(angle)
                            vy = math.sin(angle)

                            # Spawn bullet slightly in front of the player
                            bx = local_px + vx * 25
                            by = local_py + vy * 25

                            send_shoot(bx, by, vx, vy)
                            last_shot_time = now

        # 2. Movement Logic (Keyboard Input)
        keys = pygame.key.get_pressed()
        me = game_state["players"].get(client_id)

        # Only allow movement if local player is alive
        if me and me["alive"] and not game_state.get("game_over"):
            dx, dy = 0, 0
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                dy -= 1
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                dy += 1
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                dx -= 1
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                dx += 1

            if dx != 0 or dy != 0:
                # Normalize speed for diagonal movement
                length = math.hypot(dx, dy)
                ndx = (dx / length) * player_speed
                ndy = (dy / length) * player_speed

                # Check collision with solid rock obstacles before updating local position
                new_x = local_px + ndx
                new_y = local_py + ndy

                player_radius = 20
                collision = False
                for obs in obstacles:
                    if obs['type'] == 'rock':
                        if check_circle_collision(new_x, new_y, player_radius, obs['x'], obs['y'], obs['radius']):
                            collision = True
                            break

                if not collision:
                    local_px = max(20, min(map_size - 20, new_x))
                    local_py = max(20, min(map_size - 20, new_y))

            # 3. Rotate Player Towards Mouse Pointer
            mx, my = pygame.mouse.get_pos()
            world_mx = mx - (WINDOW_WIDTH//2 - local_px)
            world_my = my - (WINDOW_HEIGHT//2 - local_py)
            player_angle = math.atan2(world_my - local_py, world_mx - local_px)

            # Send movement & rotation update to Server
            send_update(local_px, local_py, player_angle)

        # 4. Camera Setup (Centering local player on screen)
        camera_offset_x = WINDOW_WIDTH // 2 - local_px
        camera_offset_y = WINDOW_HEIGHT // 2 - local_py

        # 5. Drawing Arena/Map Boundary
        arena_rect = pygame.Rect(camera_offset_x, camera_offset_y, map_size, map_size)
        pygame.draw.rect(screen, (50, 100, 50), arena_rect, 4) # Boundary outline

        # 6. Draw Safe Zone / Playzone
        sz = game_state.get("safe_zone", {"x": map_size//2, "y": map_size//2, "radius": map_size//2})
        sz_cx = int(sz["x"] + camera_offset_x)
        sz_cy = int(sz["y"] + camera_offset_y)
        sz_r = int(sz["radius"])
        if sz_r > 0:
            pygame.draw.circle(screen, COLOR_SAFE_ZONE, (sz_cx, sz_cy), sz_r, 4)

        # Draw Rocks & Bushes (Rocks on bottom, then players, then bushes so players can hide inside bushes!)
        rocks = [obs for obs in obstacles if obs['type'] == 'rock']
        bushes = [obs for obs in obstacles if obs['type'] == 'bush']

        # Render solid obstacles (Rocks)
        for r in rocks:
            rx = int(r['x'] + camera_offset_x)
            ry = int(r['y'] + camera_offset_y)
            pygame.draw.circle(screen, COLOR_ROCK, (rx, ry), r['radius'])
            pygame.draw.circle(screen, (70, 70, 70), (rx, ry), r['radius'], 4) # Rock border

        # 7. Render Players (Only if alive, else draw as gravestone/skeleton representation)
        local_player_hidden = False

        for pid, p in game_state["players"].items():
            px = int(p["x"] + camera_offset_x)
            py = int(p["y"] + camera_offset_y)

            # Check if player is hiding in a bush
            is_in_bush = False
            for b in bushes:
                if math.hypot(p["x"] - b["x"], p["y"] - b["y"]) < b["radius"]:
                    is_in_bush = True
                    break

            # Local players can see themselves faded in bushes, others might not see them
            if is_in_bush:
                if pid == client_id:
                    local_player_hidden = True
                else:
                    # Enemy hidden inside a bush is completely invisible on client
                    continue

            if p["alive"]:
                # Draw character circle
                p_color = COLOR_PLAYER if pid == client_id else COLOR_ENEMY
                if pid == client_id and local_player_hidden:
                    # Draw semi-transparent player if hiding
                    s = pygame.Surface((50, 50), pygame.SRCALPHA)
                    pygame.draw.circle(s, (30, 144, 255, 120), (25, 25), 20)
                    screen.blit(s, (px - 25, py - 25))
                else:
                    pygame.draw.circle(screen, p_color, (px, py), 20)

                # Draw direction pointer (gun barrel)
                ang = p.get("angle", 0.0)
                bx = int(px + math.cos(ang) * 25)
                by = int(py + math.sin(ang) * 25)
                pygame.draw.line(screen, (255, 255, 255), (px, py), (bx, by), 5)

                # Draw health bar
                health_width = 40
                health_bar_x = px - health_width // 2
                health_bar_y = py - 30
                # Background red
                pygame.draw.rect(screen, (200, 0, 0), (health_bar_x, health_bar_y, health_width, 6))
                # Foreground green
                green_w = int((p["health"] / 100.0) * health_width)
                pygame.draw.rect(screen, (0, 200, 0), (health_bar_x, health_bar_y, green_w, 6))

                # Draw username
                name_surf = FONT_SMALL.render(p["name"], True, COLOR_TEXT)
                screen.blit(name_surf, (px - name_surf.get_width()//2, py - 55))
            else:
                # Draw Tombstone for eliminated players
                pygame.draw.rect(screen, (150, 150, 150), (px - 12, py - 18, 24, 30), 0, 4)
                pygame.draw.line(screen, (50, 50, 50), (px - 6, py - 10), (px + 6, py - 10), 3)
                pygame.draw.line(screen, (50, 50, 50), (px, py - 15), (px, py - 2), 3)
                elim_surf = FONT_SMALL.render("RIP", True, (50, 50, 50))
                screen.blit(elim_surf, (px - elim_surf.get_width()//2, py + 12))

        # Render foliage/bushes (Bushes rendered on top of players to act as real cover!)
        for b in bushes:
            bx = int(b['x'] + camera_offset_x)
            by = int(b['y'] + camera_offset_y)
            # Create a semi-transparent surface for bushes
            bush_surf = pygame.Surface((b['radius'] * 2, b['radius'] * 2), pygame.SRCALPHA)
            pygame.draw.circle(bush_surf, (34, 139, 34, 200), (b['radius'], b['radius']), b['radius'])
            pygame.draw.circle(bush_surf, (0, 100, 0, 220), (b['radius'], b['radius']), b['radius'], 3)
            screen.blit(bush_surf, (bx - b['radius'], by - b['radius']))

        # 8. Draw Bullets
        for b in game_state.get("bullets", []):
            bx = int(b["x"] + camera_offset_x)
            by = int(b["y"] + camera_offset_y)
            pygame.draw.circle(screen, COLOR_BULLET, (bx, by), 4)

        # 9. Heads-up Display (HUD)
        my_p = game_state["players"].get(client_id)
        if my_p:
            # Stats Overlay
            hud_box = pygame.Surface((280, 110), pygame.SRCALPHA)
            hud_box.fill((0, 0, 0, 150))
            screen.blit(hud_box, (15, 15))

            hp_text = FONT_SMALL.render(f"HEALTH: {my_p['health']}/100", True, (0, 255, 0) if my_p['health'] > 30 else (255, 0, 0))
            kills_text = FONT_SMALL.render(f"KILLS: {my_p['kills']}", True, (255, 215, 0))
            status_text = FONT_SMALL.render("STATUS: ALIVE" if my_p["alive"] else "STATUS: ELIMINATED", True, (100, 255, 100) if my_p["alive"] else (255, 100, 100))

            screen.blit(hp_text, (25, 25))
            screen.blit(kills_text, (25, 50))
            screen.blit(status_text, (25, 75))

        # Players Alive Count
        alive_count = sum(1 for p in game_state["players"].values() if p["alive"])
        total_count = len(game_state["players"])
        alive_surf = FONT_SMALL.render(f"ALIVE: {alive_count} / {total_count}", True, (255, 255, 255))

        count_box = pygame.Surface((150, 45), pygame.SRCALPHA)
        count_box.fill((0, 0, 0, 150))
        screen.blit(count_box, (WINDOW_WIDTH - 165, 15))
        screen.blit(alive_surf, (WINDOW_WIDTH - 150, 25))

        # 10. Game Over / Victory Overlay Screen
        if game_state.get("game_over"):
            over_box = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            over_box.fill((0, 0, 0, 200))
            screen.blit(over_box, (0, 0))

            winner_name = game_state.get("winner", "Unknown")
            if winner_name == player_name:
                win_label = "BOOYAH!"
                win_color = (0, 255, 0)
            else:
                win_label = "ELIMINATED"
                win_color = (255, 0, 0)

            win_surf = FONT_LARGE.render(win_label, True, win_color)
            winner_surf = FONT_MEDIUM.render(f"Winner: {winner_name}", True, (255, 255, 255))

            screen.blit(win_surf, (WINDOW_WIDTH//2 - win_surf.get_width()//2, WINDOW_HEIGHT//2 - 100))
            screen.blit(winner_surf, (WINDOW_WIDTH//2 - winner_surf.get_width()//2, WINDOW_HEIGHT//2 - 20))

            # Restart game button
            btn_rect = pygame.Rect(WINDOW_WIDTH//2 - 100, WINDOW_HEIGHT//2 + 50, 200, 50)
            pygame.draw.rect(screen, (255, 69, 0), btn_rect, 0, 8)
            btn_surf = FONT_SMALL.render("PLAY AGAIN / RESTART", True, COLOR_TEXT)
            screen.blit(btn_surf, (WINDOW_WIDTH//2 - btn_surf.get_width()//2, WINDOW_HEIGHT//2 + 62))

        pygame.display.flip()

if __name__ == "__main__":
    # Show the initial connection/lobby lobby layout first
    draw_input_screen()
    # If connection succeeds, launch the actual multiplayer shooter battlefield!
    main_game()
