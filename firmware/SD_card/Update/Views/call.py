#VERSION: 4
#DATE: 2026-11-04
import sys
import time
from Views.view import View
import vga2_16x32
from machine import Timer
try:
    from Views.Icons import phone_icon
except MemoryError:
    phone_icon = None
    sys.modules.pop('Views.Icons.phone_icon', None)

# Layout
PAD         = 5                 
BG_X        = PAD
BG_Y        = 50
BG_W        = 320 - PAD * 2
BG_H        = 240 - BG_Y - 50
INNER_X     = BG_X + 8
INNER_W     = BG_W - 16
CENTER_X    = 320 // 2

ICON_W      = 60
ICON_H      = 65
ICON_X      = CENTER_X - ICON_W // 2
ICON_Y      = BG_Y + 2
NAME_Y      = ICON_Y + ICON_H + 2
TIMER_Y     = NAME_Y + 37

NAME_CHARS  = 12

class CallScreen(View):
    def __init__(self, display):
        super().__init__(display)
        self.start_time = None
        self.contact = None
        self.last_second = -1
        self.draw()

    def draw(self):
        tft = self.display.tft
        tft.fill_rect(BG_X, BG_Y, BG_W, BG_H, self.cp.get("accent"))
        if phone_icon:
            try:
                self.display.show_bitmap(phone_icon, ICON_X, ICON_Y, self.cp, "label", "accent")
            except MemoryError:
                pass
        if self.contact is not None:
            self.render_contact()
        self.render_timer("--:--")

    def render_contact(self, force=False):
        if self.contact is None:
            return
        window = self.scroll_text("call_contact", self.contact, NAME_CHARS, force=force)
        if window is None:
            return
        full = self._scroll_states["call_contact"]["text"]
        text = full if len(full) <= NAME_CHARS else window
        text_w = len(text) * 16
        x = CENTER_X - text_w // 2
        self.display.tft.text(vga2_16x32, text, x, NAME_Y, self.cp.get("label"), self.cp.get("accent"))

    def render_timer(self, text):
        text_w = len(text) * 16
        x = CENTER_X - text_w // 2
        self.display.tft.fill_rect(BG_X, TIMER_Y, BG_W, 34, self.cp.get("accent"))
        self.display.tft.text(vga2_16x32, text, x, TIMER_Y, self.cp.get("label"), self.cp.get("accent"))

    def display_contact(self, contact):
        self.contact = contact
        self.display.tft.fill_rect(BG_X, NAME_Y, BG_W, 32, self.cp.get("accent"))
        self.render_contact(force=True)

    def start_elapsed_timer(self):
        self.start_time = time.ticks_ms()
        self.last_second = -1

    def display_elapsed_time(self):
        if self.start_time is None:
            return
        s = time.ticks_diff(time.ticks_ms(), self.start_time) // 1000
        if s == self.last_second:
            return  # Update only once per second
        self.last_second = s
        self.render_timer("{:02d}:{:02d}".format(s // 60, s % 60))

    def update(self, datetime, time_format):
        self.display_time(datetime, time_format)
        self.display_elapsed_time()
        self.render_contact()
