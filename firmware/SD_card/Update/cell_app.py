#VERSION: 4-CELL
#DATE: 2026-11-28
# Glue between the CarPhone app (main.py) and the cellular modem: which line
# places a call, the call screen keys for cellular calls, incoming texts and
# the Messages screen actions. Kept out of main.py so main.py stays small
# enough to compile on the phone.
import time
from i18n import t
from cp437 import to_cp437
from memory import access_setting
import cell_config as cfg

LINES = ("AUTO", "CELL", "BT")
SMS_TONE = "sd/Effects/PLOP.wav"
_BRIDGE_ADDRS = (0x4D, 0x48, 0x49, 0x4A, 0x4B, 0x4C, 0x4E, 0x4F)


class NoModem:
    """Stand-in used when no modem adapter is fitted: costs almost no RAM."""
    present = False
    state = "OFF"
    registered = False
    signal_strength = 0
    call_status = "STANDBY"
    call_number = ""
    contact_name = None
    operator = ""
    sim = "NO SIM"
    mic_muted = False
    audio_on = False

    def tick(self):
        pass

    def ready(self):
        return False

    def has_service(self):
        return False

    def set_audio(self, on):
        pass


def _bridge_on_bus(i2c):
    try:
        found = i2c.scan()
    except OSError:
        return False
    addrs = (cfg.BRIDGE_ADDR,) if cfg.BRIDGE_ADDR else _BRIDGE_ADDRS
    for a in addrs:
        if a in found:
            return True
    return False


def _unload(*names):
    import sys
    for n in names:
        if n in sys.modules:
            del sys.modules[n]


def get_sms(app):
    """Message storage is only loaded when something needs it."""
    if app.sms is None:
        from sms_store import SmsStore
        app.sms = SmsStore()
    return app.sms


def setup(app, i2c):
    import gc
    app.sms = None
    app.active_line = None
    pref = access_setting("cell_line") or cfg.DEFAULT_LINE
    app.line_pref = pref if pref in LINES else "AUTO"
    app.modem = NoModem()
    if not _bridge_on_bus(i2c):
        print("CELL: no modem adapter, cellular off")
        return
    from modem import Modem
    app.modem = Modem(i2c)
    app.modem.listeners = {
        "status": [lambda code: on_status(app, code)],
        "number": [lambda: on_number(app)],
        "signal": [lambda: on_signal(app)],
        "registration": [lambda reg: on_registration(app, reg)],
        "sms": [lambda n, text, ts: on_sms(app, n, text, ts)],
        "missed": [lambda n: on_missed(app, n)],
    }
    try:
        ok = app.modem.start()
    except Exception as e:
        print("CELL start failed:", e)
        ok = False
    if not ok:
        app.modem.stop()
        app.modem = NoModem()
        _unload("modem", "sc16is7xx")
        gc.collect()


# ---- helpers ----------------------------------------------------------------
def now_ts(app):
    dt = app._dt
    return "%02d%02d%02d%02d%02d" % (dt[0] % 100, dt[1], dt[2], dt[4], dt[5])


def name_for(app, number):
    from sms_store import find_name
    try:
        return find_name(app.phonebook.filename, number)
    except Exception:
        return None


def busy_call(app):
    return app.bt_handler.call_status != "STANDBY" or app.modem.call_status != "STANDBY"


def bar(app, key, ms=4000, *args):
    if not app._in_game():
        app.current_view.write_message_bar(t(key, *args), ms)


# ---- placing calls --------------------------------------------------------------
def use_cell(app):
    if app.line_pref == "BT" or not app.modem.present:
        return False
    if app.line_pref == "CELL":
        return True
    return app.modem.has_service() or not app.bt_handler.is_connected


def can_call(app):
    if use_cell(app):
        return app.modem.ready()
    return app.bt_handler.is_connected


def no_line_message(app):
    if use_cell(app):
        return "NO_SERVICE" if app.modem.ready() else "MODEM_STARTING"
    return "NO_BT_CONNECTION"


def dial(app, number):
    v = app.current_view
    if not can_call(app):
        v.write_message_bar(t(no_line_message(app)), 2000)
        return False
    if use_cell(app):
        if not app.modem.has_service():
            v.write_message_bar(t("NO_SERVICE"), 2000)
            return False
        v.write_message_bar(t("DIALING"))
        app.active_line = "CELL"
        if app.modem.dial(number):
            return True
        app.active_line = None
        app.current_view.write_message_bar(t("CALL_FAILED"), 3000)
        return False
    app.bt_handler.dial(number)
    v.write_message_bar(t("DIALING"))
    return True


# ---- call screen keys during a cellular call -----------------------------------
def call_key(app, key):
    m = app.modem
    v = app.current_view
    app.stop_sound()
    app.io.audio_to_bt()
    if "0" <= key <= "9" or key in "#*":
        m.play_dtmf(key)
    elif key == "OK":
        app._ring_off = True
        m.answer_call()
    elif key == "C":
        app._ring_off = True
        m.end_call()
    elif key == "MIC":
        m.mute_mic()
        v.write_message_bar(t("MIC_MUTED" if m.mic_muted else "MIC_UNMUTED"), 2000)
    elif key in ("+", "-"):
        m.adjust_sound(key)
        v.write_message_bar(t("SOUND_LEVEL", m.volume), 2000)
    elif key == "LOUD":
        v.write_message_bar(t("UNAVAILABLE"), 2000)


# ---- modem events ---------------------------------------------------------------
def show_contact(app):
    m = app.modem
    if not app._is('Call') or not m.call_number:
        return
    if m.contact_name is None:
        m.contact_name = name_for(app, m.call_number) or m.call_number
    app.current_view.display_contact(m.contact_name)


