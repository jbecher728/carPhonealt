#VERSION: 4
#DATE: 2026-11-04
import time
import vga2_8x16
import vga2_16x32
from micropython import const
from Views.view import View
from i18n import t
from Game.tetris import COLS, ROWS, SHAPES

_GRID_Y  = const(44)
_BORDER  = const(4)
_GAP     = const(4)
_CELL    = const(11)

_PF_W = COLS * _CELL
_PF_H = ROWS * _CELL
_PF_OUTER_W = _PF_W + 2 * _BORDER
_PF_OUTER_H = _PF_H + 2 * _BORDER
_PF_OUTER_Y = _GRID_Y + (196 - _PF_OUTER_H) // 2
_PF_OUTER_X = (320 - _PF_OUTER_W) // 2
_PF_X = _PF_OUTER_X + _BORDER
_PF_Y = _PF_OUTER_Y + _BORDER

_SIDE_OUTER_Y = _PF_OUTER_Y
_SIDE_OUTER_H = _PF_OUTER_H

_LEFT_OUTER_X = 4
_LEFT_OUTER_W = _PF_OUTER_X - _GAP - _LEFT_OUTER_X
_LEFT_X = _LEFT_OUTER_X + _BORDER
_LEFT_Y = _SIDE_OUTER_Y + _BORDER
_LEFT_W = _LEFT_OUTER_W - 2 * _BORDER

_RIGHT_OUTER_X = _PF_OUTER_X + _PF_OUTER_W + _GAP
_RIGHT_OUTER_W = 320 - 4 - _RIGHT_OUTER_X
_RIGHT_X = _RIGHT_OUTER_X + _BORDER
_RIGHT_Y = _SIDE_OUTER_Y + _BORDER
_RIGHT_W = _RIGHT_OUTER_W - 2 * _BORDER

_PIECE_RGB = [
    (0, 240, 240),
    (240, 240, 0),
    (160, 0, 240),
    (0, 200, 0),
    (220, 0, 0),
    (0, 90, 240),
    (240, 140, 0),
]

