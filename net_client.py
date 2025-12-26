import socketio
import threading

class NetClient:
    # def __init__(self, url='http://localhost:5000'):
    def __init__(self, url='https://tetris-service.zeabur.app/'):
        self.sio = socketio.Client()
        self.url = url
        self.incoming = []
        self.lock = threading.Lock()
        self.room_id = None

        @self.sio.event
        def connect():
            self._push(('connect', {}))

        @self.sio.on('room_created')
        def on_room_created(data):
            self._push(('room_created', data))

        @self.sio.on('joined')
        def on_joined(data):
            self._push(('joined', data))

        @self.sio.on('start')
        def on_start(data):
            self._push(('start', data))

        @self.sio.on('attack')
        def on_attack(data):
            self._push(('attack', data))

        @self.sio.on('opponent_update')
        def on_opponent_update(data):
            # opponent's grid (serializable) received
            self._push(('opponent_update', data))

        @self.sio.on('ready_update')
        def on_ready_update(data):
            # data: {'you': bool, 'opponent': bool}
            self._push(('ready_update', data))

        @self.sio.on('player_joined')
        def on_player_joined(data):
            self._push(('player_joined', data))

        @self.sio.on('player_left')
        def on_player_left(data):
            self._push(('player_left', data))

        @self.sio.on('game_over')
        def on_game_over(data):
            self._push(('game_over', data))

        @self.sio.on('error')
        def on_error(data):
            self._push(('error', data))

    def _push(self, ev):
        with self.lock:
            self.incoming.append(ev)

    def pop_event(self):
        with self.lock:
            if self.incoming:
                return self.incoming.pop(0)
        return None

    def connect(self):
        try:
            self.sio.connect(self.url)
        except Exception as e:
            self._push(('error', {'msg': str(e)}))

    def disconnect(self):
        try:
            self.sio.disconnect()
        except Exception:
            pass

    def create_room(self):
        self.sio.emit('create_room')

    def join_room(self, room_id):
        self.sio.emit('join_room', {'room_id': room_id})
        self.room_id = room_id

    def send_clear(self, room_id, lines):
        self.sio.emit('clear', {'room_id': room_id, 'lines': lines})

    def send_board(self, room_id, grid):
        """Send a serializable snapshot of the local grid to the server.

        Grid should be a list of rows where each cell is 0 or [r,g,b].
        """
        self.sio.emit('board_update', {'room_id': room_id, 'grid': grid})

    def send_game_over(self, room_id, winner):
        # For compatibility, allow explicit winner announcement
        self.sio.emit('game_over', {'room_id': room_id, 'winner': winner})

    def report_loss(self, room_id):
        # Report that this client has lost (no explicit winner argument)
        self.sio.emit('game_over', {'room_id': room_id})

    def set_ready(self, room_id, ready=True):
        self.sio.emit('ready', {'room_id': room_id, 'ready': ready})

    def leave_room(self, room_id):
        self.sio.emit('leave_room', {'room_id': room_id})