def route_audio(app, on):
    """Relays first (3 ms operate time), then the board's own MCU/BT selector.

    The relays sit on the Bluetooth branch of that selector, so 'BT' on the
    selector carries the modem's voice whenever the relays are energised."""
    m = app.modem
    if on:
        app.stop_sound()
        m.set_audio(True)
        time.sleep_ms(10)
        app.io.audio_to_bt()
    else:
        m.set_audio(False)
        time.sleep_ms(10)
        app.io.audio_to_bt()


def on_status(app, code):
    m = app.modem
    if code == 3:
        if app.active_line == "CELL":
            app.stop_sound()
            route_audio(app, False)
            app.active_line = None
            if app._is('Call'):
                app._go_home()
                app.current_view.write_message_bar(t("CALL_ENDED"), 4000)
    elif code == 4:
        app.active_line = "CELL"
        if not app._is('Call'):
            app._go('Call')
        show_contact(app)
        route_audio(app, True)          # hear the network's ringback tone
    elif code == 5:
        if app.bt_handler.call_status != "STANDBY":
            return                      # already on a Bluetooth call
        app.active_line = "CELL"
        app._ring_off = False
        if not app._is('Call'):
            app._go('Call')
            app.current_view.write_message_bar(t("INCOMING_CALL"))
        show_contact(app)
    elif code == 6:
        if app.active_line != "CELL":
            app.active_line = "CELL"
            if not app._is('Call'):
                app._go('Call')
        if app._is('Call'):
            app.current_view.clear_message_bar()
            app.current_view.start_elapsed_timer()
            show_contact(app)
        route_audio(app, True)


def on_number(app):
    if app.active_line == "CELL":
        app.modem.contact_name = None
        show_contact(app)


def on_signal(app):
    m = app.modem
    if m.registered:
        app.current_view.display_signal(m.signal_strength)
    else:
        app.current_view.display_signal(app.bt_handler.signal_strength)


def on_registration(app, registered):
    if busy_call(app) or app._in_game():
        return
    if registered:
        name = (app.modem.operator or "LTE")[:18]
        app.current_view.write_message_bar(to_cp437(name), 3000)
    else:
        app.current_view.write_message_bar(t("NO_SERVICE"), 3000)


def on_missed(app, number):
    if number:
        name = name_for(app, number) or number
        try:
            label = t("MISSED_CALL").decode()
        except Exception:
            label = "Missed call"
        get_sms(app).add(number, label, True, now_ts(app), name)
    bar(app, "MISSED_CALL", 4000)


def on_sms(app, number, text, ts):
    if not ts:
        ts = now_ts(app)
    name = name_for(app, number)
    key = get_sms(app).add(number, text, True, ts, name)
    if app._is('Messages'):
        v = app.current_view
        v.refresh()
        if v.mode == "thread" and v.key == key:
            return
    if busy_call(app):
        return                          # don't steal call audio for a tone
    who = name or number
    if not app._in_game():
        app.current_view.write_message_bar(to_cp437(("> " + who)[:20]), 5000)
    app.play_sound(SMS_TONE)


# ---- Messages screen ------------------------------------------------------------
def open_messages(app, number=None, name=None):
    get_sms(app)
    app.current_view.message_bar_timer.deinit()
    app._go('Messages')
    v = app.current_view
    v.time_format = app.time_format
    if number:
        v.start_compose(number, name)
        v.draw()
    else:
        v.draw(30)
    if not app.modem.present:
        v.write_message_bar(t("NO_MODEM"), 2000)
    elif number and not v.dict.available:
        v.write_message_bar(t("T9_NO_DICT"), 2000)


def messages_key(app, key, longpress):
    v = app.current_view
    act = v.handle_key(key, longpress)
    if not act:
        return
    a = act[0]
    if a == "home":
        app._go_home()
    elif a == "settings":
        app._go('Settings')
    elif a == "phonebook":
        app._go('PhoneBook')
        app.show_phonebook_page(app.current_view.index)
        app.current_view.draw(60)
    elif a == "call":
        dial(app, act[1])
    elif a == "dtmf":
        app.play_dtmf(act[1])
    elif a == "send":
        send(app, act[1], act[2])


def send(app, number, text):
    v = app.current_view
    m = app.modem
    if not text:
        return
    if not m.present:
        v.write_message_bar(t("NO_MODEM"), 2000)
        return
    if not m.has_service():
        v.write_message_bar(t("NO_SERVICE"), 2000)
        return
    v.write_message_bar(t("SENDING"))
    if m.send_sms(number, text):
        key = get_sms(app).add(number, text, False, now_ts(app), v.name or name_for(app, number))
        if v.editor:
            v.editor.learn_words()
        v.message_bar_active = False
        v.sent(key)
        v.write_message_bar(t("SENT"), 2000)
    else:
        v.write_message_bar(t("SEND_FAILED"), 3000)


# ---- Settings > Cellular --------------------------------------------------------
def setting(app, name):
    v = app.current_view
    m = app.modem
    if name == "CELL_LINE":
        i = LINES.index(app.line_pref) if app.line_pref in LINES else 0
        app.line_pref = LINES[(i + 1) % len(LINES)]
        access_setting("cell_line", app.line_pref)
        v.write_message_bar(t("LINE_" + app.line_pref), 2000)
    elif name == "CELL_INFO":
        if not m.present:
            key = "NO_MODEM"
        elif not m.ready():
            key = "MODEM_STARTING"
        elif m.sim != "READY":
            key = "SIM_ERROR"
        elif not m.registered:
            key = "NO_SERVICE"
        else:
            info = "%s %d/4" % ((m.operator or "LTE")[:13], m.signal_strength)
            v.write_message_bar(to_cp437(info), 3000)
            return
        v.write_message_bar(t(key), 3000)
