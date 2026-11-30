#VERSION: 4
#DATE: 2026-11-04
from machine import PWM,Pin,mem32


class  myPWM(PWM):
    def __init__(self,pin,divider=8,top=255):
        pinstr = str(pin).split(',')[0]
        if pinstr.upper().find('GPIO') >=0 :
            self.id = int(pinstr[8:])
        else :
            self.id = int(pinstr[4:])
        self.A_B = self.id & 1
        self.channel = (self.id & 0xF) >> 1
        self.divider = divider
        self.top = top
        
        super().__init__(pin)
        super().freq(122_000)
        super().duty_u16(32768)

        self.PWM_BASE = 0x4005_0000 + (self.channel * 0x14)

        self.PWM_DIV = self.PWM_BASE + 4

        self.PWM_TOP = self.PWM_BASE + 16
        self.PWM_CC = self.PWM_BASE + 12
        mem32[self.PWM_DIV] =  self.divider << 4
        mem32[self.PWM_TOP] =  self.top
        self.duty(self.top // 2)
        
    def duty(self, value):
        if value > self.top:
            value = self.top
        reg = mem32[self.PWM_CC]
        if self.A_B == 0:
            mem32[self.PWM_CC]=  (reg & 0xffff0000) | value
        else:
            mem32[self.PWM_CC]= ( reg & 0xffff) | (value << 16)
         