import pygame
import random
import copy
import math

pygame.init()
pygame.key.stop_text_input()

# ========= 版本 =========
VERSION = 3
ver = f"V{VERSION:02d}" if VERSION < 10 else f"V{VERSION}"
pygame.display.set_caption(f"俄羅斯方塊 {ver}")

# ========= 視窗 =========
BLOCK = 30
COLS, ROWS = 10, 20
SIDE_W = 200
WIDTH = COLS * BLOCK + SIDE_W * 2
HEIGHT = ROWS * BLOCK + 40
screen = pygame.display.set_mode((WIDTH, HEIGHT))

clock = pygame.time.Clock()

# 嘗試載入中文字體，如果失敗則使用系統預設
try:
    font = pygame.font.Font("C:/Windows/Fonts/msjh.ttc", 20)  # 微軟正黑體
    font_bold = pygame.font.Font("C:/Windows/Fonts/msjhbd.ttc", 20)  # 微軟正黑體粗體
    font_large = pygame.font.Font("C:/Windows/Fonts/msjhbd.ttc", 32)
    font_small = pygame.font.Font("C:/Windows/Fonts/msjh.ttc", 16)
except:
    # 如果找不到字體檔案，嘗試使用 SysFont
    font = pygame.font.SysFont("microsoftyahei,simsun,kaiti,arial", 20)
    font_bold = pygame.font.SysFont("microsoftyahei,simsun,kaiti,arial", 20, True)
    font_large = pygame.font.SysFont("microsoftyahei,simsun,kaiti,arial", 32, True)
    font_small = pygame.font.SysFont("microsoftyahei,simsun,kaiti,arial", 16)

# ========= 顏色 =========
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
    'I': (0, 255, 255),
    'J': (0, 100, 255),
    'L': (255, 165, 0),
    'O': (255, 255, 0),
    'S': (0, 255, 100),
    'Z': (255, 50, 50),
    'T': (200, 0, 255)
}

SHAPES = {
    'I': [[1,1,1,1]],
    'T': [[1,1,1],[0,1,0]],
    'S': [[1,1,0],[0,1,1]],
    'Z': [[0,1,1],[1,1,0]],
    'O': [[1,1],[1,1]],
    'L': [[1,0,0],[1,1,1]],
    'J': [[0,0,1],[1,1,1]]
}

class Piece:
    def __init__(self, t):
        self.type = t
        self.shape = copy.deepcopy(SHAPES[t])
        self.color = COLORS[t]
        self.x = COLS // 2 - len(self.shape[0]) // 2
        self.y = 0

    def rotate(self):
        self.shape = [list(r) for r in zip(*self.shape[::-1])]

class ScorePopup:
    def __init__(self, score, x, y):
        self.score = score
        self.x = x
        self.y = y
        self.alpha = 255
        self.life = 60

    def update(self):
        self.life -= 1
        self.y -= 2
        self.alpha = int(255 * (self.life / 60))
        return self.life > 0

def draw_gradient_rect(surf, color1, color2, rect):
    """繪製漸層矩形"""
    for i in range(rect.height):
        ratio = i / rect.height
        r = int(color1[0] * (1-ratio) + color2[0] * ratio)
        g = int(color1[1] * (1-ratio) + color2[1] * ratio)
        b = int(color1[2] * (1-ratio) + color2[2] * ratio)
        pygame.draw.line(surf, (r, g, b), 
                        (rect.x, rect.y + i), 
                        (rect.x + rect.width, rect.y + i))

def draw_block_with_shadow(surf, color, x, y, size, border=1):
    """繪製帶陰影和高光的方塊"""
    # 陰影
    shadow_color = tuple(max(0, c - 80) for c in color)
    pygame.draw.rect(surf, shadow_color, (x+2, y+2, size-border, size-border))
    
    # 主體
    pygame.draw.rect(surf, color, (x, y, size-border, size-border))
    
    # 高光
    highlight = tuple(min(255, c + 40) for c in color)
    pygame.draw.rect(surf, highlight, (x, y, size-border, 3))
    pygame.draw.rect(surf, highlight, (x, y, 3, size-border))

def draw_panel(surf, x, y, w, h, title=None):
    """繪製UI面板"""
    # 背景
    panel_surf = pygame.Surface((w, h), pygame.SRCALPHA)
    panel_surf.fill((*PANEL_BG, 200))
    surf.blit(panel_surf, (x, y))
    
    # 邊框
    pygame.draw.rect(surf, BORDER_COLOR, (x, y, w, h), 2, 5)
    
    # 標題
    if title:
        title_surf = font_bold.render(title, True, ACCENT_COLOR)
        surf.blit(title_surf, (x + 10, y + 10))
        pygame.draw.line(surf, BORDER_COLOR, 
                        (x + 10, y + 35), 
                        (x + w - 10, y + 35), 1)

