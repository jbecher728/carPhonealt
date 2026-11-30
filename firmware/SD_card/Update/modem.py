#VERSION: 4-CELL
#DATE: 2026-11-28
# Cellular modem driver for SIMCom A7670 / SIM7670 class modules (and most
# other modems that speak standard 3GPP AT commands), connected through an
# SC16IS750 I2C-UART bridge. Gives the CarPhone its own phone line:
# calls with ATD/ATA/AT+CHUP and texts with AT+CMGS / +CMTI / AT+CMGR.
#
# Call state codes match the Bluetooth module's HFPSTAT codes so the existing
# call screen logic can be reused: 3 = idle, 4 = outgoing, 5 = incoming,
# 6 = active.
import time
from machine import Timer
from sc16is7xx import SC16IS7xx
import cell_config as cfg

_URC = (b"RING", b"+CLIP:", b"+CMTI:", b"+CREG:", b"+CEREG:", b"VOICE CALL:",
        b"NO CARRIER", b"BUSY", b"NO ANSWER", b"MISSED_CALL", b"+CPIN:",
        b"SMS DONE", b"PB DONE", b"*ATREADY", b"RDY", b"+CLCC:")

_RING = 512          # must be a power of two
_MASK = _RING - 1
_LINE = 256
_CODES = {"STANDBY": 3, "OUTGOING": 4, "INCOMING": 5, "ACTIVE": 6}
_CLCC_STATE = {0: "ACTIVE", 1: "ACTIVE", 2: "OUTGOING", 3: "OUTGOING",
               4: "INCOMING", 5: "INCOMING"}


def _dec(b):
    try:
        return b.decode()
    except Exception:
        return "".join(chr(c) if c < 128 else "?" for c in b)


def csv_fields(s):
    """Split an AT response parameter list, honouring double quotes."""
    out = []
    cur = []
    q = False
    for ch in s:
        if ch == '"':
            q = not q
        elif ch == "," and not q:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur).strip())
    return out


def ucs2_hex(s):
    """Decode a UCS2 hex string (how the modem shows non-GSM texts)."""
    out = []
    i = 0
    while i + 4 <= len(s):
        c = int(s[i:i + 4], 16)
        i += 4
        if 0xD800 <= c <= 0xDBFF:      # emoji etc: high surrogate
            i += 4                     # skip the low half
            out.append("?")
        elif c < 0xD800 or c > 0xDFFF:
            out.append(chr(c))
    return "".join(out)


def looks_hex(s):
    if len(s) < 8 or len(s) % 4:
        return False
    for ch in s:
        if ch not in "0123456789ABCDEFabcdef":
            return False
    return True


def compact_ts(ts):
    """'24/11/28,13:44:00-20' -> '2411281344'"""
    try:
        d, t = ts.split(",")
        y, mo, dd = d.split("/")
        hh, mi = t[0:2], t[3:5]
        return y[-2:] + mo + dd + hh + mi
    except Exception:
        return ""


def clean_number(n):
    return "".join(c for c in n if c in "0123456789+*#")


