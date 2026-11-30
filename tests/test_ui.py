"""Drive the Messages screen + cell_app glue with a fake display and fake modem."""
import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__))
ROOT = _os.path.dirname(HERE)
FW = _os.path.join(ROOT, "firmware", "SD_card")

import sys, os, types, shutil
os.chdir("/tmp")
for p in ("/tmp/msgs_ui", "/tmp/t9user_ui.txt", "/tmp/memory.json"):
    shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else (os.path.exists(p) and os.remove(p))
exec(open(_os.path.join(HERE, "test_modem.py")).read().split("import cell_config")[0])  # shims + fakes

# display / font stubs
for f in ("vga2_16x32", "vga2_16x16", "vga2_8x16"):
    mod = types.ModuleType(f); mod.WIDTH = int(f.split("_")[1].split("x")[0]); sys.modules[f] = mod
st = types.ModuleType("st7789"); st.color565 = lambda r, g, b: (r << 16) | (g << 8) | b; sys.modules["st7789"] = st
machine.Pin = lambda *a, **k: None

class TFT:
    def __init__(self): self.texts = []
    def text(self, font, s, x, y, fg, bg):
        if isinstance(s, (bytes, bytearray)): s = bytes(s).decode("latin-1")
        assert 0 <= x < 320 and 0 <= y < 240, ("off screen", s, x, y)
        assert x + len(s) * font.WIDTH <= 321, ("text overflows right edge", s, x)
        self.texts.append(s)
    def fill_rect(self, *a): pass
    def fill(self, *a): pass
    def rect(self, *a): pass
    def line(self, *a): pass
    def bitmap(self, *a): pass
class CP:
    theme = "OEM"
    def get(self, k): return 1
    def get_rgb(self, k): return (0, 0, 0)
class Display:
    def __init__(self): self.tft = TFT(); self.cp = CP()
    def turn_on(self): pass
    def show_bitmap(self, *a): pass

import json as _j; sys.modules["ujson"] = _j
import cell_config
cell_config.MODEM_BAUD = 9600
import sms_store, t9
sms_store.SmsStore.__init__.__defaults__ = ("/tmp/msgs_ui",)
t9.T9Dict.__init__.__defaults__ = (_os.path.join(FW, "T9", "en.t9"), "/tmp/t9user_ui.txt")
import cell_app
from Views.home import HomeScreen

with open("/tmp/pb.txt", "w") as f:
    f.write("Mom\t+15551234567\nJay Work\t5559876543\n")

class BT:
    call_status = "STANDBY"; is_connected = False; signal_strength = 0
    def dial(self, n): self.dialed = n
class IO:
    def audio_to_bt(self): pass
class PB:
    filename = "/tmp/pb.txt"

class App:
    def __init__(self):
        self.display = Display()
        self.current_view = HomeScreen(self.display)
        self.bt_handler = BT(); self.io = IO(); self.phonebook = PB()
        self._dt = (2026, 11, 28, 5, 15, 42, 0, 0)
        self.time_format = "12h"; self._ring_off = False; self.sounds = []
    def _is(self, n): return type(self.current_view).__name__ == n + "Screen"
    def _in_game(self): return False
    def _go_home(self): self.current_view = HomeScreen(self.display)
    def _go(self, name):
        if name == "Messages":
            from Views.messages import MessagesScreen
            self.current_view = MessagesScreen(self.display, self.sms, t9.T9Dict())
        elif name == "Call":
            from Views.call import CallScreen
            self.current_view = CallScreen(self.display)
        else:
            self.current_view = types.SimpleNamespace(name=name, draw=lambda *a: None, index=0,
                write_message_bar=lambda *a: None, message_bar_timer=Timer())
    def stop_sound(self): pass
    def play_sound(self, p): self.sounds.append(p)
    def play_dtmf(self, k): self.sounds.append("dtmf" + k)
    def show_phonebook_page(self, i): pass

app = App()
i2c = FakeI2C()
cell_app.setup(app, i2c)
m = app.modem
def spin(ms=3000, step=20):
    end = _clock[0] + ms
    while _clock[0] < end:
        _clock[0] += step
        if m._timer.cb: m._timer.cb(None)
        m.tick()
