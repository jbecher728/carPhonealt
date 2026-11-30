"""Simulate the SC16IS750 bridge + an A7670-style modem and drive modem.py."""
import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__))
ROOT = _os.path.dirname(HERE)
FW = _os.path.join(ROOT, "firmware", "SD_card")

import sys, time, types
sys.path.insert(0, _os.path.join(FW, "Update"))

# ---- MicroPython shims -------------------------------------------------------
_clock = [0]
time.ticks_ms = lambda: _clock[0]
time.ticks_diff = lambda a, b: a - b
time.ticks_add = lambda a, b: a + b
def _sleep_ms(ms):
    _clock[0] += ms
    MODEM.run()
time.sleep_ms = _sleep_ms
machine = types.ModuleType("machine")
class Timer:
    PERIODIC = 1; ONE_SHOT = 0
    def __init__(self, *a, **k): self.cb = None
    def init(self, period=0, mode=0, callback=None): self.cb = callback
    def deinit(self): self.cb = None
machine.Timer = Timer
sys.modules["machine"] = machine


class FakeModem:
    def __init__(self):
        self.baud = 115200
        self.echo = True
        self.inbuf = b""
        self.out = b""
        self.prompt = None
        self.sms = {}            # idx -> (number, ts, text, dcs)
        self.calls = []          # [id, dir, stat, number]
        self.sent = []
        self.log = []

    def feed(self, data, baud):
        if baud != self.baud:
            return               # wrong speed = garbage, ignored
        self.inbuf += data

    def emit(self, s):
        self.out += s.encode() if isinstance(s, str) else s

    def urc(self, s):
        self.emit("\r\n" + s + "\r\n")

    def run(self):
        while True:
            if self.prompt is not None:
                if b"\x1a" in self.inbuf:
                    text, self.inbuf = self.inbuf.split(b"\x1a", 1)
                    self.sent.append((self.prompt, text.decode()))
                    self.prompt = None
                    self.urc("+CMGS: 12")
                    self.urc("OK")
                    continue
                if b"\x1b" in self.inbuf:
                    self.inbuf = self.inbuf.split(b"\x1b", 1)[1]; self.prompt = None
                    continue
                return
            if b"\r" not in self.inbuf:
                return
            line, self.inbuf = self.inbuf.split(b"\r", 1)
            self.handle(line.decode().strip())

    def handle(self, c):
        self.log.append(c)
        if self.echo:
            self.emit(c + "\r")
        ok = lambda: self.urc("OK")
        if c == "AT+CLVL=?":
            self.urc("+CLVL: (0-7)"); ok()
        elif c == "AT" or c in ("AT&W", "AT+CMEE=2", "AT+CLIP=1", "AT+CMGF=1", 'AT+CSCS="IRA"',
                             "AT+CSDH=1", "AT+CNMI=2,1,0,0,0", "AT+CVHU=0") or c.startswith("AT+CLVL") \
                or c.startswith("AT+CMUT") or c.startswith("AT+VTS"):
            ok()
        elif c == "ATE0":
            self.echo = False; ok()
        elif c.startswith("AT+IPR="):
            ok(); self.flush_now = True; self.baud = int(c[7:])
        elif c.startswith("AT+CPMS"):
            self.urc("+CPMS: 0,30,0,30,0,30"); ok()
        elif c == "AT+CPIN?":
            self.urc("+CPIN: READY"); ok()
        elif c == "AT+CSQ":
            self.urc("+CSQ: 21,99"); ok()
        elif c == "AT+CEREG?":
            self.urc("+CEREG: 0,1"); ok()
        elif c == "AT+CREG?":
            self.urc("+CREG: 0,1"); ok()
        elif c == "AT+COPS?":
            self.urc('+COPS: 0,0,"T-Mobile",7'); ok()
        elif c.startswith("AT+CMGR="):
            i = int(c[8:]); n, ts, text, dcs = self.sms[i]
            self.urc('+CMGR: "REC UNREAD","%s","","%s",145,4,0,%d,"+12063130004",145,%d' % (n, ts, dcs, len(text)))
            self.emit(text + "\r\n"); ok()
        elif c.startswith("AT+CMGD="):
            self.sms.pop(int(c[8:]), None); ok()
        elif c == 'AT+CMGL="ALL"':
            for i, (n, ts, text, dcs) in sorted(self.sms.items()):
                self.emit('\r\n+CMGL: %d,"REC UNREAD","%s","","%s",145,%d\r\n%s' % (i, n, ts, len(text), text))
            self.emit("\r\n"); ok()
        elif c.startswith("AT+CMGS="):
            self.prompt = c[9:-1]; self.emit("\r\n> ")
        elif c.startswith("ATD"):
            self.calls = [[1, 0, 2, c[3:-1]]]; ok()
        elif c == "ATA":
            self.calls[0][2] = 0; ok(); self.urc("VOICE CALL: BEGIN")
        elif c == "AT+CHUP":
            self.calls = []; ok(); self.urc("VOICE CALL: END: 0:05")
        elif c == "AT+CLCC":
            for cid, d, st, n in self.calls:
                self.urc('+CLCC: %d,%d,%d,0,0,"%s",145' % (cid, d, st, n))
            ok()
        else:
            self.urc("ERROR")


