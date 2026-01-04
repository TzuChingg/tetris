import pygame
import random
import copy
import threading
import time
import math
from net_client import NetClient # Assuming net_client.py is in the same directory

# ===================================================================
# INITIALIZATION
# ===================================================================
pygame.init()
pygame.key.stop_text_input()

# ===================================================================
# VERSION
# ===================================================================
VERSION = 4 # Merged version
ver = f"V{VERSION:02d}"
pygame.display.set_caption(f"俄羅斯方塊 Online {ver}")

# ===================================================================
# WINDOW & LAYOUT
# ===================================================================
BLOCK = 30
COLS, ROWS = 10, 20
SIDE_W = 200
WIDTH = COLS * BLOCK + SIDE_W * 2
HEIGHT = ROWS * BLOCK + 40
screen = pygame.display.set_mode((WIDTH, HEIGHT))
clock = pygame.time.Clock()

# ===================================================================
# FONTS (from main1.py)
# ===================================================================
try:
    font = pygame.font.Font("C:/Windows/Fonts/msjh.ttc", 20)
    font_bold = pygame.font.Font("C:/Windows/Fonts/msjhbd.ttc", 20)
    font_large = pygame.font.Font("C:/Windows/Fonts/msjhbd.ttc", 32)
    font_small = pygame.font.Font("C:/Windows/Fonts/msjh.ttc", 16)
except:
    font = pygame.font.SysFont("microsoftjhenghei,microsoftyahei,simsun", 20)
    font_bold = pygame.font.SysFont("microsoftjhenghei,microsoftyahei,simsun", 20, True)
    font_large = pygame.font.SysFont("microsoftjhenghei,microsoftyahei,simsun", 32, True)
    font_small = pygame.font.SysFont("microsoftjhenghei,microsoftyahei,simsun", 16)

# ===================================================================
# COLORS (from main1.py)
# ===================================================================
BLACK = (0, 0, 0)
GRAY = (45, 45, 45)
DARK_GRAY = (25, 25, 25)
WHITE = (255, 255, 255)
GHOST = (140, 140, 140)
BG_COLOR = (15, 15, 25)
PANEL_BG = (25, 25, 40)
BORDER_COLOR = (60, 60, 80)
ACCENT_COLOR = (100, 200, 255)

COLORS = {
    'I': (0, 255, 255), 'J': (0, 100, 255), 'L': (255, 165, 0),
    'O': (255, 255, 0), 'S': (0, 255, 100), 'Z': (255, 50, 50),
    'T': (200, 0, 255)
}

# ===================================================================
# SHAPES
# ===================================================================
SHAPES = {
    'I': [[1,1,1,1]], 'T': [[1,1,1],[0,1,0]], 'S': [[1,1,0],[0,1,1]],
    'Z': [[0,1,1],[1,1,0]], 'O': [[1,1],[1,1]], 'L': [[1,0,0],[1,1,1]],
    'J': [[0,0,1],[1,1,1]]
}

# ===================================================================
# CLASSES
# ===================================================================
class Piece:
    def __init__(self, t):
        self.type = t
        self.shape = copy.deepcopy(SHAPES[t])
        self.color = COLORS[t]
        self.x = COLS // 2 - len(self.shape[0]) // 2
        self.y = 0

    def rotate(self):
        self.shape = [list(r) for r in zip(*self.shape[::-1])]

class ScorePopup: # from main1.py
    def __init__(self, text, x, y, color=(255,255,0)):
        self.text = text
        self.x = x
        self.y = y
        self.alpha = 255
        self.life = 60
        self.color = color

    def update(self):
        self.life -= 1
        self.y -= 1
        self.alpha = int(255 * (self.life / 60))
        return self.life > 0

# ===================================================================
# DRAWING HELPERS (from main1.py)
# ===================================================================
def draw_gradient_rect(surf, color1, color2, rect):
    for i in range(rect.height):
        ratio = i / rect.height
        r = int(color1[0] * (1-ratio) + color2[0] * ratio)
        g = int(color1[1] * (1-ratio) + color2[1] * ratio)
        b = int(color1[2] * (1-ratio) + color2[2] * ratio)
        pygame.draw.line(surf, (r, g, b), (rect.x, rect.y + i), (rect.x + rect.width, rect.y + i))

