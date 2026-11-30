#VERSION: 4
#DATE: 2026-11-04
import time
import vga2_8x16
import vga2_16x32
from micropython import const
from Views.view import View
from i18n import t
from Game.minesweeper import COLS, ROWS

_TOP    = const(44)
_BORDER = const(4)
_CELL   = const(18)

_GRID_W       = COLS * _CELL
_GRID_H       = ROWS * _CELL
_GRID_OUTER_W = _GRID_W + 2 * _BORDER
_GRID_OUTER_H = _GRID_H + 2 * _BORDER
_GRID_OUTER_X = const(4)
_GRID_OUTER_Y = _TOP + (196 - _GRID_OUTER_H) // 2
_GRID_X       = _GRID_OUTER_X + _BORDER
_GRID_Y       = _GRID_OUTER_Y + _BORDER

_PANEL_OUTER_X = _GRID_OUTER_X + _GRID_OUTER_W + 4
_PANEL_OUTER_W = 320 - 4 - _PANEL_OUTER_X
_PANEL_OUTER_Y = _GRID_OUTER_Y
_PANEL_OUTER_H = _GRID_OUTER_H
_PANEL_X       = _PANEL_OUTER_X + _BORDER
_PANEL_Y       = _PANEL_OUTER_Y + _BORDER
_PANEL_W       = _PANEL_OUTER_W - 2 * _BORDER

