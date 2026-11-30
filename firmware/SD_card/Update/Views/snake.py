#VERSION: 4
#DATE: 2026-11-04
import time
import vga2_8x16
import vga2_16x32
from micropython import const
from Views.view import View
from i18n import t
from Game.snake import COLS, ROWS

_CELL     = const(8)
_GRID_Y   = const(44)
_BORDER   = const(4)
_ARENA_W  = const(320)
_ARENA_H  = const(144)
_PLAY_X   = const(4)
_PLAY_Y   = const(48)

class SnakeScreen(View):
    def __init__(self, display, snake, play_sound, poll):
        super().__init__(display)
        self.snake           = snake
        self.turbo           = False
        self.last_step       = time.ticks_ms()
        self.game_over_drawn = False
        self._bonus_blink_on = True
        self._play_sound     = play_sound
        self._poll           = poll
        self.celebrating     = False

        # Cache to avoid repeated dict + attribute lookups in the hot path
        self._tft  = display.tft
        self._bg   = self.cp.get("background")
        self._fg   = self.cp.get("foreground")
        self._acc  = self.cp.get("accent")
        self._lbl  = self.cp.get("label")
        self._hl   = self.cp.get("highlight")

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
        if not self.snake.alive:
            self._draw_game_over()
        if self.paused:
            self.draw_pause()

    def running(self):
        return self.snake.alive and not self.celebrating

    # ── Timing ───────────────────────────────────────────────────────────────

    def _interval(self):
        # Starts at 220 ms, -20 ms every 3 points, floor at 60 ms
        base = max(60, 220 - (self.snake.score // 3) * 20)
        return base >> 1 if self.turbo else base

    # ── Warning / controls screen ───────────────────────────────────────────

    def _draw_warning(self):
        tft = self._tft
        self.clear_view()

        # Warning message — two lines of 16x32
        for text, y in [(t("SNAKE_WARNING_L1"), 56), (t("SNAKE_WARNING_L2"), 94)]:
            tft.text(vga2_16x32, text, (320 - len(text) * 16) // 2, y, self._lbl, self._bg)

        # D-pad layout — 8x16, numbers positioned as a cross
        #       2
        #   4       6    turbo: 5
        #       8
        cy = 152
        tft.text(vga2_8x16, t("SNAKE_CONTROLS"),  12,  cy,      self._lbl, self._bg)
        tft.text(vga2_8x16, "2",                  144, cy - 16, self._lbl, self._bg)
        tft.text(vga2_8x16, "4",                  120, cy,      self._lbl, self._bg)
        tft.text(vga2_8x16, "6",                  168, cy,      self._lbl, self._bg)
        tft.text(vga2_8x16, "8",                  144, cy + 16, self._lbl, self._bg)
        tft.text(vga2_8x16, t("SNAKE_TURBO_KEY"), 204, cy,      self._lbl, self._bg)

        left = t("SNAKE_OK_PLAY")
        right = t("SNAKE_C_EXIT")
        tft.text(vga2_8x16, left, 40, 196, self._lbl, self._bg)
        tft.text(vga2_8x16, right, 320 - len(right) * 8 - 40, 196, self._lbl, self._bg)

    # ── Chrome: the static accent-block border around the arena ────────────────

    def _draw_chrome(self, delay=0):
        self.clear_view()
        self._draw_border(0, _GRID_Y, _ARENA_W, _ARENA_H, _BORDER, delay)

    def start(self, delay=4):
        self._draw_chrome(delay)
        self._draw_full()
        self.last_step = time.ticks_ms()

    # ── Arena ────────────────────────────────────────────────────────────────

    def _cell(self, col, row, color):
        self._tft.fill_rect(_PLAY_X + col * _CELL, _PLAY_Y + row * _CELL, _CELL, _CELL, color)

    def _pulse_snake(self):
        body = self.snake.body
        n = len(body)
        if not n:
            return
        delay = max(3, 480 // n)
        for i, (col, row) in enumerate(body):
            normal = self._fg if i == 0 else self._acc
            self._cell(col, row, self._fg)
            self._poll()
            time.sleep_ms(delay)
            self._cell(col, row, normal)

    def _draw_full(self):
        tft = self._tft
        tft.fill_rect(_PLAY_X, _PLAY_Y, COLS * _CELL, ROWS * _CELL, self._bg)

        for i, (col, row) in enumerate(self.snake.body):
            self._cell(col, row, self._fg if i == 0 else self._acc)

        self._cell(self.snake.food[0], self.snake.food[1], self._lbl)

        if self.snake.bonus is not None:
            self._cell(self.snake.bonus[0], self.snake.bonus[1], self._hl)

        self._draw_score()

    def _draw_score(self):
        tft = self._tft
        tft.fill_rect(0, 192, 320, 48, self._bg)
        score_text = t("SNAKE_SCORE", self.snake.score)
        tft.text(vga2_16x32, score_text, (320 - len(score_text) * 16) // 2, 192, self._lbl, self._bg)
        best_text  = t("SNAKE_BEST", self.snake.high_score)
        turbo_state = (t("SNAKE_ON") if self.turbo else t("SNAKE_OFF")).decode()
        turbo_text = t("SNAKE_TURBO", turbo_state)
        tft.text(vga2_8x16, best_text,  20, 224, self._lbl, self._bg)
        tft.text(vga2_8x16, turbo_text, 320 - len(turbo_text) * 8 - 20, 224, self._lbl, self._bg)

    def _draw_game_over(self):
        tft = self._tft
        w, h = 280, 90
        x = (320 - w) // 2
        y = _GRID_Y + (_ARENA_H - h) // 2
        tft.fill_rect(x, y, w, h, self._bg)
        self._draw_border(x, y, w, h)
        msg = t("SNAKE_GAME_OVER")
        tft.text(vga2_16x32, msg, (320 - len(msg) * 16) // 2, y + 10, self._lbl, self._bg)
        self._go_y = y
        if self.prompt_ready:
            self._draw_game_over_prompt()
        self._draw_score()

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

        if not self.snake.alive:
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

        old_tail  = self.snake.body[-1]
        old_high  = self.snake.high_score
        old_bonus = self.snake.bonus
        self.snake.step()

        if not self.snake.alive:
            self.prompt_ready = False
            self._draw_game_over()
            self.game_over_drawn = True
            score = self.snake.score
            if score > old_high:
                snd = "sd/Effects/Victory.wav"
            elif score == old_high - 1:
                snd = "sd/Effects/FAH.wav"
            else:
                snd = "sd/Effects/Lose.wav"
            self.play_locked(snd, self._show_prompt)
            return

        # Incremental redraw — only the cells that changed
        if not self.snake.grew:
            self._cell(old_tail[0], old_tail[1], self._bg)

        if len(self.snake.body) > 1:
            self._cell(self.snake.body[1][0], self.snake.body[1][1], self._acc)

        self._cell(self.snake.body[0][0], self.snake.body[0][1], self._fg)

        if self.snake.grew:
            self._cell(self.snake.food[0], self.snake.food[1], self._lbl)
            self._draw_score()
            self._play_sound("sd/Effects/PLOP.wav")

        if self.snake.bonus_eaten:
            self.celebrating = True
            self._play_sound("sd/Effects/Victory.wav")
            self._pulse_snake()
            self.celebrating = False
            self._draw_score()

        self._bonus_blink_on = not self._bonus_blink_on
        if self.snake.bonus is not None:
            color = self._hl if self._bonus_blink_on else self._bg
            self._cell(self.snake.bonus[0], self.snake.bonus[1], color)
        elif old_bonus is not None and old_bonus != self.snake.body[0]:
            self._cell(old_bonus[0], old_bonus[1], self._bg)
