#VERSION: 4
#DATE: 2026-11-04
import random
import time
from memory import access_setting

COLS = 11
ROWS = 10
MINES = 15

class Minesweeper:
    def __init__(self):
        self.best_time = access_setting("minesweeper_best_time") or 0
        random.seed(time.ticks_ms())
        self.reset()

    def reset(self):
        self.mines = set()
        self._counts = None
        self.revealed = set()
        self.flagged = set()
        self.alive = True
        self.won = False
        self.first_reveal = True
        self.exploded = None
        self.start_ms = None
        self.end_ms = None
        self.cursor = (COLS // 2, ROWS // 2)

    def adjacent_mines(self, c, r):
        if self._counts is None:
            return 0
        return self._counts[r * COLS + c]

    def _place_mines(self, avoid):
        cells = [(c, r) for r in range(ROWS) for c in range(COLS) if (c, r) != avoid]
        for i in range(len(cells) - 1, 0, -1):
            j = random.randint(0, i)
            cells[i], cells[j] = cells[j], cells[i]
        self.mines = set(cells[:MINES])
        del cells
        counts = bytearray(COLS * ROWS)
        for c, r in self.mines:
            for rr in range(max(0, r - 1), min(ROWS, r + 2)):
                for cc in range(max(0, c - 1), min(COLS, c + 2)):
                    if cc != c or rr != r:
                        counts[rr * COLS + cc] += 1
        self._counts = counts

    def move_cursor(self, dx, dy):
        c, r = self.cursor
        c = max(0, min(COLS - 1, c + dx))
        r = max(0, min(ROWS - 1, r + dy))
        self.cursor = (c, r)

    def toggle_flag(self):
        if not self.alive or self.won:
            return
        pos = self.cursor
        if pos in self.revealed:
            return
        if pos in self.flagged:
            self.flagged.discard(pos)
        else:
            self.flagged.add(pos)

    def reveal(self):
        if not self.alive or self.won:
            return False
        pos = self.cursor
        if pos in self.flagged or pos in self.revealed:
            return False

        if self.first_reveal:
            self._place_mines(pos)
            self.first_reveal = False
            self.start_ms = time.ticks_ms()

        if pos in self.mines:
            self.revealed.add(pos)
            self.exploded = pos
            self.alive = False
            self.end_ms = time.ticks_ms()
            return True

        self._flood_reveal(pos)
        self._check_win()
        return True

    def _flood_reveal(self, start):
        revealed = self.revealed
        flagged = self.flagged
        mines = self.mines
        counts = self._counts
        stack = [start]
        while stack:
            pos = stack.pop()
            if pos in revealed:
                continue
            revealed.add(pos)
            flagged.discard(pos)
            c, r = pos
            if counts[r * COLS + c] == 0:
                for rr in range(max(0, r - 1), min(ROWS, r + 2)):
                    for cc in range(max(0, c - 1), min(COLS, c + 2)):
                        n = (cc, rr)
                        if n not in revealed and n not in mines:
                            stack.append(n)

    def _check_win(self):
        if len(self.revealed) == COLS * ROWS - len(self.mines):
            self.won = True
            self.end_ms = time.ticks_ms()
            elapsed = self.elapsed_seconds()
            if self.best_time == 0 or elapsed < self.best_time:
                self.best_time = elapsed
                access_setting("minesweeper_best_time", self.best_time)

    def elapsed_seconds(self):
        if self.start_ms is None:
            return 0
        end = self.end_ms if self.end_ms is not None else time.ticks_ms()
        return time.ticks_diff(end, self.start_ms) // 1000

    def mines_remaining(self):
        total = len(self.mines) if self.mines else MINES
        return total - len(self.flagged)
