#VERSION: 4-CELL
#DATE: 2026-11-28
from Views.view import View
from memory import access_setting
from i18n import t
from cp437 import to_cp437
from translations import LANGUAGES, LANGUAGE_NAMES
import vga2_16x32
import time

class SettingsScreen(View):
    def __init__(self, display):
        super().__init__(display)
        self.display = display
        customization = access_setting("customization") or "80s"
        fourth_theme = "Arcade" if customization == "Arcade" else "Custom"
        self.settings = [
            ["THEME", ["OEM", "Sport", "Turbo", fourth_theme]],
            ["BLUETOOTH", ["BT_DOWNLOAD_PB", "BT_DISCONNECT", "BT_DELETE_PAIRED", "BT_LOUDSPEAKER_MODE"]],
            ["CELLULAR", ["CELL_LINE", "CELL_INFO"]],  # CELL
            ["TIME", ["TIME_SET", "TIME_FORMAT"]],
            ["LANGUAGE", LANGUAGES],
            ["GENERAL", ["GEN_SPLASHSCREEN", "GEN_BRIGHTNESS", "GEN_AUTO_OFF", "GEN_SPEECH", "GEN_UPDATE"]],
        ]
        self.rects = self.calculate_4_rects()
        self.level = 0          # 0 = main, 1 = submenu
        self.index = 0           # first visible row into the current level's key list
        self.main_sel = 0
        self.cursor_i = 0
        self.set_time = False #UGLY
        self.set_brightness = False
        self.set_splash_text = False
        self.set_auto_off = False
        self.set_custom_color = False
        self.custom_slot_i = 0
        self.custom_channel = 0
        self.custom_hex = False
        self.custom_digits = []
        self.blink_ms = time.ticks_ms()
        self.cursor_blink = False
        self.parameter_cursor_i = 0
        self.draw_after_clear = self.draw
        self.draw(60)


    def _current_keys(self):
        if self.level == 0:
            return [s[0] for s in self.settings]
        return self.settings[self.main_sel][1]

    def _label_for(self, key):
        section = self.settings[self.main_sel][0] if self.level == 1 else None
        if section == "THEME":
            return key
        if section == "LANGUAGE":
            return to_cp437(LANGUAGE_NAMES.get(key, key))
        return t(key)

    def _items(self):
        keys = self._current_keys()[self.index:self.index + 4]
        return [self._label_for(k) for k in keys]

    def draw(self, delay=0, skip_i=None):
        items = self._items()
        count = len(self._current_keys())
        last_row = len(self.rects) - 1
        for i, (x, y, w, h) in enumerate(self.rects):
            if i == skip_i:
                continue
            is_cursor = (i == self.cursor_i)
            bg = self.cp.get("label") if is_cursor else self.cp.get("accent")
            fg = self.cp.get("accent") if is_cursor else self.cp.get("label")
            self.display.tft.fill_rect(x, y, w, h, bg)

            text = items[i] if i < len(items) else ""
            text = text[:24]
            th = 32
            tx = x + 12
            ty = y + (h - th) // 2
            self.display.tft.text(vga2_16x32, text, tx, ty, fg, bg)

            if i == 0 and self.index > 0:
                self._draw_chevron(x + w - 10, y + 10, True, fg, bg)
            if i == last_row and self.index + 4 < count:
                self._draw_chevron(x + w - 10, y + h - 10, False, fg, bg)

            if delay:
                time.sleep_ms(delay)

        if self.set_splash_text or self.set_auto_off or self.custom_hex:
            self.draw_input(True)

    def move_cursor(self, direction):
        count = len(self._current_keys())
        if count == 0:
            return
        visible = min(4, count - self.index)
        if direction < 0:
            if self.cursor_i > 0:
                self.cursor_i -= 1
            elif self.index > 0:
                self.index -= 1
        else:
            if self.cursor_i < visible - 1:
                self.cursor_i += 1
            elif self.index + 4 < count:
                self.index += 1
        self.draw()

    def enter_selection(self):
        if self.level == 0:
            self.level = 1
            self.main_sel = self.index + self.cursor_i
            self.index = 0
            self.cursor_i = 0
            self.draw()
            return False
        else:
            section = self.settings[self.main_sel][0]
            item = self.settings[self.main_sel][1][self.index + self.cursor_i]
            return [section, item]

    def go_back(self):
        if self.level == 1:
            self.level = 0
            count = len(self.settings)
            self.index = max(0, min(self.main_sel, count - 4))
            self.cursor_i = self.main_sel - self.index
            self.draw()
            return True
        return False


    def update(self, datetime, time_format):
        if self.set_time:
            now = time.ticks_ms()
            if time.ticks_diff(now, self.blink_ms) > 400:
                self.cursor_blink = not self.cursor_blink
                self.blink_ms = now
            self.display_time(datetime, time_format, self.parameter_cursor_i, self.cursor_blink)
        else:
            self.display_time(datetime, time_format)

        if self.set_splash_text or self.set_auto_off:
            now = time.ticks_ms()
            if time.ticks_diff(now, self.blink_ms) >= 400:
                self.blink_ms = now
                self.cursor_blink = not self.cursor_blink
                if not self.message_bar_active:
                    self.draw_input()