MODEM = FakeModem()


class FakeI2C:
    """SC16IS750 register model at 0x4D (XTAL 14.7456 MHz)."""
    def __init__(self):
        self.lcr = 0; self.dll = 0; self.dlh = 0; self.spr = 0
        self.iodir = 0; self.iostate = 0; self.fifo = b""
    def scan(self): return [0x20, 0x4D, 0x68]
    @property
    def baud(self):
        div = self.dll | (self.dlh << 8)
        return 14745600 // (16 * div) if div else 0
    last = 0
    overruns = 0
    def _pull(self):
        MODEM.run()
        # bytes arrive at line speed: baud/10 bytes per second
        budget = max(1, (_clock[0] - self.last) * MODEM.baud // 10000)
        self.last = _clock[0]
        chunk, MODEM.out = MODEM.out[:budget], MODEM.out[budget:]
        if self.baud != MODEM.baud:
            return                      # wrong speed: garbage, dropped
        self.fifo += chunk
        if len(self.fifo) > 64:
            self.overruns += 1
            self.fifo = self.fifo[:64]   # overrun
    def writeto_mem(self, addr, sub, buf):
        assert addr == 0x4D
        reg = sub >> 3; v = bytes(buf)
        if reg == 0 and not (self.lcr & 0x80):
            MODEM.feed(v, self.baud); MODEM.run(); return
        b = v[0]
        if reg == 0: self.dll = b
        elif reg == 1 and self.lcr & 0x80: self.dlh = b
        elif reg == 3: self.lcr = b
        elif reg == 7: self.spr = b
        elif reg == 0x0A: self.iodir = b
        elif reg == 0x0B: self.iostate = b
    def readfrom_mem_into(self, addr, sub, buf):
        if sub >> 3 == 0:                      # RHR burst read
            n = len(buf)
            assert n <= len(self.fifo), "read past FIFO level"
            buf[:] = self.fifo[:n]; self.fifo = self.fifo[n:]
            return
        buf[0] = self._reg(sub >> 3)
    def _reg(self, reg):
        if reg == 9:
            self._pull(); return min(len(self.fifo), 64)
        if reg == 8: return 64
        if reg == 7: return self.spr
        if reg == 3: return self.lcr
        if reg == 5: return 0x60
        if reg == 0x0B: return self.iostate
        return 0
    def readfrom_mem(self, addr, sub, n):
        assert sub >> 3 == 0
        d, self.fifo = self.fifo[:n], self.fifo[n:]
        return d


import cell_config
cell_config.MODEM_BAUD = 9600
from modem import Modem

i2c = FakeI2C()
m = Modem(i2c)
events = []
for name in ("status", "number", "signal", "registration", "sms", "missed", "ready"):
    m.listeners[name] = [lambda *a, _n=name: events.append((_n,) + a)]

def spin(ms=3000, step=20):
    end = _clock[0] + ms
    while _clock[0] < end:
        _clock[0] += step
        if m._timer.cb: m._timer.cb(None)
        m.tick()

assert m.start(), "bridge not detected"
assert m._timer.cb is not None
assert i2c.iodir & 0x02, "audio GPIO not set as output"
spin(8000)
assert m.state == "READY", m.state
assert MODEM.baud == 9600, "modem not moved to 9600"
assert ("ready",) in events
assert (m.vol_min, m.vol_max) == (0, 7), (m.vol_min, m.vol_max)
assert "AT+CLVL=4" in MODEM.log and not any(c.startswith("AT+CMICGAIN") for c in MODEM.log)
print("boot OK  (log:", MODEM.log[:4], "...)  volume range", m.vol_min, "-", m.vol_max)

spin(1000)
assert m.registered and m.operator == "T-Mobile" and m.signal_strength == 4, (m.registered, m.operator, m.signal_strength)
assert ("registration", True) in events
print("network OK:", m.operator, m.signal_strength, "bars")

# incoming text (plain + UCS2)
MODEM.sms[3] = ("+15551234567", "24/11/28,13:44:00-20", "Running late, see you at 7", 0)
MODEM.urc('+CMTI: "SM",3')
MODEM.sms[4] = ("+15557654321", "24/11/28,13:45:10-20", "004800690020D83DDE00", 8)
MODEM.urc('+CMTI: "SM",4')
spin(500)
sms = [e for e in events if e[0] == "sms"]
assert sms[0] == ("sms", "+15551234567", "Running late, see you at 7", "2411281344"), sms[0]
assert sms[1][2] == "Hi ?", repr(sms[1][2])
assert 3 not in MODEM.sms and 4 not in MODEM.sms, "not deleted from SIM"
print("receive OK:", sms[0][2], "|", sms[1][2])

# stored (missed while off) texts picked up by the periodic CMGL sweep
MODEM.sms[7] = ("+15550001111", "24/11/28,09:00:00-20", "Stored one", 0)
m._next_store = 0
spin(200)
assert events[-1][0] == "sms" and events[-1][2] == "Stored one", events[-1]
print("stored sweep OK")

# send a text
assert m.send_sms("+1 (555) 123-4567", "On my way!")
assert MODEM.sent[-1] == ("+15551234567", "On my way!"), MODEM.sent
print("send OK:", MODEM.sent[-1])

# outgoing call
events.clear()
assert m.dial("5551234567")
assert m.call_status == "OUTGOING" and ("status", 4) in events
MODEM.calls[0][2] = 3          # alerting
spin(1000)
MODEM.calls[0][2] = 0          # answered by far end
MODEM.urc("VOICE CALL: BEGIN")
spin(1000)
assert m.call_status == "ACTIVE" and ("status", 6) in events
m.play_dtmf("5"); assert "AT+VTS=5" in MODEM.log
for _ in range(6): m.adjust_sound("+")
assert m.volume == 7 and MODEM.log[-1] == "AT+CLVL=7", (m.volume, MODEM.log[-1])
m.mute_mic(); assert m.mic_muted
m.end_call()
spin(1000)
assert m.call_status == "STANDBY" and events[-1] == ("status", 3), events[-3:]
print("outgoing call OK:", [e for e in events if e[0] == "status"])

# incoming call answered
events.clear()
MODEM.calls = [[1, 1, 4, "+15559876543"]]
MODEM.urc("RING"); MODEM.urc('+CLIP: "+15559876543",145,"",0,"",0')
spin(300)
assert m.call_status == "INCOMING" and m.call_number == "+15559876543", (m.call_status, m.call_number)
m.answer_call(); spin(1000)
assert m.call_status == "ACTIVE"
MODEM.calls = []; MODEM.urc("NO CARRIER"); spin(500)
assert m.call_status == "STANDBY"
assert not [e for e in events if e[0] == "missed"]
print("incoming call OK")

# incoming call missed (caller hangs up)
events.clear()
MODEM.calls = [[1, 1, 4, "+15550002222"]]
MODEM.urc("RING"); MODEM.urc('+CLIP: "+15550002222",145')
spin(1000)
MODEM.calls = []
spin(1500)
assert ("missed", "+15550002222") in events, events
print("missed call OK")

# rejected call should not count as missed
events.clear()
MODEM.calls = [[1, 1, 4, "+15550003333"]]
MODEM.urc("RING"); spin(900)
m.end_call(); spin(1000)
assert m.call_status == "STANDBY" and not [e for e in events if e[0] == "missed"], events
print("reject OK")

# audio switch GPIO
m.set_audio(True); assert i2c.iostate & 0x02
m.set_audio(False); assert not i2c.iostate & 0x02
print("audio switch OK")
assert i2c.overruns == 0, i2c.overruns
assert m.dropped == 0, m.dropped
# ring buffer wrap-around: push > 512 bytes of URC traffic through it
for i in range(60):
    MODEM.urc("+CREG: 1")
spin(3000)
assert m._tail == m._head and m.dropped == 0, (m._tail, m._head, m.dropped)
print("ring wrap OK")
print("ALL MODEM TESTS PASSED (no FIFO overruns)")
