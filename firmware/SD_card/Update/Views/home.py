#VERSION: 4
#DATE: 2026-11-04
from Views.view import View
import vga2_16x32
from machine import Timer
import time

class HomeScreen(View):
    def __init__(self, display):
        super().__init__(display)
        self.display = display
        self.rects = self.calculate_grid()
        
    def init(self):
        self.display_homescreen()
        self.dialed_number = ""
        
    def calculate_grid(self, cols=7, rows=2, rect_width=35, rect_height=50, gap=6): 
        total_width = cols * rect_width + (cols - 1) * gap
        total_height = rows * rect_height + (rows - 1) * gap
        start_x = (320 - total_width) // 2
        start_y = (240 - total_height) // 2
        rects = []

        for row in range(rows):
            for col in range(cols):
                x = start_x + col * (rect_width + gap)
                y = start_y + row * (rect_height + gap)
                rects.append((x, y, rect_width, rect_height))

        return rects
    

    def display_homescreen(self):
        for x, y, w, h in self.rects:
            time.sleep_ms(30)
            self.display.tft.fill_rect(x, y, w, h, self.cp.get("accent"))
                       
        
    def write_in_rect(self, char, index):
        x, y, w, h = self.rects[index]
        text_width = 16
        text_height = 32
        text_x = x + (w - text_width) // 2
        text_y = y + (h - text_height) // 2

        self.display.tft.text(
            vga2_16x32,
            str(char),
            text_x,
            text_y,
            self.cp.get("label"),
            self.cp.get("accent")
        )
            
    
    def clear_rect(self, index):
        if 0 <= index < len(self.rects):
            x, y, w, h = self.rects[index]
            self.display.tft.fill_rect(
                x,
                y,
                w,
                h,
                self.cp.get("accent")  # Fill with background color
            )
                    
    def draw(self, delay=0):
        for x, y, w, h in self.rects:
            if delay:
                time.sleep_ms(delay)
            self.display.tft.fill_rect(x, y, w, h, self.cp.get("accent"))

        
        dn = getattr(self, "dialed_number", "")
        for i, ch in enumerate(dn[:len(self.rects)]):
            self.write_in_rect(ch, i)
            
    def update(self, datetime, time_format):
        self.display_time(datetime, time_format)
    