spin(9000)
assert m.has_service(), m.state
assert cell_app.use_cell(app) and cell_app.can_call(app)

def press(keys, lp=False):
    for k in keys:
        _clock[0] += 150
        cell_app.messages_key(app, k, lp)

# open Messages from home, new message to a number
cell_app.open_messages(app)
v = app.current_view
assert app._is("Messages") and v.mode == "inbox"
press(["OK"]); assert v.mode == "to"
press(list("5551234567")); assert v.number == "5551234567"
press(["OK"]); assert v.mode == "compose" and v.name == None
press(list("43556") + ["0"] + list("96753")); assert v.editor.display() == ("Hello ", "world"), v.editor.display()
press(["OK"]); assert v.confirm == "send"
press(["OK"])
assert MODEM.sent[-1] == ("5551234567", "Hello world"), MODEM.sent[-1]
assert v.mode == "thread" and any("Hello world" in l[0] for l in v.lines), v.lines
app.sms = cell_app.get_sms(app)
th = app.sms.thread("5551234567")
assert th and th["name"] == "Mom", th           # name found in phonebook
print("compose + send OK ->", MODEM.sent[-1], "| thread:", app.sms.label(th))

# reply arrives while the conversation is open
MODEM.sms[5] = ("+15551234567", "26/11/28,15:43:00-20", "Great, see you soon!", 0)
MODEM.urc('+CMTI: "SM",5'); spin(600)
assert any("see you soon" in l[0] for l in v.lines), v.lines
assert app.sms.thread("5551234567")["u"] == 0, "open thread should be marked read"
assert cell_app.SMS_TONE not in app.sounds, "no tone when the conversation is open"
print("live reply OK:", [l[0] for l in v.lines])

# long message wraps on screen; scroll keys
press(["+", "-"])
press(["C"]); assert v.mode == "inbox"
assert v.rows()[1]["k"] == "5551234567"

# text from someone else while on the home screen -> tone + bar + unread
app._go_home()
MODEM.sms[6] = ("+15559876543", "26/11/28,15:44:00-20", "Meeting moved to 3", 0)
MODEM.urc('+CMTI: "SM",6'); spin(600)
assert app.sounds[-1] == cell_app.SMS_TONE
assert app.sms.unread() == 1 and app.sms.threads[0]["name"] == "Jay Work"
print("background text OK: unread =", app.sms.unread())

# open it, delete it
cell_app.open_messages(app); v = app.current_view
press(["-", "OK"]); assert v.mode == "thread" and v.name == "Jay Work"
assert app.sms.unread() == 0
press(["*"]); assert v.confirm == "delete"; press(["OK"])
assert v.mode == "inbox" and app.sms.thread("5559876543") is None
print("delete OK; threads left:", [app.sms.label(t) for t in app.sms.threads])

# '#' in inbox calls the selected conversation over cellular
press(["-", "#"])
assert MODEM.log[-1].startswith("ATD5551234567") or "ATD+15551234567;" in MODEM.log[-1], MODEM.log[-1]
spin(100)
assert app._is("Call") and app.active_line == "CELL", type(app.current_view).__name__
assert app.current_view.contact == "Mom", app.current_view.contact
assert m.audio_on, "audio must be routed while dialing so ringback is heard"
MODEM.calls[0][2] = 0; MODEM.urc("VOICE CALL: BEGIN"); spin(1000)
assert m.audio_on, "audio not switched to modem"
cell_app.call_key(app, "C"); spin(1000)
assert app._is("Home") and not m.audio_on and app.active_line is None
print("call from Messages OK")

# incoming call from contact shows the name; hang up from caller
MODEM.calls = [[1, 1, 4, "+15559876543"]]
MODEM.urc("RING"); MODEM.urc('+CLIP: "+15559876543",145'); spin(300)
assert app._is("Call") and app.current_view.contact == "Jay Work", app.current_view.contact
assert not m.audio_on, "while ringing, relays stay off (ringtone plays through the MCU path)"
cell_app.call_key(app, "OK"); spin(1000); assert m.call_status == "ACTIVE" and m.audio_on
MODEM.calls = []; MODEM.urc("NO CARRIER"); spin(500)
assert app._is("Home")
print("incoming call OK")

