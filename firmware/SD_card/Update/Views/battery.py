#VERSION: 4-CELL
#DATE: 2026-11-28
from Views.view import View
from machine import ADC, Pin
from memory import access_setting
import vga2_16x32
import time

_R_HIGH      = 47000
_R_LOW       = 13000
_VREF        = 3.3
_RATIO       = (_R_HIGH + _R_LOW) / _R_LOW
_CALIBRATION = 1.0291
_V_MIN       = 11
_V_MAX       = 14.5
# CELL: portable 3S Li-ion pack range, used when ignition (ACC) is off
try:
    from cell_config import PACK_V_EMPTY as _P_MIN, PACK_V_FULL as _P_MAX
except ImportError:
    _P_MIN, _P_MAX = 9.2, 12.2
_COUNTS_PER_VOLT = 65535 / (_VREF * _RATIO)
_MIN_CAL_SPAN_V  = 1.0

_BATT_W      = 140
_BATT_H      = 96
_BATT_X      = (320 - _BATT_W) // 2
_BATT_Y      = 87
_BORDER      = 3

_POST_W      = 14
_POST_H      = 12
_POST_Y      = _BATT_Y - _POST_H
_POST_L_X    = _BATT_X + 20
_POST_R_X    = _BATT_X + _BATT_W - 20 - _POST_W

_LABEL_PAD   = 4
_LABEL_ZONE_H = _LABEL_PAD + 12 + _LABEL_PAD

_SYM_W       = 12
_SYM_T       = 3
_SYM_L_CX    = _POST_L_X + _POST_W // 2
_SYM_R_CX    = _POST_R_X + _POST_W // 2
_SYM_CY      = _BATT_Y + _BORDER + _LABEL_PAD + 6

_FILL_X      = _BATT_X + _BORDER
_FILL_Y      = _BATT_Y + _BORDER
_FILL_W      = _BATT_W - _BORDER * 2
_FILL_H      = _BATT_H - _BORDER * 2

_V_TEXT_Y    = _BATT_Y + _BATT_H + 6


class BatteryScreen(View):
    def __init__(self, display):
        super().__init__(display)
        self._adc          = ADC(Pin(28))
        self._accy         = Pin(6, Pin.IN, Pin.PULL_DOWN)  # CELL: ignition sense
        self._last_refresh = 0
        self.draw_after_clear = self.draw
        raw12 = access_setting("volt_raw_12")
        raw14 = access_setting("volt_raw_14")
        if raw12 and raw14 and (raw14 - raw12) >= _COUNTS_PER_VOLT * _MIN_CAL_SPAN_V:
            self._a = 2.0 / (raw14 - raw12)
            self._b = 12.0 - self._a * raw12
        else:
            self._a = None

    def read_voltage(self, samples=16):
        raw = sum(self._adc.read_u16() for _ in range(samples)) / samples
        if self._a is not None:
            return self._a * raw + self._b
        return raw / 65535 * _VREF * _RATIO * _CALIBRATION

    def draw(self):
        tft = self.display.tft
        bg  = self.cp.get("background")
        fg  = self.cp.get("label")
        acc = self.cp.get("accent")

        tft.fill_rect(0, 44, 320, 196, bg)

        tft.fill_rect(_POST_L_X, _POST_Y, _POST_W, _POST_H, fg)
        tft.fill_rect(_POST_R_X, _POST_Y, _POST_W, _POST_H, fg)

        tft.fill_rect(_BATT_X, _BATT_Y, _BATT_W, _BATT_H, fg)
        tft.fill_rect(_FILL_X, _FILL_Y, _FILL_W, _FILL_H, acc)

        voltage = self.read_voltage()
        self._draw_fill(voltage, bg, fg, acc)

    def _draw_fill(self, voltage, bg=None, fg=None, acc=None):
        tft = self.display.tft
        if bg  is None: bg  = self.cp.get("background")
        if fg  is None: fg  = self.cp.get("label")
        if acc is None: acc = self.cp.get("accent")

        lo, hi = (_V_MIN, _V_MAX) if self._accy.value() else (_P_MIN, _P_MAX)  # CELL
        pct     = max(0.0, min(1.0, (voltage - lo) / (hi - lo)))
        fill_h  = round(pct * _FILL_H)
        empty_h = _FILL_H - fill_h

        if empty_h > 0:
            tft.fill_rect(_FILL_X, _FILL_Y, _FILL_W, empty_h, acc)
        if fill_h > 0:
            tft.fill_rect(_FILL_X, _FILL_Y + empty_h, _FILL_W, fill_h, fg)

        label_filled = fill_h >= (_FILL_H - 16)
        sym = acc if label_filled else fg

        tft.fill_rect(_SYM_L_CX - _SYM_W // 2, _SYM_CY - _SYM_T // 2, _SYM_W, _SYM_T, sym)
        tft.fill_rect(_SYM_R_CX - _SYM_W // 2, _SYM_CY - _SYM_T // 2, _SYM_W, _SYM_T, sym)
        tft.fill_rect(_SYM_R_CX - _SYM_T // 2, _SYM_CY - _SYM_W // 2, _SYM_T, _SYM_W, sym)
        v_str = "{:.1f}V".format(voltage)
        vx    = (320 - len(v_str) * 16) // 2
        tft.fill_rect(0, _V_TEXT_Y, 320, 32, bg)
        tft.text(vga2_16x32, v_str, vx, _V_TEXT_Y, fg, bg)

    def update(self, datetime, time_format):
        self.display_time(datetime, time_format)
        now = time.ticks_ms()
        if time.ticks_diff(now, self._last_refresh) >= 500:
            self._last_refresh = now
            self._draw_fill(self.read_voltage())
