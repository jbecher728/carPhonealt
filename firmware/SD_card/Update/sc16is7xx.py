#VERSION: 4-CELL
#DATE: 2026-11-28
# Driver for the NXP SC16IS740/750/760 I2C-to-UART bridge.
# The CarPhone has no free hardware UART pins, so the cellular modem is
# connected through this chip on the existing I2C bus (GP0/GP1), next to the
# keypad expander (0x20) and the RTC (0x68).

_RHR = 0x00      # receive holding register / THR on write
_IER = 0x01
_FCR = 0x02      # write only
_LCR = 0x03
_MCR = 0x04
_LSR = 0x05
_TCR = 0x06      # only when MCR[2]=1 and EFR[4]=1
_SPR = 0x07      # scratchpad, used to detect the chip
_TXLVL = 0x08
_RXLVL = 0x09
_IODIR = 0x0A
_IOSTATE = 0x0B
_IOCONTROL = 0x0E
_EFCR = 0x0F
_DLL = 0x00      # when LCR[7]=1
_DLH = 0x01
_EFR = 0x02      # when LCR=0xBF

# Addresses the chip can take (A1/A0 strapping). 0x50-0x57 are skipped on
# purpose: the DS3231 board often carries an EEPROM there.
CANDIDATE_ADDRS = (0x4D, 0x48, 0x49, 0x4A, 0x4B, 0x4C, 0x4E, 0x4F)


class SC16IS7xx:
    def __init__(self, i2c, addr=None, xtal=14745600):
        self.i2c = i2c
        self.xtal = xtal
        self.addr = addr
        self.baud = 0
        self.gpio_dir = 0
        self.gpio_out = 0
        self._b1 = bytearray(1)

    # ---- low level -------------------------------------------------------
    def _w(self, reg, val):
        self._b1[0] = val & 0xFF
        self.i2c.writeto_mem(self.addr, reg << 3, self._b1)

    def _r(self, reg):
        self.i2c.readfrom_mem_into(self.addr, reg << 3, self._b1)
        return self._b1[0]

    # ---- detection / setup ----------------------------------------------
    def detect(self):
        """Find the bridge on the bus. Returns True if found."""
        try:
            present = self.i2c.scan()
        except OSError:
            return False
        addrs = (self.addr,) if self.addr else CANDIDATE_ADDRS
        for a in addrs:
            if a not in present:
                continue
            self.addr = a
            try:
                self._w(_SPR, 0xA5)
                if self._r(_SPR) == 0xA5:
                    self._w(_SPR, 0x5A)
                    if self._r(_SPR) == 0x5A:
                        return True
            except OSError:
                pass
        self.addr = None
        return False

    def reset(self):
        try:
            self._w(_IOCONTROL, 0x08)  # software reset (chip may NACK this)
        except OSError:
            pass

    def configure(self, baud, flow_control=False):
        div = self.xtal // (16 * baud)
        self._w(_LCR, 0x80)                 # divisor latch enable
        self._w(_DLL, div & 0xFF)
        self._w(_DLH, (div >> 8) & 0xFF)
        self._w(_LCR, 0xBF)                 # access EFR
        efr = 0x10                          # enhanced functions
        if flow_control:
            efr |= 0xC0                     # auto CTS + auto RTS
        self._w(_EFR, efr)
        self._w(_LCR, 0x03)                 # 8N1
        if flow_control:
            self._w(_MCR, 0x04)             # TCR/TLR access
            self._w(_TCR, (4 << 4) | 14)    # halt at 56, resume at 16 bytes
            self._w(_MCR, 0x00)
        self._w(_FCR, 0x07)                 # FIFO on, clear RX/TX
        self._w(_IER, 0x00)                 # polled, no interrupts
        self._w(_IODIR, self.gpio_dir)
        self._w(_IOSTATE, self.gpio_out)
        self.baud = baud

    def set_baud(self, baud):
        div = self.xtal // (16 * baud)
        lcr = self._r(_LCR)
        self._w(_LCR, lcr | 0x80)
        self._w(_DLL, div & 0xFF)
        self._w(_DLH, (div >> 8) & 0xFF)
        self._w(_LCR, lcr & 0x7F)
        self._w(_FCR, 0x07)
        self.baud = baud

    # ---- data ------------------------------------------------------------
    def rx_level(self):
        return self._r(_RXLVL)

    def read_chunk(self, view):
        """Read exactly len(view) bytes from the RX FIFO into a preallocated view."""
        self.i2c.readfrom_mem_into(self.addr, _RHR << 3, view)

    def write(self, data):
        if isinstance(data, str):
            data = data.encode()
        mv = memoryview(data)
        i = 0
        guard = 0
        while i < len(data):
            space = self._r(_TXLVL)
            if not space:
                guard += 1
                if guard > 2000:
                    return False
                continue
            guard = 0
            n = min(space, len(data) - i, 32)
            self.i2c.writeto_mem(self.addr, _RHR << 3, mv[i:i + n])
            i += n
        return True

    # ---- spare GPIO (power key, audio switch) ----------------------------
    def gpio_mode(self, pin, output):
        if output:
            self.gpio_dir |= (1 << pin)
        else:
            self.gpio_dir &= ~(1 << pin)
        self._w(_IODIR, self.gpio_dir)

    def gpio_write(self, pin, value):
        if value:
            self.gpio_out |= (1 << pin)
        else:
            self.gpio_out &= ~(1 << pin)
        self._w(_IOSTATE, self.gpio_out)

    def gpio_read(self, pin):
        return (self._r(_IOSTATE) >> pin) & 1