def draw_block_with_shadow(surf, color, x, y, size, border=1):
    shadow_color = tuple(max(0, c - 80) for c in color)
    pygame.draw.rect(surf, shadow_color, (x+2, y+2, size-border, size-border))
    pygame.draw.rect(surf, color, (x, y, size-border, size-border))
    highlight = tuple(min(255, c + 40) for c in color)
    pygame.draw.rect(surf, highlight, (x, y, size-border, 3))
    pygame.draw.rect(surf, highlight, (x, y, 3, size-border))

def draw_panel(surf, x, y, w, h, title=None):
    panel_surf = pygame.Surface((w, h), pygame.SRCALPHA)
    panel_surf.fill((*PANEL_BG, 200))
    surf.blit(panel_surf, (x, y))
    pygame.draw.rect(surf, BORDER_COLOR, (x, y, w, h), 2, 5)
    if title:
        title_surf = font_bold.render(title, True, ACCENT_COLOR)
        surf.blit(title_surf, (x + 10, y + 10))
        pygame.draw.line(surf, BORDER_COLOR, (x + 10, y + 35), (x + w - 10, y + 35), 1)

# ===================================================================
# GAME LOGIC HELPERS
# ===================================================================
def collide(p, grid, x, y):
    for i, r in enumerate(p.shape):
        for j, v in enumerate(r):
            if v:
                nx, ny = x + j, y + i
                if nx < 0 or nx >= COLS or ny >= ROWS: return True
                if ny >= 0 and grid[ny][nx]: return True
    return False

def lock(p, grid):
    for i, r in enumerate(p.shape):
        for j, v in enumerate(r):
            if v: grid[p.y + i][p.x + j] = p.color

def clear_lines(grid): # from main.py, but adapted to return count
    new = [r for r in grid if any(c == 0 for c in r)]
    cleared = ROWS - len(new)
    while len(new) < ROWS:
        new.insert(0, [0]*COLS)
    return new, cleared

def ghost_y(p, grid):
    y = p.y
    while not collide(p, grid, p.x, y + 1):
        y += 1
    return y

def apply_garbage(grid, lines): # from main.py
    for _ in range(lines):
        hole = random.randrange(COLS)
        newrow = [(100,100,100) if x!=hole else 0 for x in range(COLS)]
        grid.pop(0)
        grid.append(newrow)

