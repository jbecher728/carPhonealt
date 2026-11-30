#VERSION: 4
#DATE: 2026-11-04
from Views.view import View
import vga2_16x32
import vga2_8x16
import math
import time

# ── Cassette body ──────────────────────────────────────────────────────
_CASS_X   = 15
_CASS_Y   = 47
_CASS_W   = 290
_CASS_H   = 185
_BORDER   = 4
_CORNER_R = 10                         # outer rounded-corner radius
_INNER_R  = _CORNER_R - _BORDER       # = 6, inner rounded-corner radius
_LABEL_H  = 48       # label strip height (fits one 32px text line)

# ── Reels ──────────────────────────────────────────────────────────────
_REEL_L_CX = 105
_REEL_R_CX = 215
_REEL_CY   = 148
_REEL_R     = 40    # outer radius (full reel)
_REEL_IN_R  = 20    # inner hole radius
_REEL_R_MIN = 21    # minimum tape radius (nearly empty spool = thin ring over inner hole)
_HUB_R     = 9      # hub disc radius
_HUB_IN_R  = 5      # hub centre hole radius

# ── Tape bars (tangent lines bridging outer reel edges) ────────────────
_TAPE_X1   = _REEL_L_CX + _REEL_R     # 135  right outer edge of left reel
_TAPE_X2   = _REEL_R_CX - _REEL_R     # 185  left  outer edge of right reel
_TAPE_Y1   = _REEL_CY - _REEL_R + 10       # 118  upper tangent
_TAPE_Y2   = _REEL_CY + _REEL_R - 10     # 178  lower tangent


# ── Title + artist on label ────────────────────────────────────────────
# Screw holes at x=31 and x=289 (r=5) → safe text zone x=36…284 (248 px)
_LBL_TEXT_Y   = _CASS_Y + _BORDER                          # 51  — 32 px title, top of strip
_LBL_ARTIST_Y = _LBL_TEXT_Y + 32                           # 83  — 16 px artist, immediately below
_MAX_CHARS    = 14                                          # 15×16 = 240 px, starts at x=40
_MAX_ARTIST   = 30                                          # 30×8  = 240 px, starts at x=40

# ── Controls legend (bottom of cassette interior) ────────────────────────
_CTRL_Y     = _CASS_Y + _CASS_H - _BORDER - 16 - 2        # 210
_CTRL_ICO_H = 9                                            # icon height (odd → symmetric triangles)

_STEP = math.pi * 2 / 3   # 120° in radians


