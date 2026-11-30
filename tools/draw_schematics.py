"""Generate the CarPhone-alt wiring schematics as SVG (no dependencies).

    python tools/draw_schematics.py docs/hardware/schematics

Colour code: red = 12 V supply, orange = 3.3 V, black = ground,
blue = digital (I2C/UART/GPIO), green = audio.
"""
import os
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)

COL = {"12v": "#c62828", "3v3": "#ef6c00", "gnd": "#222", "dig": "#1565c0",
       "aud": "#2e7d32", "ink": "#222", "box": "#f5f5f5", "note": "#555"}
FONT = "font-family='Helvetica,Arial,sans-serif'"


class Sheet:
    def __init__(self, w, h, title):
        self.w, self.h = w, h
        self.el = []
        self.text(20, 32, title, 20, weight="bold")

    # ---- primitives -------------------------------------------------------
    def text(self, x, y, s, size=13, anchor="start", color=None, weight="normal"):
        color = color or COL["ink"]
        for i, line in enumerate(s.split("\n")):
            line = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            self.el.append("<text x='%d' y='%d' %s font-size='%d' text-anchor='%s' fill='%s' font-weight='%s'>%s</text>"
                           % (x, y + i * (size + 3), FONT, size, anchor, color, weight, line))

    def line(self, pts, c="ink", w=2, dash=False):
        p = " ".join("%d,%d" % xy for xy in pts)
        d = " stroke-dasharray='6,4'" if dash else ""
        self.el.append("<polyline points='%s' fill='none' stroke='%s' stroke-width='%s'%s stroke-linejoin='round'/>"
                       % (p, COL.get(c, c), w, d))

    def dot(self, x, y, c="ink"):
        self.el.append("<circle cx='%d' cy='%d' r='4' fill='%s'/>" % (x, y, COL.get(c, c)))

    def rect(self, x, y, w, h, fill=None, stroke="ink", sw=2, rx=6):
        self.el.append("<rect x='%d' y='%d' width='%d' height='%d' rx='%d' fill='%s' stroke='%s' stroke-width='%s'/>"
                       % (x, y, w, h, rx, fill or COL["box"], COL.get(stroke, stroke), sw))

    # ---- symbols ------------------------------------------------------------
    def gnd(self, x, y):
        self.line([(x, y), (x, y + 10)], "gnd")
        for i, half in enumerate((12, 8, 4)):
            self.line([(x - half, y + 10 + i * 5), (x + half, y + 10 + i * 5)], "gnd")

    def net(self, x, y, name, c, side="left"):
        anchor = "end" if side == "left" else "start"
        dx = -8 if side == "left" else 8
        self.text(x + dx, y + 5, name, 13, anchor, COL[c], "bold")

    def module(self, x, y, w, title, left=(), right=(), pitch=34, top=58):
        n = max(len(left), len(right), 1)
        h = top + n * pitch
        self.rect(x, y, w, h)
        self.text(x + w // 2, y + 22, title, 14, "middle", weight="bold")
        pins = {}
        for i, (name, c) in enumerate(left):
            py = y + top + i * pitch
            self.line([(x - 22, py), (x, py)], c)
            self.text(x + 8, py + 5, name, 12)
            pins[name] = (x - 22, py)
        for i, (name, c) in enumerate(right):
            py = y + top + i * pitch
            self.line([(x + w, py), (x + w + 22, py)], c)
            self.text(x + w - 8, py + 5, name, 12, "end")
            pins[name] = (x + w + 22, py)
        return pins

    def fuse(self, x, y, label, c="12v"):            # horizontal, x = left end, 50 wide
        self.line([(x, y), (x + 10, y)], c)
        self.rect(x + 10, y - 8, 30, 16, "#fff", c, 2, 2)
        self.line([(x + 10, y), (x + 40, y)], c, 1)
        self.line([(x + 40, y), (x + 50, y)], c)
        self.text(x + 25, y - 14, label, 12, "middle")
        return x + 50

    def diode(self, x, y, label, c="12v", schottky=True):   # horizontal, anode left
        self.line([(x, y), (x + 15, y)], c)
        self.el.append("<polygon points='%d,%d %d,%d %d,%d' fill='%s'/>" % (x + 15, y - 9, x + 15, y + 9, x + 31, y, COL[c]))
        self.line([(x + 31, y - 10), (x + 31, y + 10)], c)
        if schottky:
            self.line([(x + 31, y - 10), (x + 36, y - 10), (x + 36, y - 6)], c, 2)
            self.line([(x + 31, y + 10), (x + 26, y + 10), (x + 26, y + 6)], c, 2)
        self.line([(x + 31, y), (x + 50, y)], c)
        self.text(x + 25, y - 16, label, 12, "middle")
        return x + 50

    def switch(self, x, y, label, c="12v"):
        self.line([(x, y), (x + 12, y)], c)
        self.el.append("<circle cx='%d' cy='%d' r='3' fill='none' stroke='%s' stroke-width='2'/>" % (x + 15, y, COL[c]))
        self.line([(x + 17, y - 1), (x + 38, y - 14)], c)
        self.el.append("<circle cx='%d' cy='%d' r='3' fill='none' stroke='%s' stroke-width='2'/>" % (x + 40, y, COL[c]))
        self.line([(x + 43, y), (x + 55, y)], c)
        self.text(x + 28, y - 20, label, 12, "middle")
        return x + 55

    def resistor_h(self, x, y, label, c="dig"):
        self.line([(x, y), (x + 10, y)], c)
        self.rect(x + 10, y - 7, 34, 14, "#fff", c, 2, 1)
        self.line([(x + 44, y), (x + 54, y)], c)
        self.text(x + 27, y - 13, label, 12, "middle")
        return x + 54

    def resistor_v(self, x, y, label, c="dig"):
        self.line([(x, y), (x, y + 10)], c)
        self.rect(x - 7, y + 10, 14, 34, "#fff", c, 2, 1)
        self.line([(x, y + 44), (x, y + 54)], c)
        self.text(x + 12, y + 32, label, 12)
        return y + 54

    def cap_v(self, x, y, label, c="12v"):
        self.line([(x, y), (x, y + 18)], c)
        self.line([(x - 14, y + 18), (x + 14, y + 18)], c, 3)
        self.line([(x - 14, y + 26), (x + 14, y + 26)], c, 3)
        self.line([(x, y + 26), (x, y + 44)], "gnd")
        self.text(x + 18, y + 18, label, 12)
        self.text(x - 20, y + 14, "+", 13)
        return y + 44

    def tvs_v(self, x, y, label):
        self.line([(x, y), (x, y + 14)], "12v")
        self.el.append("<polygon points='%d,%d %d,%d %d,%d' fill='%s'/>" % (x - 9, y + 30, x + 9, y + 30, x, y + 14, COL["12v"]))
        self.line([(x - 10, y + 14), (x + 10, y + 14)], "12v")
        self.line([(x - 10, y + 14), (x - 13, y + 10)], "12v")
        self.line([(x + 10, y + 14), (x + 13, y + 18)], "12v")
        self.line([(x, y + 30), (x, y + 44)], "gnd")
        self.text(x + 16, y + 26, label, 12)
        return y + 44

    def cell(self, x, y, label):                       # vertical cell, + on top
        self.line([(x - 14, y), (x + 14, y)], "12v", 3)
        self.line([(x - 8, y + 8), (x + 8, y + 8)], "12v", 5)
        self.text(x + 20, y + 9, label, 12)

    def save(self, name):
        svg = ("<svg xmlns='http://www.w3.org/2000/svg' width='%d' height='%d' viewBox='0 0 %d %d'>"
               "<rect width='100%%' height='100%%' fill='white'/>%s</svg>"
               % (self.w, self.h, self.w, self.h, "".join(self.el)))
        with open(os.path.join(OUT, name), "w") as f:
            f.write(svg)


# =============================================================================
# 00 - system overview
# =============================================================================
s = Sheet(1100, 470, "CarPhone-alt - system overview")
def box(x, y, w, h, t, c="ink"):
    s.rect(x, y, w, h, stroke=c)
    lines = t.split("\n")
    for i, ln in enumerate(lines):
        s.text(x + w // 2, y + h // 2 - (len(lines) - 1) * 8 + i * 16 + 5, ln, 13, "middle",
               weight="bold" if i == 0 else "normal")
box(30, 70, 190, 70, "Car 12 V\nfused, + ACC/ignition")
box(30, 220, 190, 90, "Portable pack\n3S 21700 + BMS\nUSB-C charger")
box(290, 150, 150, 70, "Diode-OR\n12V_SYS")
box(520, 60, 260, 110, "CarPhone main board\nPico 2 (RP2350) · display · keypad\nFSC-BT10xx BT · SD card")
box(520, 250, 200, 70, "SC16IS750\nI2C → UART bridge")
box(800, 250, 200, 80, "A7670SA core board\nLTE Cat-1 modem\n5 V from buck U4")
box(800, 380, 200, 60, "LTE antenna\n+ nano SIM")
box(800, 60, 200, 80, "Audio relays K1+K2\nFeasycom ↔ A7670\nahead of the amp")
box(800, 160, 200, 60, "CarPhone amp\n8 Ω speaker + mic")
s.line([(220, 105), (255, 105), (255, 170), (290, 170)], "12v", 3)
s.line([(220, 265), (255, 265), (255, 200), (290, 200)], "12v", 3)
s.line([(440, 185), (480, 185), (480, 115), (520, 115)], "12v", 3)
s.line([(480, 185), (480, 360), (900, 360), (900, 330)], "12v", 3)
s.text(640, 355, "12V_SYS → 5 V buck (U4)", 12, "middle", COL["12v"], "bold")
s.line([(620, 170), (620, 250)], "dig", 3); s.text(628, 215, "I2C (GP0/GP1)", 12, color=COL["dig"])
s.line([(720, 285), (800, 285)], "dig", 3); s.text(760, 278, "UART", 12, "middle", COL["dig"])
s.line([(900, 330), (900, 380)], "ink", 2)
s.line([(780, 100), (800, 100)], "aud", 3); s.text(782, 92, "BT", 11, color=COL["aud"])
s.line([(900, 140), (900, 160)], "aud", 3)
s.line([(1000, 290), (1040, 290), (1040, 100), (1000, 100)], "aud", 3); s.text(1046, 200, "audio", 12, color=COL["aud"])
s.line([(700, 250), (700, 225), (840, 225), (840, 140)], "dig", 2, dash=True); s.text(705, 242, "GPIO1", 11, color=COL["dig"])
s.save("00_system.svg")


# ---- extra symbols ----------------------------------------------------------
COL["5v"] = "#6a1b9a"


def nmos(s, gx, y, label):
    """Simple N-MOSFET: gate wire ends at gx; returns (drain_xy, source_xy)."""
    s.line([(gx, y - 22), (gx, y + 22)], "dig", 3)
    for a, b in ((-24, -8), (-6, 6), (8, 24)):
        s.line([(gx + 10, y + a), (gx + 10, y + b)], "ink", 3)
    s.line([(gx + 10, y - 16), (gx + 40, y - 16), (gx + 40, y - 40)], "ink")
    s.line([(gx + 10, y + 16), (gx + 40, y + 16), (gx + 40, y + 40)], "ink")
    s.line([(gx + 10, y), (gx + 40, y), (gx + 40, y + 16)], "ink")
    s.el.append("<polygon points='%d,%d %d,%d %d,%d' fill='%s'/>" % (gx + 12, y, gx + 20, y - 5, gx + 20, y + 5, COL["ink"]))
    s.text(gx + 50, y + 5, label, 12)
    return (gx + 40, y - 40), (gx + 40, y + 40)


def coil(s, x, ytop, label, c="ink"):
    """Relay coil, vertical, 50 px tall from ytop."""
    s.rect(x - 14, ytop, 28, 50, "#fff", c, 2, 2)
    s.line([(x - 14, ytop), (x + 14, ytop + 50)], c, 1)
    s.text(x + 20, ytop + 30, label, 12)


def spdt(s, x, y, c="aud"):
    """Form-C contact drawn at rest (COM-NC closed). Returns (com, nc, no)."""
    s.dot(x, y, c)
    s.line([(x, y), (x + 52, y - 18)], c, 3)
    s.dot(x + 60, y - 22, c)
    s.dot(x + 60, y + 22, c)
    return (x, y), (x + 60, y - 22), (x + 60, y + 22)


def buffer_left(s, x, y, label):
    """Non-inverting buffer pointing left: input at x+50, output at x."""
    s.el.append("<polygon points='%d,%d %d,%d %d,%d' fill='#fff' stroke='%s' stroke-width='2'/>"
                % (x + 44, y - 18, x + 44, y + 18, x + 8, y, COL["ink"]))
    s.line([(x, y), (x + 8, y)], "dig")
    s.line([(x + 44, y), (x + 52, y)], "dig")
    s.text(x + 26, y - 24, label, 11, "middle")


def cap_h(s, x, y, label, c="aud"):
    """Non-polar capacitor, horizontal, 40 px."""
    s.line([(x, y), (x + 16, y)], c)
    s.line([(x + 16, y - 10), (x + 16, y + 10)], c, 3)
    s.line([(x + 24, y - 10), (x + 24, y + 10)], c, 3)
    s.line([(x + 24, y), (x + 40, y)], c)
    s.text(x + 20, y - 15, label, 11, "middle")
    return x + 40


def cap_vg(s, x, y, label, c="aud", polar=False):
    """Capacitor from (x,y) down to ground."""
    s.line([(x, y), (x, y + 14)], c)
    s.line([(x - 10, y + 14), (x + 10, y + 14)], c, 3)
    s.line([(x - 10, y + 21), (x + 10, y + 21)], c, 3)
    s.line([(x, y + 21), (x, y + 32)], "gnd")
    s.gnd(x, y + 32)
    s.text(x + 14, y + 20, label, 11)
    if polar:
        s.text(x - 18, y + 12, "+", 12)


# =============================================================================
# 01 - modem link
# =============================================================================
s = Sheet(1320, 640, "Sheet 01 - Modem link (Pico 2 I2C → SC16IS750 → A7670SA)")
cp = s.module(40, 90, 240, "CarPhone · Pico 2 pins",
              right=[("GP0 / SDA  (pin 1)", "dig"), ("GP1 / SCL  (pin 2)", "dig"), ("3V3 OUT  (pin 36)", "3v3"),
                     ("GND  (pin 3)", "gnd"), ("VSYS  (pin 39)", "5v")])
br = s.module(500, 90, 230, "U1  SC16IS750 breakout",
              left=[("SDA", "dig"), ("SCL", "dig"), ("VDD (3.3 V)", "3v3"), ("GND", "gnd"), ("A0", "gnd"), ("A1", "gnd")],
              right=[("TX", "dig"), ("RX", "dig"), ("GPIO1", "dig"), ("GPIO0", "dig")])
md = s.module(1040, 90, 240, "U2  A7670SA core board",
              left=[("RXD", "dig"), ("TXD", "dig"), ("K / PWRKEY", "gnd"), ("VIN 5-16 V", "5v"), ("GND", "gnd")])
for a, b, c in (("GP0 / SDA  (pin 1)", "SDA", "dig"), ("GP1 / SCL  (pin 2)", "SCL", "dig"),
                ("3V3 OUT  (pin 36)", "VDD (3.3 V)", "3v3"), ("GND  (pin 3)", "GND", "gnd")):
    s.line([cp[a], br[b]], c, 2)
x, y = cp["VSYS  (pin 39)"]
s.line([(x, y), (x + 20, y), (x + 20, 420), (x + 60, 420)], "5v"); s.net(x + 60, 420, "VSYS → relay coils (sheet 03)", "5v", "right")
s.text(290, 66, "I2C bus already has 4.7 kΩ pull-ups (R1/R2 on the CarPhone board) and carries\n"
       "TCA9555 (0x20) + DS3231 (0x68). Disable/remove the breakout's own pull-ups if it has them.", 12, color=COL["note"])
for p in ("A0", "A1"):
    x, y = br[p]
    s.line([(x, y), (x - 30, y)], "gnd"); s.gnd(x - 30, y)
s.text(500, 370, "A0 = A1 = GND  →  I2C address 0x4D.  Breakout's I2C/SPI select = I2C.", 12, color=COL["note"])
# TX straight to modem RXD
s.line([br["TX"], md["RXD"]], "dig"); s.text(880, br["TX"][1] - 8, "TX → RXD  (3.3 V)", 11, "middle", COL["dig"])
# modem TXD -> buffer -> bridge RX
bx = 830
s.line([md["TXD"], (bx + 52, md["TXD"][1])], "dig")
buffer_left(s, bx, br["RX"][1], "U3 74LVC1G17")
s.line([(bx, br["RX"][1]), br["RX"]], "dig")
s.text(bx + 26, br["RX"][1] + 34, "VCC = 3V3 (pin 5), GND (pin 3)\nA = pin 2, Y = pin 4\nC2 100 nF at VCC", 10, "middle", COL["note"])
s.text(980, br["RX"][1] - 8, "TXD (3.3-4.3 V)", 11, "middle", COL["dig"])
x, y = md["K / PWRKEY"]; s.line([(x, y), (x - 14, y), (x - 14, y + 6)], "gnd"); s.gnd(x - 14, y + 6)
x, y = md["VIN 5-16 V"]; s.line([(x, y), (x - 60, y), (x - 60, 440), (x - 20, 440)], "5v"); s.net(x - 14, 445, "+5V_MDM from U4 (sheet 02)", "5v", "right")
x, y = md["GND"]; s.line([(x, y), (x - 30, y), (x - 30, y + 6)], "gnd"); s.gnd(x - 30, y + 6)
gx, gy = br["GPIO1"]
s.line([(gx, gy), (gx + 18, gy), (gx + 18, 470), (gx + 40, 470)], "dig"); s.net(gx + 40, 470, "AUDIO_SW → sheet 03", "dig", "right")
s.text(1160, 330, "K/PWRKEY tied to GND = auto power-on\n(common on SIMCom boards - confirm for yours;\nelse pulse K from GPIO0 via a transistor)\n"
       "SPK± / MIC± → sheet 03\nLTE MAIN u.FL → antenna", 11, "middle", COL["note"])
s.text(40, 520, "Why U3: the 23-pin core boards default to 3.3-4.3 V TTL on their UART. The 74LVC1G17 runs from 3V3 and its input\n"
       "tolerates up to 5.5 V, so a 4.3 V high from the modem can't overdrive the bridge's RX. GPIO0 is spare (optional PWRKEY driver).\n"
       "Bridge crystal 14.7456 MHz (else set BRIDGE_XTAL in cell_config.py). Keep UART wires short (<15 cm).", 12, color=COL["note"])
s.save("01_modem_link.svg")


# =============================================================================
# 02 - power
# =============================================================================
s = Sheet(1200, 700, "Sheet 02 - Power: car 12 V + portable 3S pack → 12V_SYS")
BUS = 760
# car path
y = 120
s.dot(190, y, "12v"); s.text(180, y - 6, "CAR +12 V\n(switched)", 12, "end")
s.line([(190, y), (230, y)], "12v")
x = s.fuse(230, y, "F1 2 A")
s.line([(x, y), (x + 90, y)], "12v"); s.dot(x + 40, y, "12v"); s.tvs_v(x + 40, y, "TVS SMBJ18A"); s.gnd(x + 40, y + 44)
x = s.diode(x + 90, y, "D1 SS54 / LM74700")
s.line([(x, y), (BUS, y)], "12v")
# bus
s.line([(BUS, y), (BUS, 470)], "12v", 4); s.net(BUS + 8, 100, "12V_SYS", "12v", "right")
# loads
s.line([(BUS, 160), (900, 160)], "12v"); s.dot(BUS, 160, "12v")
ld1 = s.module(900, 120, 240, "CarPhone 12 V input", left=[("+12V", "12v"), ("GND", "gnd")], top=40)
s.line([(BUS, 160), ld1["+12V"]], "12v")
x2, y2 = ld1["GND"]; s.line([(x2, y2), (x2 - 20, y2), (x2 - 20, y2 + 4)], "gnd"); s.gnd(x2 - 20, y2 + 4)
bk = s.module(830, 240, 170, "U4 buck 5 V 3 A\n(D36V28F5)", left=[("VIN", "12v"), ("GND", "gnd")], right=[("VOUT", "5v")], top=52)
s.line([(BUS, bk["VIN"][1]), bk["VIN"]], "12v"); s.dot(BUS, bk["VIN"][1], "12v")
x2, y2 = bk["GND"]; s.line([(x2, y2), (x2 - 14, y2), (x2 - 14, y2 + 4)], "gnd"); s.gnd(x2 - 14, y2 + 4)
md2 = s.module(1060, 240, 120, "A7670SA\nVIN", left=[("VIN", "5v")], top=52)
s.line([bk["VOUT"], md2["VIN"]], "5v")
s.text(1035, bk["VOUT"][1] - 8, "+5V_MDM", 11, "middle", COL["5v"], "bold")
s.dot(1030, bk["VOUT"][1], "5v"); s.line([(1030, bk["VOUT"][1]), (1030, bk["VOUT"][1] + 50)], "5v")
s.cap_v(1030, bk["VOUT"][1] + 50, "C1 470 µF 16 V low-ESR", "5v"); s.gnd(1030, bk["VOUT"][1] + 94)
s.text(830, 420, "U4 (input up to 50 V) shields the 5-16 V modem board from\ncar spikes and runs from the pack down to its 9 V cut-off.", 11, color=COL["note"])

# pack
py = 360
for i, lab in enumerate(("Cell 3  (B+)", "Cell 2", "Cell 1  (B-)")):
    s.cell(90, py + i * 50, lab)
s.line([(90, py + 8), (90, py + 50)], "12v"); s.line([(90, py + 58), (90, py + 100)], "12v")
s.text(40, py - 30, "3S1P Molicel P45B 21700\n9.0-12.6 V · 4.5 Ah · 48 Wh", 12, weight="bold")
bms = s.module(260, 330, 190, "BMS  3S 10 A", left=[("B+", "12v"), ("B2", "12v"), ("B1", "12v"), ("B-", "gnd")],
               right=[("P+", "12v"), ("P-", "gnd")], top=50, pitch=34)
s.line([(90, py), (90, py - 10), (200, py - 10), (200, bms["B+"][1]), bms["B+"]], "12v")
s.line([(90, py + 50), (215, py + 50), (215, bms["B2"][1]), bms["B2"]], "12v", 1.5)
s.line([(90, py + 100), (225, py + 100), (225, bms["B1"][1]), bms["B1"]], "12v", 1.5)
s.line([(90, py + 108), (90, py + 130), (232, py + 130), (232, bms["B-"][1]), bms["B-"]], "gnd")
s.text(110, py + 150, "balance taps to B1/B2", 11, color=COL["note"])
x, y = bms["P+"]
s.line([(x, y), (x + 20, y)], "12v"); s.dot(x + 20, y, "12v")
x = s.switch(x + 20, y, "SW1 on/off")
s.line([(x, y), (x + 30, y)], "12v")
x = s.fuse(x + 30, y, "F2 3 A")
s.line([(x, y), (x + 30, y)], "12v")
x = s.diode(x + 30, y, "D2 SS54")
s.line([(x, y), (BUS, y)], "12v"); s.dot(BUS, y, "12v")
x, y = bms["P-"]; s.line([(x, y), (x, y + 8)], "gnd"); s.gnd(x, y + 8)
# charger
ch = s.module(300, 540, 260, "Charger: USB-C 5 V → 12.6 V\n3S boost CC/CV (IP2326, 4 A)",
              left=[("5V IN (USB-C)", "3v3"), ("GND", "gnd")], right=[("BAT+", "12v"), ("BAT-", "gnd")], top=60)
bx, by = ch["BAT+"]
s.line([(bx, by), (bx + 30, by), (bx + 30, 470), (bms["P+"][0] + 20, 470), (bms["P+"][0] + 20, bms["P+"][1])], "12v")
x, y = ch["BAT-"]; s.line([(x, y), (x + 40, y), (x + 40, y + 6)], "gnd"); s.gnd(x + 40, y + 6)
x, y = ch["5V IN (USB-C)"]; s.text(x - 8, y - 12, "car USB port / any\nUSB charger / 12→5 V buck", 11, "end", COL["note"])
x, y = ch["GND"]; s.line([(x, y), (x - 20, y), (x - 20, y + 4)], "gnd"); s.gnd(x - 20, y + 4)
s.text(640, 560, "Notes\n• Car ACC/ignition wire goes to the CarPhone's ACC input only in the car harness.\n"
       "  On battery, start the phone with its power button and set Auto-Off to 0.\n"
       "• Charge from USB-C while driving; the diodes stop the car and pack back-feeding.\n"
       "• Build the pack with spot-welded nickel strip, not solder, and insulate it fully.\n"
       "• D1/D2 can be LM74700-Q1 ideal-diode modules for less heat and voltage drop.", 12, color=COL["note"])
s.save("02_power.svg")

# =============================================================================
# 03 - audio switch (relays) + modem mic bias
# =============================================================================
s = Sheet(1440, 820, "Sheet 03 - Audio switch: Feasycom ↔ A7670 ahead of the CarPhone amplifier")
# --- coil driver ---
y = 330
s.net(120, y, "AUDIO_SW", "dig"); s.text(40, y + 22, "(U1 GPIO1)", 11, color=COL["note"])
s.line([(120, y), (130, y)], "dig")
x = s.resistor_h(130, y, "R1 100 Ω")
s.line([(x, y), (250, y)], "dig"); s.dot(214, y, "dig")
s.resistor_v(214, y, ""); s.text(204, y + 32, "R2 100 kΩ", 12, "end"); s.gnd(214, y + 54)
drain, source = nmos(s, 250, y, "Q1 AO3400A")
s.gnd(source[0], source[1])
cy = drain[1]
s.line([drain, (drain[0], cy - 20)], "ink")
top = cy - 20
s.dot(drain[0], top)
s.line([(drain[0], top), (430, top)], "ink")
for cx, lab in ((350, "K1"), (430, "K2")):
    s.line([(cx, top), (cx, top - 20)], "ink")
    coil(s, cx, top - 70, lab + " coil")
    s.line([(cx, top - 70), (cx, top - 100)], "5v")
s.line([(drain[0], top), (drain[0], top - 30)], "ink")
s.el.append("<polygon points='%d,%d %d,%d %d,%d' fill='%s'/>" % (drain[0] - 9, top - 30, drain[0] + 9, top - 30, drain[0], top - 46, COL["ink"]))
s.line([(drain[0] - 10, top - 47), (drain[0] + 10, top - 47)], "ink")
s.line([(drain[0], top - 47), (drain[0], top - 100)], "5v")
s.text(drain[0] - 8, top - 34, "D3\n1N4148W", 11, "end")
s.line([(drain[0], top - 100), (430, top - 100)], "5v"); s.net(drain[0], top - 100, "VSYS", "5v")
s.text(30, 470, "K1, K2 = Omron G6K-2F-Y DC4.5 (DPDT, 4.5 V coil, 194 Ω, 23 mA;\nmust-operate 3.6 V) running from Pico VSYS (~4.6-4.8 V).\n"
       "Q1 sinks ~50 mA. R2 keeps both relays OFF at power-up and if\nthe bridge resets, so the stock Bluetooth path is the default.", 12, color=COL["note"])

# --- K1: speaker pair ---
X = 770
rows = [("K1a", "AMP_IN+", "Feasycom SPK_LP  (pin 49)", "A7670 SPK_P", "R3 0 Ω"),
        ("K1b", "AMP_IN−", "Feasycom SPK_LN  (pin 48)", "A7670 SPK_N", "R4 0 Ω")]
for i, (k, com, nc, no, r) in enumerate(rows):
    yy = 110 + i * 110
    c_, n_c, n_o = spdt(s, X, yy)
    s.line([(X - 140, yy), c_], "aud"); s.text(X - 146, yy + 5, com, 13, "end", COL["aud"], "bold")
    s.line([n_c, (X + 190, n_c[1])], "aud"); s.text(X + 198, n_c[1] + 5, nc + "   (NC, normal)", 12)
    xe = s.resistor_h(n_o[0], n_o[1], r, "aud")
    s.line([(xe, n_o[1]), (X + 190, n_o[1])], "aud"); s.text(X + 198, n_o[1] + 5, no + "   (NO, cell call)", 12)
    s.text(X + 18, yy + 40, k, 11, color=COL["note"])
s.text(X - 146, 300, "AMP_IN± = the trace from the Feasycom speaker output to the CarPhone's amplifier input.\n"
       "If your board uses SPK_RP/RN (pins 47/46) instead, use those. Never switch the 8 Ω speaker wires.\n"
       "Both codecs drive 1.8 V-domain differential outputs of similar level; R3/R4 can become a divider if too loud.", 11, color=COL["note"])

# --- K2: microphone pair with independent bias for the modem ---
rows = [("K2a", "MIC capsule +", "board's MIC net  → Feasycom MIC_LP (43), biased by MIC_BIAS (45)"),
        ("K2b", "MIC capsule −", "board's MIC− net → Feasycom MIC_LN (44) / GND")]
ybase = 480
nos = []
for i, (k, com, nc) in enumerate(rows):
    yy = ybase + i * 110
    c_, n_c, n_o = spdt(s, X, yy)
    s.line([(X - 140, yy), c_], "aud"); s.text(X - 146, yy + 5, com, 13, "end", COL["aud"], "bold")
    s.line([n_c, (X + 190, n_c[1])], "aud"); s.text(X + 198, n_c[1] + 5, nc + "   (NC)", 12)
    s.text(X + 18, yy + 40, k, 11, color=COL["note"])
    nos.append(n_o)
# K2a NO -> bias node -> C4 -> MIC_P
n_o = nos[0]
bx = X + 110
s.line([n_o, (bx, n_o[1])], "aud"); s.dot(bx, n_o[1], "aud")
s.line([(bx, n_o[1]), (bx, n_o[1] - 40)], "aud")
s.resistor_v(bx, n_o[1] - 94, "")
s.text(bx + 12, n_o[1] - 62, "R5 2.2 kΩ", 11)
s.line([(bx, n_o[1] - 94), (bx, n_o[1] - 104)], "3v3"); s.dot(bx, n_o[1] - 104, "3v3")
s.text(bx - 6, n_o[1] - 110, "VBIAS", 12, "end", COL["3v3"], "bold")
xe = cap_h(s, bx, n_o[1], "C4 1 µF")
s.line([(xe, n_o[1]), (X + 330, n_o[1])], "aud"); s.dot(X + 330, n_o[1], "aud")
s.line([(X + 330, n_o[1]), (X + 380, n_o[1])], "aud"); s.text(X + 388, n_o[1] + 5, "A7670 MIC_P", 12, weight="bold")
cap_vg(s, X + 330, n_o[1], "C6 33 pF")
# K2b NO -> GND
n_o2 = nos[1]
s.line([n_o2, (X + 90, n_o2[1]), (X + 90, n_o2[1] + 6)], "gnd"); s.gnd(X + 90, n_o2[1] + 6)
# MIC_N via C5 to GND
my = n_o2[1] + 60
s.text(X + 388, my + 5, "A7670 MIC_N", 12, weight="bold")
s.line([(X + 380, my), (X + 330, my)], "aud"); s.dot(X + 330, my, "aud")
cap_vg(s, X + 330, my, "C7 33 pF")
xe = cap_h(s, X + 250, my, "C5 1 µF")
s.line([(X + 290, my), (X + 330, my)], "aud")
s.line([(X + 250, my), (X + 230, my), (X + 230, my + 12)], "gnd"); s.gnd(X + 230, my + 12)
# VBIAS source
vx, vy = 150, 660
s.net(vx, vy, "3V3", "3v3")
s.line([(vx, vy), (vx + 10, vy)], "3v3")
x = s.resistor_h(vx + 10, vy, "R6 470 Ω", "3v3")
s.line([(x, vy), (x + 60, vy)], "3v3"); s.dot(x + 30, vy, "3v3")
cap_vg(s, x + 30, vy, "C3 22 µF", "3v3", True)
s.net(x + 60, vy, "VBIAS (≈3.1 V, filtered)", "3v3", "right")
s.text(30, 740, "During a cellular call the mic capsule is moved to its own bias network (R5 from filtered VBIAS) and AC-coupled into the A7670's\n"
       "differential mic input, so it works whether or not the modem biases its MIC pins internally. C6/C7 are optional RF filters like those\n"
       "in SIMCom's reference design. Identify AMP_IN± and the mic wires on your board before cutting anything.", 12, color=COL["note"])
s.save("03_audio_switch.svg")


# =============================================================================
# 04 - complete add-on board (netlist-driven) + NETLIST.md
# =============================================================================
# (ref, value / part, [(pin, net), ...]) - every connection of the add-on board.
PARTS = [
    ("J1", "CarPhone tap (wires to Pico 2 pins)", [("1 SDA (Pico 1)", "SDA"), ("2 SCL (Pico 2)", "SCL"), ("3 GND (Pico 3)", "GND"),
                                                  ("4 3V3 (Pico 36)", "+3V3"), ("5 VSYS (Pico 39)", "VSYS")]),
    ("J2", "Audio tap (cut traces on CarPhone board)", [("1 amp input +", "AMP_IN_P"), ("2 amp input −", "AMP_IN_N"),
                                                        ("3 Feasycom SPK_LP (49)", "BT_SPK_P"), ("4 Feasycom SPK_LN (48)", "BT_SPK_N"),
                                                        ("5 mic capsule +", "MICCAP_P"), ("6 mic capsule −", "MICCAP_N"),
                                                        ("7 board MIC net (→43)", "BT_MIC_P"), ("8 board MIC− net (→44)", "BT_MIC_N")]),
    ("J3", "Power in (sheet 02)", [("1 +12V_SYS", "+12V_SYS"), ("2 GND", "GND")]),
    ("U4", "5 V 3 A buck (Pololu D36V28F5)", [("VIN", "+12V_SYS"), ("GND", "GND"), ("VOUT", "+5V_MDM")]),
    ("U1", "SC16IS750 breakout (14.7456 MHz)", [("VDD", "+3V3"), ("GND", "GND"), ("SDA", "SDA"), ("SCL", "SCL"), ("A0", "GND"),
                                                ("A1", "GND"), ("TX", "UART_TX"), ("RX", "UART_RX"), ("GPIO1", "AUDIO_SW")]),
    ("U2", "A7670SA core board, 23-pin", [("VIN", "+5V_MDM"), ("GND", "GND"), ("RXD", "UART_TX"), ("TXD", "MDM_TXD"),
                                          ("K (PWRKEY)", "GND"), ("SPK_P", "MDM_SPK_P"), ("SPK_N", "MDM_SPK_N"),
                                          ("MIC_P", "MDM_MIC_P"), ("MIC_N", "MDM_MIC_N")]),
    ("U3", "74LVC1G17 buffer (SOT-23-5)", [("1 NC", "—"), ("2 A", "MDM_TXD"), ("3 GND", "GND"), ("4 Y", "UART_RX"), ("5 VCC", "+3V3")]),
    ("K1", "G6K-2F-Y DC4.5 relay (speaker)", [("COIL+", "VSYS"), ("COIL−", "COIL_N"), ("COM1", "AMP_IN_P"), ("NC1", "BT_SPK_P"),
                                              ("NO1", "MDM_SPK_P_R"), ("COM2", "AMP_IN_N"), ("NC2", "BT_SPK_N"), ("NO2", "MDM_SPK_N_R")]),
    ("K2", "G6K-2F-Y DC4.5 relay (mic)", [("COIL+", "VSYS"), ("COIL−", "COIL_N"), ("COM1", "MICCAP_P"), ("NC1", "BT_MIC_P"),
                                          ("NO1", "MIC_BIASED"), ("COM2", "MICCAP_N"), ("NC2", "BT_MIC_N"), ("NO2", "GND")]),
    ("Q1", "AO3400A N-MOSFET (SOT-23)", [("G", "AUDIO_SW_G"), ("D", "COIL_N"), ("S", "GND")]),
    ("D3", "1N4148W flyback", [("A", "COIL_N"), ("K", "VSYS")]),
    ("R1", "100 Ω", [("1", "AUDIO_SW"), ("2", "AUDIO_SW_G")]),
    ("R2", "100 kΩ", [("1", "AUDIO_SW_G"), ("2", "GND")]),
    ("R3", "0 Ω (or divider)", [("1", "MDM_SPK_P_R"), ("2", "MDM_SPK_P")]),
    ("R4", "0 Ω (or divider)", [("1", "MDM_SPK_N_R"), ("2", "MDM_SPK_N")]),
    ("R5", "2.2 kΩ mic bias", [("1", "VBIAS"), ("2", "MIC_BIASED")]),
    ("R6", "470 Ω", [("1", "+3V3"), ("2", "VBIAS")]),
    ("C1", "470 µF 16 V", [("+", "+5V_MDM"), ("−", "GND")]),
    ("C2", "100 nF", [("1", "+3V3"), ("2", "GND")]),
    ("C3", "22 µF 6.3 V", [("+", "VBIAS"), ("−", "GND")]),
    ("C4", "1 µF X7R", [("1", "MIC_BIASED"), ("2", "MDM_MIC_P")]),
    ("C5", "1 µF X7R", [("1", "MDM_MIC_N"), ("2", "GND")]),
    ("C6", "33 pF (opt.)", [("1", "MDM_MIC_P"), ("2", "GND")]),
    ("C7", "33 pF (opt.)", [("1", "MDM_MIC_N"), ("2", "GND")]),
]


def net_class(n):
    if n in ("GND", "—"):
        return "gnd"
    if n.startswith("+12V"):
        return "12v"
    if n in ("+3V3", "VBIAS"):
        return "3v3"
    if n in ("VSYS", "+5V_MDM"):
        return "5v"
    if any(k in n for k in ("SPK", "MIC", "AMP")):
        return "aud"
    return "dig"


def part_box(s, x, y, w, ref, val, pins):
    h = 44 + len(pins) * 22
    s.rect(x, y, w, h)
    s.text(x + 10, y + 20, ref, 14, weight="bold")
    s.text(x + 44, y + 20, val, 11, color=COL["note"])
    for i, (pin, net) in enumerate(pins):
        py = y + 44 + i * 22
        s.text(x + 10, py + 4, pin, 11)
        c = net_class(net)
        s.line([(x + w, py), (x + w + 18, py)], c)
        s.text(x + w + 22, py + 4, net, 11, color=COL[c], weight="bold")
    return h


s = Sheet(1500, 1180, "Sheet 04 - Complete add-on board (every connection; nets with the same name are connected)")
cols = [(30, ["J1", "J3", "U1", "U3"]), (530, ["U2", "J2", "Q1", "D3"]), (1030, ["K1", "K2", "U4"])]
byref = {p[0]: p for p in PARTS}
for x0, refs in cols:
    y0 = 60
    for r in refs:
        ref, val, pins = byref[r]
        h = part_box(s, x0, y0, 290, ref, val, pins)
        y0 += h + 18
# two-pin parts in rows along the bottom
rows = [["R1", "R2", "R3", "R4", "R5", "R6"], ["C1", "C2", "C3", "C4", "C5", "C6"], ["C7"]]
for ri, refs in enumerate(rows):
    x0 = 30
    for r in refs:
        ref, val, pins = byref[r]
        part_box(s, x0, 800 + ri * 125, 110, ref, "", pins)
        s.text(x0 + 10, 795 + ri * 125, val, 10, color=COL["note"])
        x0 += 245
s.save("04_addon_board.svg")

# netlist markdown
nets = {}
for ref, val, pins in PARTS:
    for pin, net in pins:
        if net != "—":
            nets.setdefault(net, []).append("%s.%s" % (ref, pin.split(" ")[0] if pin[0].isdigit() else pin))
md_lines = ["# Add-on board netlist", "",
            "Generated by `tools/draw_schematics.py` from the same data as [sheet 04](schematics/04_addon_board.svg).", "",
            "## Parts", "", "| Ref | Part | Pins → nets |", "|---|---|---|"]
for ref, val, pins in PARTS:
    md_lines.append("| %s | %s | %s |" % (ref, val, ", ".join("%s → **%s**" % (p, n) for p, n in pins)))
md_lines += ["", "## Nets", "", "| Net | Connects |", "|---|---|"]
for net in sorted(nets):
    md_lines.append("| **%s** | %s |" % (net, ", ".join(nets[net])))
md_lines += ["", "Relay pins are named by function (COIL±, COM/NC/NO); map them to physical pins with the Omron G6K datasheet."]
NETLIST_MD = "\n".join(md_lines) + "\n"


# =============================================================================
# 05 - 3-way analog switch option for a future CarPhone board revision
# =============================================================================
s = Sheet(1400, 860, "Sheet 05 - Option for a new board revision: 3-way solid-state audio switch (TS3A5017)")
u = s.module(560, 100, 300, "U10  TS3A5017  (TSSOP-16)",
             left=[("6  1S1", "aud"), ("5  1S2", "aud"), ("4  1S3", "aud"), ("3  1S4", "aud"),
                   ("10  2S1", "aud"), ("11  2S2", "aud"), ("12  2S3", "aud"), ("13  2S4", "aud")],
             right=[("1D  7", "aud"), ("2D  9", "aud"), ("V+  16", "3v3"), ("GND  8", "gnd"),
                    ("1EN  1", "gnd"), ("2EN  15", "gnd"), ("IN1  14", "dig"), ("IN2  2", "dig")], pitch=36)
src = [("6  1S1", "Feasycom SPK_LP (49)"), ("5  1S2", "A7670 SPK_P"), ("4  1S3", "MCU audio (filtered GP22)"), ("3  1S4", "VMID (mute)"),
       ("10  2S1", "Feasycom SPK_LN (48)"), ("11  2S2", "A7670 SPK_N"), ("12  2S3", "VMID (MCU ref.)"), ("13  2S4", "VMID (mute)")]
for pin, label in src:
    x, y = u[pin]
    s.line([(x, y), (x - 40, y)], "aud")
    s.text(x - 48, y + 5, label, 12, "end", COL["aud"] if "VMID" not in label else COL["3v3"], "bold")
x, y = u["1D  7"]; s.line([(x, y), (x + 40, y)], "aud"); s.net(x + 40, y, "→ C 1 µF → AMP_IN+", "aud", "right")
x, y = u["2D  9"]; s.line([(x, y), (x + 40, y)], "aud"); s.net(x + 40, y, "→ C 1 µF → AMP_IN−", "aud", "right")
x, y = u["V+  16"]; s.line([(x, y), (x + 40, y)], "3v3"); s.net(x + 40, y, "3V3  (+100 nF to GND)", "3v3", "right")
for p in ("GND  8", "1EN  1", "2EN  15"):
    x, y = u[p]; s.line([(x, y), (x + 30, y), (x + 30, y + 6)], "gnd"); s.gnd(x + 30, y + 6)
s.text(u["1EN  1"][0] + 50, u["1EN  1"][1] + 5, "EN active-low: tied low = always enabled", 11, color=COL["note"])
x, y = u["IN1  14"]; s.line([(x, y), (x + 40, y)], "dig"); s.net(x + 40, y, "SEL0  (GPIO)", "dig", "right")
x, y = u["IN2  2"]; s.line([(x, y), (x + 40, y)], "dig"); s.net(x + 40, y, "SEL1  (GPIO)", "dig", "right")
# truth table
tx, ty = 980, 470
s.rect(tx, ty, 380, 170, "#fff")
s.text(tx + 12, ty + 24, "Selection (EN = low)", 13, weight="bold")
for i, row in enumerate(["IN2 IN1   path to amplifier", " L    L    S1 = Bluetooth (Feasycom)", " L    H    S2 = cellular (A7670)",
                         " H    L    S3 = MCU sounds / ringtones", " H    H    S4 = mute (VMID)"]):
    s.text(tx + 12, ty + 52 + i * 22, row, 12, weight="bold" if i == 0 else "normal")
# VMID
s.text(40, 470, "VMID: 3V3 → 10 kΩ → VMID → 10 kΩ → GND, 10 µF to GND.\nIt's the quiet reference for the unused leg of single-ended\nMCU audio and for 'mute'.", 12, color=COL["note"])
s.text(40, 560, "Microphone on a new revision - no switch needed:\n"
       "one mic bias network (e.g. 2.2 kΩ from a filtered 2.5-3 V rail) keeps the capsule\n"
       "always powered, and the capsule feeds BOTH codecs through 1 µF caps\n"
       "(Feasycom MIC_LP/LN 43/44 and A7670 MIC_P/N). Whichever chip is on a call uses it.", 12, color=COL["note"])
s.text(40, 700, "Why TS3A5017: dual 4:1 (one chip switches both legs of the differential speaker pair), 2.3-3.6 V supply, ~11 Ω on-resistance\n"
       "(negligible into a high-impedance amp input), signals 0 V to V+. The Feasycom and A7670 outputs are 1.8 V-domain and the\n"
       "MCU audio is 0-3.3 V, so every source stays inside the rails. Output is AC-coupled into the amplifier, so DC offsets between\n"
       "sources don't matter. It replaces both the board's existing MCU/BT selector and relays K1/K2. Check the function table in TI's\n"
       "datasheet when laying it out.", 12, color=COL["note"])
s.save("05_three_way_switch.svg")

with open(os.path.join(OUT, "..", "NETLIST.md"), "w", encoding="utf-8") as f:
    f.write(NETLIST_MD)
print("schematics written to", OUT)
