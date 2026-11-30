#VERSION: 4
#DATE: 2026-11-04
import time

class TCA955:
    # Register addresses
    REG_INPUT_0     = 0x00
    REG_INPUT_1     = 0x01
    REG_OUTPUT_0    = 0x02
    REG_OUTPUT_1    = 0x03
    REG_CONFIG_0    = 0x06
    REG_CONFIG_1    = 0x07

    def __init__(self, i2c, address=0x20):
        self.i2c = i2c
        self.address = address
        self.config = 0x001F # 0 = output, 1 = input
        self.output_state = 0x0000
        # Write config registers to device
        self.write_register(self.REG_CONFIG_0, self.config & 0xFF)
        self.write_register(self.REG_CONFIG_1, (self.config >> 8) & 0xFF)

        # Initialize outputs to LOW
        self.write_register(self.REG_OUTPUT_0, self.output_state & 0xFF)
        self.write_register(self.REG_OUTPUT_1, (self.output_state >> 8) & 0xFF)

    def write_register(self, reg, value):
        try:
            self.i2c.writeto_mem(self.address, reg, bytes([value]))
        except OSError:
            pass

    def read_register(self, reg):
        try:
            return self.i2c.readfrom_mem(self.address, reg, 1)[0]
        except OSError:
            return 0

    def set_pin_mode(self, pin, mode):
        if mode == 1:
            self.config |= (1 << pin)
        else:
            self.config &= ~(1 << pin)
        self.write_register(self.REG_CONFIG_0, self.config & 0xFF)
        self.write_register(self.REG_CONFIG_1, (self.config >> 8) & 0xFF)

    def digital_write(self, pin, value):
        if value:
            self.output_state |= (1 << pin)
        else:
            self.output_state &= ~(1 << pin)
        self.write_register(self.REG_OUTPUT_0, self.output_state & 0xFF)
        self.write_register(self.REG_OUTPUT_1, (self.output_state >> 8) & 0xFF)

    def digital_read(self, pin):
        if pin < 8:
            val = self.read_register(self.REG_INPUT_0)
        else:
            val = self.read_register(self.REG_INPUT_1)
            pin -= 8
        return (val >> pin) & 1
    
    def audio_to_mcu(self):
        self.digital_write(7,0)
    
    def audio_to_bt(self):
        self.digital_write(7,1)
        