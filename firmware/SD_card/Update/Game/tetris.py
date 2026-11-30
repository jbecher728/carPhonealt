#VERSION: 4
#DATE: 2026-11-04
import random
import time
from memory import access_setting

COLS = 10
ROWS = 16

_BASE = [
    (4, [(0,1),(1,1),(2,1),(3,1)]),
    (2, [(0,0),(1,0),(0,1),(1,1)]),
    (3, [(0,1),(1,1),(2,1),(1,0)]),
    (3, [(1,0),(2,0),(0,1),(1,1)]),
    (3, [(0,0),(1,0),(1,1),(2,1)]),
    (3, [(0,0),(0,1),(1,1),(2,1)]),
    (3, [(2,0),(0,1),(1,1),(2,1)]),
]

def _rotate_cells(cells, n):
    return [(n - 1 - r, c) for (c, r) in cells]

SHAPES = []
BBOX = []
for _n, _base in _BASE:
    _states = [_base]
    _cur = _base
    for _ in range(3):
        _cur = _rotate_cells(_cur, _n)
        _states.append(_cur)
    SHAPES.append(_states)
    BBOX.append(_n)

SPAWN_X = [(COLS - b) // 2 for b in BBOX]

SCORE_TABLE = {1: 40, 2: 100, 3: 300, 4: 1200}

class Tetris:
    def __init__(self):
        self.high_score = access_setting("tetris_high_score") or 0
        random.seed(time.ticks_ms())
        self.reset()

    def reset(self):
        self.board = [[0] * COLS for _ in range(ROWS)]
        self.score = 0
        self.level = 1
        self.lines = 0
        self.alive = True
        self.last_cleared = 0
        self.piece_counts = [0] * 7
        self._bag = []
        self.next_piece = self._next_from_bag()
        self._spawn()

    def _next_from_bag(self):
        if not self._bag:
            self._bag = list(range(7))
            for i in range(len(self._bag) - 1, 0, -1):
                j = random.randint(0, i)
                self._bag[i], self._bag[j] = self._bag[j], self._bag[i]
        return self._bag.pop()

    def _spawn(self):
        piece_id = self.next_piece
        self.next_piece = self._next_from_bag()
        self.current = {"id": piece_id, "rot": 0, "x": SPAWN_X[piece_id], "y": 0}
        if self._collides(self.current["x"], self.current["y"], self.current["rot"], piece_id):
            self.alive = False
            self._check_high_score()

    def cells(self, piece_id, rot):
        return SHAPES[piece_id][rot]

    def _collides(self, x, y, rot, piece_id):
        for cx, cy in self.cells(piece_id, rot):
            bx, by = x + cx, y + cy
            if bx < 0 or bx >= COLS or by >= ROWS:
                return True
            if self.board[by][bx]:
                return True
        return False

    def move(self, dx):
        if not self.alive:
            return
        c = self.current
        if not self._collides(c["x"] + dx, c["y"], c["rot"], c["id"]):
            c["x"] += dx

    def rotate(self):
        if not self.alive:
            return
        c = self.current
        new_rot = (c["rot"] + 1) % 4
        for kick in (0, -1, 1, -2, 2):
            if not self._collides(c["x"] + kick, c["y"], new_rot, c["id"]):
                c["x"] += kick
                c["rot"] = new_rot
                return

    def _drop_one(self):
        c = self.current
        if not self._collides(c["x"], c["y"] + 1, c["rot"], c["id"]):
            c["y"] += 1
            return True
        return False

    def soft_drop(self):
        if not self.alive:
            return False
        return self._drop_one()

    def hard_drop(self):
        if not self.alive:
            return
        while self._drop_one():
            pass
        self._lock()

    def step(self):
        if not self.alive:
            return False
        if self._drop_one():
            return False
        self._lock()
        return True

    def _lock(self):
        c = self.current
        self.piece_counts[c["id"]] += 1
        for cx, cy in self.cells(c["id"], c["rot"]):
            bx, by = c["x"] + cx, c["y"] + cy
            if 0 <= by < ROWS:
                self.board[by][bx] = c["id"] + 1
        cleared = self._clear_lines()
        self.last_cleared = cleared
        if cleared:
            self.score += SCORE_TABLE[cleared] * self.level
            self.lines += cleared
            self.level = 1 + self.lines // 10
            self._check_high_score()
        self._spawn()

    def _clear_lines(self):
        new_board = [row for row in self.board if 0 in row]
        cleared = ROWS - len(new_board)
        for _ in range(cleared):
            new_board.insert(0, [0] * COLS)
        self.board = new_board
        return cleared

    def ghost_y(self):
        c = self.current
        y = c["y"]
        while not self._collides(c["x"], y + 1, c["rot"], c["id"]):
            y += 1
        return y

    def _check_high_score(self):
        if self.score > self.high_score:
            self.high_score = self.score
            access_setting("tetris_high_score", self.score)