# ===================================================================
# THE GAME
# ===================================================================
def play_game(online=False, net=None, room_id=None, piece_seq=None):
    # This function is a merge of main1.py's game loop and main.py's online logic

    def reset(seq=None):
        # Merged reset from main.py and main1.py
        if seq:
            next_pieces = [Piece(seq[i]) for i in range(4)]
            seq_index = 4
            current_piece = Piece(seq[0])
        else:
            next_pieces = [Piece(random.choice(list(SHAPES))) for _ in range(4)]
            seq_index = None
            current_piece = Piece(random.choice(list(SHAPES)))
        return (
            [[0]*COLS for _ in range(ROWS)], # grid
            current_piece, # cur
            next_pieces, # nexts
            None,  # hold
            True,  # can_hold
            0,     # score
            1,     # level
            0,     # cleared_lines
            [],    # popups
            seq_index
        )

    # Game state variables from both files
    grid, cur, nexts, hold, can_hold, score, level, cleared_lines, popups, seq_index = reset(piece_seq)
    fall_t = move_t = soft_t = 0
    space_pressed = False
    game_over = False
    overlay_alpha = 0

    # Online-specific state variables from main.py
    pending_garbage = 0
    opponent_grid = None
    board_send_t = 0
    local_ready = False
    opponent_ready = False
    game_result = None  # 'win' | 'lose' | None
    game_end_cause = None # 'disconnect' | 'local_loss' | 'normal' | None

    # Helper to handle piece spawning and locking logic to reduce duplication
    def handle_piece_lock():
        nonlocal grid, score, cleared_lines, level, popups, cur, nexts, can_hold, seq_index, game_over, game_result, game_end_cause
        
        lock(cur, grid)
        grid, c = clear_lines(grid)
        if c:
            points = [0, 100, 300, 500, 800][c]
            score += points
            cleared_lines += c
            level = 1 + cleared_lines // 10
            popups.append(ScorePopup(f"+{points}", SIDE_W + COLS*BLOCK//2, HEIGHT//2))
            if online and net and room_id:
                net.send_clear(room_id, c)

        # Send immediate board snapshot after lock/clear
        if online and net and room_id:
            ser = [[list(cell) if cell else 0 for cell in row] for row in grid]
            net.send_board(room_id, ser)

        # Spawn next piece
        if seq_index is not None and piece_seq and seq_index < len(piece_seq):
            cur = nexts.pop(0)
            nexts.append(Piece(piece_seq[seq_index]))
            seq_index += 1
        else:
            cur = nexts.pop(0)
            nexts.append(Piece(random.choice(list(SHAPES))))
        
        can_hold = True
        if collide(cur, grid, cur.x, cur.y):
            game_over = True
            game_result = 'lose'
            game_end_cause = 'local_loss'
            if online and net and room_id:
                net.report_loss(room_id)

    # Main game loop
    while True:
        dt = clock.tick(60)
        if not game_over:
            fall_t += dt
            move_t += dt
            soft_t += dt

        # --- Network event polling (from main.py) ---
        if online and net:
            ev = net.pop_event()
            while ev:
                typ, data = ev
                if typ == 'attack':
                    lines = int(data.get('lines', 0))
                    if lines > 0:
                        pending_garbage += lines
                        popups.append(ScorePopup(f"+{lines} ATTACK", SIDE_W + COLS*BLOCK//2, HEIGHT-100, color=(255,80,80)))
                elif typ == 'opponent_update':
                    opponent_grid = data.get('grid')
                elif typ == 'ready_update':
                    local_ready = data.get('you', False)
                    opponent_ready = data.get('opponent', False)
                    if local_ready: game_result = None
                elif typ == 'start':
                    piece_seq = data.get('piece_seq')
                    grid, cur, nexts, hold, can_hold, score, level, cleared_lines, popups, seq_index = reset(piece_seq)
                    fall_t = move_t = soft_t = 0
                    space_pressed = False
                    game_over = False
                    overlay_alpha = 0
                    pending_garbage = 0
                    opponent_grid = None
                    local_ready = False
                    opponent_ready = False
                    game_result = None
                elif typ == 'game_over':
                    w = data.get('winner')
                    game_result = 'win' if w == 'you' else 'lose'
                    game_end_cause = 'normal'
                    game_over = True
                elif typ == 'player_left':
                    game_result = 'win'
                    game_end_cause = 'disconnect'
                    game_over = True
                ev = net.pop_event()

        # --- Input handling (merged) ---
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                if online and net: net.disconnect()
                return

            if e.type == pygame.KEYDOWN:
                if game_over:
                    if online:
                        if e.key == pygame.K_r:
                            local_ready = True
                            if net and room_id: net.set_ready(room_id, True)
                            game_result = None
                            game_end_cause = None
                        elif e.key == pygame.K_ESCAPE:
                            if net and room_id: net.leave_room(room_id)
                            return # Return to menu
                    else: # Offline
                        return # Any key returns to menu
                    continue

                if e.key == pygame.K_ESCAPE:
                    if online and net: net.disconnect()
                    return # Return to menu

                if e.key == pygame.K_UP or e.key == pygame.K_w:
                    old = copy.deepcopy(cur.shape)
                    cur.rotate()
                    for dx in [0, -1, 1, -2, 2]:
                        if not collide(cur, grid, cur.x + dx, cur.y):
                            cur.x += dx
                            break
                    else:
                        cur.shape = old

                elif e.key == pygame.K_SPACE and not space_pressed:
                    cur.y = ghost_y(cur, grid)
                    handle_piece_lock()
                    space_pressed = True

                elif (e.key == pygame.K_LSHIFT or e.key == pygame.K_c) and can_hold:
                    if hold:
                        hold, cur = cur, hold
                        cur.x = COLS//2 - len(cur.shape[0])//2
                        cur.y = 0
                    else:
                        hold = cur
                        if seq_index is not None and piece_seq and seq_index < len(piece_seq):
                            cur = nexts.pop(0)
                            nexts.append(Piece(piece_seq[seq_index]))
                            seq_index += 1
                        else:
                            cur = nexts.pop(0)
                            nexts.append(Piece(random.choice(list(SHAPES))))
                    can_hold = False

            if e.type == pygame.KEYUP and e.key == pygame.K_SPACE:
                space_pressed = False

        # --- Game logic (from main1.py, with online hooks) ---
        if not game_over:
            keys = pygame.key.get_pressed()

            if move_t > 120:
                if (keys[pygame.K_LEFT] or keys[pygame.K_a]) and not collide(cur, grid, cur.x-1, cur.y):
                    cur.x -= 1
                    move_t = 0
                elif (keys[pygame.K_RIGHT] or keys[pygame.K_d]) and not collide(cur, grid, cur.x+1, cur.y):
                    cur.x += 1
                    move_t = 0

            if (keys[pygame.K_DOWN] or keys[pygame.K_s]) and soft_t > 55:
                if not collide(cur, grid, cur.x, cur.y+1):
                    cur.y += 1
                    score += 1 # Soft drop score
                soft_t = 0

            fall_delay = max(50, 520 - (level-1)*30)
            if fall_t > fall_delay:
                fall_t = 0
                if not collide(cur, grid, cur.x, cur.y+1):
                    cur.y += 1
                else:
                    handle_piece_lock()

        # --- Post-logic updates ---
        if pending_garbage:
            apply_garbage(grid, pending_garbage)
            pending_garbage = 0
            if collide(cur, grid, cur.x, cur.y): # Check for death by garbage
                game_over = True
                game_result = 'lose'
                game_end_cause = 'local_loss'
                if online and net and room_id: net.report_loss(room_id)

        if online and net and room_id:
            board_send_t += dt
            if board_send_t >= 300:
                board_send_t = 0
                ser = [[list(cell) if cell else 0 for cell in row] for row in grid]
                net.send_board(room_id, ser)

        popups = [p for p in popups if p.update()]

        # ===================================================================
        # DRAWING (from main1.py, with additions)
        # ===================================================================
        draw_gradient_rect(screen, BG_COLOR, (20, 20, 35), pygame.Rect(0, 0, WIDTH, HEIGHT))
        
        game_x, game_y = SIDE_W, 20
        game_area = pygame.Surface((COLS*BLOCK, ROWS*BLOCK), pygame.SRCALPHA)
        game_area.fill((*DARK_GRAY, 230))
        screen.blit(game_area, (game_x, game_y))
        
        pygame.draw.rect(screen, ACCENT_COLOR, (game_x-3, game_y-3, COLS*BLOCK+6, ROWS*BLOCK+6), 3, 5)
        
        for y in range(ROWS):
            for x in range(COLS):
                if grid[y][x]:
                    draw_block_with_shadow(screen, grid[y][x], game_x + x*BLOCK, game_y + y*BLOCK, BLOCK)

        if not game_over:
            gy = ghost_y(cur, grid)
            for i,r in enumerate(cur.shape):
                for j,v in enumerate(r):
                    if v: pygame.draw.rect(screen, GHOST, (game_x+(cur.x+j)*BLOCK, game_y+(gy+i)*BLOCK, BLOCK-1, BLOCK-1), 2)
            
            for i,r in enumerate(cur.shape):
                for j,v in enumerate(r):
                    if v: draw_block_with_shadow(screen, cur.color, game_x+(cur.x+j)*BLOCK, game_y+(cur.y+i)*BLOCK, BLOCK)

        # --- Right Panel (Score, Level, Next) ---
        rx = SIDE_W + COLS*BLOCK + 15
        draw_panel(screen, rx, 20, 170, 100, "SCORE")
        score_text = font_large.render(str(score), True, WHITE)
        screen.blit(score_text, (rx + 85 - score_text.get_width()//2, 50))
        
        draw_panel(screen, rx, 130, 170, 80, "LEVEL")
        level_text = font_large.render(str(level), True, ACCENT_COLOR)
        screen.blit(level_text, (rx + 85 - level_text.get_width()//2, 160))
        
        lines_text = font_small.render(f"Lines: {cleared_lines}", True, (180, 180, 180))
        screen.blit(lines_text, (rx + 85 - lines_text.get_width()//2, 190))
        
        draw_panel(screen, rx, 220, 170, 250, "NEXT")
        for n,p in enumerate(nexts[:3]):
            py = 260 + n*75
            for i,r in enumerate(p.shape):
                for j,v in enumerate(r):
                    if v: draw_block_with_shadow(screen, p.color, rx+60+j*22, py+i*22, 22, 1)

        # --- Left Panel (Hold, Opponent) ---
        lx = 15
        draw_panel(screen, lx, 20, 170, 140, "HOLD")
        if hold:
            for i,r in enumerate(hold.shape):
                for j,v in enumerate(r):
                    if v: draw_block_with_shadow(screen, hold.color, lx+60+j*22, 60+i*22, 22, 1)
        
        # --- Opponent mini-board (online) ---
        if online:
            draw_panel(screen, lx, 170, 170, 300, "OPPONENT")
            mini_block = 12
            op_x = lx + (170 - COLS*mini_block) // 2
            op_y = 220
            pygame.draw.rect(screen, BORDER_COLOR, (op_x-2, op_y-2, COLS*mini_block+4, ROWS*mini_block+4), 1)
            if opponent_grid:
                for yy, row in enumerate(opponent_grid):
                    for xx, cell in enumerate(row):
                        if cell:
                            col = tuple(cell) if isinstance(cell, (list, tuple)) else GRAY
                            pygame.draw.rect(screen, col, (op_x + xx*mini_block, op_y + yy*mini_block, mini_block-1, mini_block-1))
            else:
                for yy in range(ROWS):
                    for xx in range(COLS):
                        pygame.draw.rect(screen, (30,30,30), (op_x + xx*mini_block, op_y + yy*mini_block, mini_block-1, mini_block-1))
        else: # Show controls in single player
            draw_panel(screen, lx, 170, 170, 300, "CONTROLS")
            controls = [("Left/Right", "移動"), ("Down", "下降"), ("Up", "旋轉"), ("SPACE", "快降"), ("SHIFT/C", "保留")]
            cy = 210
            for key, desc in controls:
                key_surf = font_small.render(key, True, ACCENT_COLOR)
                desc_surf = font_small.render(desc, True, (200, 200, 200))
                screen.blit(key_surf, (lx + 15, cy))
                screen.blit(desc_surf, (lx + 105, cy))
                cy += 40

        # --- Popups ---
        for popup in popups:
            popup_surf = font_bold.render(popup.text, True, popup.color)
            popup_surf.set_alpha(popup.alpha)
            screen.blit(popup_surf, (popup.x - popup_surf.get_width()//2, popup.y))

        # --- Game Over / Match End (merged) ---
        if game_over:
            overlay_alpha = min(overlay_alpha+6, 200)
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, overlay_alpha))
            screen.blit(overlay, (0, 0))

            over_font = pygame.font.SysFont("microsoftjhenghei,consolas", 48, True)
            
            if online and game_end_cause == 'disconnect':
                header, header_col = 'OPPONENT LEFT', (255,200,80)
            elif online:
                header, header_col = 'MATCH ENDED', ((255,80,80) if game_result == 'lose' else (80,255,120))
            else:
                header, header_col = 'GAME OVER', (255,80,80)

            txt = over_font.render(header, True, header_col)
            screen.blit(txt,(WIDTH//2-txt.get_width()//2, HEIGHT//2-100))

            if game_result == 'win':
                rtxt = font_large.render('YOU WIN!', True, WHITE)
                screen.blit(rtxt, (WIDTH//2-rtxt.get_width()//2, HEIGHT//2-30))
            elif game_result == 'lose':
                rtxt = font_large.render('YOU LOSE', True, WHITE)
                screen.blit(rtxt, (WIDTH//2-rtxt.get_width()//2, HEIGHT//2-30))
            else: # Offline score
                score_txt = font_large.render(f"最終分數: {score}", True, WHITE)
                screen.blit(score_txt, (WIDTH//2 - score_txt.get_width()//2, HEIGHT//2 - 30))

            if online:
                instr = font.render('按 R 準備重賽，Esc 返回大廳', True, WHITE)
                rect = instr.get_rect(center=(WIDTH//2, HEIGHT//2+40))
                pygame.draw.rect(screen, ACCENT_COLOR, rect.inflate(20,10), 2, 6)
                screen.blit(instr, rect)
            else:
                btn = font.render("按任意鍵返回主選單", True, WHITE)
                rect = btn.get_rect(center=(WIDTH//2, HEIGHT//2+40))
                pygame.draw.rect(screen, ACCENT_COLOR, rect.inflate(20,10), 2, 6)
                screen.blit(btn, rect)

        pygame.display.flip() # Use flip instead of update for full-screen redraws

# ===================================================================
# MAIN MENU (from main.py)
# ===================================================================
def main():
    net = None
    state = 'menu'
    menu_idx = 0
    online_input = ''
    status_msg = ''
    caret_timer = 0
    caret_visible = True
    local_ready = False
    opponent_ready = False

    while True:
        dt = clock.tick(30)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                if net: net.disconnect()
                return
            if state == 'menu' and e.type == pygame.KEYDOWN:
                if e.key == pygame.K_UP: menu_idx = (menu_idx - 1) % 3
                elif e.key == pygame.K_DOWN: menu_idx = (menu_idx + 1) % 3
                elif e.key == pygame.K_RETURN:
                    if menu_idx == 0:
                        play_game(online=False)
                        # After game, reset menu state
                        state = 'menu'
                        status_msg = ''
                    elif menu_idx == 1:
                        net = NetClient()
                        net.connect()
                        state = 'online_menu'
                        status_msg = '連線中...'
                    elif menu_idx == 2:
                        if net: net.disconnect()
                        return
            elif state == 'online_menu' and e.type == pygame.KEYDOWN:
                if e.key == pygame.K_c:
                    if net:
                        net.create_room()
                        status_msg = '創建房間中...'
                elif e.key == pygame.K_j:
                    state = 'join_input'
                    online_input = ''
                    caret_timer = 0
                elif e.key == pygame.K_ESCAPE:
                    if net: net.disconnect()
                    net = None
                    state = 'menu'
            elif state == 'waiting_room' and e.type == pygame.KEYDOWN:
                if e.key == pygame.K_r:
                    local_ready = not local_ready
                    if net and net.room_id: net.set_ready(net.room_id, local_ready)
                elif e.key == pygame.K_ESCAPE:
                    if net and net.room_id: net.leave_room(net.room_id)
                    state = 'online_menu'
                    status_msg = '已離開房間'
            elif state == 'join_input' and e.type == pygame.KEYDOWN:
                if e.key == pygame.K_RETURN or e.key == pygame.K_KP_ENTER:
                    if net and online_input:
                        net.join_room(online_input)
                        status_msg = f'嘗試加入 {online_input}...'
                        state = 'waiting_room'
                elif e.key == pygame.K_ESCAPE:
                    state = 'online_menu'
                elif e.key == pygame.K_BACKSPACE:
                    online_input = online_input[:-1]
                else:
                    digit = None
                    if pygame.K_0 <= e.key <= pygame.K_9:
                        digit = str(e.key - pygame.K_0)
                    elif pygame.K_KP0 <= e.key <= pygame.K_KP9:
                        digit = str(e.key - pygame.K_KP0)
                    
                    if digit is not None and len(online_input) < 4:
                        online_input += digit

        # --- Network events for lobby (from main.py) ---
        if state != 'menu' and net:
            ev = net.pop_event()
            while ev:
                typ, data = ev
                if typ == 'connect':
                    status_msg = '連線成功. 按 C 建立房間, J 加入房間'
                elif typ == 'room_created':
                    rid = data.get('room_id')
                    if rid:
                        net.room_id = rid
                        status_msg = f'房間 {rid} 已建立，等待對手...'
                        local_ready = opponent_ready = False
                        state = 'waiting_room'
                elif typ == 'joined':
                    if data.get('ok'):
                        status_msg = f"已加入房間 {data.get('room_id')}"
                        local_ready = opponent_ready = False
                        state = 'waiting_room'
                    else:
                        status_msg = f"加入失敗: {data.get('msg')}"
                        state = 'online_menu'
                elif typ == 'player_joined':
                    status_msg = f'對手已加入 (房內 {data.get("count", 1)} 人)'
                elif typ == 'player_left':
                    status_msg = '對手已離開'
                    opponent_ready = False
                elif typ == 'ready_update':
                    local_ready = data.get('you', False)
                    opponent_ready = data.get('opponent', False)
                elif typ == 'start':
                    play_game(online=True, net=net, room_id=net.room_id, piece_seq=data.get('piece_seq'))
                    # After game, reset to online menu
                    state = 'online_menu'
                    status_msg = '遊戲結束. 按 C 建立房間, J 加入房間'
                    local_ready = opponent_ready = False
                elif typ == 'error':
                    status_msg = f"錯誤: {data.get('msg')}"
                    state = 'online_menu'
                ev = net.pop_event()

        if state == 'join_input':
            caret_timer = (caret_timer + dt) % 1000
            caret_visible = caret_timer < 500

        # --- Draw Menu (using main1.py's style) ---
        draw_gradient_rect(screen, BG_COLOR, (20, 20, 35), pygame.Rect(0, 0, WIDTH, HEIGHT))
        title = font_large.render('俄羅斯方塊 Online', True, WHITE)
        screen.blit(title, (WIDTH//2 - title.get_width()//2, 80))

        if state == 'menu':
            opts = ['單人遊戲', '連線對戰', '離開遊戲']
            for i, o in enumerate(opts):
                color = ACCENT_COLOR if i == menu_idx else WHITE
                text = font.render(o, True, color)
                rect = text.get_rect(center=(WIDTH//2, 200 + i*60))
                if i == menu_idx:
                    pygame.draw.rect(screen, BORDER_COLOR, rect.inflate(40, 20), 2, 8)
                screen.blit(text, rect)
        elif state == 'online_menu':
            draw_panel(screen, WIDTH//2-200, 180, 400, 150, "連線大廳")
            msg_surf = font.render(status_msg, True, WHITE)
            screen.blit(msg_surf, (WIDTH//2 - msg_surf.get_width()//2, 230))
            instr_surf = font_small.render('按 C 建立房間 | 按 J 加入房間 | 按 Esc 返回', True, GRAY)
            screen.blit(instr_surf, (WIDTH//2 - instr_surf.get_width()//2, 280))
        elif state == 'join_input':
            draw_panel(screen, WIDTH//2-200, 180, 400, 150, "加入房間")
            prompt = font.render('輸入4位數房間代碼:', True, WHITE)
            screen.blit(prompt, (WIDTH//2 - prompt.get_width()//2, 210))
            
            box_w, box_h = 220, 50
            box_x, box_y = WIDTH//2 - box_w//2, 250
            pygame.draw.rect(screen, BORDER_COLOR, (box_x, box_y, box_w, box_h), 2, 6)
            input_txt = font_large.render(online_input, True, WHITE)
            screen.blit(input_txt, (box_x+15, box_y+5))
            if caret_visible:
                caret_x = box_x + 15 + input_txt.get_width() + 2
                pygame.draw.line(screen, ACCENT_COLOR, (caret_x, box_y+10), (caret_x, box_y+box_h-10), 2)
        elif state == 'waiting_room':
            draw_panel(screen, WIDTH//2-250, 150, 500, 250, f"房間號碼: {net.room_id if net else '----'}")
            
            status_surf = font.render(status_msg, True, WHITE)
            screen.blit(status_surf, (WIDTH//2 - status_surf.get_width()//2, 200))

            you_status = "準備" if local_ready else "未準備"
            you_color = (80, 255, 120) if local_ready else (255, 200, 80)
            you_surf = font.render(f'你: {you_status}', True, you_color)
            screen.blit(you_surf, (WIDTH//2 - 200, 250))

            opp_status = "準備" if opponent_ready else "未準備"
            opp_color = (80, 255, 120) if opponent_ready else (255, 200, 80)
            opp_surf = font.render(f'對手: {opp_status}', True, opp_color)
            screen.blit(opp_surf, (WIDTH//2 + 200 - opp_surf.get_width(), 250))

            instr_surf = font.render('按 R 切換準備狀態 | 按 Esc 離開房間', True, WHITE)
            screen.blit(instr_surf, (WIDTH//2 - instr_surf.get_width()//2, 320))
            
            if local_ready and opponent_ready:
                start_msg = font_bold.render('雙方皆已準備，遊戲即將開始...', True, ACCENT_COLOR)
                screen.blit(start_msg, (WIDTH//2 - start_msg.get_width()//2, 360))

        pygame.display.flip()

if __name__ == "__main__":
    main()