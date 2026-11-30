#VERSION: 4
#DATE: 2026-11-04
from Views.view import View
import vga2_16x32
import vga2_16x16
import time

_SD_NAME_CHARS = 6

class SpeedDialScreen(View):
    def __init__(self, display):
        super().__init__(display)
        self.contacts = []
        self.rects = self.calculate_grid_3x3()

    def get_contact(self, key):
        return self.contacts.get(str(key))

    def draw(self, delay = 0):
            self.clear_view()
            for i in range(9):
                time.sleep_ms(delay)
                x, y, w, h = self.rects[i]
                key = str(i + 1)

                self.display.tft.fill_rect(x, y, w, h, self.cp.get("label"))

                padding = 3
                inner_x = x + padding
                inner_y = y + padding
                inner_w = w - (padding * 2)
                inner_h = h - (padding * 2)
                self.display.tft.fill_rect(inner_x, inner_y, inner_w, inner_h, self.cp.get("accent"))
                key_x = inner_x + (inner_w - 16) // 2
                self.display.tft.text(vga2_16x16, key, key_x, inner_y, self.cp.get("label"), self.cp.get("accent"))

                self._draw_contact_name(i, force=True)

    def _draw_contact_name(self, i, force=False):
        x, y, w, h = self.rects[i]
        key = str(i + 1)
        contact = self.get_contact(key)
        padding = 3
        inner_x = x + padding
        inner_y = y + padding
        inner_w = w - (padding * 2)

        value = contact[0] if contact else ""
        state_key = ("speeddial_name", key)
        window = self.scroll_text(state_key, value, _SD_NAME_CHARS, force=force)
        if window is None:
            return
        full = self._scroll_states[state_key]["text"]
        text = full if len(full) <= _SD_NAME_CHARS else window
        text_x = inner_x + (inner_w - len(text)*16) // 2
        text_y = inner_y + 16
        self.display.tft.text(vga2_16x32, text, text_x, text_y, self.cp.get("label"), self.cp.get("accent"))

    def update(self, datetime, time_format):
        self.display_time(datetime, time_format)
        for i in range(9):
            self._draw_contact_name(i)
