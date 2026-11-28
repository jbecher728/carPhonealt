#VERSION: 4-CELL
#DATE: 2026-11-28
# Text messaging screens: inbox, conversation, recipient entry and a T9
# compose screen. Key handling lives here; main.py runs the returned actions
# ("send", "call", "home", ...) because those touch the modem.
import time
from Views.view import View
from i18n import t
from cp437 import to_cp437
from t9 import T9Editor, MAX_LEN
import vga2_16x32
import vga2_16x16
import vga2_8x16

TOP = 48
TEXT_BOTTOM = 170
THREAD_BOTTOM = 186
BOTTOM = 190
NAME_CHARS = 13
BIG_COLS = 20          # vga2_16x16 columns
SMALL_COLS = 38        # vga2_8x16 columns used for conversations


def wrap(text, cols):
    """Word-wrap text into lines of at most cols characters."""
    out = []
    for para in text.split("\n"):
        line = ""
        for word in para.split(" "):
            while len(word) > cols:
                if line:
                    out.append(line)
                    line = ""
                out.append(word[:cols])
                word = word[cols:]
            if not line:
                line = word
            elif len(line) + 1 + len(word) <= cols:
                line += " " + word
            else:
                out.append(line)
                line = word
        out.append(line)
    return out


def fmt_ts(ts, time_format):
    if len(ts) < 10:
        return ""
    hour = int(ts[6:8])
    if time_format == "12h":
        clock = "%d:%s%s" % (hour % 12 or 12, ts[8:10], "a" if hour < 12 else "p")
    else:
        clock = ts[6:8] + ":" + ts[8:10]
    return ts[4:6] + "/" + ts[2:4] + " " + clock