class JukeboxScreen(View):
    def __init__(self, display, jukebox):
        super().__init__(display)
        self.jukebox    = jukebox
        self.reel_angle = 0.0
        self._last_spin = 0
        self._r_left    = _REEL_R      # supply reel — starts full
        self._r_right   = _REEL_R_MIN  # take-up reel — starts empty
        self.draw_after_clear = self.draw

    def draw(self):
        tft = self.display.tft
        bg  = self.cp.get("background")
        fg  = self.cp.get("label")
        acc = self.cp.get("accent")
        tft.fill_rect(0, 44, 320, 196, bg)
        self._draw_cassette(tft, fg, bg, acc)
        self._draw_controls()

    @staticmethod
    def _fill_rrect(tft, x, y, w, h, r, color):
        """Filled rounded rectangle using two rects + 4 corner circles."""
        tft.fill_rect(x + r, y,     w - 2*r, h,         color)
        tft.fill_rect(x,     y + r, w,       h - 2*r,   color)
        tft.fill_circle(x + r,         y + r,         r, color)
        tft.fill_circle(x + w - r - 1, y + r,         r, color)
        tft.fill_circle(x + r,         y + h - r - 1, r, color)
        tft.fill_circle(x + w - r - 1, y + h - r - 1, r, color)

    def _draw_cassette(self, tft, fg, bg, acc):
        ix = _CASS_X + _BORDER
        iy = _CASS_Y + _BORDER
        iw = _CASS_W - _BORDER * 2
        ih = _CASS_H - _BORDER * 2

        # ── Outer body (rounded) ───────────────────────────────────────
        self._fill_rrect(tft, _CASS_X, _CASS_Y, _CASS_W, _CASS_H, _CORNER_R, fg)

        # ── Inner area (rounded) ───────────────────────────────────────
        self._fill_rrect(tft, ix, iy, iw, ih, _INNER_R, bg)

        # ── Label strip: rounded top corners, square bottom ────────────
        tft.fill_rect(ix + _INNER_R, iy,            iw - 2*_INNER_R, _LABEL_H,            acc)
        tft.fill_rect(ix,            iy + _INNER_R, iw,              _LABEL_H - _INNER_R, acc)
        tft.fill_circle(ix + _INNER_R,          iy + _INNER_R, _INNER_R, acc)
        tft.fill_circle(ix + iw - _INNER_R - 1, iy + _INNER_R, _INNER_R, acc)
        self._draw_label_text(tft, fg, acc)

        # ── Corner screw holes ─────────────────────────────────────────
        for sx, sy in ((_CASS_X + 16, _CASS_Y + 16),
                       (_CASS_X + _CASS_W - 16, _CASS_Y + 16),
                       (_CASS_X + 16, _CASS_Y + _CASS_H - 16),
                       (_CASS_X + _CASS_W - 16, _CASS_Y + _CASS_H - 16)):
            tft.fill_circle(sx, sy, 5, fg)
            tft.fill_circle(sx, sy, 3, bg)


        # ── Tape bars (tangent lines bridging the reels) ───────────────
        tape_x1 = _REEL_L_CX + self._r_left
        tape_x2 = _REEL_R_CX - self._r_right
        if tape_x1 < tape_x2:
            tft.hline(tape_x1, _TAPE_Y1, tape_x2 - tape_x1, fg)
            tft.hline(tape_x1, _TAPE_Y2, tape_x2 - tape_x1, fg)

        # ── Reels on top of tape bars ───────────────────────────────────
        self._draw_reel(tft, _REEL_L_CX, _REEL_CY, fg, bg, acc, self.reel_angle, self._r_left)
        self._draw_reel(tft, _REEL_R_CX, _REEL_CY, fg, bg, acc, self.reel_angle, self._r_right)

    def _draw_reel(self, tft, cx, cy, fg, bg, acc, angle, r=_REEL_R):
        tft.fill_circle(cx, cy, r,              fg)   # tape disc
        tft.fill_circle(cx, cy, _REEL_IN_R + 3, acc)  # 3 px accent ring
        tft.fill_circle(cx, cy, _REEL_IN_R,     bg)   # inner hole
        for i in range(3):
            a = angle + i * _STEP
            ca, sa = math.cos(a), math.sin(a)
            tft.line(cx + int((_HUB_R  + 1)    * ca),
                     cy + int((_HUB_R  + 1)    * sa),
                     cx + int((_REEL_IN_R - 2) * ca),
                     cy + int((_REEL_IN_R - 2) * sa),
                     fg)
        tft.fill_circle(cx, cy, _HUB_R,    fg)
        tft.fill_circle(cx, cy, _HUB_IN_R, bg)


    def _draw_label_text(self, tft, fg, acc, force=False):
        title_win = self.scroll_text("jukebox_title", self.jukebox.track_title, _MAX_CHARS, force=force)
        if title_win is not None:
            x = (320 - _MAX_CHARS * 16) // 2
            tft.text(vga2_16x32, title_win, x, _LBL_TEXT_Y, fg, acc)
        artist_win = self.scroll_text("jukebox_artist", self.jukebox.track_artist, _MAX_ARTIST, force=force)
        if artist_win is not None:
            full = self._scroll_states["jukebox_artist"]["text"]
            if len(full) <= _MAX_ARTIST:
                x = (320 - len(full) * 8) // 2
                tft.text(vga2_8x16, full, x, _LBL_ARTIST_Y, fg, acc)
            else:
                x = (320 - _MAX_ARTIST * 8) // 2
                tft.text(vga2_8x16, artist_win, x, _LBL_ARTIST_Y, fg, acc)

    def update_label(self):
        """Redraw only the label strip — avoids full cassette redraw on track change."""
        tft = self.display.tft
        acc = self.cp.get("accent")
        fg  = self.cp.get("label")
        bg  = self.cp.get("background")
        ix  = _CASS_X + _BORDER
        iy  = _CASS_Y + _BORDER
        iw  = _CASS_W - _BORDER * 2
        tft.fill_rect(ix + _INNER_R, iy,            iw - 2*_INNER_R, _LABEL_H,            acc)
        tft.fill_rect(ix,            iy + _INNER_R, iw,              _LABEL_H - _INNER_R, acc)
        tft.fill_circle(ix + _INNER_R,          iy + _INNER_R, _INNER_R, acc)
        tft.fill_circle(ix + iw - _INNER_R - 1, iy + _INNER_R, _INNER_R, acc)
        self._draw_label_text(tft, fg, acc, force=True)
        # Top screw holes sit at y=63, inside the label strip — restore them after repaint
        for sx in (_CASS_X + 16, _CASS_X + _CASS_W - 16):
            tft.fill_circle(sx, _CASS_Y + 16, 5, fg)
            tft.fill_circle(sx, _CASS_Y + 16, 3, bg)

    def _reel_radii(self):
        """Physics-accurate tape winding: area conservation gives sqrt formula."""
        dur = self.jukebox.track_duration
        pos = self.jukebox.track_position
        if dur <= 0:
            return _REEL_R, _REEL_R_MIN
        p = min(1.0, pos / dur)
        r2_max = _REEL_R * _REEL_R
        r2_min = _REEL_R_MIN * _REEL_R_MIN
        span = r2_max - r2_min
        return (int(math.sqrt(r2_min + (1 - p) * span)),
                int(math.sqrt(r2_min +       p  * span)))

    def _update_reel_sizes(self):
        r_left, r_right = self._reel_radii()
        if r_left == self._r_left and r_right == self._r_right:
            return
        self._r_left  = r_left
        self._r_right = r_right
        tft = self.display.tft
        fg  = self.cp.get("label")
        bg  = self.cp.get("background")
        # erase entire reel zone (both reels + tape gap between them)
        ez = _REEL_CY - _REEL_R - 1
        tft.fill_rect(_REEL_L_CX - _REEL_R - 1, ez,
                      (_REEL_R_CX + _REEL_R + 2) - (_REEL_L_CX - _REEL_R - 1),
                      2 * _REEL_R + 3, bg)
        # tape bars
        tape_x1 = _REEL_L_CX + r_left
        tape_x2 = _REEL_R_CX - r_right
        if tape_x1 < tape_x2:
            tft.hline(tape_x1, _TAPE_Y1, tape_x2 - tape_x1, fg)
            tft.hline(tape_x1, _TAPE_Y2, tape_x2 - tape_x1, fg)
        # reels with spokes at current angle
        acc = self.cp.get("accent")
        self._draw_reel(tft, _REEL_L_CX, _REEL_CY, fg, bg, acc, self.reel_angle, r_left)
        self._draw_reel(tft, _REEL_R_CX, _REEL_CY, fg, bg, acc, self.reel_angle, r_right)

    def update_time(self):
        """Update reel sizes when track progress changes."""
        self._update_reel_sizes()

    def _draw_controls(self):
        """Draw media key legend at the bottom of the cassette interior."""
        tft = self.display.tft
        fg  = self.cp.get("label")
        bg  = self.cp.get("background")
        iy  = _CTRL_Y + (16 - _CTRL_ICO_H) // 2   # vertically centre icons in the text row

        def tri_r(x):   # ▶  right-pointing — base left, tip right
            h, half = _CTRL_ICO_H, (_CTRL_ICO_H + 1) // 2
            for i in range(h):
                w = half - abs(i - h // 2)
                tft.hline(x, iy + i, w, fg)

        def tri_l(x):   # ◀  left-pointing — base right, tip left
            h, half = _CTRL_ICO_H, (_CTRL_ICO_H + 1) // 2
            for i in range(h):
                w = half - abs(i - h // 2)
                tft.hline(x + half - w, iy + i, w, fg)

        def vbar(x):    # |  2-px wide vertical bar
            tft.fill_rect(x, iy, 2, _CTRL_ICO_H, fg)

        # ── 1 : Previous  |◀ ──────────────────────────────────────────
        vbar(107);  tri_l(110)
        tft.text(vga2_8x16, "1", 119, _CTRL_Y, fg, bg)

        # ── 2 : Play/Pause  ▶|| ───────────────────────────────────────
        tri_r(147);  vbar(155);  vbar(158)
        tft.text(vga2_8x16, "2", 164, _CTRL_Y, fg, bg)

        # ── 3 : Next  ▶| ──────────────────────────────────────────────
        tri_r(192);  vbar(200)
        tft.text(vga2_8x16, "3", 205, _CTRL_Y, fg, bg)

    def spin_reels(self, delta=0.15):
        """Advance angle, erasing old spokes and drawing new ones — no full redraw."""
        tft = self.display.tft
        fg  = self.cp.get("label")
        bg  = self.cp.get("background")
        old_angle       = self.reel_angle
        self.reel_angle = (self.reel_angle + delta) % (math.pi * 2)
        for cx in (_REEL_L_CX, _REEL_R_CX):
            for i in range(3):
                # erase old spoke
                a = old_angle + i * _STEP
                ca, sa = math.cos(a), math.sin(a)
                tft.line(cx + int((_HUB_R  + 1)    * ca),
                         _REEL_CY + int((_HUB_R  + 1)    * sa),
                         cx + int((_REEL_IN_R - 2) * ca),
                         _REEL_CY + int((_REEL_IN_R - 2) * sa), bg)
                # draw new spoke
                a = self.reel_angle + i * _STEP
                ca, sa = math.cos(a), math.sin(a)
                tft.line(cx + int((_HUB_R  + 1)    * ca),
                         _REEL_CY + int((_HUB_R  + 1)    * sa),
                         cx + int((_REEL_IN_R - 2) * ca),
                         _REEL_CY + int((_REEL_IN_R - 2) * sa), fg)

    def update(self, datetime, time_format):
        self.display_time(datetime, time_format)
        if self.jukebox.is_playing:
            now = time.ticks_ms()
            if time.ticks_diff(now, self._last_spin) >= 50:
                self._last_spin = now
                self.spin_reels(0.2)
        self._draw_label_text(self.display.tft, self.cp.get("label"), self.cp.get("accent"))
