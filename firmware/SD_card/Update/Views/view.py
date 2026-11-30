#VERSION: 4
#DATE: 2026-11-04
import st7789
from Views.Icons import bluetooth_icon
from i18n import t
from cp437 import to_cp437
import vga2_16x32, vga2_16x16, vga2_8x16
import time
from machine import Timer

_CLASH_THRESHOLD = 90

def _color_dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])

"""
HEADER
------
VIEW
------
MESSAGE BAR
"""
class View:
    def __init__(self, display):
        self.display = display
        self.cp = display.cp
        self.clear_view()
        self.message_bar_timer = Timer()
        self.signal_strength = 0
        self.battery_level = 0
        self.bt_status = False
        self.draw_after_clear = lambda: None
        self.input_buf = []
        self.cursor_blink = True
        self.blink_ms = time.ticks_ms()
        self.stop_blinking = time.ticks_ms()
        self.max_input_len = 24
        self.lowercase = False
        self.input_rect_index = -1
        self.message_bar_active = False
        self.input_locked = False
        self.prompt_ready = True
        self.paused = False
        self._scroll_states = {}
        self._shown_dt = None

    def play_locked(self, path, done=None):
        self.input_locked = True
        try:
            self._play_sound(path)
        finally:
            self.input_locked = False
        if done:
            done()

    def write_char(self, ch, replace_last=False):
        if replace_last and self.input_buf:
            self.input_buf[-1] = ch
        else:
            if len(self.input_buf) >= self.max_input_len:
                return
            self.input_buf.append(ch)
        self.cursor_blink = True
        self.blink_ms = time.ticks_ms()
        self.draw_input(True)

    def backspace(self):
        if self.input_buf == []:
            return
        self.input_buf.pop()
        self.cursor_blink = True
        self.blink_ms = time.ticks_ms()
        self.draw_input(True)

    def get_query(self):
        return "".join(self.input_buf)

    def draw_input(self, render_bg=False):
        x, y, w, h = self.rects[self.input_rect_index]
        bg = self.cp.get("label")
        fg = self.cp.get("accent")
        pad = 5
        ix, iy = x + pad, y + pad
        iw, ih = w - 2*pad, h - 2*pad
        if render_bg:
            self.display.tft.fill_rect(x, y, w, h, bg)
            self.display.tft.fill_rect(ix, iy, iw, ih, fg)

        glyph_w, glyph_h = 16, 32
        text = self.get_query()
        text_w = len(text) * glyph_w
        tx = ix + max((iw - text_w) // 2, 4)
        ty = iy + (ih - glyph_h) // 2

        for idx, ch in enumerate(text):
            cx = tx + idx * glyph_w
            cf, cb = bg, fg
            if idx == len(text) - 1 and self.cursor_blink:
                cf, cb = fg, bg
            self.display.tft.text(vga2_16x32, ch, cx, ty, cf, cb)
        
    def init_background(self):
        self.display.tft.fill(self.cp.get("background"))
        self.display.turn_on()
        self.display.tft.fill_rect(0,40, 320, 4, self.cp.get("label"))

    def re_render(self, battery_level, signal_strength, bt_status):
        self.init_background()
        self.display_battery(battery_level)
        self.display_signal(signal_strength)
        self.display_bt_status(bt_status)
        
    def clear_view(self):
        self.display.tft.fill_rect(0, 44, 320, 240 - 44, self.cp.get("background"))
    
    def display_time(self, dt, format="24h", blink_digit_idx=None, blink_on=True):
        if blink_digit_idx is None:
            if dt is self._shown_dt:
                return
            self._shown_dt = dt
        dot = " " if dt[6] % 2 else ":"
        hour, minute = dt[4], dt[5]

        if format == "12h":
            suffix = (t("TIME_AM") if hour < 12 else t("TIME_PM")).decode()
            hour = hour % 12 or 12
            time_str = "{:02d}{}{:02d}{}".format(hour, dot, minute, suffix)
        else:
            time_str = "{:02d}{}{:02d}".format(hour, dot, minute)

        glyph_w = 16
        text_width = len(time_str) * glyph_w
        x = (320 - text_width) // 2
        y = 5
        fg = self.cp.get("label")
        bg = self.cp.get("background")

        if blink_digit_idx is None:
            self.display.tft.text(vga2_16x32, time_str, x, y, fg, bg)
            return

        fg_inv, bg_inv = bg, fg
        digit_i = 0
        for i, ch in enumerate(time_str):
            cx = x + i * glyph_w
            if ch.isdigit():
                if blink_on and digit_i == blink_digit_idx:
                    self.display.tft.text(vga2_16x32, ch, cx, y, fg_inv, bg_inv)
                else:
                    self.display.tft.text(vga2_16x32, ch, cx, y, fg, bg)
                digit_i += 1
            else:
                self.display.tft.text(vga2_16x32, ch, cx, y, fg, bg)
        
    def scroll_text(self, state_key, value, chars, step_ms=400, gap=b"  ", force=False):
        """Generic marquee window for text that may be longer than the space
        available (track title/artist, contact name, ...). Returns the CP437
        bytes window to draw, or None if nothing changed and no redraw is due.
        value may be a plain str (converted via to_cp437) or already-CP437 bytes.
        Pass force=True when the caller just wiped the pixels behind the text
        (e.g. after a fill_rect) and needs the window redrawn even if unchanged."""
        now = time.ticks_ms()
        st = self._scroll_states.get(state_key)
        if st is None or st["name"] != value:
            if isinstance(value, bytes):
                text = value
            else:
                text = to_cp437(str(value) if value else "")
            st = {"name": value, "text": text, "offset": 0, "last": now, "dirty": True}
            self._scroll_states[state_key] = st
            force = True
        text = st["text"]
        scrolling = len(text) > chars
        if scrolling and time.ticks_diff(now, st["last"]) >= step_ms:
            st["last"] = now
            st["offset"] = (st["offset"] + 1) % (len(text) + len(gap))
            st["dirty"] = True
        if not (st["dirty"] or force):
            return None
        st["dirty"] = False
        if scrolling:
            loop = text + gap
            return (loop + loop)[st["offset"]:st["offset"] + chars]
        return text + b" " * (chars - len(text))

    def display_signal(self, strength):
        x = 7
        y = 10
        bar_width = 6
        bar_spacing = 3
        max_height = 22
        strength = max(0, min(strength, 4)) 
        fg = self.cp.get("label")
        bg = self.cp.get("accent")
        
        for i in range(4):
            height = max_height * (i + 1) // 4
            bar_x = x + i * (bar_width + bar_spacing)
            bar_y = y + max_height - height
            color = fg if i < strength else bg
            self.display.tft.fill_rect(bar_x, bar_y, bar_width, height, color)
           
           
    def display_battery(self,level):
        x = 272
        y = 9
        width = 39
        height = 22
        bar_width = 5
        bar_spacing = 2
        padding = 3
        cap_width = 4

        self.display.tft.fill_rect(x, y, width, height, self.cp.get("label"))
        self.display.tft.fill_rect(x+2, y+2, width-4, height-4, self.cp.get("background"))

        
        cap_height = 8
        cap_x = x + width
        cap_y = y + (height - cap_height) // 2
        self.display.tft.fill_rect(cap_x, cap_y, cap_width, cap_height, self.cp.get("label"))

        
        max_bars = 5
        level = max(0, min(level, max_bars))

        for i in range(level):
            bar_x = x + padding + i * (bar_width + bar_spacing)
            bar_y = y + padding
            bar_h = height - 2 * padding
            self.display.tft.fill_rect(bar_x, bar_y, bar_width, bar_h, self.cp.get("label"))
             
    def display_bt_status(self, is_connected):
        if is_connected:
            self.display.show_bitmap(bluetooth_icon, 250, 5, self.cp, "label", "background")
        else:
            self.display.show_bitmap(bluetooth_icon, 250, 5, self.cp, "background", "background")
    

    def show_gauge(self, level):
        self.message_bar_timer.deinit()
        self.clear_message_bar()
        max_level = 10
        margin = 20
        bar_y = 195  # vertical position of the bar
        bar_height = 25
        bar_width = 320 - 2 * margin
        fill_width = (bar_width * level) // max_level

        x = margin
        y = bar_y

        self.display.tft.rect(x, y, bar_width, bar_height, self.cp.get("label"))
        self.display.tft.fill_rect(x + 1, y + 1, bar_width - 2, bar_height - 2, self.cp.get("accent"))

        if level > 0:
            self.display.tft.fill_rect(x + 1, y + 1, fill_width - 2, bar_height - 2, self.cp.get("label"))           
        
        
        self.message_bar_timer = Timer(mode=Timer.ONE_SHOT, period = 4000, callback = self.clear_message_bar)
        #TODO: DRAW + AND -

    def show_channel_gauge(self, label, value, max_level=255):
        bar_y = 240 - 50
        self.display.tft.fill_rect(0, bar_y, 320, 50, self.cp.get("background"))
        label_x = (320 - len(label) * 8) // 2
        self.display.tft.text(vga2_8x16, label, label_x, bar_y + 2, self.cp.get("label"), self.cp.get("background"))

        margin = 20
        gauge_y = bar_y + 20
        gauge_h = 26
        gauge_w = 320 - 2 * margin
        fill_w = (gauge_w * value) // max_level

        self.display.tft.rect(margin, gauge_y, gauge_w, gauge_h, self.cp.get("label"))
        self.display.tft.fill_rect(margin + 1, gauge_y + 1, gauge_w - 2, gauge_h - 2, self.cp.get("accent"))
        if value > 0:
            self.display.tft.fill_rect(margin + 1, gauge_y + 1, max(0, fill_w - 2), gauge_h - 2, self.cp.get("label"))


    def write_message_bar(self, message, duration= False):
        self.clear_message_bar()
        self.message_bar_timer.deinit()
        self.message_bar_active = True
        bar_height = 50
        bar_y = 240 - bar_height
        text_width = len(message) * 16
        text_x = (320 - text_width) // 2
        text_y = bar_y + (bar_height//2) - 16 # vertically centered
        self.display.tft.text(
            vga2_16x32,
            message,
            text_x,
            text_y,
            self.cp.get("label"),
            self.cp.get("background")
        )
        if duration:
            self.message_bar_timer = Timer(mode=Timer.ONE_SHOT, period = duration, callback = self.clear_message_bar)

    def draw_status_bar(self, message):
        bar_height = 50
        bar_y = 240 - bar_height
        self.display.tft.fill_rect(0, bar_y, 320, bar_height, self.cp.get("background"))
        text_width = len(message) * 16
        text_x = (320 - text_width) // 2
        text_y = bar_y + (bar_height//2) - 16
        self.display.tft.text(vga2_16x32, message, text_x, text_y, self.cp.get("label"), self.cp.get("background"))

    def clear_message_bar(self, timer = None):
        self.message_bar_active = False
        bar_height = 50
        bar_y = 240 - bar_height
        self.display.tft.fill_rect(
            0,
            bar_y,
            320,
            bar_height,
            self.cp.get("background")  # background color
        )
        if timer is not None:
            self.draw_after_clear()
             
    def calculate_4_rects(self, gap=5):
        start_y = 50
        rect_h = ((240-50)-(4*gap))//4

        width = 310
        start_x = (320 - width) // 2
        
        out = []
        for i in range(4):
            x = start_x
            y = start_y + i * (rect_h + gap)
            out.append((x, y, width, rect_h))
        return out

    def pause(self):
        self.paused = True
        self.draw_pause()

    def resume(self):
        self.paused = False
        self.draw()
        self.last_step = time.ticks_ms()

    def draw_pause(self):
        tft = self.display.tft
        bg = self.cp.get("background")
        fg = self.cp.get("label")
        w, h = 280, 90
        x = (320 - w) // 2
        y = (240 - h) // 2 + 2
        tft.fill_rect(x, y, w, h, bg)
        self._draw_border(x, y, w, h)
        msg = t("GAME_PAUSED")
        tft.text(vga2_16x32, msg, (320 - len(msg) * 16) // 2, y + 10, fg, bg)
        sub = t("GAME_RESUME")
        tft.text(vga2_8x16, sub, (320 - len(sub) * 8) // 2, y + 54, fg, bg)

    def _draw_chevron(self, cx, cy, up, fg, bg):
        glyph = "\x1e" if up else "\x1f"
        self.display.tft.text(vga2_16x16, glyph, cx - 8, cy - 8, fg, bg)

    def calculate_grid_3x3(self):
        rows, cols = 3, 3
        gap = 3
        margin_top = 50
        available_w = 320
        available_h = 240 - margin_top

        rect_w = (available_w - (cols + 1) * gap) // cols
        rect_h = (available_h - (rows + 1) * gap) // rows

        rects = []
        for row in range(rows):
            for col in range(cols):
                x = gap + col * (rect_w + gap)
                y = margin_top + row * (rect_h + gap)
                rects.append((x, y, rect_w, rect_h))
        return rects

    def pick_colors(self, rgb_list):
        """Map fixed RGB colors to color565, swapping any that clash with the
        theme's background/accent/label for a more contrasting variant."""
        cp = self.cp
        avoid = [cp.get_rgb("background"), cp.get_rgb("accent"), cp.get_rgb("label")]
        result = []
        for base in rgb_list:
            best = base
            best_d = min(_color_dist(base, a) for a in avoid)
            if best_d < _CLASH_THRESHOLD:
                for cand in ((255 - base[0], 255 - base[1], 255 - base[2]),
                             (base[1], base[2], base[0]),
                             (base[2], base[0], base[1])):
                    d = min(_color_dist(cand, a) for a in avoid)
                    if d > best_d:
                        best, best_d = cand, d
            result.append(st7789.color565(*best))
        return result

    def _draw_border(self, x, y, w, h, block=4, delay=0):
        tft = self.display.tft
        color = self.cp.get("accent")
        b = block
        for bx in range(x, x + w, b):
            bw = min(b, x + w - bx)
            tft.fill_rect(bx, y, bw, b, color)
            if delay:
                time.sleep_ms(delay)
        for bx in range(x, x + w, b):
            bw = min(b, x + w - bx)
            tft.fill_rect(bx, y + h - b, bw, b, color)
            if delay:
                time.sleep_ms(delay)
        for by in range(y + b, y + h - b, b):
            bh = min(b, y + h - b - by)
            tft.fill_rect(x, by, b, bh, color)
            if delay:
                time.sleep_ms(delay)
            tft.fill_rect(x + w - b, by, b, bh, color)
            if delay:
                time.sleep_ms(delay)

    def show_splashscreen(self):
        from memory import access_setting
        import sys, gc
        tft = self.display.tft
        bg = self.cp.get("background")
        accent = self.cp.get("label")
        tft.fill(bg)

        custom_text = access_setting("splashscreen_text")
        if custom_text:
            glyph_w, glyph_h = 16, 32
            tx = (320 - len(custom_text) * glyph_w) // 2
            ty = (240 - glyph_h) // 2
            tft.text(vga2_16x32, custom_text, tx, ty, accent, bg)
        else:
            logo_name = "splashscreen_80s"
            if (access_setting("customization") or "80s") == "Arcade":
                try:
                    from Views.Icons import splashscreen_arcade as logo
                    logo_name = "splashscreen_arcade"
                except ImportError:
                    from Views.Icons import splashscreen_80s as logo
                    
            elif (access_setting("customization") or "80s") == "Boiserie":
                try:
                    from Views.Icons import splashscreen_boiserie as logo
                    logo_name = "splashscreen_boiserie"
                except ImportError:
                    from Views.Icons import splashscreen_80s as logo 

            else:
                from Views.Icons import splashscreen_80s as logo
                
            x = (320 - logo.WIDTH) // 2
            y = (240 - logo.HEIGHT) // 2
            self.display.show_bitmap(logo, x, y, self.cp, "background", "label")
            del sys.modules['Views.Icons.' + logo_name]

        text = "V4 - 2026"
        tx = (320 - len(text) * 8) // 2
        ty = 240 - 16 - 8
        tft.text(vga2_8x16, text, tx, ty, accent, bg)
        self.display.turn_on()
        gc.collect()
 
