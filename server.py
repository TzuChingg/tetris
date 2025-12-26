import asyncio
from aiohttp import web
import socketio

# 建立非同步 Socket.IO 伺服器
sio = socketio.AsyncServer(cors_allowed_origins='*')
app = web.Application()
# 將 Socket.IO 附加到 aiohttp 應用程式中
sio.attach(app)

# 房間管理 (room_id -> [sids])
rooms = {}  # room_id -> {'sids': [sid,...], 'ready': {sid: bool}}

# 標註為 async 的事件處理器
@sio.event
async def connect(sid, environ):
    print(f"【伺服器】客戶端已連線: {sid}")

@sio.on('hello')
async def handle_hello(sid, data):
    print(f"【伺服器】收到資料: {data}")
    # 使用 await 發送訊息
    await sio.emit('reply', {'msg': '這是來自 asyncio 伺服器的回應！'}, room=sid)

@sio.event
async def disconnect(sid):
    print(f"【伺服器】客戶端已斷開: {sid}")
    # 從房間移除
    for room_id, sids in list(rooms.items()):
        if sid in sids:
            sids.remove(sid)
            # 若房間空了就刪除
            if not sids:
                del rooms[room_id]
            break


@sio.on('create_room')
async def handle_create_room(sid, data=None):
    # 簡單產生 4 位數字房間代碼
    import random
    for _ in range(100):
        room_id = str(random.randint(1000, 9999))
        if room_id not in rooms:
            rooms[room_id] = {'sids': [sid], 'ready': {sid: False}}
            await sio.enter_room(sid, room_id)
            await sio.emit('room_created', {'room_id': room_id}, room=sid)
            print(f"【伺服器】房間 {room_id} 已建立 by {sid}")
            return
    await sio.emit('error', {'msg': '無法建立房間'}, room=sid)


@sio.on('join_room')
async def handle_join_room(sid, data):
    room_id = data.get('room_id')
    if not room_id or room_id not in rooms:
        await sio.emit('joined', {'ok': False, 'msg': '房間不存在'}, room=sid)
        return
    room = rooms[room_id]
    sids = room['sids']
    if len(sids) >= 2:
        await sio.emit('joined', {'ok': False, 'msg': '房間已滿'}, room=sid)
        return
    sids.append(sid)
    room['ready'][sid] = False
    await sio.enter_room(sid, room_id)
    await sio.emit('joined', {'ok': True, 'room_id': room_id}, room=sid)
    print(f"【伺服器】{sid} 已加入房間 {room_id}")
    # notify room about player join
    await sio.emit('player_joined', {'count': len(sids)}, room=room_id)


@sio.on('clear')
async def handle_clear(sid, data):
    room_id = data.get('room_id')
    lines = int(data.get('lines', 0))
    if not room_id:
        return
    # 簡單攻擊規則：attack = max(0, lines - 1)
    attack = max(0, lines - 1)
    if attack > 0:
        await sio.emit('attack', {'lines': attack}, room=room_id, skip_sid=sid)
        print(f"【伺服器】{sid} 在 {room_id} 清除 {lines} 行，攻擊 {attack}")


@sio.on('leave_room')
async def handle_leave_room(sid, data):
    room_id = data.get('room_id')
    if not room_id or room_id not in rooms:
        return
    room = rooms[room_id]
    if sid in room['sids']:
        room['sids'].remove(sid)
        room['ready'].pop(sid, None)
        await sio.leave_room(sid, room_id)
        await sio.emit('player_left', {'sid': sid}, room=room_id)
        print(f"【伺服器】{sid} 離開房間 {room_id}")
    # delete room if empty
    if not room['sids']:
        del rooms[room_id]


@sio.on('ready')
async def handle_ready(sid, data):
    room_id = data.get('room_id')
    ready = bool(data.get('ready'))
    if not room_id or room_id not in rooms:
        return
    room = rooms[room_id]
    room['ready'][sid] = ready
    # send personalized ready_update to each participant (you/opponent mapping)
    for s in room['sids']:
        you_ready = room['ready'].get(s, False)
        # find opponent
        opp = [x for x in room['sids'] if x != s]
        opp_ready = room['ready'].get(opp[0], False) if opp else False
        await sio.emit('ready_update', {'you': you_ready, 'opponent': opp_ready}, room=s)
    print(f"【伺服器】房間 {room_id} ready states: {room['ready']}")
    # start when both players present and ready
    if len(room['sids']) == 2 and all(room['ready'].get(sid_, False) for sid_ in room['sids']):
        import random
        piece_seq = [random.choice(list('IJLOSTZ')) for _ in range(200)]
        await sio.emit('start', {'piece_seq': piece_seq}, room=room_id)
        print(f"【伺服器】房間 {room_id} 遊戲開始（雙方已準備）")


@sio.on('board_update')
async def handle_board_update(sid, data):
    """Relay a player's board to the opponent in the same room.

    The client should send {'room_id':..., 'grid': <serializable grid>}.
    The server forwards it as 'opponent_update' to other clients in the room.
    """
    room_id = data.get('room_id')
    grid = data.get('grid')
    if not room_id or grid is None:
        return
    # forward to other clients
    await sio.emit('opponent_update', {'grid': grid}, room=room_id, skip_sid=sid)
    # small log
    print(f"【伺服器】轉發棋盤更新於房間 {room_id} 來自 {sid}")


@sio.on('game_over')
async def handle_game_over(sid, data=None):
    # If client reports game_over without explicit winner, treat reporting sid as loser
    room_id = data.get('room_id') if data else None
    if not room_id or room_id not in rooms:
        return
    room = rooms[room_id]
    # Notify loser and winner appropriately
    for s in room['sids']:
        if s == sid:
            await sio.emit('game_over', {'winner': 'opponent'}, room=s)
        else:
            await sio.emit('game_over', {'winner': 'you'}, room=s)
    print(f"【伺服器】房間 {room_id} 遊戲結束，由 {sid} 報告敗北")
    # optional: clean up room
    #del rooms[room_id]

if __name__ == '__main__':
    print("AsyncIO 伺服器啟動於 http://localhost:5000")
    web.run_app(app, port=5000)