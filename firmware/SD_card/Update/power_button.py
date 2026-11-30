#VERSION: 4
#DATE: 2026-11-04
from machine import Pin
import time 

class PowerButton:
    def __init__(self, pin, function):
        self.pin = pin
        self.startup = True
        self.desarm_function = function
        self.last_press = 0
    
    def check_long_press(self):
        start = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), start) < 500:
            if not self.pin.value():
                return False
        return True
    
    def can_startup(self):
        if self.startup and self.pin.value():
            return self.check_long_press()
    
    def desarm_power_button(self, pin = None):
        self.pin.irq(handler= self.desarm_function, trigger= Pin.IRQ_RISING)

    def arm(self):
        if self.pin.value():
            self.pin.irq(handler=self.desarm_power_button, trigger=Pin.IRQ_FALLING)
        else:
            self.pin.irq(handler=self.desarm_function, trigger=Pin.IRQ_RISING)