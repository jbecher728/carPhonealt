#VERSION: 4
#DATE: 2026-11-04
from Views.view import View
from i18n import t
import vga2_16x32
import vga2_8x16
import time

_PB_NAME_CHARS = 18
_CALL_NAME_CHARS = 13
_CALL_ARROW_X = 230
_CALL_INFO_RIGHT = 296
_MSG_BAR_Y = 240 - 50

class PhoneBookScreen(View):
    def __init__(self, display):
        super().__init__(display)
        self.display = display
        self.contacts = []
        self.index = 0 # index of the first visible contact
        self.has_more = False # whether more contacts exist below the visible window
        self.cursor_i = 0
        self.parameter_cursor_i = 0
        self.rects = self.calculate_4_rects()
        self.confirm_calling = False
        self.draw_after_clear = self.draw
        self.in_app = False
        self.calls = False
        self.time_format = "24h"
        
    def draw(self, delay=0, hide_last=False, only_cursor=False):
        last_idx = len(self.rects) - 1
        last_content_row = 2 if self.input_buf else last_idx
        cursor = self.cursor_i
        for i, (x, y, w, h) in enumerate(self.rects):
            if only_cursor and i != cursor:
                self.display.tft.fill_rect(x, y, w, h, self.cp.get("accent"))
                continue
            if (not only_cursor) and hide_last and i == last_idx:
                self.display.tft.fill_rect(x, y, w, h, self.cp.get("accent"))
                continue

            is_cursor = (i == cursor)
            bg = self.cp.get("label") if is_cursor else self.cp.get("accent")
            fg = self.cp.get("accent") if is_cursor else self.cp.get("label")
            self.display.tft.fill_rect(x, y, w, h, bg)

            self._draw_name(i, force=True)
            if self.calls and i < len(self.contacts) and len(self.contacts[i]) > 2:
                self._draw_call_info(self.contacts[i], y, h, fg, bg)

            if not self.in_app:
                if i == 0 and self.index > 0:
                    self._draw_chevron(x + w - 10, y + 10, True, fg, bg)
                if i == last_content_row and self.has_more:
                    self._draw_chevron(x + w - 10, y + h - 10, False, fg, bg)

            if delay:
                time.sleep_ms(delay)
        if self.input_buf != []:
            self.draw_input(True)

    def _draw_name(self, i, force=False):
        if i >= len(self.rects):
            return
        x, y, w, h = self.rects[i]
        if not force and self.message_bar_active and y + h > _MSG_BAR_Y:
            return
        is_cursor = (i == self.cursor_i)
        bg = self.cp.get("label") if is_cursor else self.cp.get("accent")
        fg = self.cp.get("accent") if is_cursor else self.cp.get("label")

        value = ""
        if 0 <= i < len(self.contacts):
            number = self.contacts[i][1]
            raw = self.contacts[i][0]
            value = t("APPLICATIONS") if number == "applications" else raw

        chars = _CALL_NAME_CHARS if self.calls else _PB_NAME_CHARS
        window = self.scroll_text(("phonebook_name", i), value, chars, force=force)
        if window is None:
            return
        th = 32
        tx = x + 12
        ty = y + (h - th) // 2
        self.display.tft.text(vga2_16x32, window, tx, ty, fg, bg)

    def _draw_call_info(self, call, y, h, fg, bg):
        tft = self.display.tft
        stamp = call[2]
        if len(stamp) >= 13:
            date = stamp[6:8] + "/" + stamp[4:6]
            hour = int(stamp[9:11])
            if self.time_format == "12h":
                clock = "{}:{}{}".format(hour % 12 or 12, stamp[11:13], "A" if hour < 12 else "P")
            else:
                clock = stamp[9:11] + ":" + stamp[11:13]
            top = y + (h - 32) // 2
            tft.text(vga2_8x16, clock, _CALL_INFO_RIGHT - len(clock) * 8, top, fg, bg)
            tft.text(vga2_8x16, date, _CALL_INFO_RIGHT - len(date) * 8, top + 16, fg, bg)
        ax = _CALL_ARROW_X
        ay = y + (h - 12) // 2
        tft.line(ax, ay + 11, ax + 11, ay, fg)
        tft.line(ax + 1, ay + 11, ax + 11, ay + 1, fg)
        if call[3] == "3":
            tft.fill_rect(ax + 5, ay, 7, 2, fg)
            tft.fill_rect(ax + 10, ay, 2, 7, fg)
        else:
            tft.fill_rect(ax, ay + 10, 7, 2, fg)
            tft.fill_rect(ax, ay + 5, 2, 7, fg)

    def get_number(self):
        if not (0 <= self.cursor_i < len(self.contacts)):
            return "no match"
        number = self.contacts[self.cursor_i][1]
        return number

    def get_name(self):
        if not (0 <= self.cursor_i < len(self.contacts)):
            return ""
        name = self.contacts[self.cursor_i][0]
        return name


    def stop_cursor(self):
        """Erase the search bar and stop blinking — call this after dialing."""
        self.input_buf = []
        self.cursor_blink = False
        x, y, w, h = self.rects[-1]
        self.display.tft.fill_rect(x, y, w, h, self.cp.get("accent"))

    def update(self, datetime, time_format):
        self.display_time(datetime, time_format)
        last_row = len(self.rects) - 1 if not self.input_buf else len(self.rects) - 2
        for i in range(last_row + 1):
            self._draw_name(i)
        if not self.input_buf:
            return
        now = time.ticks_ms()
        if time.ticks_diff(now, self.blink_ms) >= 400 and time.ticks_diff(self.stop_blinking, now) > 0:
            self.blink_ms = now
            self.cursor_blink = not self.cursor_blink
            self.draw_input()
        



