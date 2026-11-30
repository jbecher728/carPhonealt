#VERSION: 4
#DATE: 2026-11-04
import random
import time
from memory import access_setting

COLS = 4
ROWS = 4

class Game2048:
    def __init__(self):
        self.high_score = access_setting("2048_high_score") or 0
        random.seed(time.ticks_ms())
        self.reset()

    def reset(self):
        self.board = [[0] * COLS for _ in range(ROWS)]
        self.score = 0
        self.alive = True
        self.moved = False
        self._place_random_tile()
        self._place_random_tile()

    def _empty_cells(self):
        return [(c, r) for r in range(ROWS) for c in range(COLS) if self.board[r][c] == 0]

    def _place_random_tile(self):
        empties = self._empty_cells()
        if not empties:
            return None
        c, r = empties[random.randint(0, len(empties) - 1)]
        self.board[r][c] = 4 if random.randint(1, 10) == 1 else 2
        return (c, r)

    def _compress_merge(self, line):
        vals = [v for v in line if v]
        merged = []
        gained = 0
        i = 0
        while i < len(vals):
            if i + 1 < len(vals) and vals[i] == vals[i + 1]:
                merged.append(vals[i] * 2)
                gained += vals[i] * 2
                i += 2
            else:
                merged.append(vals[i])
                i += 1
        merged += [0] * (len(line) - len(merged))
        return merged, gained

    def slide(self, dx, dy):
        """Compress+merge only — does not spawn a new tile or check game-over."""
        if not self.alive:
            return False
        moved = False
        gained = 0

        if dx:
            for r in range(ROWS):
                original = self.board[r][:]
                line = original[::-1] if dx > 0 else original
                newline, g = self._compress_merge(line)
                if dx > 0:
                    newline = newline[::-1]
                if newline != original:
                    moved = True
                self.board[r] = newline
                gained += g
        else:
            for c in range(COLS):
                original = [self.board[r][c] for r in range(ROWS)]
                col = original[::-1] if dy > 0 else original
                newcol, g = self._compress_merge(col)
                if dy > 0:
                    newcol = newcol[::-1]
                if newcol != original:
                    moved = True
                for r in range(ROWS):
                    self.board[r][c] = newcol[r]
                gained += g

        self.moved = moved
        if moved:
            self.score += gained
            self._check_high_score()
        return moved

    def spawn_and_check(self):
        """Places the post-move tile and evaluates game-over. Returns (col, row) or None."""
        pos = self._place_random_tile()
        if not self._can_move():
            self.alive = False
            self._check_high_score()
        return pos

    def move(self, dx, dy):
        """Convenience: slide then spawn in one call (used when no animation is needed)."""
        moved = self.slide(dx, dy)
        if moved:
            self.spawn_and_check()
        return moved

    def _can_move(self):
        if self._empty_cells():
            return True
        for r in range(ROWS):
            for c in range(COLS):
                v = self.board[r][c]
                if c + 1 < COLS and self.board[r][c + 1] == v:
                    return True
                if r + 1 < ROWS and self.board[r + 1][c] == v:
                    return True
        return False

    def _check_high_score(self):
        if self.score > self.high_score:
            self.high_score = self.score
            access_setting("2048_high_score", self.score)