class Modem:
    def __init__(self, i2c):
        self.bridge = SC16IS7xx(i2c, cfg.BRIDGE_ADDR, cfg.BRIDGE_XTAL)
        self.present = False          # bridge found on I2C
        self.state = "OFF"            # OFF -> PROBE -> READY
        self.listeners = {}
        # Fixed buffers, allocated once: the 15 ms poll never touches the heap.
        self._ring = bytearray(_RING)
        self._head = 0                # written by the timer poll
        self._tail = 0                # read by the main loop
        self.dropped = 0
        self._chunk = bytearray(64)
        mv = memoryview(self._chunk)
        self._views = [mv[:n] for n in range(65)]
        self._line = bytearray(_LINE)
        self._llen = 0
        self._pending = []
        self._busy = False
        self._in_tick = False
        self._timer = Timer()
        self._probe_ok = False
        self._probe_n = 0
        self._next_probe = 0
        self._probe_started = 0
        self._pulsed = False
        self._sms_queue = []
        self._next_net = 0
        self._next_store = 0
        self._next_clcc = 0
        self._watch_until = 0
        self.sim = "UNKNOWN"
        self.registered = False
        self.operator = ""
        self.rssi = 99
        self.signal_strength = 0      # 0-4 bars
        self.call_status = "STANDBY"
        self.call_number = ""
        self.contact_name = None
        self.mic_muted = False
        self.volume = cfg.CALL_VOLUME
        self.vol_min = 0
        self.vol_max = 5
        self.audio_on = False
        self._rejected = False

    # ---- events ----------------------------------------------------------
    def notify(self, name, *args):
        for cb in self.listeners.get(name, []):
            try:
                cb(*args)
            except Exception as e:
                print("cell listener", name, e)

    # ---- startup -----------------------------------------------------------
    def start(self):
        try:
            self.present = self.bridge.detect()
        except OSError:
            self.present = False
        if not self.present:
            print("CELL: no SC16IS750 bridge found")
            return False
        self.bridge.reset()
        time.sleep_ms(5)
        if cfg.PWRKEY_GPIO is not None:
            self.bridge.gpio_dir |= 1 << cfg.PWRKEY_GPIO
            self._pwrkey(False, write=False)
        if cfg.AUDIO_GPIO is not None:
            self.bridge.gpio_dir |= 1 << cfg.AUDIO_GPIO
            self._audio_pin(False, write=False)
        self.bridge.configure(cfg.MODEM_BAUD, cfg.FLOW_CONTROL)
        self.state = "PROBE"
        self._probe_started = time.ticks_ms()
        self._timer.init(period=15, mode=Timer.PERIODIC, callback=self._poll_cb)
        print("CELL: bridge at", hex(self.bridge.addr))
        return True

    def stop(self):
        self._timer.deinit()

    def _pwrkey(self, active, write=True):
        level = active if cfg.PWRKEY_ACTIVE_HIGH else not active
        if level:
            self.bridge.gpio_out |= 1 << cfg.PWRKEY_GPIO
        else:
            self.bridge.gpio_out &= ~(1 << cfg.PWRKEY_GPIO)
        if write:
            self.bridge.gpio_write(cfg.PWRKEY_GPIO, level)

    def _audio_pin(self, on, write=True):
        level = on if cfg.AUDIO_ACTIVE_HIGH else not on
        if level:
            self.bridge.gpio_out |= 1 << cfg.AUDIO_GPIO
        else:
            self.bridge.gpio_out &= ~(1 << cfg.AUDIO_GPIO)
        if write:
            self.bridge.gpio_write(cfg.AUDIO_GPIO, level)

    def set_audio(self, on):
        """Route the handset speaker/mic to the modem (True) or back to BT."""
        self.audio_on = on
        if self.present and cfg.AUDIO_GPIO is not None:
            try:
                self._audio_pin(on)
            except OSError:
                pass

    def ready(self):
        return self.state == "READY"

    def has_service(self):
        return self.state == "READY" and self.registered

    # ---- byte pump -------------------------------------------------------
    def _pump(self):
        """Move whatever is in the bridge FIFO into the ring buffer."""
        n = self.bridge.rx_level()
        if not n:
            return 0
        if n > 64:
            n = 64
        self.bridge.read_chunk(self._views[n])
        ring = self._ring
        chunk = self._chunk
        head = self._head
        tail = self._tail
        for i in range(n):
            nxt = (head + 1) & _MASK
            if nxt == tail:
                self.dropped += 1
                break
            ring[head] = chunk[i]
            head = nxt
        self._head = head
        return n

    def _poll_cb(self, t):
        if self._busy:
            return
        try:
            self._pump()
        except OSError:
            pass

    def _take_lines(self):
        """Complete lines from the ring buffer (only allocates per line)."""
        if self._tail == self._head:
            return []
        out = []
        ring = self._ring
        line = self._line
        t = self._tail
        h = self._head
        n = self._llen
        while t != h:
            c = ring[t]
            t = (t + 1) & _MASK
            if c == 10:
                if n:
                    ln = bytes(line[:n]).strip()
                    if ln:
                        out.append(ln)
                n = 0
            elif n < _LINE:
                line[n] = c
                n += 1
        self._tail = t
        self._llen = n
        return out

    def _prompt_seen(self):
        """The '> ' text-entry prompt arrives without a newline."""
        line = self._line
        for i in range(self._llen):
            if line[i] == 62:
                self._llen = 0
                return True
        return False

    def _is_urc(self, line):
        for p in _URC:
            if line.startswith(p):
                return True
        return False

    def write(self, s):
        try:
            return self.bridge.write(s)
        except OSError:
            return False

    def cmd(self, s, timeout=2000, body=False):
        """Send an AT command and wait for OK/ERROR. Returns (ok, lines)."""
        if not self.present:
            return False, []
        prefix = None
        if s.startswith("AT+"):
            j = 3
            while j < len(s) and s[j] not in "=?":
                j += 1
            prefix = ("+" + s[3:j] + ":").encode()
        self._busy = True
        resp = []
        try:
            self._pending.extend(self._take_lines())
            if not self.write(s + "\r"):
                return False, []
            start = time.ticks_ms()
            while time.ticks_diff(time.ticks_ms(), start) < timeout:
                try:
                    self._pump()
                except OSError:
                    pass
                lines = self._take_lines()
                for i in range(len(lines)):
                    line = lines[i]
                    if line == b"OK" or line == b"ERROR" or line.startswith(b"+CME ERROR") or line.startswith(b"+CMS ERROR"):
                        self._pending.extend(lines[i + 1:])
                        if line != b"OK":
                            resp.append(line)
                        return line == b"OK", resp
                    if prefix and line.startswith(prefix):
                        resp.append(line)
                    elif body and resp:
                        resp.append(line)
                    elif self._is_urc(line):
                        self._pending.append(line)
                    elif line.startswith(b"AT"):
                        continue          # command echo
                    else:
                        resp.append(line)
                time.sleep_ms(5)
            return False, resp
        finally:
            self._busy = False

    # ---- main-loop hook ----------------------------------------------------
    def tick(self):
        if not self.present or self._in_tick or self._busy:
            return
        self._in_tick = True
        try:
            if self._pending or self._tail != self._head:
                lines = self._pending + self._take_lines()
                self._pending = []
                for line in lines:
                    self._urc(line)
            now = time.ticks_ms()
            if self.state == "PROBE":
                self._probe(now)
                return
            if self.state != "READY":
                return
            if self._sms_queue:
                self._read_sms(self._sms_queue.pop(0))
            if (self.call_status != "STANDBY" or time.ticks_diff(self._watch_until, now) > 0) \
                    and time.ticks_diff(now, self._next_clcc) >= 0:
                self._next_clcc = time.ticks_add(now, 800)
                self._poll_calls()
            if self.call_status == "STANDBY" and time.ticks_diff(now, self._next_net) >= 0:
                self._next_net = time.ticks_add(now, 20000 if self.registered else 5000)
                self._poll_network()
            if self.call_status == "STANDBY" and time.ticks_diff(now, self._next_store) >= 0:
                self._next_store = time.ticks_add(now, 90000)
                self._read_stored_sms()
        except OSError as e:
            print("CELL tick I/O:", e)
        finally:
            self._in_tick = False

    def _probe(self, now):
        if self._probe_ok:
            self._probe_ok = False
            if self.bridge.baud != cfg.MODEM_BAUD:
                # Found it at the factory default speed: move it to ours.
                self.cmd("AT+IPR=%d" % cfg.MODEM_BAUD, 500)
                time.sleep_ms(50)
                self.bridge.set_baud(cfg.MODEM_BAUD)
                time.sleep_ms(50)
                ok, _ = self.cmd("AT", 500)
                if not ok:
                    return
                self.cmd("AT&W", 1000)
            self._init_modem()
            return
        if time.ticks_diff(now, self._next_probe) < 0:
            return
        self._next_probe = time.ticks_add(now, 1500)
        self._probe_n += 1
        # Alternate between our speed and the factory default (115200).
        baud = cfg.MODEM_BAUD if self._probe_n % 2 else 115200
        if self.bridge.baud != baud:
            try:
                self.bridge.set_baud(baud)
            except OSError:
                return
        self.write("AT\r")
        if cfg.PWRKEY_GPIO is not None and not self._pulsed and \
                time.ticks_diff(now, self._probe_started) > 20000:
            self._pulsed = True
            print("CELL: pulsing PWRKEY")
            self._pwrkey(True)
            time.sleep_ms(1200)
            self._pwrkey(False)
            self._probe_started = now

    def _init_modem(self):
        for c in ("ATE0", "AT+CMEE=2", "AT+CLIP=1", "AT+CMGF=1", 'AT+CSCS="IRA"',
                  "AT+CSDH=1", "AT+CNMI=2,1,0,0,0", "AT+CVHU=0"):
            self.cmd(c, 1500)
        self._init_audio()
        self.cmd('AT+CPMS="SM","SM","SM"', 3000)
        ok, lines = self.cmd("AT+CPIN?", 2000)
        self.sim = "READY" if (ok and lines and b"READY" in lines[0]) else \
            (_dec(lines[0][7:]).strip() if lines else "NO SIM")
        self.state = "READY"
        self._next_net = 0
        self._next_store = time.ticks_add(time.ticks_ms(), 8000)
        print("CELL: modem ready, SIM", self.sim)
        self.notify("ready")

    # ---- unsolicited messages ----------------------------------------------
    def _urc(self, line):
        if self.state == "PROBE":
            if line == b"OK":
                self._probe_ok = True
            return
        if line == b"RING":
            self._watch_until = time.ticks_add(time.ticks_ms(), 8000)
            if self.call_status == "STANDBY":
                self._set_call("INCOMING")
        elif line.startswith(b"+CLIP:"):
            f = csv_fields(_dec(line[6:]))
            num = f[0] if f else ""
            self._watch_until = time.ticks_add(time.ticks_ms(), 8000)
            if num and num != self.call_number:
                self.call_number = num
                self.notify("number")
            if self.call_status == "STANDBY":
                self._set_call("INCOMING")
        elif line.startswith(b"VOICE CALL: BEGIN"):
            self._set_call("ACTIVE")
        elif line.startswith(b"VOICE CALL: END") or line in (b"NO CARRIER", b"BUSY", b"NO ANSWER"):
            self._set_call("STANDBY")
        elif line.startswith(b"MISSED_CALL"):
            self._set_call("STANDBY")
        elif line.startswith(b"+CMTI:"):
            f = csv_fields(_dec(line[6:]))
            try:
                self._sms_queue.append(int(f[1]))
            except (IndexError, ValueError):
                self._next_store = 0
        elif line.startswith(b"+CPIN:"):
            self.sim = "READY" if b"READY" in line else _dec(line[6:]).strip()
        elif line.startswith(b"+CREG:") or line.startswith(b"+CEREG:"):
            self._next_net = 0
        elif line in (b"RDY", b"*ATREADY"):
            # Modem rebooted on its own: run the setup again.
            print("CELL: modem restarted")
            self.state = "PROBE"
            self._probe_ok = True

    # ---- network -------------------------------------------------------------
    def _poll_network(self):
        ok, lines = self.cmd("AT+CSQ", 1000)
        if ok and lines:
            try:
                self.rssi = int(_dec(lines[0][5:]).split(",")[0].strip())
            except ValueError:
                self.rssi = 99
        r = self.rssi
        bars = 0 if r == 99 else 4 if r >= 20 else 3 if r >= 15 else 2 if r >= 10 else 1 if r >= 4 else 0
        reg = False
        for c in ("AT+CEREG?", "AT+CREG?"):
            ok, lines = self.cmd(c, 1000)
            if ok and lines:
                f = csv_fields(_dec(lines[0].split(b":", 1)[1]))
                if len(f) > 1 and f[1] in ("1", "5"):
                    reg = True
                    break
        if reg and (not self.operator or reg != self.registered):
            ok, lines = self.cmd("AT+COPS?", 2000)
            if ok and lines:
                f = csv_fields(_dec(lines[0][6:]))
                self.operator = f[2] if len(f) > 2 else ""
        if not reg:
            bars = 0
        changed = reg != self.registered
        self.registered = reg
        if bars != self.signal_strength or changed:
            self.signal_strength = bars
            self.notify("signal")
        if changed:
            self.notify("registration", reg)

    # ---- calls -----------------------------------------------------------------
    def _set_call(self, status):
        old = self.call_status
        if status == old:
            return
        self.call_status = status
        if status == "STANDBY":
            if old == "INCOMING" and not self._rejected:
                self.notify("missed", self.call_number)
            self.mic_muted = False
        self._rejected = False
        self.notify("status", _CODES[status])
        if status == "STANDBY":
            self.call_number = ""
            self.contact_name = None

    def _init_audio(self):
        """Read the modem's real volume range, then apply volume and gains."""
        ok, lines = self.cmd("AT+CLVL=?", 1500)
        if ok and lines:
            s = _dec(lines[0])
            try:
                lo, hi = s[s.index("(") + 1:s.index(")")].split("-")
                self.vol_min, self.vol_max = int(lo), int(hi)
            except (ValueError, IndexError):
                pass
        self.volume = max(self.vol_min, min(self.vol_max, self.volume))
        self.cmd("AT+CLVL=%d" % self.volume, 1500)
        if cfg.MIC_GAIN is not None:
            self.cmd("AT+CMICGAIN=%d" % cfg.MIC_GAIN, 1500)
        if cfg.OUT_GAIN is not None:
            self.cmd("AT+COUTGAIN=%d" % cfg.OUT_GAIN, 1500)

    def _poll_calls(self):
        ok, lines = self.cmd("AT+CLCC", 1500)
        if not ok:
            return
        best = None
        for line in lines:
            f = csv_fields(_dec(line[6:]))
            if len(f) < 5 or f[3] != "0":
                continue                   # not a voice call
            try:
                stat = int(f[2])
            except ValueError:
                continue
            if stat not in _CLCC_STATE:
                continue
            if best is None or stat < best[0]:
                best = (stat, f[5] if len(f) > 5 else "")
        if best is None:
            self._set_call("STANDBY")
            return
        stat, num = best
        if num and num != self.call_number:
            self.call_number = num
            self.notify("number")
        new = _CLCC_STATE[stat]
        if stat == 5 and self.call_status == "ACTIVE":
            new = "ACTIVE"                 # call waiting: keep current call
        self._set_call(new)

    def dial(self, number):
        n = clean_number(number)
        if not n or not self.ready():
            return False
        self.call_number = n
        ok, _ = self.cmd("ATD%s;" % n, 10000)
        if ok:
            self._watch_until = time.ticks_add(time.ticks_ms(), 8000)
            self._next_clcc = 0
            self._set_call("OUTGOING")
        return ok

    def answer_call(self):
        ok, _ = self.cmd("ATA", 5000)
        self._next_clcc = 0
        return ok

    def end_call(self):
        if self.call_status == "INCOMING":
            self._rejected = True
        ok, _ = self.cmd("AT+CHUP", 5000)
        if not ok:
            ok, _ = self.cmd("ATH", 5000)
        self._next_clcc = 0
        return ok

    def play_dtmf(self, key):
        if key in "0123456789*#":
            self.cmd("AT+VTS=%s" % key, 2000)

    def adjust_sound(self, key):
        self.volume = max(self.vol_min, min(self.vol_max, self.volume + (1 if key == "+" else -1)))
        self.cmd("AT+CLVL=%d" % self.volume, 1000)
        return self.volume

    def mute_mic(self):
        self.mic_muted = not self.mic_muted
        self.cmd("AT+CMUT=%d" % (1 if self.mic_muted else 0), 1000)

    # ---- texts -------------------------------------------------------------------
    def _body(self, lines, dcs=None):
        text = "\n".join(_dec(l) for l in lines)
        if dcs == 8 or (dcs is None and looks_hex(text)):
            try:
                text = ucs2_hex(text.replace("\n", ""))
            except ValueError:
                pass
        return text

    def _read_sms(self, idx):
        ok, lines = self.cmd("AT+CMGR=%d" % idx, 5000, body=True)
        if not ok or not lines:
            return
        f = csv_fields(_dec(lines[0][6:]))
        number = f[1] if len(f) > 1 else ""
        ts = f[3] if len(f) > 3 else ""
        dcs = None
        if len(f) > 7:
            try:
                dcs = int(f[7]) & 0x0C
            except ValueError:
                pass
        text = self._body(lines[1:], dcs)
        self.cmd("AT+CMGD=%d" % idx, 5000)
        self.notify("sms", number, text, compact_ts(ts))

    def _read_stored_sms(self):
        ok, lines = self.cmd('AT+CMGL="ALL"', 10000, body=True)
        if not ok:
            return
        msgs = []
        cur = None
        for line in lines:
            if line.startswith(b"+CMGL:"):
                f = csv_fields(_dec(line[6:]))
                cur = [f[0], f[2] if len(f) > 2 else "", f[4] if len(f) > 4 else "", []]
                msgs.append(cur)
            elif cur is not None:
                cur[3].append(line)
        for idx, number, ts, body in msgs:
            self.notify("sms", number, self._body(body), compact_ts(ts))
            self.cmd("AT+CMGD=%s" % idx, 5000)

    def send_sms(self, number, text):
        """Send a text. Blocks until the network accepts it (usually 2-6 s)."""
        n = clean_number(number)
        if not n or not self.ready():
            return False
        text = "".join(c if 32 <= ord(c) < 127 or c == "\n" else "?" for c in text)
        self._busy = True
        try:
            self._pending.extend(self._take_lines())
            self.write('AT+CMGS="%s"\r' % n)
            start = time.ticks_ms()
            prompt = False
            failed = False
            while time.ticks_diff(time.ticks_ms(), start) < 5000 and not failed:
                self._pump()
                for line in self._take_lines():
                    if b"ERROR" in line:
                        failed = True
                    elif self._is_urc(line):
                        self._pending.append(line)
                if self._prompt_seen():
                    prompt = True
                    break
                time.sleep_ms(10)
            if not prompt:
                self.write(b"\x1b")
                return False
            self.write(text.encode() + b"\x1a")
            start = time.ticks_ms()
            while time.ticks_diff(time.ticks_ms(), start) < 60000:
                self._pump()
                for line in self._take_lines():
                    if line.startswith(b"+CMGS:"):
                        continue
                    elif line == b"OK":
                        return True
                    elif b"ERROR" in line:
                        print("CELL send failed:", line)
                        return False
                    elif self._is_urc(line):
                        self._pending.append(line)
                time.sleep_ms(20)
            return False
        except OSError:
            return False
        finally:
            self._busy = False
