#VERSION: 4
#DATE: 2026-11-04
import uos
import random
from memory import access_setting
from i18n import get_language

VOICE_BASE = "sd/Voice"

COOLDOWNS = {
    "boot":           120,
    "bt_connected":     5,
    "bt_disconnected":  5,
    "shutdown":        30,
}

class VoiceManager:

    def __init__(self, play_sound, rtc):
        self._play_sound = play_sound
        self._rtc        = rtc
        self._pools      = {}

    def speak_boot(self):
        dt     = self._rtc.datetime()
        hour   = dt[4]
        period = self._time_period(hour)
        self._speak("{}/{}/Boot/{}".format(VOICE_BASE, get_language(), period), "boot")

    def speak_bt_connected(self):
        self._speak("{}/{}/Bluetooth/Connected".format(VOICE_BASE, get_language()), "bt_connected")

    def speak_bt_disconnected(self):
        self._speak("{}/{}/Bluetooth/Disconnected".format(VOICE_BASE, get_language()), "bt_disconnected")

    def speak_shutdown(self):
        dt     = self._rtc.datetime()
        hour   = dt[4]
        period = self._time_period(hour)
        self._speak("{}/{}/Shutdown/LightsOff/{}".format(VOICE_BASE, get_language(), period), "shutdown")

    def speak_lights_on(self):
        self._speak("{}/{}/Shutdown/LightsOn".format(VOICE_BASE, get_language()), "shutdown")

    def _speak(self, folder, event):
        enabled = access_setting("voice_enabled")
        if enabled is False:
            return
        try:
            if enabled != 2 and not self._cooldown_elapsed(event):
                return
            path = self._pick(folder)
            if not path and get_language() != "en":
                fallback = folder.replace("/Voice/" + get_language() + "/", "/Voice/en/", 1)
                path = self._pick(fallback)
            if path:
                self._play_sound(path)
                self._save_timestamp(event)
        except OSError as e:
            print("voice skipped:", e)

    def _time_period(self, hour):
        if hour <  6: return "Night"
        if hour < 12: return "Morning"
        if hour < 14: return "Midday"
        if hour < 18: return "Afternoon"
        return "Evening"

    def _dt_to_minutes(self, dt):
        y, mo, d, _, h, m, _, _ = dt
        return ((y * 12 + mo) * 31 + d) * 1440 + h * 60 + m

    def _cooldown_elapsed(self, event):
        if self._rtc.OSF():
            return True
        key  = "last_voice_{}".format(event)
        last = access_setting(key) or 0
        now  = self._dt_to_minutes(self._rtc.datetime())
        return (now - last) >= COOLDOWNS[event] or now < last

    def _save_timestamp(self, event):
        key = "last_voice_{}".format(event)
        now = self._dt_to_minutes(self._rtc.datetime())
        access_setting(key, now)

    def _pick(self, folder):
        if folder not in self._pools or not self._pools[folder]:
            self._pools[folder] = self._load_pool(folder)
        pool = self._pools[folder]
        if not pool:
            return None
        return "{}/{}".format(folder, pool.pop())

    def _load_pool(self, folder):
        try:
            files = [f for f in uos.listdir(folder) if f.endswith(".wav")]
        except OSError:
            print("Folder not found:", folder)
            return []
        for i in range(len(files) - 1, 0, -1):
            j = random.randint(0, i)
            files[i], files[j] = files[j], files[i]
        return files
