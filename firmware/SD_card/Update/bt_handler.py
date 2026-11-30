#VERSION: 4
#DATE: 2026-11-04
import time
import gc
from machine import Timer


class BT_Handler:
    def __init__(self, uart):
        self.uart = uart
        self.uart_buf = bytearray(2048)
        self.name = "CarPhone"
        self.remote_mac = ""
        self.is_connected = False
        self.loudspeaker_on = False
        self.loudspeaker_mode = "SPEAKER"
        self.mic_muted = False
        self.battery_level = 0
        self.signal_strength = 0
        self.call_status = "STANDBY" #OUTGOING / INCOMING / ACTIVE
        self.call_number = "" #Outgoing or incoming call number
        self.contact_name = None #Outgoing or incoming call contact_name
        self.track_title    = None
        self.track_artist   = None
        self.track_position = 0
        self.track_duration = 0
        self._parse_buf     = bytearray()
        self.parsing_phonebook = False
        self.parsing_calls = False
        self.status_check_timer = Timer()
        self.listeners = {}
        
        
    def add_listeners(self, event_name, callback):
        """Register a callback for a given event."""
        if event_name not in self.listeners:
            self.listeners[event_name] = []
        self.listeners[event_name].append(callback)
    
    def notify(self, event_name, *args, **kwargs):
        """Call all callbacks registered for the event."""
        for callback in self.listeners.get(event_name, []):
            callback(*args, **kwargs)    
        
    def send_command(self, cmd, delay = 100):
        """Send uart command to BT Module"""
        self.uart.write((cmd + '\r\n').encode())
        print("SENT "+str(cmd))
        if delay:
            time.sleep_ms(delay)
    
    def get_event(self):
        """Reads incoming uart data and get them parsed"""
        if self.uart.any():
            gc.collect()   # defragment heap before callbacks allocate display buffers
            try:
                n = self.uart.readinto(self.uart_buf)
                if n:
                    self.parse(self.uart_buf[:n])
            except Exception as e:
                print("Error while getting BT events:", e)
                try:
                    self.uart.read()
                except:
                    pass
    
          
    def init_module(self, timer = None):
        self.send_command("AT+NAME")
        self.send_command("AT+COD")
        self.send_command("AT+PROFILE")
        self.send_command("AT+HFPSTAT")

    def enable_pairing(self, timer = None):
        if not self.is_connected:
            self.send_command("AT+PAIR=1")
    
    def paired_list(self, command = ""):
        self.send_command("AT+PLIST="+command)
        
    def disconnect(self):
        self.send_command("AT+DSCA")
    
            
    def adjust_sound(self, level):
        self.send_command(str("AT+SPKVOL="+level), 0)
    
    def adjust_mic_gain(self, level):
        self.send_command(str("AT+MICGAIN="+str(level)), 0)
        
    def play_dtmf(self, key):
        self.send_command(str("AT+HFPDTMF="+key))
        
    def dial(self, number):
        self.send_command(str("AT+HFPDIAL="+number))
    
    def answer_call(self):
        self.send_command("AT+HFPANSW")
        
    def end_call(self):
        self.send_command("AT+HFPCHUP")
        
    def set_name(self, name):
        if name != self.name:
            self.send_command(str("AT+NAME="+self.name))
    
    def restore_settings(self):
        """Restore to factory settings"""
        self.send_command("AT+PLIST=0")
        self.send_command("AT+RESTORE")
        
    def set_device_class(self, cod):
        carphone_cod = "200210"
        if cod != carphone_cod:
            self.send_command(str("AT+COD="+carphone_cod))
    
    def set_profile(self, profile):
        if profile != "1160":
            self.send_command("AT+PROFILE=1160")
    
            
    def download_phonebook(self):
        self.send_command("AT+PBDOWN=0")

    def download_calls(self):
        self.parsing_calls = True
        self.send_command("AT+PBDOWN=5,8")

    
    def play_ringtone(self, ringtone):
        self.send_command("AT+TONEPLAY=" + str(ringtone))
    
    def ask_agent(self, start_stop):
        self.send_command("AT+HFPVR="+str(start_stop))

    def media_play_pause(self):
        self.send_command("AT+PLAYPAUSE", 0)

    def media_play(self):
        self.send_command("AT+PLAY", 0)

    def media_pause(self):
        self.send_command("AT+PAUSE", 0)

    def media_next(self):
        self.send_command("AT+FORWARD", 0)

    def media_prev(self):
        self.send_command("AT+BACKWARD", 0)
        
    def set_loudspeaker(self, enable = None):
        if enable is not None:
            self.loudspeaker_on = enable
            
        if not self.loudspeaker_on:
            self.adjust_mic_gain(1)
            for _ in range(15):
                self.adjust_sound("+")
            for _ in range(3):
                self.adjust_sound("-")
        else:
            self.adjust_mic_gain(5)
            for _ in range(15):
                self.adjust_sound("-")
            for _ in range(3):
                self.adjust_sound("+")
        if enable is None:
            self.loudspeaker_on = not self.loudspeaker_on

    def mute_mic(self):
        if not self.mic_muted:
            command = 1
        else:
            command = 0
        self.send_command("AT+MICMUTE="+str(command))
        self.mic_muted = not self.mic_muted
    
    def transfer_audio(self): 
        if not self.loudspeaker_on:
            command = 1
        else:
            command = 0
        self.send_command("AT+HFPADTS="+str(command))
        self.loudspeaker_on = not self.loudspeaker_on
    
    

    def parse(self, raw_data):
        if self.parsing_calls:
            self.notify("calls_data", raw_data)
            if b'+PBDATA=E' in raw_data or b'+PBSTAT=1' in raw_data or b'\r\nERROR' in raw_data:
                self.parsing_calls = False
                self.notify("calls_complete")

        if self.parsing_phonebook:
            if b'+PBCNT=' in raw_data:
                try:
                    cnt_line = raw_data.split(b'+PBCNT=')[1].split(b'\r')[0]
                    total = int(cnt_line)
                    self.notify('phonebook_count', total)
                except:
                    pass
            self.notify("phonebook_data", raw_data)
            if b'+PBDATA=E' in raw_data or b'+PBSTAT=1' in raw_data:
                self.parsing_phonebook = False
                self.notify("phonebook_complete")
            return

        # Accumulate into line buffer
        try:
            self._parse_buf.extend(raw_data)
        except MemoryError:
            self._parse_buf = bytearray()
            return
        if len(self._parse_buf) > 512:
            self._parse_buf = bytearray()
            return

        pos = 0
        for _ in range(256):
            end = self._parse_buf.find(b'\r\n', pos)
            if end < 0:
                break
            line_b = self._parse_buf[pos:end]
            pos = end + 2

            if not line_b or line_b[0] != 43 or line_b[:8] == b'+PBDATA=':  # 43 == ord('+')
                continue

            try:
                # ── TRACKINFO: split on \xff separator at byte level ──────
                if line_b[:11] == b'+TRACKINFO=':
                    parts = line_b[11:].split(b'\xff')
                    self.track_title  = parts[0].decode('utf-8', 'ignore').strip() if parts else None
                    self.track_artist = parts[1].decode('utf-8', 'ignore').strip() if len(parts) > 1 else None
                    self.track_position = 0
                    print("GOT TRACKINFO:", self.track_title, "/", self.track_artist)
                    self.notify("trackinfo")

                # ── TRACKSTAT: status,position_ms,duration_ms ─────────────
                elif line_b[:11] == b'+TRACKSTAT=':
                    parts = line_b[11:].split(b',')
                    if len(parts) >= 3:
                        self.track_position = int(parts[1].decode())
                        self.track_duration = int(parts[2].decode())
                        self.notify("trackstat")

                # ── All other events: decode then dispatch ─────────────────
                else:
                    line = line_b.decode('utf-8', 'ignore').strip()
                    if not line:
                        continue
                    print("GOT", line)

                    if line.startswith("+HFPSTAT="):
                        data = int(line.split("=")[1])
                        self.notify("status", data)

                    elif line.startswith("+HFPBATT="):
                        self.battery_level = int(line.split("=")[1])
                        self.notify("battery")

                    elif line.startswith("+HFPSIG="):
                        self.signal_strength = int(line.split("=")[1])
                        self.notify("signal")

                    elif line.startswith("+HFPCIE="):
                        self.contact_name = line.split("=", 1)[1][:32]
                        self.notify("contact")

                    elif line.startswith("+HFPCID="):
                        self.call_number = line.split("=", 1)[1][:25]
                        self.notify("number")

                    elif line.startswith("+HFPDEV="):
                        self.remote_mac = line.split("=")[1].split(",")[0]
                        self.notify("remote_mac")

                    elif line.startswith("+NAME="):
                        self.notify("name", line.split("=")[1])

                    elif line.startswith("+COD="):
                        self.notify("class_of_device", line.split("=")[1])

                    elif line.startswith("+PROFILE="):
                        self.notify("profile", line.split("=")[1])

                    elif line.startswith("+DEVSTAT="):
                        if int(line.split("=")[1]) == 0:
                            self.notify("power")

                    elif line.startswith("+SPKVOL="):
                        self.notify("volume", line.split("=")[1])

                    elif line.startswith("+PBSTAT="):
                        self.notify('phonebook_status', int(line.split("=")[1]))

                    elif line.startswith("+PLAYSTAT="):
                        self.notify("playstat", int(line.split("=")[1]))

            except Exception as e:
                print("bt parse error:", line_b[:32], e)

        # Keep only the incomplete trailing bytes (no \r\n found yet)
        if pos >= len(self._parse_buf):
            self._parse_buf = bytearray()
        else:
            self._parse_buf = self._parse_buf[pos:]
                
