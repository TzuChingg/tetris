import pygame
import random
import copy
import threading
import time
from net_client import NetClient

pygame.init()
pygame.key.stop_text_input()

# ========= 版本 =========
VERSION = 2
ver = f"V{VERSION:02d}" if VERSION < 10 else f"V{VERSION}"
pygame.display.set_caption(f"俄羅斯方塊 {ver}")

# ========= 視窗 =========
BLOCK = 30
COLS, ROWS = 10, 20
SIDE_W = 180
WIDTH = COLS * BLOCK + SIDE_W * 2
HEIGHT = ROWS * BLOCK
screen = pygame.display.set_mode((WIDTH, HEIGHT))

clock = pygame.time.Clock()
# font = pygame.font.SysFont("consolas", 22)
font = pygame.font.SysFont("microsoftjhenghei", 26)

# ========= 顏色 =========
BLACK = (0, 0, 0)
GRAY = (45, 45, 45)
WHITE = (255, 255, 255)
GHOST = (140, 140, 140)

COLORS = {
    'I': (0, 255, 255),
    'J': (0, 0, 255),
    'L': (255, 165, 0),
    'O': (255, 255, 0),
    'S': (0, 255, 0),
    'Z': (255, 0, 0),
    'T': (160, 0, 240)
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

def main():
    # Notes:
    # - In online lobby: press R to ready/unready, Esc to leave room
    # - In game after loss: press R to ready for rematch, Esc to return to lobby
    # - Network messages expected/used:
    #   server -> 'start' {'piece_seq': [...]}
    #   server -> 'attack' {'lines': n}
    #   client -> 'clear' {'room_id','lines'}
    #   client -> 'board_update' {'room_id','grid'}
    #   server -> 'opponent_update' {'grid'}
    #   client -> 'ready' {'room_id','ready':bool}
    #   server -> 'ready_update' {'you':bool,'opponent':bool}
    #   client -> 'game_over' {'room_id'} (report loss)
    # --- helper: apply garbage lines to a grid ---
    def apply_garbage(grid, lines):
        for _ in range(lines):
            hole = random.randrange(COLS)
            newrow = [(100,100,100) if x!=hole else 0 for x in range(COLS)]
            grid.pop(0)
            grid.append(newrow)

    # --- play_game: single or online (if online, pass net and room_id and piece_seq) ---
    def play_game(online=False, net=None, room_id=None, piece_seq=None):
        def reset(seq=None):
            if seq:
                # initialize with provided sequence
                nexts = [Piece(seq[i]) for i in range(4)]
                seq_index = 4
            else:
                nexts = [Piece(random.choice(list(SHAPES))) for _ in range(4)]
                seq_index = None
            return (
                [[0]*COLS for _ in range(ROWS)],
                Piece(seq[0] if seq else random.choice(list(SHAPES))),
                nexts,
                None,
                True,
                0,
                1,  # level
                0,  # cleared_lines
                seq_index
            )

        grid, cur, nexts, hold, can_hold, score, level, cleared_lines, seq_index = reset(piece_seq)
        fall_t = move_t = soft_t = 0
        space_pressed = False
        game_over = False
        overlay_alpha = 0
        pending_garbage = 0
        opponent_grid = None  # latest opponent snapshot received from server
        board_send_t = 0      # timer for periodic board snapshots
        local_ready = False
        opponent_ready = False
        game_result = None  # 'win' | 'lose' | None
        game_end_cause = None  # 'disconnect' | 'local_loss' | 'normal' | None

        while True:
            dt = clock.tick(60)
            if not game_over:
                fall_t += dt
                move_t += dt
                soft_t += dt

            # network events polling
            if online and net:
                ev = net.pop_event()
                while ev:
                    typ, data = ev
                    if typ == 'attack':
                        lines = int(data.get('lines', 0))
                        pending_garbage += lines
                    elif typ == 'opponent_update':
                        # store opponent grid for rendering
                        opponent_grid = data.get('grid')
                    elif typ == 'ready_update':
                        # during/after match readiness updates
                        local_ready = data.get('you', False)
                        opponent_ready = data.get('opponent', False)
                        # reset game_result when rematch preparations begin
                        if local_ready:
                            game_result = None
                    elif typ == 'start':
                        # server started a match (e.g., rematch) with optional piece_seq
                        piece_seq = data.get('piece_seq')
                        # reinitialize game state with provided sequence
                        grid, cur, nexts, hold, can_hold, score, level, cleared_lines, seq_index = reset(piece_seq)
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
                        # remote reports winner
                        w = data.get('winner')
                        if w == 'you':
                            game_result = 'win'
                        else:
                            game_result = 'lose'
                        game_end_cause = 'normal'
                        game_over = True
                    elif typ == 'player_left':
                        # opponent disconnected -> immediate win
                        game_result = 'win'
                        game_end_cause = 'disconnect'
                        game_over = True
                    ev = net.pop_event()

            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    if online and net:
                        net.disconnect()
                    return

                if e.type == pygame.KEYDOWN:
                    if game_over:
                        # When online, only allow specific keys after game end
                        if online:
                            if e.key == pygame.K_r:
                                # ready for rematch
                                local_ready = True
                                if online and net and room_id:
                                    net.set_ready(room_id, True)
                                game_result = None
                                game_end_cause = None
                                continue
                            elif e.key == pygame.K_ESCAPE:
                                # leave room and return to menu
                                if online and net and room_id:
                                    net.leave_room(room_id)
                                return
                            else:
                                # ignore other keys while in online post-game
                                continue
                        else:
                            # offline: any key restarts (return to menu)
                            return

                    if e.key == pygame.K_ESCAPE:
                        # return to menu
                        return

                    if e.key == pygame.K_UP:
                        old = copy.deepcopy(cur.shape)
                        cur.rotate()
                        for dx in [0, -1, 1, -2, 2]:
                            if not collide(cur, grid, cur.x + dx, cur.y):
                                cur.x += dx
                                break
                        else:
                            cur.shape = old

                    elif e.key == pygame.K_SPACE and not space_pressed:
                        # Hard Drop
                        cur.y = ghost_y(cur, grid)
                        lock(cur, grid)
                        grid, c = clear_lines(grid)
                        if c:
                            score += [0,100,300,500,800][c]
                            cleared_lines += c
                            level = 1 + cleared_lines // 10
                            if online and net and room_id:
                                net.send_clear(room_id, c)
                        # send immediate board snapshot after lock/clear so opponent updates quickly
                        if online and net and room_id:
                            ser = [[list(cell) if cell else 0 for cell in row] for row in grid]
                            net.send_board(room_id, ser)
                        # spawn next
                        if seq_index is not None and piece_seq and seq_index < len(piece_seq):
                            cur = Piece(piece_seq[seq_index]); seq_index += 1
                        else:
                            cur = nexts.pop(0)
                            nexts.append(Piece(random.choice(list(SHAPES))))
                        can_hold = True
                        space_pressed = True
                        if collide(cur, grid, cur.x, cur.y):
                            # local spawn blocked -> local loss; report to server
                            game_over = True
                            game_result = 'lose'
                            game_end_cause = 'local_loss'
                            if online and net and room_id:
                                net.report_loss(room_id)

                    elif e.key == pygame.K_LSHIFT and can_hold:
                        if hold:
                            hold, cur = cur, hold
                            cur.x = COLS//2 - len(cur.shape[0])//2
                            cur.y = 0
                        else:
                            hold = cur
                            if seq_index is not None and piece_seq and seq_index < len(piece_seq):
                                cur = Piece(piece_seq[seq_index]); seq_index += 1
                            else:
                                cur = nexts.pop(0)
                                nexts.append(Piece(random.choice(list(SHAPES))))
                        can_hold = False

                if e.type == pygame.KEYUP and e.key == pygame.K_SPACE:
                    space_pressed = False

            if not game_over:
                keys = pygame.key.get_pressed()

                if move_t > 120:
                    if keys[pygame.K_LEFT] and not collide(cur, grid, cur.x-1, cur.y):
                        cur.x -= 1
                        move_t = 0
                    elif keys[pygame.K_RIGHT] and not collide(cur, grid, cur.x+1, cur.y):
                        cur.x += 1
                        move_t = 0

                if keys[pygame.K_DOWN] and soft_t > 55:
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
                        grid, c = clear_lines(grid)
                        if c:
                            score += [0,100,300,500,800][c]
                            cleared_lines += c
                            level = 1 + cleared_lines // 10
                            if online and net and room_id:
                                net.send_clear(room_id, c)
                        # send immediate board snapshot after lock/clear so opponent updates quickly
                        if online and net and room_id:
                            ser = [[list(cell) if cell else 0 for cell in row] for row in grid]
                            net.send_board(room_id, ser)
                        # spawn next
                        if seq_index is not None and piece_seq and seq_index < len(piece_seq):
                            cur = Piece(piece_seq[seq_index]); seq_index += 1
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

            # apply pending garbage immediately
            if pending_garbage:
                apply_garbage(grid, pending_garbage)
                pending_garbage = 0

            # periodic board snapshot (also helps show moving pieces)
            if online and net and room_id:
                board_send_t += dt
                if board_send_t >= 300:
                    board_send_t = 0
                    ser = [[list(cell) if cell else 0 for cell in row] for row in grid]
                    net.send_board(room_id, ser)

            # ===== 繪製 =====
            screen.fill(BLACK)
            for y in range(ROWS):
                for x in range(COLS):
                    pygame.draw.rect(
                        screen,
                        grid[y][x] or GRAY,
                        (SIDE_W + x*BLOCK, y*BLOCK, BLOCK-1, BLOCK-1)
                    )

            if not game_over:
                gy = ghost_y(cur, grid)
                for i,r in enumerate(cur.shape):
                    for j,v in enumerate(r):
                        if v:
                            pygame.draw.rect(
                                screen, GHOST,
                                (SIDE_W+(cur.x+j)*BLOCK,(gy+i)*BLOCK,BLOCK-1,BLOCK-1)
                            )
                for i,r in enumerate(cur.shape):
                    for j,v in enumerate(r):
                        if v:
                            pygame.draw.rect(
                                screen, cur.color,
                                (SIDE_W+(cur.x+j)*BLOCK,(cur.y+i)*BLOCK,BLOCK-1,BLOCK-1)
                            )

            # ===== UI =====
            rx = SIDE_W + COLS*BLOCK + 20
            screen.blit(font.render("SCORE", True, WHITE), (rx, 20))
            screen.blit(font.render(str(score), True, WHITE), (rx, 45))
            screen.blit(font.render("LEVEL", True, WHITE), (rx, 70))
            screen.blit(font.render(str(level), True, WHITE), (rx, 95))
            screen.blit(font.render("NEXT", True, WHITE), (rx, 120))
            for n,p in enumerate(nexts):
                for i,r in enumerate(p.shape):
                    for j,v in enumerate(r):
                        if v:
                            pygame.draw.rect(
                                screen, p.color,
                                (rx+j*20,150+n*70+i*20,18,18)
                            )

            screen.blit(font.render("HOLD", True, WHITE), (20, 20))
            if hold:
                for i,r in enumerate(hold.shape):
                    for j,v in enumerate(r):
                        if v:
                            pygame.draw.rect(
                                screen, hold.color,
                                (20+j*20,50+i*20,18,18)
                            )

            # ===== Opponent mini-board (online) =====
            # Draw a small representation of opponent's board if available
            if online and net:
                mini_block = 12
                op_x = SIDE_W + COLS*BLOCK + 60
                op_y = 150
                # frame
                pygame.draw.rect(screen, WHITE, (op_x-4, op_y-4, COLS*mini_block+8, ROWS*mini_block+8), 1)
                if opponent_grid:
                    # opponent_grid is a list of rows, each cell is 0 or [r,g,b]
                    for yy, row in enumerate(opponent_grid):
                        for xx, cell in enumerate(row):
                            if cell:
                                # cell might be list -> tuple for pygame
                                col = tuple(cell) if isinstance(cell, (list, tuple)) else GRAY
                                pygame.draw.rect(screen, col, (op_x + xx*mini_block, op_y + yy*mini_block, mini_block-1, mini_block-1))
                else:
                    # draw faint empty grid
                    for yy in range(ROWS):
                        for xx in range(COLS):
                            pygame.draw.rect(screen, (30,30,30), (op_x + xx*mini_block, op_y + yy*mini_block, mini_block-1, mini_block-1))


            # ===== Game Over / Match End =====
            if game_over:
                overlay_alpha = min(overlay_alpha+6,180)
                overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                overlay.fill((0,0,0,overlay_alpha))
                screen.blit(overlay,(0,0))

                over_font = pygame.font.SysFont("consolas", 48, True)
                # choose header and color based on cause
                if online and game_end_cause == 'disconnect':
                    header = 'OPPONENT DISCONNECTED'
                    header_col = (255,200,80)
                elif online:
                    header = 'MATCH ENDED'
                    header_col = (255,80,80) if game_result == 'lose' else (80,255,120)
                else:
                    header = 'GAME OVER'
                    header_col = (255,80,80)

                txt = over_font.render(header, True, header_col)
                screen.blit(txt,(WIDTH//2-txt.get_width()//2, HEIGHT//2-80))

                # show result (if available)
                if game_result == 'win':
                    rtxt = font.render('YOU WIN!', True, WHITE)
                    screen.blit(rtxt, (WIDTH//2-rtxt.get_width()//2, HEIGHT//2-20))
                elif game_result == 'lose':
                    rtxt = font.render('YOU LOSE', True, WHITE)
                    screen.blit(rtxt, (WIDTH//2-rtxt.get_width()//2, HEIGHT//2-20))

                # instructions
                if online:
                    instr = font.render('按 R 準備重賽，Esc 返回大廳', True, WHITE)
                    rect = instr.get_rect(center=(WIDTH//2, HEIGHT//2+40))
                    pygame.draw.rect(screen, WHITE, rect.inflate(20,10), 2, 6)
                    screen.blit(instr, rect)
                else:
                    btn = font.render("Press Any Key to Return to Menu", True, WHITE)
                    rect = btn.get_rect(center=(WIDTH//2, HEIGHT//2+20))
                    pygame.draw.rect(screen, WHITE, rect.inflate(20,10), 2, 6)
                    screen.blit(btn, rect)

            pygame.display.update()

    # --- menu handling ---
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
                if net:
                    net.disconnect()
                return
            if state == 'menu' and e.type == pygame.KEYDOWN:
                if e.key == pygame.K_UP:
                    menu_idx = (menu_idx - 1) % 3
                elif e.key == pygame.K_DOWN:
                    menu_idx = (menu_idx + 1) % 3
                elif e.key == pygame.K_RETURN:
                    if menu_idx == 0:
                        # 單人遊戲
                        play_game(online=False)
                    elif menu_idx == 1:
                        # 線上
                        # 建立 net client
                        net = NetClient()
                        net.connect()
                        state = 'online_menu'
                        status_msg = 'Connected. Press C to Create, J to Join'
                    elif menu_idx == 2:
                        if net:
                            net.disconnect()
                        return
            elif state == 'online_menu' and e.type == pygame.KEYDOWN:
                if e.key == pygame.K_c:
                    if net:
                        net.create_room()
                        status_msg = '創建房間中...'
                        state = 'waiting_room'
                elif e.key == pygame.K_j:
                    state = 'join_input'
                    online_input = ''
                    caret_timer = 0
                    caret_visible = True
                elif e.key == pygame.K_ESCAPE:
                    if net:
                        net.disconnect()
                    net = None
                    state = 'menu'
            elif state == 'waiting_room' and e.type == pygame.KEYDOWN:
                if e.key == pygame.K_r:
                    # toggle ready
                    local_ready = not local_ready
                    if net and net.room_id:
                        net.set_ready(net.room_id, local_ready)
                    status_msg = f'你已{"準備" if local_ready else "取消準備"}'
                elif e.key == pygame.K_ESCAPE:
                    # leave room and return to online menu
                    if net and net.room_id:
                        net.leave_room(net.room_id)
                    state = 'online_menu'
                    status_msg = '已離開房間'
            elif state == 'join_input' and e.type == pygame.KEYDOWN:
                if e.key == pygame.K_RETURN:
                    if net:
                        net.join_room(online_input)
                        status_msg = f'嘗試加入 {online_input}...'
                        state = 'waiting_room'
                elif e.key == pygame.K_ESCAPE:
                    # cancel input
                    state = 'online_menu'
                elif e.key == pygame.K_BACKSPACE:
                    online_input = online_input[:-1]
                else:
                    # 只允許數字（房號為數字）且限制長度為 4
                    ch = e.unicode
                    if ch.isdigit() and len(online_input) < 4:
                        online_input += ch

        # network events for lobby
        if state in ('waiting_room', 'online_menu') and net:
            ev = net.pop_event()
            while ev:
                typ, data = ev
                if typ == 'room_created':
                    rid = data.get('room_id')
                    if rid:
                        net.room_id = rid
                        status_msg = f'房間 {rid} 已建立，等待對手加入...'
                        local_ready = False
                        opponent_ready = False
                        state = 'waiting_room'
                elif typ == 'joined':
                    ok = data.get('ok')
                    if ok:
                        status_msg = f"已加入房間 {data.get('room_id')}, 等待開始..."
                        # reset ready states
                        local_ready = False
                        opponent_ready = False
                        state = 'waiting_room'
                    else:
                        status_msg = f"加入失敗: {data.get('msg')}"
                        state = 'online_menu'
                elif typ == 'player_joined':
                    cnt = data.get('count', 1)
                    status_msg = f'房內人數: {cnt} (按 R 準備)'
                    state = 'waiting_room'
                elif typ == 'player_left':
                    status_msg = '對手已離開，等待其他玩家或返回'
                    state = 'waiting_room'
                elif typ == 'ready_update':
                    # display readiness; personalized: {'you': bool, 'opponent': bool}
                    you = data.get('you', False)
                    opp = data.get('opponent', False)
                    status_msg = f'準備: 你={"準備" if you else "未準備"} 對手={"準備" if opp else "未準備"}'
                elif typ == 'start':
                    piece_seq = data.get('piece_seq')
                    status_msg = '對手已就緒，遊戲開始'
                    # launch online game
                    play_game(online=True, net=net, room_id=net.room_id, piece_seq=piece_seq)
                    # after game return to menu
                    state = 'menu'
                    status_msg = ''
                elif typ == 'error':
                    status_msg = f"錯誤: {data.get('msg')}"
                ev = net.pop_event()

        # waiting_room input: Esc to leave, R to toggle ready
        if state == 'waiting_room' and net:
            keys = pygame.key.get_pressed()
            # we rely on KEYDOWN events handled above; check for R or Esc
            # (also allow ready by pressing 'r' key)
            # Note: pygame.key.get_pressed doesn't detect single press well here, so we rely on events.

        # caret blink update (for input box)
        if state == 'join_input':
            caret_timer += dt
            if caret_timer > 500:
                caret_timer -= 500
                caret_visible = not caret_visible

        # draw menu
        screen.fill(BLACK)
        title = font.render('俄羅斯方塊', True, WHITE)
        screen.blit(title, (WIDTH//2 - title.get_width()//2, 40))
        opts = ['單人遊戲', '連線對戰', '離開遊戲']
        for i,o in enumerate(opts):
            color = WHITE if i == menu_idx else GRAY
            screen.blit(font.render(f'{i+1}. {o}', True, color), (WIDTH//2-80, 120 + i*40))
        if state == 'online_menu':
            screen.blit(font.render(status_msg, True, WHITE), (20, HEIGHT-40))
            screen.blit(font.render('按 C 建立房間，J 加入房間，Esc 返回', True, WHITE), (20, HEIGHT-70))
        elif state == 'join_input':
            # prompt
            prompt = '輸入房間代碼並按 Enter：'
            screen.blit(font.render(prompt, True, WHITE), (20, HEIGHT-80))
            # input box
            box_w, box_h = 220, 44
            box_x, box_y = 20, HEIGHT-40 - box_h//2
            pygame.draw.rect(screen, WHITE, (box_x, box_y, box_w, box_h), 2, 6)
            input_txt = font.render(online_input, True, WHITE)
            screen.blit(input_txt, (box_x+8, box_y+6))
            # caret
            if caret_visible:
                caret_x = box_x + 8 + input_txt.get_width() + 2
                caret_top = box_y + 8
                caret_h = box_h - 16
                pygame.draw.rect(screen, WHITE, (caret_x, caret_top, 2, caret_h))
        elif state == 'waiting_room':
            # show room status and readiness
            screen.blit(font.render(status_msg, True, WHITE), (20, HEIGHT-80))
            if net and net.room_id:
                screen.blit(font.render(f'房號: {net.room_id}', True, WHITE), (20, HEIGHT-60))
                screen.blit(font.render(f'你: {"準備" if local_ready else "未準備"}', True, WHITE), (20, HEIGHT-40))
                screen.blit(font.render(f'對手: {"準備" if opponent_ready else "未準備"}', True, WHITE), (200, HEIGHT-40))
                screen.blit(font.render('按 R 準備 / 取消準備，Esc 離開', True, WHITE), (20, HEIGHT-20))

        pygame.display.update()

if __name__ == "__main__":
    main()