def collide(p, grid, x, y):
    for i, r in enumerate(p.shape):
        for j, v in enumerate(r):
            if v:
                nx, ny = x + j, y + i
                if nx < 0 or nx >= COLS or ny >= ROWS:
                    return True
                if ny >= 0 and grid[ny][nx]:
                    return True
    return False

def lock(p, grid):
    for i, r in enumerate(p.shape):
        for j, v in enumerate(r):
            if v:
                grid[p.y + i][p.x + j] = p.color

def clear_lines(grid):
    full_lines = []
    for i, r in enumerate(grid):
        if all(c != 0 for c in r):
            full_lines.append(i)
    
    new = [r for i, r in enumerate(grid) if i not in full_lines]
    cleared = len(full_lines)
    while len(new) < ROWS:
        new.insert(0, [0]*COLS)
    return new, cleared, full_lines

def ghost_y(p, grid):
    y = p.y
    while not collide(p, grid, p.x, y + 1):
        y += 1
    return y

def main():
    def reset():
        return (
            [[0]*COLS for _ in range(ROWS)],
            Piece(random.choice(list(SHAPES))),
            [Piece(random.choice(list(SHAPES))) for _ in range(3)],
            None,
            True,
            0,
            1,
            0,
            []  # score popups
        )

    grid, cur, nexts, hold, can_hold, score, level, cleared_lines, popups = reset()
    fall_t = move_t = soft_t = 0
    space_pressed = False
    game_over = False
    overlay_alpha = 0

    while True:
        dt = clock.tick(60)
        if not game_over:
            fall_t += dt
            move_t += dt
            soft_t += dt

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return

            if e.type == pygame.KEYDOWN:
                if game_over:
                    grid, cur, nexts, hold, can_hold, score, level, cleared_lines, popups = reset()
                    fall_t = move_t = soft_t = 0
                    overlay_alpha = 0
                    space_pressed = False
                    game_over = False
                    continue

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
                    lock(cur, grid)
                    grid, c, lines = clear_lines(grid)
                    if c:
                        points = [0,100,300,500,800][c]
                        score += points
                        cleared_lines += c
                        level = 1 + cleared_lines // 10
                        popups.append(ScorePopup(f"+{points}", WIDTH//2, HEIGHT//2))
                    cur = nexts.pop(0)
                    nexts.append(Piece(random.choice(list(SHAPES))))
                    can_hold = True
                    space_pressed = True
                    if collide(cur, grid, cur.x, cur.y):
                        game_over = True

                elif (e.key == pygame.K_LSHIFT or e.key == pygame.K_c) and can_hold:
                    if hold:
                        hold, cur = cur, hold
                        cur.x = COLS//2 - len(cur.shape[0])//2
                        cur.y = 0
                    else:
                        hold = cur
                        cur = nexts.pop(0)
                        nexts.append(Piece(random.choice(list(SHAPES))))
                    can_hold = False

            if e.type == pygame.KEYUP and e.key == pygame.K_SPACE:
                space_pressed = False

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
                soft_t = 0

            fall_delay = max(50, 520 - (level-1)*30)
            if fall_t > fall_delay:
                fall_t = 0
                if not collide(cur, grid, cur.x, cur.y+1):
                    cur.y += 1
                else:
                    lock(cur, grid)
                    grid, c, lines = clear_lines(grid)
                    if c:
                        points = [0,100,300,500,800][c]
                        score += points
                        cleared_lines += c
                        level = 1 + cleared_lines // 10
                        popups.append(ScorePopup(f"+{points}", WIDTH//2, HEIGHT//2))
                    cur = nexts.pop(0)
                    nexts.append(Piece(random.choice(list(SHAPES))))
                    can_hold = True
                    if collide(cur, grid, cur.x, cur.y):
                        game_over = True

        # 更新彈出動畫
        popups = [p for p in popups if p.update()]

        # ===== 繪製 =====
        # 背景漸層
        draw_gradient_rect(screen, BG_COLOR, (20, 20, 35), pygame.Rect(0, 0, WIDTH, HEIGHT))
        
        # 遊戲區域背景
        game_x = SIDE_W
        game_y = 20
        game_area = pygame.Surface((COLS*BLOCK, ROWS*BLOCK), pygame.SRCALPHA)
        game_area.fill((*DARK_GRAY, 230))
        screen.blit(game_area, (game_x, game_y))
        
        # 網格
        for y in range(ROWS):
            for x in range(COLS):
                pygame.draw.rect(screen, (30, 30, 40), 
                               (game_x + x*BLOCK, game_y + y*BLOCK, BLOCK-1, BLOCK-1), 1)
        
        # 遊戲區域邊框
        pygame.draw.rect(screen, ACCENT_COLOR, 
                        (game_x-3, game_y-3, COLS*BLOCK+6, ROWS*BLOCK+6), 3, 5)
        
        # 繪製已鎖定的方塊
        for y in range(ROWS):
            for x in range(COLS):
                if grid[y][x]:
                    draw_block_with_shadow(screen, grid[y][x],
                                         game_x + x*BLOCK, game_y + y*BLOCK, BLOCK)

        if not game_over:
            # 鬼影
            gy = ghost_y(cur, grid)
            for i,r in enumerate(cur.shape):
                for j,v in enumerate(r):
                    if v:
                        pygame.draw.rect(screen, GHOST,
                                       (game_x+(cur.x+j)*BLOCK, game_y+(gy+i)*BLOCK, BLOCK-1, BLOCK-1), 2)
            
            # 當前方塊
            for i,r in enumerate(cur.shape):
                for j,v in enumerate(r):
                    if v:
                        draw_block_with_shadow(screen, cur.color,
                                             game_x+(cur.x+j)*BLOCK, game_y+(cur.y+i)*BLOCK, BLOCK)

        # ===== 右側面板 =====
        rx = SIDE_W + COLS*BLOCK + 15
        
        # 分數面板
        draw_panel(screen, rx, 20, 170, 100, "SCORE")
        score_text = font_large.render(str(score), True, WHITE)
        screen.blit(score_text, (rx + 85 - score_text.get_width()//2, 50))
        
        # 等級面板
        draw_panel(screen, rx, 130, 170, 80, "LEVEL")
        level_text = font_large.render(str(level), True, ACCENT_COLOR)
        screen.blit(level_text, (rx + 85 - level_text.get_width()//2, 160))
        
        # 已消除行數
        lines_text = font_small.render(f"Lines: {cleared_lines}", True, (180, 180, 180))
        screen.blit(lines_text, (rx + 85 - lines_text.get_width()//2, 190))
        
        # Next面板
        draw_panel(screen, rx, 220, 170, 250, "NEXT")
        for n,p in enumerate(nexts):
            py = 260 + n*75
            for i,r in enumerate(p.shape):
                for j,v in enumerate(r):
                    if v:
                        draw_block_with_shadow(screen, p.color,
                                             rx+60+j*22, py+i*22, 22, 1)

        # ===== 左側面板 =====
        lx = 15
        
        # Hold面板
        draw_panel(screen, lx, 20, 170, 140, "HOLD")
        if hold:
            for i,r in enumerate(hold.shape):
                for j,v in enumerate(r):
                    if v:
                        draw_block_with_shadow(screen, hold.color,
                                             lx+60+j*22, 60+i*22, 22, 1)
        
        # 操作說明面板
        draw_panel(screen, lx, 170, 170, 300, "CONTROLS")
        controls = [
            ("Left/Right", "移動"),
            ("A / D", "移動"),
            ("Down / S", "下降"),
            ("Up / W", "旋轉"),
            ("SPACE", "快降"),
            ("SHIFT / C", "保留")
        ]
        cy = 210
        for key, desc in controls:
            key_surf = font_small.render(key, True, ACCENT_COLOR)
            desc_surf = font_small.render(desc, True, (200, 200, 200))
            screen.blit(key_surf, (lx + 15, cy))
            screen.blit(desc_surf, (lx + 105, cy))
            cy += 40

        # 繪製得分彈出
        for popup in popups:
            popup_surf = font_bold.render(popup.score, True, (255, 255, 0))
            popup_surf.set_alpha(popup.alpha)
            screen.blit(popup_surf, 
                       (popup.x - popup_surf.get_width()//2, popup.y))

        # ===== Game Over =====
        if game_over:
            overlay_alpha = min(overlay_alpha+6, 200)
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, overlay_alpha))
            screen.blit(overlay, (0, 0))

            over_font = pygame.font.SysFont("consolas", 56, True)
            txt = over_font.render("GAME OVER", True, (255, 100, 100))
            screen.blit(txt, (WIDTH//2 - txt.get_width()//2, HEIGHT//2 - 80))
            
            score_txt = font_large.render(f"最終分數: {score}", True, WHITE)
            screen.blit(score_txt, (WIDTH//2 - score_txt.get_width()//2, HEIGHT//2 - 20))
            print()
            btn = font.render("按任意鍵重新開始", True, WHITE)
            rect = btn.get_rect(center=(WIDTH//2, HEIGHT//2 + 40))
            pygame.draw.rect(screen, ACCENT_COLOR, rect.inflate(30, 15), 3, 8)
            screen.blit(btn, rect)

        pygame.display.flip()

if __name__ == "__main__":
    main()