# missed call shows up in Messages
MODEM.calls = [[1, 1, 4, "+15550004444"]]
MODEM.urc("RING"); spin(900); MODEM.calls = []; spin(1500)
assert app.sms.threads[0]["p"].upper() == "MISSED CALL", app.sms.threads[0]
print("missed call logged OK")

# compose from phonebook ('#' on a contact) and ABC / 123 modes + long-press digit
cell_app.open_messages(app, "+15551234567", "Mom"); v = app.current_view
assert v.mode == "compose"
press(["#", "#", "#"]); assert v.editor.mode == "Abc"
press(["4", "4"]); _clock[0] += 1500; press(["4", "4", "4"])
press(["#"]); press(list("42"))
press(["C"]); press(["C"], lp=True); press(["C"], lp=True)
print("modes/long-press OK, text now:", repr(v.editor.text))
assert v.editor.text == "H"
press(["C", "C"])     # delete last letter, then empty C leaves the editor
assert v.mode == "thread"

# settings: line cycling
class Bar:
    def write_message_bar(self, msg, *a): self.msg = msg
app.current_view = Bar()
cell_app.setting(app, "CELL_LINE"); assert app.line_pref == "CELL"
cell_app.setting(app, "CELL_LINE"); assert app.line_pref == "BT"
assert not cell_app.use_cell(app) and not cell_app.can_call(app)
assert cell_app.no_line_message(app) == "NO_BT_CONNECTION"
cell_app.setting(app, "CELL_LINE"); assert app.line_pref == "AUTO"
cell_app.setting(app, "CELL_INFO"); print("network info bar:", app.current_view.msg)

# every message-bar string must fit the 20-column big font
from translations import TRANSLATIONS
for k in ("LINE_AUTO", "LINE_CELL", "LINE_BT", "NO_SERVICE", "NO_MODEM", "MODEM_STARTING", "SIM_ERROR",
          "CALL_FAILED", "MISSED_CALL", "SENDING", "SENT", "SEND_FAILED", "T9_NO_DICT", "MSG_DELETE",
          "MSG_SEND_CONFIRM", "MSG_NEW"):
    assert len(TRANSLATIONS["en"][k]) <= 20, k
# ---- no adapter fitted: modem code must not load at all -------------------------
for mod in ("modem", "sc16is7xx", "sms_store"):
    sys.modules.pop(mod, None)
class NoBridgeI2C(FakeI2C):
    def scan(self): return [0x20, 0x68]
app2 = App()
cell_app.setup(app2, NoBridgeI2C())
assert isinstance(app2.modem, cell_app.NoModem), type(app2.modem)
assert "modem" not in sys.modules and "sc16is7xx" not in sys.modules and "sms_store" not in sys.modules
app2.modem.tick()
assert not cell_app.use_cell(app2) and cell_app.no_line_message(app2) == "NO_BT_CONNECTION"
app2.bt_handler.is_connected = True
app2.current_view = Bar()
cell_app.dial(app2, "5551234567"); assert app2.bt_handler.dialed == "5551234567"
cell_app.setting(app2, "CELL_INFO"); assert app2.current_view.msg == b"NO MODEM"
app2.current_view = HomeScreen(app2.display)
cell_app.open_messages(app2)                 # history still browsable
assert app2._is("Messages") and "sms_store" in sys.modules
print("no-adapter path OK (modem code never loaded)")

# adapter answers the bus scan but fails the chip check -> modules unloaded again
for mod in ("modem", "sc16is7xx"):
    sys.modules.pop(mod, None)
class FakeChipI2C(FakeI2C):
    def readfrom_mem_into(self, addr, sub, buf): buf[0] = 0
app3 = App()
cell_app.setup(app3, FakeChipI2C())
assert isinstance(app3.modem, cell_app.NoModem) and "modem" not in sys.modules
print("failed-detect path OK (modules unloaded)")
print("ALL UI TESTS PASSED")
