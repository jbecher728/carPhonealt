#VERSION: 4
#DATE: 2026-11-04
import time
import vga2_8x16
import vga2_16x32
from micropython import const
from Views.view import View
from i18n import t
from Game.game2048 import COLS, ROWS

_TOP     = const(44)
_BORDER  = const(4)
_GAP     = const(2)
_CELL_W  = const(52)
_CELL_H  = const(44)

_GRID_W       = COLS * _CELL_W + (COLS - 1) * _GAP
_GRID_H       = ROWS * _CELL_H + (ROWS - 1) * _GAP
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

class Game2048Screen(View):
    def __init__(self, display, game, play_sound):
        super().__init__(display)
        self.game             = game
        self.game_over_drawn  = False
        self._play_sound      = play_sound

        self._tft = display.tft
        self._bg  = self.cp.get("background")
        self._fg  = self.cp.get("foreground")
        self._acc = self.cp.get("accent")
        self._lbl = self.cp.get("label")

        self.warning = True
        self._draw_warning()

    # ── Public redraw (called by check_lights after theme change) ─────────────

    def draw(self):
        self._bg  = self.cp.get("background")
        self._fg  = self.cp.get("foreground")
        self._acc = self.cp.get("accent")
        self._lbl = self.cp.get("label")
        if self.warning:
            self._draw_warning()
            return
        self._draw_chrome()
        self._draw_full()
        if not self.game.alive:
            self._draw_game_over()
        if self.paused:
            self.draw_pause()

    def running(self):
        return self.game.alive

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

    def _tile_xy(self, col, row):
        return _GRID_X + col * (_CELL_W + _GAP), _GRID_Y + row * (_CELL_H + _GAP)

    def _draw_tile(self, col, row, value):
        tft = self._tft
        x, y = self._tile_xy(col, row)
        if not value:
            tft.fill_rect(x, y, _CELL_W, _CELL_H, self._bg)
            return
        tft.fill_rect(x, y, _CELL_W, _CELL_H, self._acc)
        text = str(value)
        if value < 1000:
            font, gw, gh = vga2_16x32, 16, 32
        else:
            font, gw, gh = vga2_8x16, 8, 16
        tx = x + (_CELL_W - len(text) * gw) // 2
        ty = y + (_CELL_H - gh) // 2
        tft.text(font, text, tx, ty, self._lbl, self._acc)

    def _draw_grid(self):
        board = self.game.board
        for row in range(ROWS):
            for col in range(COLS):
                self._draw_tile(col, row, board[row][col])

    def _draw_panel(self):
        tft = self._tft
        x = _PANEL_X
        tft.fill_rect(x, _PANEL_Y, _PANEL_W, _PANEL_OUTER_H - 2 * _BORDER, self._bg)
        tft.text(vga2_8x16, t("LABEL_SCORE"), x, _PANEL_Y,      self._lbl, self._bg)
        tft.text(vga2_8x16, str(self.game.score).encode(), x, _PANEL_Y + 20, self._lbl, self._bg)
        tft.text(vga2_8x16, t("LABEL_BEST"),  x, _PANEL_Y + 50, self._lbl, self._bg)
        tft.text(vga2_8x16, str(self.game.high_score).encode(), x, _PANEL_Y + 70, self._lbl, self._bg)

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

    # ── Main update (called every loop tick) ──────────────────────────────────

    def update(self, datetime, time_format):
        self.display_time(datetime, time_format)

        if self.warning or self.paused:
            return

        if not self.game.alive and not self.game_over_drawn:
            self._draw_game_over()
            self.game_over_drawn = True

    # ── Action entry point (called from main.py's key handler) ────────────────

    def _flash_tile(self, col, row):
        x, y = self._tile_xy(col, row)
        self._tft.fill_rect(x, y, _CELL_W, _CELL_H, self._fg)
        time.sleep_ms(90)
        self._draw_tile(col, row, self.game.board[row][col])

    def move(self, dx, dy):
        old_high = self.game.high_score
        moved = self.game.slide(dx, dy)
        if not moved:
            return
        self._draw_grid()
        self._draw_panel()
        self._play_sound("sd/Effects/PLOP.wav")

        time.sleep_ms(150)

        pos = self.game.spawn_and_check()
        if pos is not None:
            self._flash_tile(pos[0], pos[1])

        if not self.game.alive:
            self.prompt_ready = False
            self._draw_game_over()
            self.game_over_drawn = True
            score = self.game.score
            snd = "sd/Effects/Victory.wav" if score > old_high else "sd/Effects/Lose.wav"
            self.play_locked(snd, self._show_prompt)
