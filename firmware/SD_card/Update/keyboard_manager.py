#VERSION: 4
#DATE: 2026-11-04
import time

class KeyboardManager:
    HOLD_MS = 300
    REPEAT_MS = 150
    CALL_KEYS = (("OK", 1, 1), ("C", 0, 3))

    def __init__(self, io_expander):
        self.io_expander = io_expander
        self.COL_PINS = [15, 14, 13, 12, 11]  # Outputs
        self.ROW_PINS = [0, 1, 2, 3, 4]       # Inputs
        self.armed = True
        self.pressed_key = None
        self.longpress = False
        self.last_coord = None
        self.defer_ok = False
        self.pending = False
        self.repeat_ms = 0
        self.keys_map = {
                (0, 0): "BOOK", (0, 1): "MENU",
                (0, 3): "C", (0, 4): "MIC", (1, 0): "+",
                (1, 1): "OK", (1, 2): "LOUD", (1, 3): "-",
                (1, 4): "1", (2, 0): "2", (2, 1): "3",
                (2, 2): "4", (2, 3): "5", (2, 4): "6",
                (3, 0): "7", (3, 1): "8", (3, 2): "9",
                (3, 3): "*", (3, 4): "0", (4, 0): "#"
                }
                
    def scan_matrix(self):
        io = self.io_expander
        idle = (io.output_state >> 8) & 0x07
        for col_idx, col_pin in enumerate(self.COL_PINS):
            io.write_register(io.REG_OUTPUT_1, idle | (1 << (col_pin - 8)))
            rows = io.read_register(io.REG_INPUT_0)
            if rows & 0x1F:
                io.write_register(io.REG_OUTPUT_1, idle)
                for row_idx in self.ROW_PINS:
                    if rows & (1 << row_idx):
                        return (row_idx, col_idx)
        io.write_register(io.REG_OUTPUT_1, idle)
        return None

    def light_read_press(self):
        io = self.io_expander
        idle = (io.output_state >> 8) & 0x07
        found = None
        for name, row_idx, col_idx in self.CALL_KEYS:
            io.write_register(io.REG_OUTPUT_1, idle | (1 << (self.COL_PINS[col_idx] - 8)))
            if io.read_register(io.REG_INPUT_0) & (1 << row_idx):
                found = name
                break
        io.write_register(io.REG_OUTPUT_1, idle)
        if found:
            self.pressed_key = found
        return found

    def read_press(self):
        coord = self.scan_matrix()
        if coord is None:
            self.armed = True
            if self.pending:
                self.pending = False
                if self.defer_ok:
                    return self.pressed_key
            return None

        now = time.ticks_ms()
        if not self.armed and coord == self.last_coord:
            if time.ticks_diff(now, self.repeat_ms) >= 0:
                self.repeat_ms = now + self.REPEAT_MS
                if self.defer_ok and self.pressed_key == "OK" and not self.pending:
                    return None
                self.pending = False
                self.longpress = True
                return self.pressed_key
            return None

        self.armed = False
        self.last_coord = coord
        self.longpress = False
        self.repeat_ms = now + self.HOLD_MS
        self.pressed_key = self.keys_map.get(coord, None)
        if self.defer_ok and self.pressed_key == "OK":
            self.pending = True
            return None
        return self.pressed_key
