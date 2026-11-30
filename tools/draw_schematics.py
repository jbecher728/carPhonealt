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
box(800, 250, 200, 80, "A7670SA core board\nLTE Cat-1 modem\n5-16 V in")
box(800, 380, 200, 60, "LTE antenna\n+ nano SIM")
box(800, 60, 200, 80, "Audio relays K1+K2\nhandset → modem\nduring cell calls")
box(800, 160, 200, 60, "Handset\nspeaker + mic")
s.line([(220, 105), (255, 105), (255, 170), (290, 170)], "12v", 3)
s.line([(220, 265), (255, 265), (255, 200), (290, 200)], "12v", 3)
s.line([(440, 185), (480, 185), (480, 115), (520, 115)], "12v", 3)
s.line([(480, 185), (480, 360), (900, 360), (900, 330)], "12v", 3)
s.text(600, 355, "12V_SYS", 12, "middle", COL["12v"], "bold")
s.line([(620, 170), (620, 250)], "dig", 3); s.text(628, 215, "I2C (GP0/GP1)", 12, color=COL["dig"])
s.line([(720, 285), (800, 285)], "dig", 3); s.text(760, 278, "UART", 12, "middle", COL["dig"])
s.line([(900, 330), (900, 380)], "ink", 2)
s.line([(780, 100), (800, 100)], "aud", 3); s.text(782, 92, "BT", 11, color=COL["aud"])
s.line([(900, 140), (900, 160)], "aud", 3)
s.line([(1000, 290), (1040, 290), (1040, 100), (1000, 100)], "aud", 3); s.text(1046, 200, "audio", 12, color=COL["aud"])
s.line([(700, 250), (700, 225), (840, 225), (840, 140)], "dig", 2, dash=True); s.text(705, 242, "GPIO1", 11, color=COL["dig"])
s.save("00_system.svg")

# =============================================================================
# 01 - modem link
# =============================================================================
s = Sheet(1200, 580, "Sheet 01 - Modem link (I2C → UART → A7670SA)")
cp = s.module(40, 90, 230, "CarPhone · Pico 2 pins",
              right=[("GP0 / SDA  (pin 1)", "dig"), ("GP1 / SCL  (pin 2)", "dig"), ("3V3 OUT  (pin 36)", "3v3"), ("GND  (pin 3)", "gnd")])
br = s.module(470, 90, 230, "U1  SC16IS750 breakout",
              left=[("SDA", "dig"), ("SCL", "dig"), ("VDD (3.3 V)", "3v3"), ("GND", "gnd"), ("A0", "gnd"), ("A1", "gnd")],
              right=[("TX", "dig"), ("RX", "dig"), ("GPIO1", "dig"), ("GPIO0", "dig"), ("RTS", "dig"), ("CTS", "dig")])
md = s.module(930, 90, 240, "U2  A7670SA core board",
              left=[("RXD", "dig"), ("TXD", "dig"), ("K / PWRKEY", "gnd"), ("VIN 5-16 V", "12v"), ("GND", "gnd")],
              right=[])
for a, b, c in (("GP0 / SDA  (pin 1)", "SDA", "dig"), ("GP1 / SCL  (pin 2)", "SCL", "dig"), ("3V3 OUT  (pin 36)", "VDD (3.3 V)", "3v3"), ("GND  (pin 3)", "GND", "gnd")):
    s.line([cp[a], br[b]], c, 2)
s.text(290, 66, "bus also carries TCA9555 keypad expander (0x20)\nand DS3231 RTC (0x68) - existing pull-ups are fine", 12, color=COL["note"])
for p in ("A0", "A1"):
    x, y = br[p]
    s.line([(x, y), (x - 30, y)], "gnd"); s.gnd(x - 30, y)