class MinesweeperScreen(View):
    def __init__(self, display, game, play_sound):
        super().__init__(display)
        self.game            = game
        self.game_over_drawn = False
        self._play_sound     = play_sound
        self._last_elapsed   = -1

        self._tft = display.tft
        self._bg  = self.cp.get("background")
        self._fg  = self.cp.get("foreground")
        self._acc = self.cp.get("accent")
        self._lbl = self.cp.get("label")
        self._hl  = self.cp.get("highlight")

        self.warning = True
        self._draw_warning()

    # ── Public redraw (called by check_lights after theme change) ─────────────

    def draw(self):
        self._bg  = self.cp.get("background")
        self._fg  = self.cp.get("foreground")
        self._acc = self.cp.get("accent")
        self._lbl = self.cp.get("label")
        self._hl  = self.cp.get("highlight")
        if self.warning:
            self._draw_warning()
            return
        self._draw_chrome()
        self._draw_full()
        if not self.game.alive or self.game.won:
            self._draw_game_over()
        if self.paused:
            self.draw_pause()

    def running(self):
        return self.game.alive and not self.game.won

    def pause(self):
        self._pause_ms = time.ticks_ms()
        super().pause()

    def resume(self):
        game = self.game
        if game.start_ms is not None:
            game.start_ms = time.ticks_add(game.start_ms, time.ticks_diff(time.ticks_ms(), self._pause_ms))
        super().resume()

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
        tft.text(vga2_8x16, t("MINESWEEPER_DIG_KEY"),  210, cy - 8, self._lbl, self._bg)
        tft.text(vga2_8x16, t("MINESWEEPER_FLAG_KEY"), 210, cy + 8, self._lbl, self._bg)

        left = t("SNAKE_OK_PLAY")
        right = t("SNAKE_C_EXIT")
        tft.text(vga2_8x16, left, 40, 196, self._lbl, self._bg)
        tft.text(vga2_8x16, right, 320 - len(right) * 8 - 40, 196, self._lbl, self._bg)

    # ── Chrome: the static accent-block borders around each panel ──────────────

    def _draw_chrome(self, delay=0):
        self.clear_view()
        self._draw_border(_GRID_OUTER_X, _GRID_OUTER_Y, _GRID_OUTER_W, _GRID_OUTER_H, _BORDER, delay)
        self._draw_border(_PANEL_OUTER_X, _PANEL_OUTER_Y, _PANEL_OUTER_W, _PANEL_OUTER_H, _BORDER, delay)

    def start(self, delay=4):
        self._draw_chrome(delay)
        self._draw_full()

    # ── Grid ─────────────────────────────────────────────────────────────────

    def _cell_xy(self, c, r):
        return _GRID_X + c * _CELL, _GRID_Y + r * _CELL

    def _draw_cell(self, c, r):
        tft = self._tft
        x, y = self._cell_xy(c, r)
        pos = (c, r)
        game = self.game
        show_mines = not game.alive

        if pos in game.flagged:
            tft.fill_rect(x, y, _CELL, _CELL, self._hl)
        elif show_mines and pos in game.mines:
            tft.fill_rect(x, y, _CELL, _CELL, self._lbl)
        elif pos not in game.revealed:
            tft.fill_rect(x, y, _CELL, _CELL, self._acc)
        elif pos in game.mines:
            tft.fill_rect(x, y, _CELL, _CELL, self._lbl)
        else:
            tft.fill_rect(x, y, _CELL, _CELL, self._bg)
            n = game.adjacent_mines(c, r)
            if n:
                text = str(n)
                tx = x + (_CELL - 8) // 2
                ty = y + (_CELL - 16) // 2
                tft.text(vga2_8x16, text, tx, ty, self._lbl, self._bg)

    def _draw_cursor(self):
        c, r = self.game.cursor
        x, y = self._cell_xy(c, r)
        self._tft.rect(x, y, _CELL, _CELL, self._fg)

    def _draw_grid(self):
        for r in range(ROWS):
            for c in range(COLS):
                self._draw_cell(c, r)
        self._draw_cursor()

    # ── Side panel ───────────────────────────────────────────────────────────

    def _draw_time_value(self):
        tft = self._tft
        x = _PANEL_X
        tft.fill_rect(x, _PANEL_Y + 70, _PANEL_W, 16, self._bg)
        tft.text(vga2_8x16, str(self.game.elapsed_seconds()).encode(), x, _PANEL_Y + 70, self._lbl, self._bg)

    def _draw_panel(self):
        tft = self._tft
        x = _PANEL_X
        tft.fill_rect(x, _PANEL_Y, _PANEL_W, _PANEL_OUTER_H - 2 * _BORDER, self._bg)
        tft.text(vga2_8x16, t("LABEL_MINES"), x, _PANEL_Y, self._lbl, self._bg)
        tft.text(vga2_8x16, str(self.game.mines_remaining()).encode(), x, _PANEL_Y + 20, self._lbl, self._bg)
        tft.text(vga2_8x16, t("LABEL_TIME"), x, _PANEL_Y + 50, self._lbl, self._bg)
        tft.text(vga2_8x16, str(self.game.elapsed_seconds()).encode(), x, _PANEL_Y + 70, self._lbl, self._bg)
        tft.text(vga2_8x16, t("LABEL_BEST"), x, _PANEL_Y + 100, self._lbl, self._bg)
        best = str(self.game.best_time) if self.game.best_time else "--"
        tft.text(vga2_8x16, best.encode(), x, _PANEL_Y + 120, self._lbl, self._bg)
        self._last_elapsed = self.game.elapsed_seconds()

    def _draw_full(self):
        self._draw_grid()
        self._draw_panel()

    def _draw_game_over(self):
        tft = self._tft
        w, h = 280, 90
        x = (320 - w) // 2
        y = _TOP + (196 - h) // 2
        tft.fill_rect(x, y, w, h, self._bg)
        self._draw_border(x, y, w, h)
        msg = t("MINESWEEPER_WIN") if self.game.won else t("SNAKE_GAME_OVER")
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

    # ── Main update (called every loop tick) ──────────────────────────────────

    def update(self, datetime, time_format):
        self.display_time(datetime, time_format)

        if self.warning or self.paused:
            return

        if not self.game.alive or self.game.won:
            if not self.game_over_drawn:
                self._draw_game_over()
                self.game_over_drawn = True
            return

        elapsed = self.game.elapsed_seconds()
        if elapsed != self._last_elapsed:
            self._last_elapsed = elapsed
            self._draw_time_value()

    # ── Action entry points (called from main.py's key handler) ───────────────

    def move_cursor(self, dx, dy):
        old = self.game.cursor
        self.game.move_cursor(dx, dy)
        if self.game.cursor != old:
            self._draw_cell(old[0], old[1])
            self._draw_cursor()

    def reveal(self):
        if not self.game.reveal():
            return
        self._draw_grid()
        self._draw_panel()
        if not self.game.alive:
            self.prompt_ready = False
            self._draw_game_over()
            self.game_over_drawn = True
            self.play_locked("sd/Effects/Lose.wav", self._show_prompt)
        elif self.game.won:
            self.prompt_ready = False
            self._draw_game_over()
            self.game_over_drawn = True
            self.play_locked("sd/Effects/Victory.wav", self._show_prompt)
        else:
            self._play_sound("sd/Effects/PLOP.wav")

    def toggle_flag(self):
        self.game.toggle_flag()
        c, r = self.game.cursor
        self._draw_cell(c, r)
        self._draw_cursor()
        self._draw_panel()
