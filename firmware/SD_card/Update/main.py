#VERSION: 4-CELL
#DATE: 2026-11-28
# 4-CELL: adds a cellular modem line (calls + texts) and T9 messaging.
# Cellular code lives in cell_app.py / modem.py; changes here are marked CELL.
from machine import Pin, SPI, PWM
from display import Display
from Views.colorprofile import ColorProfile, get_custom_theme
from Views.home import HomeScreen
from memory import access_setting
from power_button import PowerButton
from i18n import t
import time

class CarPhone:
    def __init__(self):
        self.running = False
        self.power_button = PowerButton(Pin(21, Pin.IN, Pin.PULL_DOWN), self.power_off)
        self.latch = Pin(10, Pin.OUT)
        self.sys_ctrl = Pin(4, Pin.OUT)
        self.get_accy = Pin(6, Pin.IN, Pin.PULL_DOWN)
        print("READY")
        self.loop()

#-----------------------SYSTEM RELATED FUNCTIONS--------------------------
    def deferred_init(self):
        global I2C, Timer, UART, DS3231, TCA955, KeyboardManager
        global SDCard, BT_Handler, soundPlayer, PhoneBook, SpeedDial, VoiceManager, Jukebox
        global uos, gc, sys, idle, reset, cell_app
        from machine import I2C, Timer, UART, idle, reset
        import cell_app  # CELL
        import uos, gc, sys
        from ds3231 import DS3231
        from tca955 import TCA955
        from keyboard_manager import KeyboardManager
        from sdcard import SDCard
        _sd_cmd = SDCard.cmd
        SDCard.cmd = lambda s, cmd, arg, crc, final=0, release=True, skip1=False: _sd_cmd(s, cmd, arg, crc | 1, final, release, skip1)
        from bt_handler import BT_Handler
        from soundplayer import soundPlayer
        from phonebook import PhoneBook
        from speeddial import SpeedDial
        from jukebox import Jukebox
        from voice_manager import VoiceManager

        gc.enable()

        self.last_accy_trigger = 0
        self.pwm_r = PWM(Pin(18))
        self.pwm_g = PWM(Pin(19))
        self.pwm_b = PWM(Pin(20))
        auto_off_minutes = access_setting("auto_off_minutes")
        if auto_off_minutes is None:
            auto_off_minutes = 60
        self.shutdown_delay = auto_off_minutes * 60000
        self.shutdown_timer = Timer()
        self.volume_level = 5 #0-15
        self.battery_level = 0
        self.signal_strength = 0
        self.sd_cs = Pin(13, Pin.OUT)
        self.card_detect = Pin(11, Pin.IN, Pin.PULL_UP)
        self.led = Pin(25, Pin.OUT)
        
        
    def power_on(self):
        print("POWER ON")
        self.power_button.arm()
        self.power_button.startup = False
        self.latch.high()
        self.sys_ctrl.high()
        self.running = True
        theme = access_setting("Theme")
        self.lights_on = Pin(27, Pin.IN, Pin.PULL_DOWN)
        lights_on = self.lights_on.value()
        self.last_light_edge = 0
        self.last_confirmed_lights = lights_on
        self.lights_on.irq(handler=self.handle_backlight, trigger=Pin.IRQ_FALLING|Pin.IRQ_RISING)
        self.cp = ColorProfile(theme, lights_on)
        brightness = access_setting("brightness") or 7
        self.display_cs = Pin(5, Pin.OUT)
        spi_lcd = SPI(0, sck=Pin(2), mosi=Pin(3), miso=None, baudrate=100_000_000)
        dimming = 3 if lights_on else 0
        self.display = Display(spi_lcd, self.cp, brightness - dimming)
        self.current_view = HomeScreen(self.display)
        self.current_view.show_splashscreen()

        self.deferred_init()

        if lights_on:
            r, g, b = self.cp.get('backlight')
            self.shine_rgb(r, g, b, brightness)
        self.init_communication()
        self.voice_manager.speak_boot()
        self.bt_handler.init_module()
        self.set_bt_listeners()
        self.phonebook = PhoneBook()
        self.speeddial = SpeedDial()
        self.jukebox   = Jukebox()
        self.time_format = access_setting("time_format")
        self.current_view.init_background()
        self.current_view.init()
        self.get_accy.irq(handler=self.handle_accy, trigger=Pin.IRQ_FALLING)
        self.reset_shutdown_timer()       
    
    def init_communication(self):
        i2c = I2C(id=0, sda=Pin(0), scl=Pin(1), freq=115200)
        self.rtc = DS3231(i2c)
        self._dt = self.rtc.datetime()
        self.io = TCA955(i2c)
        self.io.audio_to_bt()
        self.keyboard_manager = KeyboardManager(self.io)
        self.uart = UART(0, baudrate=115200, rx=Pin(17), tx=Pin(16), rxbuf=8192)
        self.bt_handler = BT_Handler(self.uart)
        self.spi_sd = SPI(1, sck=Pin(14), mosi=Pin(15), miso=Pin(12), baudrate=100_000_000)
        if not self.card_detect.value():
            try:
                self.sdcard = SDCard(self.spi_sd, self.sd_cs)
                uos.mount(self.sdcard, '/sd')
            except OSError:
                pass
        self.card_detect.irq(handler=self.card_detect_handler, trigger=(Pin.IRQ_FALLING | Pin.IRQ_RISING))
        self.last_card_trigger = 0
        self.sound_player = soundPlayer()
        self.voice_manager = VoiceManager(self.play_sound, self.rtc)
        cell_app.setup(self, i2c)  # CELL: modem on the same I2C bus
        

    def power_off(self, pin = None):
        now = time.ticks_ms()
        if time.ticks_diff(now, self.power_button.last_press) < 500:
            return
        self.power_button.last_press = now
        self.led.high()
        self.display.turn_off()
        if not self.card_detect.value():
            try:
                uos.umount('/sd')
            except OSError:
                pass
        self.bt_handler.disconnect()
        self.handle_bt_status(1)
        self.led.low()
        self.rgb_off()
        self.running = False
        self.latch.low()
        self.power_button.pin.irq(handler=lambda p: self.wake(p, from_button=True), trigger=Pin.IRQ_RISING)
        self.get_accy.irq(handler=lambda p: self.wake(p, from_button=False), trigger=Pin.IRQ_RISING)
        print("POWER OFF")

    
    def wake(self, pin=None, from_button=True):
        now = time.ticks_ms()
        if time.ticks_diff(now, self.last_accy_trigger) < 500:
            return
        self.last_accy_trigger = now
        
        if from_button:
            if not self.power_button.check_long_press():
                return
            print("WAKING UP (button)")
        else:
            time.sleep_ms(100)
            if not self.get_accy.value():
                return
            print("WAKING UP (ACCY)")
        
        self.latch.high()
        self.current_view = HomeScreen(self.display)
        self.display.turn_on()
        self.current_view.init()
        if not self.card_detect.value():
            try:
                self.sdcard = SDCard(self.spi_sd, self.sd_cs)
                uos.mount(self.sdcard, '/sd')
            except OSError:
                pass
        if self.lights_on.value():
            r, g, b = self.cp.get('backlight')
            self.shine_rgb(r, g, b)
        self.running = True
        self.power_button.arm()
        self.get_accy.irq(handler=self.handle_accy, trigger=Pin.IRQ_FALLING)
        self.reset_shutdown_timer() 
        
    def reset_shutdown_timer(self):
        self.shutdown_timer.deinit()
        if self.shutdown_delay > 0:
            self.shutdown_timer.init(mode=Timer.ONE_SHOT,
                                          period=self.shutdown_delay,
                                          callback=self.power_off)
        
    def set_bt_listeners(self):
        listeners = {"name": [lambda value: self.bt_handler.set_name(value)],
                     "profile":[lambda value: self.bt_handler.set_profile(value)],
                     "status": [lambda value: self.handle_bt_status(value)],
                     "remote_mac": [self.set_mac_address],
                     "power": [],
                     "battery": [lambda: self.current_view.display_battery(self.bt_handler.battery_level)],
                     "signal" : [lambda: None if self.modem.registered else self.current_view.display_signal(self.bt_handler.signal_strength)],  # CELL
                     "class_of_device" : [lambda value: self.bt_handler.set_device_class(value)],
                     "contact" : [lambda: self.handle_contact_name(self.bt_handler.contact_name)],
                     "number" : [self.handle_call_number],
                     "volume" : [],
                     "phonebook_data": [lambda value: self.phonebook.accumulate(value)],
                     "phonebook_count": [lambda value: self.handle_phonebook_count(value)],
                     "phonebook_complete": [self.handle_phonebook_complete],
                     "phonebook_status": [lambda value: self.handle_phonebook_status(value)],
                     "calls_data": [lambda value: self.phonebook.accumulate_calls(value)],
                     "calls_complete": [self.handle_calls_complete],
                     "trackinfo":  [self.handle_trackinfo],
                     "trackstat":  [self.handle_trackstat],
                     "playstat":   [lambda value: self.handle_playstat(value)]
                     }
        self.bt_handler.listeners = listeners

    def handle_backlight(self, Pin = None):
        self.last_light_edge = time.ticks_ms()
        
    def check_lights(self):
        if not self.last_light_edge:
            return
        now = time.ticks_ms()
        if time.ticks_diff(now, self.last_light_edge) > 500:
            self.last_light_edge = 0
            lights_on = self.lights_on.value()
            if lights_on == self.last_confirmed_lights:
                return  # no actual state change
            self.last_confirmed_lights = lights_on
            brightness = access_setting("brightness") or 7
            if lights_on:
                r, g, b = self.cp.get('backlight')
                self.display.set_brightness(max(2, brightness - 6))
            else:
                r, g, b = 0, 0, 0
                self.display.set_brightness(brightness)
            self.shine_rgb(r, g, b, brightness)
            self.cp.set_backlight(lights_on)
            self.current_view.re_render(self.bt_handler.battery_level, self.bt_handler.signal_strength, self.bt_handler.is_connected)
            self.current_view.draw()
            
    def handle_accy(self, pin=None):
        now = time.ticks_ms()
        if time.ticks_diff(now, self.last_accy_trigger) < 500:
            self.last_accy_trigger = now
            return
        self.last_accy_trigger = now
        if self.lights_on.value() and not pin.value():
            print("LIGHTS ARE STILL ON")
            self.voice_manager.speak_lights_on()
            self.current_view.write_message_bar(t("LIGHTS_STILL_ON"))
            while self.lights_on.value() and not pin.value() and time.ticks_diff(time.ticks_ms(), now) < 1000 * 3:
                self.current_view.update(self.rtc.datetime(), self.time_format)
                key = self.keyboard_manager.read_press()
                time.sleep_ms(50)
                if key:
                    self.current_view.clear_message_bar()
                    return
            self.current_view.clear_message_bar()
        if not pin.value() and self.running:
            print("ACCY OFF")
            self.voice_manager.speak_shutdown()
            self.power_off()
            
            
    def handle_bt_status(self, data):
        status = data not in (0, 1, 2)
        if data == 0:
            print("BT module off")

        if status != self.bt_handler.is_connected:
            self.current_view.display_bt_status(status)
            self.bt_handler.is_connected = status
            gaming = self._in_game()
            if not self.bt_handler.is_connected:
                if not gaming:
                    self._go_home()
                    self.current_view.write_message_bar(t("BT_DISCONNECTED"), 4000)
                self.current_view.display_battery(0)
                self.current_view.display_signal(0)
                self.bt_handler.battery_level = 0
                self.bt_handler.signal_strength = 0
                self.bt_handler.call_status = "STANDBY"
                self.phonebook = PhoneBook()
                #self.enable_pairing()
                if not gaming:
                    self.voice_manager.speak_bt_disconnected()
            elif not gaming:
                if not self._is('Settings'):
                    self.current_view.write_message_bar(t("BT_CONNECTED"), 4000)
                self.voice_manager.speak_bt_connected()


        elif data == 3:
            if self.bt_handler.call_status in ["ACTIVE", "OUTGOING", "INCOMING"]:
                self.stop_sound()
                self.io.audio_to_bt()
                self._go_home()
                self.current_view.write_message_bar(t("CALL_ENDED"), 4000)
                self.bt_handler.call_number = ""
                self.bt_handler.contact_name = None
            self.bt_handler.call_status = "STANDBY"
            
        elif data == 4:
            self.bt_handler.call_status = "OUTGOING"
            if not self._is('Call'):
                self._go('Call')

        elif data == 5:
            if not self._is('Call'):
                self.bt_handler.call_status = "INCOMING"
                self._ring_off = False
                self._go('Call')
                self.current_view.write_message_bar(t("INCOMING_CALL"))

        elif data == 6:
            if self.bt_handler.call_status in ["OUTGOING", "INCOMING"] and self._is('Call'):
                self.current_view.clear_message_bar()
                self.current_view.start_elapsed_timer()
                self.stop_sound()
                time.sleep_ms(200)
                self.io.audio_to_bt()
            self.bt_handler.call_status = "ACTIVE"

    def handle_phonebook_count(self, count):
        self.phonebook.total_contacts = count
    
    def handle_phonebook_complete(self):
        self.phonebook.save()
        self.phonebook.prepend_contact("Applications", "applications")
        gc.collect()
        self.current_view.draw()
        msg = t("CONTACTS_COUNT", self.phonebook.contacts_parsed)
        self.current_view.write_message_bar(msg, 4000)
    
    def handle_phonebook_status(self, status):
        if status == 0:
            self.current_view.write_message_bar(t("UNAVAILABLE"), 4000)
        
        elif status == 1:
            if self._is('PhoneBook') and self.current_view.calls:
                return
            if len(self.phonebook.get_contact_at_index(0)) == 1 and self.bt_handler.is_connected:
                self.current_view.write_message_bar(t("ACCESS_DENIED"), 4000)
            
    def set_mac_address(self):
        self.phonebook.set_filename(self.bt_handler.remote_mac)
        self.speeddial.set_filename(self.bt_handler.remote_mac)
        
    def handle_multitap(self, key): #TODO: UNHERIT BACK TO VIEW
        keymap = {"1": "1",
               "2": "ABC2",
               "3": "DEF3",
               "4": "GHI4",
               "5": "JKL5",
               "6": "MNO6",
               "7": "PQRS7",
               "8": "TUV8",
               "9": "WXYZ9"}
        chars = keymap[key]
        if self.current_view.lowercase:
            chars = chars.lower()
        if self.current_view.input_buf != [] and time.ticks_diff(self.current_view.stop_blinking, time.ticks_ms()) > 0:
            last_char = self.current_view.input_buf[-1]
            if last_char in chars:
                index = chars.index(last_char)
                char = chars[(index + 1) % len(chars)]
                self.current_view.write_char(char, replace_last = True)
                return
        self.current_view.write_char(chars[0])
        
    def handle_contact_name(self, contact_name):
        if not self._is('Call'):
            self._go('Call')
        self.current_view.display_contact(contact_name)

    def handle_call_number(self):
        if self._is('Call') and self.current_view.contact is None:
            self.current_view.display_contact(self.bt_handler.call_number)
        

    def handle_trackinfo(self):
        self.jukebox.track_title  = self.bt_handler.track_title
        self.jukebox.track_artist = self.bt_handler.track_artist
        if self._is('Jukebox'):
            self.current_view.update_label()

    def handle_trackstat(self):
        self.jukebox.track_position = self.bt_handler.track_position
        self.jukebox.track_duration = self.bt_handler.track_duration
        if self._is('Jukebox'):
            self.current_view.update_time()

    def handle_playstat(self, data):
        # AVRCP: 0=stopped, 1=playing, 2=paused
        self.jukebox.is_playing = (data == 1)

    def handle_setting(self, setting, key=None):
        section, setting = setting[0], setting[1]
        if section == "THEME":
            self.cp.set_theme(setting)
            access_setting("Theme", setting)
            self.current_view.re_render(self.bt_handler.battery_level, self.bt_handler.signal_strength, self.bt_handler.is_connected)
            self.current_view.draw()
            if self.lights_on.value():
                r, g, b = self.cp.get('backlight')
                self.shine_rgb(r, g, b)
            if setting == "Custom":
                self._enter_custom_editor()

        elif section == "LANGUAGE":
            from i18n import set_language
            from Views.settings import SettingsScreen
            set_language(setting)
            self.current_view = SettingsScreen(self.display)

        elif section == "BLUETOOTH":
            if setting == "BT_DISCONNECT":
                self.bt_handler.disconnect()
            elif setting == "BT_DOWNLOAD_PB":
                self.current_view.write_message_bar(t("DOWNLOADING"))
                self.phonebook.reset()
                self.phonebook.start_download()
                self.bt_handler.download_phonebook()
                self.bt_handler.parsing_phonebook = True
            elif setting == "BT_DELETE_PAIRED":
                self.bt_handler.paired_list("0")
                self.phonebook.delete_phonebooks()
            elif setting == "BT_LOUDSPEAKER_MODE":
                self.bt_handler.loudspeaker_mode = access_setting("loudspeaker_mode")
                self.bt_handler.loudspeaker_mode = "BT" if self.bt_handler.loudspeaker_mode == "SPEAKER" else "SPEAKER"
                if self.bt_handler.loudspeaker_mode == "BT":
                    self.current_view.write_message_bar(t("ON_BT_RADIO"), 1000)
                else:
                    self.current_view.write_message_bar(t("ON_SPEAKER"), 1000)
                access_setting("loudspeaker_mode", str(self.bt_handler.loudspeaker_mode))

        elif section == "CELLULAR":  # CELL
            cell_app.setting(self, setting)

        elif section == "GENERAL":
            if setting == "GEN_BRIGHTNESS":
                brightness = access_setting("brightness") or 7
                if key == "C" or (key is None and self.current_view.set_brightness):
                    self.current_view.set_brightness = False
                    self.current_view.draw()
                    return
                elif key is None:
                    self.current_view.set_brightness = True
                elif key == "-":
                    brightness = max(1, brightness - 1)
                elif key == "+":
                    brightness = min(10, brightness + 1)

                access_setting("brightness", brightness)
                if self.lights_on.value():
                    r, g, b = self.cp.get('backlight')
                    self.shine_rgb(r, g, b, brightness)
                self.display.set_brightness(brightness)
                self.current_view.show_gauge(brightness)


            elif setting == "GEN_AUTO_OFF":
                if key is None:
                    self.current_view.set_auto_off = True
                    self.current_view.input_rect_index = self.current_view.cursor_i
                    self.current_view.max_input_len = 3
                    self.current_view.input_buf = list(str(self.shutdown_delay // 60000))
                    self.current_view.cursor_blink = True
                    self.current_view.blink_ms = time.ticks_ms()
                    self.current_view.draw()
                elif key == "OK":
                    raw = self.current_view.get_query()
                    minutes = int(raw) if raw.isdigit() else 0
                    access_setting("auto_off_minutes", minutes)
                    self.shutdown_delay = minutes * 60000
                    self.reset_shutdown_timer()
                    self.current_view.set_auto_off = False
                    self.current_view.draw()
                    self.current_view.write_message_bar(t("SAVED"), 2000)

            elif setting == "GEN_SPEECH":
                mode = access_setting("voice_enabled")
                if mode is False:
                    mode, label = True, "SPEECH_OCCASIONAL"
                elif mode == 2:
                    mode, label = False, "SPEECH_OFF"
                else:
                    mode, label = 2, "SPEECH_ON"
                access_setting("voice_enabled", mode)
                self.current_view.write_message_bar(t(label), 2000)

            elif setting == "GEN_UPDATE":
                from update import install_update
                self.current_view.write_message_bar(t("UPDATING"))
                install_update()
                reset()

            elif setting == "GEN_SPLASHSCREEN":
                if key is None:
                    self.current_view.set_splash_text = True
                    self.current_view.input_rect_index = self.current_view.cursor_i
                    self.current_view.max_input_len = 18
                    self.current_view.input_buf = list((access_setting("splashscreen_text") or "")[:18])
                    self.current_view.lowercase = False
                    self.current_view.cursor_blink = True
                    self.current_view.blink_ms = time.ticks_ms()
                    self.current_view.draw()
                elif key == "OK":
                    access_setting("splashscreen_text", self.current_view.get_query())
                    self.current_view.set_splash_text = False
                    self.current_view.draw()
                    self.current_view.write_message_bar(t("SAVED"), 2000)

        elif section == "TIME":
            if setting == "TIME_FORMAT":
                time_format = "24h" if self.time_format == "12h" else "12h"
                access_setting("time_format", time_format)
                self.time_format = time_format
                self.current_view.re_render(self.bt_handler.battery_level, self.bt_handler.signal_strength, self.bt_handler.is_connected)
                self.current_view.draw()

            elif setting == "TIME_SET":
                def enter():
                    self.current_view.parameter_cursor_i += 1
                    if self.current_view.parameter_cursor_i == 4:
                        self.current_view.parameter_cursor_i = 0
                        self.time_format = access_setting("time_format")
                        self.current_view.set_time = False
                        
                if key is None:
                    if not self.current_view.set_time:
                        self.current_view.set_time = True
                        self.time_format = "24h"
                        self.current_view.re_render(self.bt_handler.battery_level, self.bt_handler.signal_strength, self.bt_handler.is_connected)
                        self.current_view.draw()
                        return
                    enter()
  
                elif "0" <= key <= "9" and self.current_view.set_time:
                    year, month, day, weekday, hour, minutes, seconds, milliseconds = self.rtc.datetime()
                    if self.current_view.parameter_cursor_i == 0:
                        if 0 <= int(key) <= 2:
                            hour = min(hour % 10 + int(key) * 10, 23)
                    elif self.current_view.parameter_cursor_i == 1:
                        dozen = hour // 10
                        hour = min(dozen * 10 + int(key), 23)
                    elif self.current_view.parameter_cursor_i == 2:
                        if 0 <= int(key) <= 5:
                            minutes = min(minutes % 10 + int(key) * 10, 59)
                    elif self.current_view.parameter_cursor_i == 3:
                        dozen = minutes // 10
                        minutes = min(dozen * 10 + int(key), 59)
                    datetime = (year, month, day, weekday, hour, minutes, seconds, milliseconds)
                    self.rtc.datetime(datetime)
                    enter()

    _CUSTOM_LABELS = {"background": "COLOR_BACKGROUND", "accent": "COLOR_ACCENT",
                       "label": "COLOR_LABEL", "backlight": "COLOR_BACKLIGHT"}

    def _custom_slots(self):
        return ["background", "accent", "label", "backlight"] if self.lights_on.value() else ["background", "accent", "label"]

    def _custom_variant_key(self):
        return "night" if self.lights_on.value() else "day"

    def _custom_rgb(self, slot):
        if slot == "backlight":
            return self.custom_colors["backlight"]
        return self.custom_colors[self._custom_variant_key()][slot]

    def _custom_guard_ok(self, slot):
        if slot == "backlight":
            return True
        colors = self.custom_colors[self._custom_variant_key()]
        order = ["background", "accent", "label"]
        current = tuple(colors[slot])
        for other in order[:order.index(slot)]:
            if tuple(colors[other]) == current:
                return False
        return True

    def _apply_custom_color(self, slot):
        rgb = self._custom_rgb(slot)
        if slot == "backlight":
            if self.lights_on.value():
                self.shine_rgb(rgb[0], rgb[1], rgb[2])
        else:
            self.cp.set_color(slot, rgb)
            self._refresh_custom_preview()
        access_setting("custom_theme", self.custom_colors)

    def _refresh_custom_preview(self):
        view = self.current_view
        view.clear_message_bar()
        view.re_render(self.bt_handler.battery_level, self.bt_handler.signal_strength, self.bt_handler.is_connected)
        skip_i = view.cursor_i if view.set_custom_color else None
        view.draw(skip_i=skip_i)

    def _show_custom_hud(self):
        view = self.current_view
        slot = self._custom_slots()[view.custom_slot_i]
        label = t(self._CUSTOM_LABELS[slot])
        if view.custom_hex:
            x, y, w, h = view.rects[view.cursor_i]
            if y + h > 240 - 50:
                return
            hud = label + b" #" + "".join(view.input_buf).encode()
            view.draw_status_bar(hud)
        else:
            channel = "RGB"[view.custom_channel]
            value = self._custom_rgb(slot)[view.custom_channel]
            text = label + b" " + channel.encode() + b" " + str(value).encode()
            view.show_channel_gauge(text, value)

    def _enter_custom_editor(self):
        self.custom_colors = get_custom_theme()
        view = self.current_view
        view.set_custom_color = True
        view.custom_slot_i = 0
        view.custom_channel = 0
        view.custom_hex = False
        view.custom_digits = []
        self._show_custom_hud()

    def _exit_custom_editor(self):
        view = self.current_view
        view.set_custom_color = False
        view.custom_hex = False
        view.custom_digits = []
        view.input_buf = []
        self._refresh_custom_preview()

    def _adjust_custom_channel(self, direction):
        view = self.current_view
        view.custom_digits = []
        slot = self._custom_slots()[view.custom_slot_i]
        rgb = self._custom_rgb(slot)
        rgb[view.custom_channel] = max(0, min(255, rgb[view.custom_channel] + direction * 8))
        self._apply_custom_color(slot)
        self._show_custom_hud()

    def _type_custom_channel(self, key):
        view = self.current_view
        if len(view.custom_digits) >= 3:
            return
        view.custom_digits.append(key)
        self._apply_typed_channel()

    def _apply_typed_channel(self):
        view = self.current_view
        raw = "".join(view.custom_digits)
        value = min(255, int(raw)) if raw else 0
        slot = self._custom_slots()[view.custom_slot_i]
        rgb = self._custom_rgb(slot)
        rgb[view.custom_channel] = value
        self._apply_custom_color(slot)
        self._show_custom_hud()

    def _toggle_custom_hex(self):
        view = self.current_view
        slot = self._custom_slots()[view.custom_slot_i]
        view.custom_hex = not view.custom_hex
        view.custom_digits = []
        if view.custom_hex:
            rgb = self._custom_rgb(slot)
            view.input_rect_index = view.cursor_i
            view.max_input_len = 6
            view.input_buf = list("{:02X}{:02X}{:02X}".format(rgb[0], rgb[1], rgb[2]))
            view.lowercase = False
            view.cursor_blink = True
            view.blink_ms = time.ticks_ms()
        else:
            view.input_buf = []
            view.custom_channel = 0
        view.draw()
        self._show_custom_hud()

    def handle_custom_color_ok(self):
        view = self.current_view
        slots = self._custom_slots()
        slot = slots[view.custom_slot_i]

        if view.custom_hex:
            raw = view.get_query()
            if len(raw) == 6 and all(c in "0123456789ABCDEFabcdef" for c in raw):
                rgb = self._custom_rgb(slot)
                rgb[0], rgb[1], rgb[2] = int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
                self._apply_custom_color(slot)
            else:
                self.current_view.write_message_bar(t("INVALID_HEX"), 2000)
                return
            view.custom_hex = False
        else:
            view.custom_digits = []
            view.custom_channel += 1
            if view.custom_channel < 3:
                self._show_custom_hud()
                return
            view.custom_channel = 0

        if not self._custom_guard_ok(slot):
            self.current_view.write_message_bar(t("COLOR_CONFLICT"), 2000)
            return

        view.custom_slot_i += 1
        finished = view.custom_slot_i >= len(slots)
        if finished:
            view.set_custom_color = False
            view.custom_slot_i = 0

        self._refresh_custom_preview()

        if finished:
            self.current_view.write_message_bar(t("SAVED"), 2000)
            return

        self._show_custom_hud()

    _clock_ms = 0
    _ring_off = False
    active_line = None  # CELL: "CELL" while a cellular call is up
    _calls_ms = 0

    _VIEW_MODULES = {
        "CallScreen":      ["Views.call"],
        "SettingsScreen":  ["Views.settings"],
        "PhoneBookScreen": ["Views.phonebook"],
        "SpeedDialScreen": ["Views.speeddial"],
        "BatteryScreen":   ["Views.battery"],
        "JukeboxScreen":   ["Views.jukebox"],
        "SnakeScreen":     ["Views.snake", "Game.snake"],
        "TetrisScreen":    ["Views.tetris", "Game.tetris"],
        "Game2048Screen":  ["Views.game2048", "Game.game2048"],
        "MinesweeperScreen": ["Views.minesweeper", "Game.minesweeper"],
        "MessagesScreen":  ["Views.messages"],  # CELL
    }

    def _unload_view_modules(self):
        """Evict the outgoing screen's lazily-imported modules so their compiled
        bytecode doesn't stay resident in RAM for the rest of the session."""
        cls_name = type(self.current_view).__name__
        for mod in self._VIEW_MODULES.get(cls_name, ()):
            if mod in sys.modules:
                del sys.modules[mod]
                p, c = mod.split('.')
                delattr(sys.modules[p], c)

    def _go_home(self):
        self.phonebook.calls = []
        self._unload_view_modules()
        gc.collect()
        self.current_view = HomeScreen(self.display)
        self.current_view.init()

    def _go(self, view_name):
        """Lazy-import and instantiate a view, collecting garbage first."""
        self._unload_view_modules()
        gc.collect()
        if view_name == 'Call':
            from Views.call import CallScreen
            self.current_view = CallScreen(self.display)
        elif view_name == 'Settings':
            from Views.settings import SettingsScreen
            self.current_view = SettingsScreen(self.display)
        elif view_name == 'PhoneBook':
            from Views.phonebook import PhoneBookScreen
            self.current_view = PhoneBookScreen(self.display)
        elif view_name == 'SpeedDial':
            from Views.speeddial import SpeedDialScreen
            self.current_view = SpeedDialScreen(self.display)
        elif view_name == 'Battery':
            from Views.battery import BatteryScreen
            self.current_view = BatteryScreen(self.display)
        elif view_name == 'Jukebox':
            from Views.jukebox import JukeboxScreen
            self.current_view = JukeboxScreen(self.display, self.jukebox)
        elif view_name == 'Snake':
            from Views.snake import SnakeScreen
            from Game.snake import Snake
            self.current_view = SnakeScreen(self.display, Snake(), self.play_sound, self.keyboard_handler)
        elif view_name == 'Tetris':
            from Views.tetris import TetrisScreen
            from Game.tetris import Tetris
            self.current_view = TetrisScreen(self.display, Tetris(), self.play_sound)
        elif view_name == 'Game2048':
            from Views.game2048 import Game2048Screen
            from Game.game2048 import Game2048
            self.current_view = Game2048Screen(self.display, Game2048(), self.play_sound)
        elif view_name == 'Minesweeper':
            from Views.minesweeper import MinesweeperScreen
            from Game.minesweeper import Minesweeper
            self.current_view = MinesweeperScreen(self.display, Minesweeper(), self.play_sound)
        elif view_name == 'Messages':  # CELL
            from Views.messages import MessagesScreen
            from t9 import T9Dict
            self.current_view = MessagesScreen(self.display, cell_app.get_sms(self), T9Dict())
        self.keyboard_manager.armed = True

    def _is(self, view_name):
        """Check current view type by name — avoids keeping class references."""
        return type(self.current_view).__name__ == view_name + 'Screen'

    def download_calls(self):
        if not self.bt_handler.is_connected:
            self.current_view.write_message_bar(t("NO_BT_CONNECTION"), 2000)
            return
        self.current_view.message_bar_timer.deinit()
        self._go('PhoneBook')
        self.current_view.calls = True
        self.current_view.time_format = self.time_format
        self.current_view.draw(30)
        self.current_view.write_message_bar(t("DOWNLOADING_CALLS"))
        self.phonebook.start_calls()
        self._calls_ms = time.ticks_ms()
        self.bt_handler.download_calls()

    def check_calls_timeout(self):
        if time.ticks_diff(time.ticks_ms(), self._calls_ms) < 10000:
            return
        self.bt_handler.parsing_calls = False
        self.handle_calls_complete()
        if self._is('PhoneBook') and self.current_view.calls and not self.phonebook.calls:
            self.current_view.write_message_bar(t("UNAVAILABLE"), 4000)

    def handle_calls_complete(self):
        if not (self._is('PhoneBook') and self.current_view.calls):
            return
        self.current_view.clear_message_bar()
        self.show_phonebook_page(0)
        if not self.current_view.contacts:
            self.current_view.contacts = [(t("NO_MATCHES"), "no match")]
        self.current_view.draw()

    def _pause_key(self, key):
        view = self.current_view
        if view.warning:
            return False
        if view.paused:
            if key == "OK":
                view.resume()
            elif key in ("C", "BOOK"):
                self._show_games()
            return True
        if key == "C" and view.running():
            view.pause()
            return True
        return False

    def _in_game(self):
        return self._is('Snake') or self._is('Tetris') or self._is('Game2048') or self._is('Minesweeper')

    def launcher_apps(self):
        return [(t("APP_SIRI"), "siri"), (t("APP_JUKEBOX"), "jukebox"),
                (t("APP_BATTERY"), "battery"), (t("APP_GAMES"), "games")]

    def games_list(self):
        return [(t("APP_SNAKE"), "Snake"), (t("APP_TETRIS"), "Tetris"),
                (t("APP_2048"), "Game2048"), (t("APP_MINESWEEPER"), "Minesweeper")]

    def _show_games(self):
        self._go('PhoneBook')
        self.current_view.contacts = self.games_list()
        self.current_view.in_app = True
        self.current_view.draw(30)

    def show_phonebook_page(self, index):
        if self.current_view.calls:
            page = self.phonebook.calls[index:index + 5]
        else:
            page = self.phonebook.get_contact_at_index(index, amount=5)
        self.current_view.has_more = len(page) > 4
        self.current_view.contacts = page[:4]

    def show_phonebook_matches(self, index=0, amount=4):
        self.current_view.has_more = len(self.phonebook.matches) > index + amount
        self.current_view.contacts = self.phonebook.matches[index:index + amount]

    def keyboard_handler(self): #TODO: Clean
        km = self.keyboard_manager
        km.defer_ok = self._is('Home')
        keyboard_scanner = km.read_press if not self.sound_player._playing or self._in_game() else km.light_read_press
        if keyboard_scanner() is not None:
            self.reset_shutdown_timer()
            if self.current_view.input_locked:
                return
            key = km.pressed_key
            if self._is('Messages'):  # CELL
                lp = km.longpress
                km.longpress = False
                cell_app.messages_key(self, key, lp)
                return
            if km.longpress and not self._is('Home'):
                km.longpress = False
                if key not in ("468" if self._is('Tetris') else "" if self._in_game() else "+-"):
                    return
            if self._in_game() and self._pause_key(key):
                return
            if isinstance(self.current_view, HomeScreen): #HOMESCREEN
                if self.keyboard_manager.longpress:
                    if key == "0" and self.current_view.dialed_number[-1:] != "+":
                        self.current_view.dialed_number = self.current_view.dialed_number[:-1] + "+"
                        self.current_view.write_in_rect("+", len(self.current_view.dialed_number)-1)
                        self.play_dtmf(key)
                    elif key == "OK":
                        self.download_calls()
                    self.keyboard_manager.longpress = False
                    return
                if "0" <= key <= "9" or key in "#*":
                    self.play_dtmf(key)
                    if len(self.current_view.dialed_number) > 13:
                        return
                    self.current_view.dialed_number += key
                    self.current_view.write_in_rect(key, len(self.current_view.dialed_number)-1)
                    
                elif key == "C":
                    self.current_view.dialed_number = self.current_view.dialed_number[:-1]
                    self.current_view.clear_rect(len(self.current_view.dialed_number))
            
                elif key == "OK":
                    if not cell_app.can_call(self):  # CELL
                        self.current_view.write_message_bar(t(cell_app.no_line_message(self)), 2000)
                        return
                    if len(self.current_view.dialed_number) > 0:
                        cell_app.dial(self, self.current_view.dialed_number)  # CELL
                    else:
                        self.current_view.message_bar_timer.deinit()
                        self.speeddial.load_file()                        
                        self._go('SpeedDial')
                        self.current_view.contacts = self.speeddial.records
                        self.current_view.draw(30)

                elif key == "MENU":
                    self.current_view.message_bar_timer.deinit()
                    self._go('Settings')

                elif key == "MIC":  # CELL: Messages
                    cell_app.open_messages(self)

                elif key == "BOOK":
                    self.current_view.message_bar_timer.deinit()
                    self._go('PhoneBook')
                    self.show_phonebook_page(self.current_view.index)
                    self.current_view.draw(60)
                  
            elif self._is('Call') and self.active_line == "CELL":  # CELL
                cell_app.call_key(self, key)

            elif self._is('Call'): #CALLSCREEN
                self.stop_sound()
                self.io.audio_to_bt()
                if "0" <= key <= "9" or key in "#*":
                    self.bt_handler.play_dtmf(key)
                elif key == "OK":
                    self._ring_off = True
                    self.bt_handler.answer_call()
                elif key == "C":
                    self._ring_off = True
                    self.bt_handler.end_call()
                elif key == "LOUD":
                    if self.bt_handler.loudspeaker_mode == "BT":
                        self.bt_handler.transfer_audio()
                    else: 
                        self.bt_handler.set_loudspeaker()
                    if self.bt_handler.loudspeaker_on:
                        self.current_view.write_message_bar(t("LOUDSPEAKER_ON"), 2000)
                    else:
                        self.current_view.write_message_bar(t("LOUDSPEAKER_OFF"), 2000)
                elif key == "MIC":
                    self.bt_handler.mute_mic()
                    if self.bt_handler.mic_muted:
                        self.current_view.write_message_bar(t("MIC_MUTED"), 2000)
                    else:
                        self.current_view.write_message_bar(t("MIC_UNMUTED"), 2000)
                elif key in ("+", "-"):
                    self.bt_handler.adjust_sound(key)
                    self.current_view.write_message_bar(t("SOUND_LEVEL", key), 2000)
            
            elif self._is('Settings'): #SETTINGS
                if key == "MENU":
                    self._go_home()

                elif key == "BOOK":
                    self.current_view.message_bar_timer.deinit()
                    self._go('PhoneBook')
                    self.show_phonebook_page(self.current_view.index)
                    self.current_view.draw(60)
                    
                elif key in "+-":
                    if self.current_view.set_time:
                        return
                    elif self.current_view.set_splash_text:
                        self.current_view.lowercase = (key == "-")
                        return
                    elif self.current_view.set_brightness:
                        setting = self.current_view.enter_selection()
                        self.handle_setting(setting, key)
                        return
                    elif self.current_view.set_auto_off:
                        return
                    elif self.current_view.set_custom_color:
                        if self.current_view.custom_hex:
                            return
                        self._adjust_custom_channel(1 if key == "+" else -1)
                        return
                    elif key == "+":
                        self.current_view.move_cursor(-1)
                    else:
                        self.current_view.move_cursor(1)

                elif key == "*":
                    if self.current_view.set_custom_color:
                        self._toggle_custom_hex()

                elif key == "OK":
                    if self.current_view.set_splash_text:
                        self.handle_setting(("GENERAL", "GEN_SPLASHSCREEN"), "OK")
                    elif self.current_view.set_auto_off:
                        self.handle_setting(("GENERAL", "GEN_AUTO_OFF"), "OK")
                    elif self.current_view.set_custom_color:
                        self.handle_custom_color_ok()
                    else:
                        setting = self.current_view.enter_selection()
                        if setting:
                            self.handle_setting(setting)

                elif key == "C":
                    if self.current_view.set_brightness:
                        self.handle_setting(("GENERAL", "GEN_BRIGHTNESS"), "C")
                    elif self.current_view.set_splash_text:
                        if self.current_view.input_buf:
                            self.current_view.backspace()
                        else:
                            self.current_view.set_splash_text = False
                            self.current_view.draw()
                    elif self.current_view.set_auto_off:
                        if self.current_view.input_buf:
                            self.current_view.backspace()
                        else:
                            self.current_view.set_auto_off = False
                            self.current_view.draw()
                    elif self.current_view.set_custom_color:
                        if self.current_view.custom_hex:
                            if self.current_view.input_buf:
                                self.current_view.backspace()
                            else:
                                self._exit_custom_editor()
                        elif self.current_view.custom_digits:
                            self.current_view.custom_digits.pop()
                            self._apply_typed_channel()
                        else:
                            self._exit_custom_editor()
                    elif not self.current_view.set_time:
                        if not self.current_view.go_back():
                            self.current_view.message_bar_timer.deinit()
                            self._go_home()

                elif "0" <= key <= "9":
                    if self.current_view.set_time:
                        self.play_dtmf(key)
                        setting = self.current_view.enter_selection()
                        self.handle_setting(setting, key)
                    elif self.current_view.set_splash_text:
                        self.play_dtmf(key)
                        if key == "0":
                            self.current_view.write_char(" ")
                        else:
                            self.handle_multitap(key)
                            self.current_view.stop_blinking = time.ticks_add(time.ticks_ms(), 2000)
                    elif self.current_view.set_auto_off:
                        self.play_dtmf(key)
                        self.current_view.write_char(key)
                        self.current_view.stop_blinking = time.ticks_add(time.ticks_ms(), 2000)
                    elif self.current_view.set_custom_color and self.current_view.custom_hex:
                        self.play_dtmf(key)
                        if key in ("2", "3"):
                            self.handle_multitap(key)
                        else:
                            self.current_view.write_char(key)
                        self.current_view.stop_blinking = time.ticks_add(time.ticks_ms(), 4000)
                        self._show_custom_hud()
                    elif self.current_view.set_custom_color:
                        self.play_dtmf(key)
                        self._type_custom_channel(key)

            elif self._is('PhoneBook'): #PHONEBOOK
                if key == "MENU":
                    self.current_view.message_bar_timer.deinit()
                    self._go('Settings')

                elif key == "BOOK":
                    self._go_home()

                elif key == "+":
                    self.current_view.confirm_calling = False
                    if self.current_view.in_app:
                        if self.current_view.cursor_i >= 1:
                            self.current_view.cursor_i -= 1
                            self.current_view.draw()
                    else:
                        if self.current_view.cursor_i >= 1:
                            self.current_view.cursor_i -= 1
                            hide = len(self.current_view.input_buf) > 0
                            self.current_view.draw(hide_last=hide)
                        else:
                            if self.current_view.index > 0:
                                if self.current_view.input_buf == []:
                                    self.current_view.index -= 1
                                    self.show_phonebook_page(self.current_view.index)
                                    self.current_view.draw()
                                else:
                                    self.current_view.index -= 1
                                    self.show_phonebook_matches(self.current_view.index, amount=3)
                                    self.current_view.draw(hide_last=True)

                elif key == "-":
                    self.current_view.confirm_calling = False
                    if self.current_view.in_app:
                        if self.current_view.cursor_i < len(self.current_view.contacts) - 1:
                            self.current_view.cursor_i += 1
                            self.current_view.draw()
                    else:
                        if self.current_view.input_buf == []:
                            if self.current_view.cursor_i <= 2 and self.current_view.cursor_i < len(self.current_view.contacts) - 1:
                                self.current_view.cursor_i += 1
                                self.current_view.draw()
                            elif self.current_view.has_more:
                                self.current_view.index += 1
                                self.show_phonebook_page(self.current_view.index)
                                self.current_view.draw()
                        else:
                            if self.current_view.cursor_i < 2:
                                self.current_view.cursor_i += 1
                                self.current_view.draw(hide_last=True)
                            elif self.current_view.index < (len(self.phonebook.matches) - 3):
                                self.current_view.index += 1
                                self.show_phonebook_matches(self.current_view.index, amount=3)
                                self.current_view.draw(hide_last=True)

                elif key == "OK":
                    number = self.current_view.get_number()
                    if number == "applications":
                        self.current_view.contacts = self.launcher_apps()
                        self.current_view.cursor_i = 0
                        self.current_view.in_app = True
                        self.current_view.draw(30)
                    elif number == "siri":
                        if not self.bt_handler.is_connected:
                            self.current_view.write_message_bar(t("NO_BT_CONNECTION"), 2000)
                            return
                        self.bt_handler.set_loudspeaker(True)
                        self.bt_handler.ask_agent(1)
                        self.current_view.draw(only_cursor=True)
                    elif number == "battery":
                        self._go('Battery')
                        self.current_view.draw()
                    elif number == "jukebox":
                        self._go('Jukebox')
                        self.current_view.draw()
                    elif number == "games":
                        self.current_view.contacts = self.games_list()
                        self.current_view.cursor_i = 0
                        self.current_view.draw(30)
                    elif number in ("Snake", "Tetris", "Game2048", "Minesweeper"):
                        self._go(number)
                    elif number == "no match":
                        return
                    elif not cell_app.can_call(self):  # CELL
                        self.current_view.write_message_bar(t(cell_app.no_line_message(self)), 2000)
                    elif self.current_view.confirm_calling:
                        cell_app.dial(self, number)  # CELL
                    else:
                        self.current_view.draw(only_cursor=False)
                        self.current_view.stop_cursor()
                        self.current_view.write_message_bar(t("CALL_CONFIRM", number))
                        self.current_view.confirm_calling = True
                        

                elif key == "C":
                    if self.current_view.in_app:
                        if self.current_view.contacts[0][1] == "Snake":
                            self.current_view.contacts = self.launcher_apps()
                            self.current_view.cursor_i = 3
                            self.current_view.draw(30)
                            return
                        self.current_view.in_app = False
                        self.current_view.cursor_i = 0
                        self.current_view.index = 0
                        self.show_phonebook_page(0)
                        self.current_view.draw(30)
                        return
                    if self.current_view.confirm_calling:
                        self.current_view.confirm_calling = False
                        self.current_view.draw(60)
                        return
                    if self.current_view.input_buf == []:
                        self.current_view.message_bar_timer.deinit()
                        self._go_home()
                        return
                    self.current_view.backspace()
                    self.current_view.index = 0
                    if self.current_view.input_buf == []:
                        self.show_phonebook_page(self.current_view.index)
                        self.current_view.draw(60)
                        return
                    self.phonebook.search(self.current_view.get_query())
                    self.show_phonebook_matches(amount=3)
                    self.current_view.draw()

                elif key == "#" and not self.current_view.in_app:  # CELL: text this contact
                    number = self.current_view.get_number()
                    if number not in ("no match", "applications"):
                        cell_app.open_messages(self, number, self.current_view.get_name())

                elif "2" <= key <= "9":
                    if self.current_view.in_app or (self.current_view.calls and not self.current_view.confirm_calling):
                        return
                    self.play_dtmf(key)
                    if not self.current_view.confirm_calling:
                        self.handle_multitap(key)
                        self.current_view.index = 0
                        self.phonebook.search(self.current_view.get_query())
                        self.show_phonebook_matches(amount=3)
                        if len(self.current_view.contacts) == 0:
                            self.current_view.contacts.append((t("NO_MATCHES"), "no match"))
                        self.current_view.draw()
                        self.current_view.stop_blinking = time.ticks_add(time.ticks_ms(), 2000)
                    else:
                        name = self.current_view.get_name()
                        number = self.current_view.get_number()
                        self.speeddial.save_contact(key, name, number)
                        self.current_view.confirm_calling = False
                        self.current_view.draw(60)
                        self.current_view.write_message_bar(t("SPEED_DIAL_SET", key), 2000)
      
            elif self._is('Battery'): #BATTERY
                if key == "MENU":
                    self.current_view.message_bar_timer.deinit()
                    self._go('Settings')
                elif key in ("C", "BOOK"):
                    self._go('PhoneBook')
                    self.current_view.contacts = self.launcher_apps()
                    self.current_view.in_app = True
                    self.current_view.draw(30)

            elif self._is('Jukebox'): #JUKEBOX
                if key == "MENU":
                    self.current_view.message_bar_timer.deinit()
                    self._go('Settings')
                elif key in ("C", "BOOK"):
                    self._go('PhoneBook')
                    self.current_view.contacts = self.launcher_apps()
                    self.current_view.in_app = True
                    self.current_view.draw(30)
                elif key in ("1", "2", "3"):
                    {"1": self.bt_handler.media_prev,
                     "2": self.bt_handler.media_play_pause,
                     "3": self.bt_handler.media_next}[key]()
                    self.play_dtmf(key)
                
        
            elif self._is('Snake'): #SNAKE
                if self.current_view.warning:
                    if key == "OK":
                        self.current_view.warning = False
                        self.current_view.last_step = time.ticks_ms()
                        self.current_view.start()
                    elif key in ("C", "BOOK", "MENU"):
                        self._show_games()
                else:
                    if key == "2":
                        self.current_view.snake.set_direction(0, -1)
                    elif key == "8":
                        self.current_view.snake.set_direction(0, 1)
                    elif key == "4":
                        self.current_view.snake.set_direction(-1, 0)
                    elif key == "6":
                        self.current_view.snake.set_direction(1, 0)
                    elif key == "5":
                        self.current_view.turbo = not self.current_view.turbo
                        self.current_view._draw_score()
                    elif key == "OK":
                        if not self.current_view.snake.alive:
                            self.current_view.snake.reset()
                            self.current_view.game_over_drawn = False
                            self.current_view.last_step = time.ticks_ms()
                            self.current_view.start()
                    elif key in ("C", "BOOK") and not self.current_view.celebrating:
                        self._show_games()

            elif self._is('SpeedDial'): #SPEEDDIAL
                if key == "MENU":
                    self.current_view.message_bar_timer.deinit()
                    self._go('Settings')
                elif key == "BOOK":
                    self.current_view.message_bar_timer.deinit()
                    self._go('PhoneBook')
                    self.show_phonebook_page(self.current_view.index)
                    self.current_view.draw(60)
                elif key in ["C", "OK"]:
                    self._go_home()
                
                elif "1" <= key <= "9":
                    self.play_dtmf(key)
                    number = self.speeddial.get_contact(key)
                    if number:
                        if number[1] == "siri":
                            self.bt_handler.set_loudspeaker(True)
                            self.bt_handler.ask_agent(1)
                            return
                        cell_app.dial(self, number[1])  # CELL

            elif self._is('Tetris'): #TETRIS
                if self.current_view.warning:
                    if key == "OK":
                        self.current_view.warning = False
                        self.current_view.last_step = time.ticks_ms()
                        self.current_view.start()
                    elif key in ("C", "BOOK", "MENU"):
                        self._show_games()
                else:
                    if key == "4" and self.current_view.tetris.alive:
                        self.current_view.tetris.move(-1)
                        self.current_view._redraw_piece()
                    elif key == "6" and self.current_view.tetris.alive:
                        self.current_view.tetris.move(1)
                        self.current_view._redraw_piece()
                    elif key == "2" and self.current_view.tetris.alive:
                        self.current_view.tetris.rotate()
                        self.current_view._draw_playfield()
                    elif key == "8" and self.current_view.tetris.alive:
                        self.current_view.tetris.soft_drop()
                        self.current_view._redraw_piece()
                    elif key == "5" and self.current_view.tetris.alive:
                        self.current_view.hard_drop()
                    elif key == "OK":
                        if not self.current_view.tetris.alive:
                            self.current_view.tetris.reset()
                            self.current_view.game_over_drawn = False
                            self.current_view.last_step = time.ticks_ms()
                            self.current_view.start()
                    elif key in ("C", "BOOK"):
                        self._show_games()

            elif self._is('Game2048'): #2048
                if self.current_view.warning:
                    if key == "OK":
                        self.current_view.warning = False
                        self.current_view.start()
                    elif key in ("C", "BOOK", "MENU"):
                        self._show_games()
                else:
                    if key == "4" and self.current_view.game.alive:
                        self.current_view.move(-1, 0)
                    elif key == "6" and self.current_view.game.alive:
                        self.current_view.move(1, 0)
                    elif key == "2" and self.current_view.game.alive:
                        self.current_view.move(0, -1)
                    elif key == "8" and self.current_view.game.alive:
                        self.current_view.move(0, 1)
                    elif key == "OK":
                        if not self.current_view.game.alive:
                            self.current_view.game.reset()
                            self.current_view.game_over_drawn = False
                            self.current_view.start()
                    elif key in ("C", "BOOK"):
                        self._show_games()

            elif self._is('Minesweeper'): #MINESWEEPER
                if self.current_view.warning:
                    if key == "OK":
                        self.current_view.warning = False
                        self.current_view.start()
                    elif key in ("C", "BOOK", "MENU"):
                        self._show_games()
                else:
                    playing = self.current_view.game.alive and not self.current_view.game.won
                    if key == "4" and playing:
                        self.current_view.move_cursor(-1, 0)
                    elif key == "6" and playing:
                        self.current_view.move_cursor(1, 0)
                    elif key == "2" and playing:
                        self.current_view.move_cursor(0, -1)
                    elif key == "8" and playing:
                        self.current_view.move_cursor(0, 1)
                    elif key == "5" and playing:
                        self.play_dtmf(key)
                        self.current_view.toggle_flag()
                    elif key == "OK":
                        if playing:
                            self.current_view.reveal()
                        else:
                            self.current_view.game.reset()
                            self.current_view.game_over_drawn = False
                            self.current_view.start()
                    elif key in ("C", "BOOK"):
                        self._show_games()

    def card_detect_handler(self, pin):
        now = time.ticks_ms()
        if time.ticks_diff(now, self.last_card_trigger) < 250:
            return  #Debounce
        self.last_card_trigger = now
        if pin.value():
            self.current_view.write_message_bar(t("CARD_REMOVED"), 2000)
            try:
                uos.umount('/sd')
            except Exception as e:
                print('Can not unmount card', e)
        else:
            self.current_view.write_message_bar(t("CARD_INSERTED"), 2000)
            time.sleep_ms(50)
            try:
                self.sdcard = SDCard(self.spi_sd, self.sd_cs)
                uos.mount(self.sdcard, '/sd')
            except OSError as e:
                print('Can not mount card', e)
    
    def play_sound(self, path, give_audio_back = True):
        gc.collect()
        self.io.audio_to_mcu()
        if self.sound_player._playing:
            self.sound_player.stop()
        played = self.sound_player.play(path, self.handle_events)
        if give_audio_back:
            self.io.audio_to_bt()
        return played
    
    def stop_sound(self):
        if self.sound_player._playing:
            self.sound_player.stop()
        
        
    def play_dtmf(self, key):
        if key != "*":
            path = "sd/DTMF/%s.wav" % (str(key))
        else:
            path = "sd/DTMF/x.wav"
        self.play_sound(path)
    
    def play_ringtone(self):
        if self._ring_off:
            return
        if self.play_sound("sd/Ringtones/%s.wav" % (self.cp.theme or "OEM"), False) is False:
            if self.play_sound("sd/Ringtones/OEM.wav", False) is False:
                self._ring_off = True
    
    def shine_rgb(self, r, g, b, brightness = 10):
        # scale to 16-bit PWM (0–65535) and apply brightness factor
        scale = int(65535 * 0.012 * brightness / 255)
        self.pwm_r.freq(20_000)
        self.pwm_g.freq(20_000)
        self.pwm_b.freq(20_000)

        self.pwm_r.duty_u16(int(r * scale))
        self.pwm_g.duty_u16(int(g * scale))
        self.pwm_b.duty_u16(int(b * scale))
        
    def rgb_off(self):
        self.pwm_r.duty_u16(0)
        self.pwm_g.duty_u16(0)
        self.pwm_b.duty_u16(0)
        
    def handle_events(self):
        self.bt_handler.get_event()
        self.modem.tick()  # CELL
        self.keyboard_handler()
        idle()
        
    def loop(self):
        while True:
            if self.running:
                self.led.toggle()
                now = time.ticks_ms()
                if time.ticks_diff(now, self._clock_ms) >= 250:
                    self._clock_ms = now
                    self._dt = self.rtc.datetime()
                self.current_view.update(self._dt, self.time_format)
                self.bt_handler.get_event()
                self.modem.tick()  # CELL
                self.keyboard_handler()
                self.check_lights()
                if self.bt_handler.parsing_calls:
                    self.check_calls_timeout()
                if self.bt_handler.call_status == "INCOMING" or self.modem.call_status == "INCOMING":  # CELL
                    self.play_ringtone()
            else:
                if (self.power_button.startup and self.get_accy.value()) or self.power_button.can_startup():
                    self.power_on()
CarPhone()