s.text(470, 370, "A0 = A1 = GND  →  I2C address 0x4D", 12, color=COL["note"])
s.line([br["TX"], (800, br["TX"][1]), (800, md["RXD"][1]), md["RXD"]], "dig")
s.line([br["RX"], (820, br["RX"][1]), (820, md["TXD"][1]), md["TXD"]], "dig")
s.text(760, 142, "TX → RXD", 11, color=COL["dig"]); s.text(760, 176, "RX ← TXD", 11, color=COL["dig"])
x, y = md["K / PWRKEY"]; s.line([(x, y), (x - 14, y), (x - 14, y + 6)], "gnd"); s.gnd(x - 14, y + 6)
x, y = md["VIN 5-16 V"]; s.line([(x, y), (x - 50, y), (x - 50, 420), (x - 10, 420)], "12v"); s.net(x - 4, 425, "12V_SYS (sheet 02)", "12v", "right")
x, y = md["GND"]; s.line([(x, y), (x - 30, y), (x - 30, y + 6)], "gnd"); s.gnd(x - 30, y + 6)
gx, gy = br["GPIO1"]
s.line([(gx, gy), (gx + 18, gy), (gx + 18, 455), (gx + 40, 455)], "dig"); s.net(gx + 40, 455, "AUDIO_SW → sheet 03", "dig", "right")
s.text(1050, 315, "K/PWRKEY tied to GND = auto power-on\nMIC± / SPK± pads → sheet 03\nLTE MAIN u.FL → antenna", 12, "middle", COL["note"])
s.text(40, 500, "GPIO0 = spare (optional PWRKEY driver).  RTS/CTS = optional flow control.\nNotes:  modem UART must idle at 3.3 V (the 23-pin core board has level shifting; set its VTTL/level jumper to 3.3 V if present).\n"
       "Bridge crystal 14.7456 MHz (set BRIDGE_XTAL in cell_config.py if different).  Keep UART wires short (<15 cm).", 12, color=COL["note"])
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
ld2 = s.module(900, 250, 240, "A7670SA board VIN", left=[("VIN", "12v"), ("GND", "gnd")], top=40)
s.line([(BUS, ld2["VIN"][1]), ld2["VIN"]], "12v"); s.dot(BUS, ld2["VIN"][1], "12v")
x2, y2 = ld2["GND"]; s.line([(x2, y2), (x2 - 20, y2), (x2 - 20, y2 + 4)], "gnd"); s.gnd(x2 - 20, y2 + 4)
s.line([(BUS, 400), (820, 400)], "12v"); s.dot(BUS, 400, "12v"); s.cap_v(820, 400, "C1 470 µF / 25 V\n(near modem)"); s.gnd(820, 444)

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
# 03 - audio switch
# =============================================================================
s = Sheet(1200, 640, "Sheet 03 - Audio switch (amp input + mic → modem during cellular calls)")
# driver
y = 300
s.net(110, y, "AUDIO_SW", "dig"); s.text(30, y + 22, "(U1 GPIO1)", 11, color=COL["note"])
s.line([(110, y), (120, y)], "dig")
x = s.resistor_h(120, y, "R1 220 Ω")
s.line([(x, y), (240, y)], "dig"); s.dot(200, y, "dig")
s.resistor_v(200, y, ""); s.text(188, y + 32, "R2 100 kΩ", 12, "end"); s.gnd(200, y + 54)
# NMOS (simple symbol)
gx = 240
s.line([(gx, y - 22), (gx, y + 22)], "dig", 3)
s.line([(gx + 10, y - 24), (gx + 10, y - 8)], "ink", 3); s.line([(gx + 10, y - 6), (gx + 10, y + 6)], "ink", 3); s.line([(gx + 10, y + 8), (gx + 10, y + 24)], "ink", 3)
s.line([(gx + 10, y - 16), (gx + 40, y - 16), (gx + 40, y - 60)], "ink")
s.line([(gx + 10, y + 16), (gx + 40, y + 16), (gx + 40, y + 50)], "ink"); s.gnd(gx + 40, y + 50)
s.line([(gx + 10, y), (gx + 40, y), (gx + 40, y + 16)], "ink")
s.text(gx + 50, y + 5, "Q1 2N7002", 12)
# coils
cy = y - 60
s.line([(gx + 40, cy), (420, cy)], "ink"); s.dot(gx + 40, cy)
for cx, lab in ((340, "K1"), (420, "K2")):
    s.line([(cx, cy), (cx, cy - 20)], "ink"); s.rect(cx - 14, cy - 70, 28, 50, "#fff", "ink", 2, 2)
    s.line([(cx - 14, cy - 70), (cx + 14, cy - 20)], "ink", 1)
    s.text(cx + 20, cy - 40, lab + " coil", 12)
    s.line([(cx, cy - 70), (cx, cy - 100)], "3v3")
s.line([(gx + 40, cy), (gx + 40, cy - 30)], "ink")
s.el.append("<polygon points='%d,%d %d,%d %d,%d' fill='%s'/>" % (gx + 31, cy - 30, gx + 49, cy - 30, gx + 40, cy - 46, COL["ink"]))
s.line([(gx + 30, cy - 47), (gx + 50, cy - 47)], "ink"); s.line([(gx + 40, cy - 47), (gx + 40, cy - 100)], "3v3")
s.text(gx + 8, cy - 32, "D3\n1N4148", 11, "end")
s.line([(gx + 40, cy - 100), (420, cy - 100)], "3v3"); s.net(gx + 40, cy - 100, "3V3", "3v3")
s.text(30, 520, "K1, K2 = Omron G6K-2F-Y DC3 (DPDT, 3 V coil, 91 Ω ≈ 33 mA each).\nQ1 sinks both coils (~70 mA); the bridge GPIO only drives the gate.", 12, color=COL["note"])

# contacts
X = 700
rows = [("K1a", "SPK+"), ("K1b", "SPK−"), ("K2a", "MIC+"), ("K2b", "MIC−")]
for i, (k, sig) in enumerate(rows):
    yy = 120 + i * 110
    s.text(X - 120, yy + 5, ("amp input " if sig.startswith("SPK") else "mic ") + sig, 13, "end", COL["aud"], "bold")
    s.line([(X - 115, yy), (X, yy)], "aud"); s.dot(X, yy, "aud")
    s.line([(X, yy), (X + 52, yy - 18)], "aud", 3)               # blade at rest (NC)
    s.dot(X + 60, yy - 22, "aud"); s.dot(X + 60, yy + 22, "aud")
    s.line([(X + 60, yy - 22), (X + 160, yy - 22)], "aud"); s.text(X + 168, yy - 17, "BT module " + sig + "   (NC - normal)", 12)
    s.line([(X + 60, yy + 22), (X + 160, yy + 22)], "aud"); s.text(X + 168, yy + 27, "A7670 " + sig + "   (NO - cell call)", 12)
    s.text(X + 20, yy + 42, k, 11, color=COL["note"])
s.text(X - 115, 556, "Amp input SPK± = the CarPhone AMPLIFIER INPUT (where the BT module's speaker output arrives).\n"
       "Never switch the 8 Ω Visaton speaker wires: the A7670 output needs a ≥32 Ω load.\n"
       "Mic MIC± = the microphone lines going into the BT module.  Identify both before cutting.", 12, color=COL["note"])
s.save("03_audio_switch.svg")
print("schematics written to", OUT)