class TetrisScreen(View):
    def __init__(self, display, tetris, play_sound):
        super().__init__(display)
        self.tetris          = tetris
        self.last_step       = time.ticks_ms()
        self.game_over_drawn = False
        self._play_sound     = play_sound

        self._tft  = display.tft
        self._bg   = self.cp.get("background")
        self._fg   = self.cp.get("foreground")
        self._acc  = self.cp.get("accent")
        self._lbl  = self.cp.get("label")
        self._piece_colors = self.pick_colors(_PIECE_RGB)

        self._last_cells = set()
        self._last_ghost = set()

        self.warning = True
        self._draw_warning()

    # ── Public redraw (called by check_lights after theme change) ─────────────

    def draw(self):
        self._bg  = self.cp.get("background")
        self._fg  = self.cp.get("foreground")
        self._acc = self.cp.get("accent")
        self._lbl = self.cp.get("label")
        self._piece_colors = self.pick_colors(_PIECE_RGB)
        if self.warning:
            self._draw_warning()
            return
        self._draw_chrome()
        self._draw_full()
        if not self.tetris.alive:
            self._draw_game_over()
        if self.paused:
            self.draw_pause()

    def running(self):
        return self.tetris.alive

    # ── Timing ───────────────────────────────────────────────────────────────

    def _interval(self):
        return max(100, 700 - (self.tetris.level - 1) * 60)

    # ── Warning / controls screen ───────────────────────────────────────────

    def _draw_warning(self):
        tft = self._tft
        self.clear_view()

        for text, y in [(t("SNAKE_WARNING_L1"), 56), (t("SNAKE_WARNING_L2"), 94)]:
            tft.text(vga2_16x32, text, (320 - len(text) * 16) // 2, y, self._lbl, self._bg)

        cy = 152
        tft.text(vga2_8x16, t("SNAKE_CONTROLS"), 12, cy, self._lbl, self._bg)
        tft.text(vga2_8x16, "2", 144, cy - 16, self._lbl, self._bg)
        tft.text(vga2_8x16, "4", 120, cy,      self._lbl, self._bg)
        tft.text(vga2_8x16, "6", 168, cy,      self._lbl, self._bg)
        tft.text(vga2_8x16, "8", 144, cy + 16, self._lbl, self._bg)
        tft.text(vga2_8x16, t("TETRIS_ROTATE_KEY"), 210, cy - 16, self._lbl, self._bg)
        tft.text(vga2_8x16, t("TETRIS_DROP_KEY"),   210, cy,      self._lbl, self._bg)
        tft.text(vga2_8x16, t("TETRIS_FALL_KEY"),   210, cy + 16, self._lbl, self._bg)

        left = t("SNAKE_OK_PLAY")
        right = t("SNAKE_C_EXIT")
        tft.text(vga2_8x16, left, 40, 196, self._lbl, self._bg)
        tft.text(vga2_8x16, right, 320 - len(right) * 8 - 40, 196, self._lbl, self._bg)

    # ── Chrome: the static accent-block borders around each panel ──────────────

    def _draw_chrome(self, delay=0):
        self.clear_view()
        self._draw_border(_LEFT_OUTER_X, _SIDE_OUTER_Y, _LEFT_OUTER_W, _SIDE_OUTER_H, _BORDER, delay)
        self._draw_border(_PF_OUTER_X, _PF_OUTER_Y, _PF_OUTER_W, _PF_OUTER_H, _BORDER, delay)
        self._draw_border(_RIGHT_OUTER_X, _SIDE_OUTER_Y, _RIGHT_OUTER_W, _SIDE_OUTER_H, _BORDER, delay)

    # ── Playfield ────────────────────────────────────────────────────────────

    def _cell_xy(self, col, row):
        return _PF_X + col * _CELL, _PF_Y + row * _CELL

    def _fill_cell(self, col, row, color):
        x, y = self._cell_xy(col, row)
        self._tft.fill_rect(x, y, _CELL, _CELL, color)

    def _outline_cell(self, col, row, color):
        x, y = self._cell_xy(col, row)
        self._tft.rect(x, y, _CELL, _CELL, color)

    def _piece_cells(self):
        c = self.tetris.current
        return {(c["x"] + cx, c["y"] + cy) for cx, cy in self.tetris.cells(c["id"], c["rot"])}

    def _ghost_cells(self):
        c = self.tetris.current
        gy = self.tetris.ghost_y()
        return {(c["x"] + cx, gy + cy) for cx, cy in self.tetris.cells(c["id"], c["rot"])}

    def _draw_playfield(self):
        tft = self._tft
        tft.fill_rect(_PF_X, _PF_Y, _PF_W, _PF_H, self._bg)
        board = self.tetris.board
        for row in range(ROWS):
            for col in range(COLS):
                value = board[row][col]
                if value:
                    self._fill_cell(col, row, self._piece_colors[value - 1])

        ghost = self._ghost_cells()
        for col, row in ghost:
            if 0 <= row < ROWS:
                self._outline_cell(col, row, self._lbl)

        piece_color = self._piece_colors[self.tetris.current["id"]]
        piece = self._piece_cells()
        for col, row in piece:
            if 0 <= row < ROWS:
                self._fill_cell(col, row, piece_color)

        self._last_cells = piece
        self._last_ghost = ghost

    def _redraw_piece(self):
        new_piece = self._piece_cells()
        new_ghost = self._ghost_cells()

        stale = (self._last_cells | self._last_ghost) - new_piece - new_ghost
        for col, row in stale:
            if 0 <= row < ROWS:
                self._fill_cell(col, row, self._bg)

        for col, row in new_ghost:
            if 0 <= row < ROWS:
                self._outline_cell(col, row, self._lbl)

        piece_color = self._piece_colors[self.tetris.current["id"]]
        for col, row in new_piece:
            if 0 <= row < ROWS:
                self._fill_cell(col, row, piece_color)

        self._last_cells = new_piece
        self._last_ghost = new_ghost

    # ── Side panels ──────────────────────────────────────────────────────────

    def _draw_stats(self):
        tft = self._tft
        tft.fill_rect(_LEFT_X, _LEFT_Y, _LEFT_W, _SIDE_OUTER_H - 2 * _BORDER, self._bg)
        tft.text(vga2_8x16, t("TETRIS_STATS"), _LEFT_X, _LEFT_Y, self._lbl, self._bg)
        row_y = _LEFT_Y + 20
        for i in range(7):
            tft.fill_rect(_LEFT_X, row_y, 12, 12, self._piece_colors[i])
            count = "{:03d}".format(self.tetris.piece_counts[i])
            tft.text(vga2_8x16, count, _LEFT_X + 18, row_y - 2, self._lbl, self._bg)
            row_y += 22

    def _draw_score_panel(self):
        tft = self._tft
        x = _RIGHT_X
        tft.fill_rect(x, _RIGHT_Y, _RIGHT_W, _SIDE_OUTER_H - 2 * _BORDER, self._bg)
        tft.text(vga2_8x16, t("SNAKE_SCORE", self.tetris.score),     x, _RIGHT_Y,      self._lbl, self._bg)
        tft.text(vga2_8x16, t("TETRIS_LEVEL", self.tetris.level),    x, _RIGHT_Y + 20, self._lbl, self._bg)
        tft.text(vga2_8x16, t("TETRIS_LINES", self.tetris.lines),    x, _RIGHT_Y + 40, self._lbl, self._bg)
        tft.text(vga2_8x16, t("SNAKE_BEST", self.tetris.high_score), x, _RIGHT_Y + 60, self._lbl, self._bg)

        tft.text(vga2_8x16, t("TETRIS_NEXT"), x, _RIGHT_Y + 88, self._lbl, self._bg)
        box = 44
        box_x = x + (_RIGHT_W - box) // 2
        box_y = _RIGHT_Y + 106
        tft.rect(box_x, box_y, box, box, self._lbl)
        next_color = self._piece_colors[self.tetris.next_piece]
        for cx, cy in SHAPES[self.tetris.next_piece][0]:
            tft.fill_rect(box_x + 4 + cx * 10, box_y + 4 + cy * 10, 10, 10, next_color)

    def _draw_full(self):
        self._draw_playfield()
        self._draw_stats()
        self._draw_score_panel()

    def _draw_game_over(self):
        tft = self._tft
        w, h = 280, 90
        x = (320 - w) // 2
        y = (240 - h) // 2 + 2
        tft.fill_rect(x, y, w, h, self._bg)
        self._draw_border(x, y, w, h)
        msg = t("SNAKE_GAME_OVER")
        tft.text(vga2_16x32, msg, (320 - len(msg) * 16) // 2, y + 10, self._lbl, self._bg)
        self._go_y = y
        if self.prompt_ready:
            self._draw_game_over_prompt()

    def _draw_game_over_prompt(self):
        sub = t("SNAKE_RESTART")
        self._tft.text(vga2_8x16, sub, (320 - len(sub) * 8) // 2, self._go_y + 54, self._lbl, self._bg)

    def _show_prompt(self):
        self.prompt_ready = True
        self._draw_game_over_prompt()

    # ── Action entry points (called from main.py's key handler) ───────────────

    def start(self, delay=4):
        self._draw_chrome(delay)
        self._draw_full()
        self.last_step = time.ticks_ms()

    def hard_drop(self):
        old_high = self.tetris.high_score
        self.tetris.hard_drop()
        self._after_step(True, old_high)

    def _after_step(self, locked, old_high):
        if locked:
            self._draw_full()
        else:
            self._redraw_piece()

        if not self.tetris.alive:
            self.prompt_ready = False
            self._draw_game_over()
            self.game_over_drawn = True
            score = self.tetris.score
            if score > old_high:
                snd = "sd/Effects/Victory.wav"
            elif old_high and score >= old_high - 1:
                snd = "sd/Effects/FAH.wav"
            else:
                snd = "sd/Effects/Lose.wav"
            self.play_locked(snd, self._show_prompt)
            return

        if locked:
            cleared = self.tetris.last_cleared
            if cleared == 4:
                self._play_sound("sd/Effects/Victory.wav")
            elif cleared:
                self._play_sound("sd/Effects/PLOP.wav")

    # ── Main update (called every loop tick) ──────────────────────────────────

    def update(self, datetime, time_format):
        self.display_time(datetime, time_format)

        if self.warning or self.paused:
            return

        if not self.tetris.alive:
            if not self.game_over_drawn:
                self._draw_game_over()
                self.game_over_drawn = True
            return

        now      = time.ticks_ms()
        interval = self._interval()
        elapsed  = time.ticks_diff(now, self.last_step)
        if elapsed < interval:
            return
        self.last_step = now if elapsed >= interval * 2 else self.last_step + interval

        old_high = self.tetris.high_score
        locked = self.tetris.step()
        self._after_step(locked, old_high)
