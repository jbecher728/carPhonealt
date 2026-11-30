#VERSION: 4
#DATE: 2026-11-04
import st7789
#import vga1_bold_16x32 as font
import time
from machine import Pin, PWM, Timer

class Display:
    def __init__(self, spi, colorprofile, brightness):
        self.tft = st7789.ST7789(
        spi,
        240,
        320,
        reset=Pin(8, Pin.OUT),
        cs=Pin(5, Pin.OUT),
        dc=Pin(7, Pin.OUT),
        backlight=Pin(25,Pin.OUT),
        rotation=3,
        options=0,
        buffer_size=0,
        inversion = False)
        self.tft.init()
        self.backlight_pwm = PWM(Pin(9))
        self.backlight_pwm.freq(100_000)
        
        self.brightness = brightness #in percents
        self.cp = colorprofile
    
    def show_background(self):
        self.tft.fill(self.cp.get("background"))
        
    def set_brightness(self, percent):
        """Set brightness in tenths of %"""
        self.brightness = percent
        percent = 10*percent
        if percent < 10: percent = 10
        if percent > 100: percent = 100
        duty = int((percent / 100) * 65535)
        self.backlight_pwm.duty_u16(duty)
        
    def turn_off(self):
        self.backlight_pwm.duty_u16(0)

    def turn_on(self):
        self.set_brightness(self.brightness)
    
    def show_bitmap(self, bitmap, x, y, cp, fg, bg):
        def le(color565):
            return ((color565 & 0xFF) << 8) | ((color565 >> 8) & 0xFF)
        bitmap.PALETTE[0] = le(cp.get(bg))
        bitmap.PALETTE[1] = le(cp.get(fg))
        self.tft.bitmap(bitmap, x, y)