class MessagesScreen(View):
    def __init__(self, display, store, dictionary):
        super().__init__(display)
        self.store = store
        self.dict = dictionary
        self.rects = self.calculate_4_rects()
        self.mode = "inbox"
        self.cursor_i = 0
        self.index = 0
        self.key = None
        self.number = ""
        self.name = None
        self.lines = []
        self.scroll = 0
        self.editor = None
        self.reply_to = None
        self.confirm = None
        self.time_format = "24h"
        self.draw_after_clear = self._draw_bottom

    # ---- navigation helpers ------------------------------------------------
    def rows(self):
        return [None] + self.store.threads

    def open_thread(self, key):
        th = self.store.thread(key)
        self.key = key
        self.number = th["n"] if th else key
        self.name = th.get("name") if th else None
        self.store.mark_read(key)
        self.mode = "thread"
        self.scroll = 0
        self._build_lines()

    def start_compose(self, number, name=None):
        self.number = number
        self.name = name
        self.mode = "compose"
        self.editor = T9Editor(self.dict, max_len=MAX_LEN)
        self.confirm = None

    def title(self):
        return self.name or self.number or "?"

    def _build_lines(self):
        self.lines = []
        for incoming, ts, text in self.store.messages(self.key):
            self.lines.append((fmt_ts(ts, self.time_format), incoming, True))
            for ln in wrap(text, SMALL_COLS):
                self.lines.append((ln, incoming, False))

    def refresh(self):
        """New message arrived while this screen is open."""
        if self.mode == "inbox":
            self.draw()
        elif self.mode == "thread":
            self.store.mark_read(self.key)
            self.scroll = 0
            self._build_lines()
            self.draw()

    def sent(self, key):
        self.editor = None
        self.open_thread(key)
        self.draw()

    # ---- drawing -------------------------------------------------------------
    def draw(self, delay=0):
        tft = self.display.tft
        tft.fill_rect(0, 44, 320, 240 - 44, self.cp.get("background"))
        if self.mode == "inbox":
            self._draw_inbox(delay)
        elif self.mode == "thread":
            self._draw_thread()
        elif self.mode == "to":
            self._draw_to()
        elif self.mode == "compose":
            self._draw_compose()
        self._draw_bottom()

    def _draw_inbox(self, delay=0):
        rows = self.rows()
        for i, (x, y, w, h) in enumerate(self.rects):
            idx = self.index + i
            is_cursor = i == self.cursor_i
            bg = self.cp.get("label") if is_cursor else self.cp.get("accent")
            fg = self.cp.get("accent") if is_cursor else self.cp.get("label")
            self.display.tft.fill_rect(x, y, w, h, bg)
            if idx < len(rows):
                th = rows[idx]
                ty = y + (h - 32) // 2
                if th is None:
                    self.display.tft.text(vga2_16x32, t("MSG_NEW"), x + 12, ty, fg, bg)
                else:
                    label = self.store.label(th)
                    mark = "*" if th.get("u") else " "
                    text = to_cp437(mark + label)[:NAME_CHARS + 1]
                    self.display.tft.text(vga2_16x32, text, x + 4, ty, fg, bg)
                    stamp = fmt_ts(th.get("ts", ""), self.time_format)
                    if stamp:
                        d, c = stamp.split(" ")
                        self.display.tft.text(vga2_8x16, c, x + w - 22 - len(c) * 8, y + 4, fg, bg)
                        self.display.tft.text(vga2_8x16, d, x + w - 22 - len(d) * 8, y + h - 20, fg, bg)
            if i == 0 and self.index > 0:
                self._draw_chevron(x + w - 10, y + 10, True, fg, bg)
            if i == 3 and self.index + 4 < len(rows):
                self._draw_chevron(x + w - 10, y + h - 10, False, fg, bg)
            if delay:
                time.sleep_ms(delay)

    def _draw_thread(self):
        tft = self.display.tft
        bg = self.cp.get("background")
        fg = self.cp.get("label")
        acc = self.cp.get("accent")
        rows = (THREAD_BOTTOM - TOP) // 17
        end = len(self.lines) - self.scroll
        start = max(0, end - rows)
        y = TOP
        if not self.lines:
            tft.text(vga2_8x16, t("MSG_EMPTY"), 8, TOP + 40, fg, bg)
        for text, incoming, header in self.lines[start:end]:
            b = to_cp437(text)
            w = len(b) * 8
            x = 6 if incoming else 314 - w
            if header:
                tft.text(vga2_8x16, b, x, y, acc, bg)
            elif incoming:
                tft.fill_rect(x - 3, y, w + 6, 17, acc)
                tft.text(vga2_8x16, b, x, y, fg, acc)
            else:
                tft.fill_rect(x - 3, y, w + 6, 17, fg)
                tft.text(vga2_8x16, b, x, y, bg, fg)
            y += 17
        if start > 0:
            self._draw_chevron(310, TOP + 6, True, fg, bg)
        if self.scroll > 0:
            self._draw_chevron(310, THREAD_BOTTOM - 8, False, fg, bg)

    def _draw_to(self):
        tft = self.display.tft
        bg = self.cp.get("background")
        fg = self.cp.get("label")
        acc = self.cp.get("accent")
        tft.text(vga2_16x32, t("MSG_TO"), 10, 60, fg, bg)
        tft.fill_rect(5, 100, 310, 50, fg)
        tft.fill_rect(10, 105, 300, 40, acc)
        num = self.number[-17:]
        tft.text(vga2_16x32, num + "_", 18, 109, fg, acc)

    def _draw_compose(self):
        tft = self.display.tft
        bg = self.cp.get("background")
        fg = self.cp.get("label")
        acc = self.cp.get("accent")
        ed = self.editor
        text, word = ed.display()
        full = text + word
        lines = wrap(full, BIG_COLS)
        rows = (TEXT_BOTTOM - TOP) // 17
        lines = lines[-rows:]
        tft.fill_rect(0, TOP - 2, 320, TEXT_BOTTOM - TOP + 2, acc)
        y = TOP
        for ln in lines:
            tft.text(vga2_16x16, to_cp437(ln), 4, y, fg, acc)
            y += 17
        if word and lines:
            # the word being typed is always the tail of the last line
            last = lines[-1]
            n = min(len(word), len(last))
            x = 4 + (len(last) - n) * 16
            tft.text(vga2_16x16, to_cp437(last[-n:]), x, TOP + (len(lines) - 1) * 17, acc, fg)
        if not word:
            last = lines[-1] if lines else ""
            cy = TOP + (len(lines) - 1 if lines else 0) * 17
            cx = 4 + len(last) * 16
            if cx > 300:
                cx, cy = 4, cy + 17
            tft.fill_rect(cx, cy + 13, 14, 3, fg)
        # status line
        tft.fill_rect(0, TEXT_BOTTOM + 2, 320, 17, bg)
        tft.text(vga2_8x16, ed.mode, 6, TEXT_BOTTOM + 2, fg, bg)
        count = "%d/%d" % (ed.length(), ed.max_len)
        tft.text(vga2_8x16, count, 314 - len(count) * 8, TEXT_BOTTOM + 2, fg, bg)
        if ed.seq and len(ed.cands) > 1:
            c = "%d/%d" % (ed.ci + 1, len(ed.cands))
            tft.text(vga2_8x16, c, 160 - len(c) * 4, TEXT_BOTTOM + 2, fg, bg)
        elif ed.seq and not ed.cands:
            tft.text(vga2_8x16, "?", 156, TEXT_BOTTOM + 2, fg, bg)

    def _draw_bottom(self):
        if self.message_bar_active:
            return
        tft = self.display.tft
        bg = self.cp.get("background")
        fg = self.cp.get("label")
        tft.fill_rect(0, BOTTOM, 320, 50, bg)
        if self.mode == "inbox":
            hint = t("MSG_HINT_INBOX")
        elif self.mode == "thread":
            tft.text(vga2_16x16, to_cp437(self.title())[:20], 4, BOTTOM + 4, fg, bg)
            hint = t("MSG_HINT_THREAD")
        elif self.mode == "to":
            hint = t("MSG_HINT_TO")
        else:
            tft.text(vga2_16x16, to_cp437(t("MSG_TO").decode() + " " + self.title())[:20], 4, BOTTOM + 4, fg, bg)
            hint = t("MSG_HINT_COMPOSE")
        tft.text(vga2_8x16, hint, (320 - len(hint) * 8) // 2, BOTTOM + 28, fg, bg)

    def update(self, datetime, time_format):
        self.time_format = time_format
        self.display_time(datetime, time_format)

    # ---- keys --------------------------------------------------------------
    def handle_key(self, key, longpress=False):
        """Returns an action tuple for main.py, or None."""
        if self.confirm:
            what = self.confirm
            self.confirm = None
            self.clear_message_bar()
            if key == "OK":
                if what == "delete":
                    self.store.delete(self.key)
                    self.mode = "inbox"
                    self.cursor_i = 0
                    self.index = 0
                    self.draw()
                    return None
                if what == "send":
                    text = self.editor.finish()
                    return ("send", self.number, text)
            self._draw_bottom()
            return None

        if self.mode == "compose":
            return self._key_compose(key, longpress)
        if longpress and key not in ("+", "-", "C", "0"):
            return None
        if key == "MENU":
            return ("settings",)
        if key == "BOOK":
            return ("phonebook",)
        if self.mode == "inbox":
            return self._key_inbox(key)
        if self.mode == "thread":
            return self._key_thread(key)
        if self.mode == "to":
            return self._key_to(key, longpress)
        return None

    def _key_inbox(self, key):
        rows = self.rows()
        sel = self.index + self.cursor_i
        if key == "+":
            if self.cursor_i > 0:
                self.cursor_i -= 1
            elif self.index > 0:
                self.index -= 1
            self.draw()
        elif key == "-":
            if sel + 1 < len(rows):
                if self.cursor_i < 3:
                    self.cursor_i += 1
                else:
                    self.index += 1
                self.draw()
        elif key == "OK":
            if sel == 0:
                self.mode = "to"
                self.number = ""
                self.name = None
            else:
                self.open_thread(rows[sel]["k"])
            self.draw()
        elif key == "C":
            return ("home",)
        elif sel > 0 and key == "#":
            th = rows[sel]
            return ("call", th["n"])
        elif sel > 0 and key == "*":
            self.key = rows[sel]["k"]
            self.confirm = "delete"
            self.write_message_bar(t("MSG_DELETE"))
        return None

    def _key_thread(self, key):
        rows = (THREAD_BOTTOM - TOP) // 17
        if key == "+":
            if len(self.lines) - self.scroll > rows:
                self.scroll = min(self.scroll + 3, len(self.lines) - rows)
                self.draw()
        elif key == "-":
            if self.scroll > 0:
                self.scroll = max(0, self.scroll - 3)
                self.draw()
        elif key == "OK":
            self.start_compose(self.number, self.name)
            self.draw()
        elif key == "C":
            self.mode = "inbox"
            self.draw()
        elif key == "#":
            return ("call", self.number)
        elif key == "*":
            self.confirm = "delete"
            self.write_message_bar(t("MSG_DELETE"))
        return None

    def _key_to(self, key, longpress):
        if longpress:
            if key == "0" and self.number.endswith("0"):
                self.number = self.number[:-1] + "+"
                self.draw()
            elif key == "C" and self.number:
                self.number = self.number[:-1]
                self.draw()
            return None
        if "0" <= key <= "9" or key in "*#":
            if len(self.number) < 20:
                self.number += key
                self._draw_to()
            return ("dtmf", key)
        if key == "C":
            if self.number:
                self.number = self.number[:-1]
                self.draw()
            else:
                self.mode = "inbox"
                self.draw()
        elif key == "OK" and self.number:
            th = self.store.thread(self._key_for(self.number))
            self.start_compose(self.number, th.get("name") if th else None)
            self.draw()
        return None

    def _key_for(self, number):
        from sms_store import thread_key
        return thread_key(number)

    def _key_compose(self, key, longpress):
        ed = self.editor
        if key == "OK":
            if not ed.length():
                return None
            self.confirm = "send"
            self.write_message_bar(t("MSG_SEND_CONFIRM"))
            return None
        if key == "C" and not longpress and not ed.length():
            # empty message: leave the editor
            self.editor = None
            if self.store.thread(self._key_for(self.number)):
                self.open_thread(self._key_for(self.number))
            else:
                self.mode = "inbox"
            self.draw()
            return None
        if key in ("MENU", "BOOK", "MIC", "LOUD"):
            return None
        if ed.key(key, time.ticks_ms(), longpress):
            self._draw_compose()
        return None
