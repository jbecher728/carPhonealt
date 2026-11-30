#VERSION: 4-CELL
#DATE: 2026-11-28
# Hardware settings for the cellular modem add-on. Edit these to match how
# your modem is wired, then copy this file into the SD card's Update folder.

# I2C address of the SC16IS750 bridge. None = search 0x48-0x4F automatically.
BRIDGE_ADDR = None

# Crystal on the bridge board. Most breakouts use 14.7456 MHz; some use 1.8432 MHz.
BRIDGE_XTAL = 14745600

# Serial speed used with the modem. The driver switches a factory-fresh
# modem from 115200 down to this rate the first time it finds it.
MODEM_BAUD = 9600

# Set True only if the modem's RTS/CTS lines are wired to the bridge.
FLOW_CONTROL = False

# Bridge GPIO that pulses the modem's PWRKEY, or None if PWRKEY is tied to
# GND so the modem turns on by itself whenever it gets power (recommended).
PWRKEY_GPIO = None
PWRKEY_ACTIVE_HIGH = True     # True if the GPIO drives a transistor that pulls PWRKEY low

# Bridge GPIO that flips the handset speaker/mic from the Bluetooth module to
# the modem during a cellular call. None = no audio switch fitted.
AUDIO_GPIO = 1
AUDIO_ACTIVE_HIGH = True

# Call audio. CALL_VOLUME is the modem's AT+CLVL level; the driver reads the
# modem's real range (AT+CLVL=?) at start-up and clamps to it.
CALL_VOLUME = 4
# Optional SIMCom gain trims (AT+CMICGAIN / AT+COUTGAIN, see the A76XX AT
# manual section 7.2). None = leave the modem's defaults. Tune these once on
# the real hardware if the far end hears echo (lower OUT_GAIN or MIC_GAIN) or
# you are too quiet.
MIC_GAIN = None
OUT_GAIN = None

# Which line places outgoing calls: "AUTO" (cellular when it has service,
# Bluetooth otherwise), "CELL" or "BT". Changeable in Settings > Cellular.
DEFAULT_LINE = "AUTO"

# Portable battery pack (3S Li-ion) voltage range shown on the Battery screen
# when the car's ignition/ACC input is off. Note the ~0.4 V drop of a
# Schottky OR-ing diode if you use one (D2 on sheet 02).
PACK_V_EMPTY = 9.2      # 9.6 with ideal diodes (LM74700)
PACK_V_FULL = 12.2      # 12.5 with ideal diodes
