# Install & use

Hardware settings (adapter address, crystal, audio-switch GPIO, battery voltage range) live in `addons/Update/cell_config.py`. Edit that file before building if your build differs from the [reference design](hardware/README.md).

## Install

1. Back up your SD card.
2. Get a ready-to-install SD card build one of two ways:
   - **Ready-made:** download `dist/CarPhone_V4_CELL_full_SD.zip` from this repo (or use `firmware/SD_card/`).
   - **Build it yourself** (after changing `cell_config.py`, or for a newer stock release): download the official [V4 software](https://80s.engineering/products/the-carphone) from 80s Engineering, then run
     `python tools/build_firmware.py V4_software.zip`
     This writes `CarPhone_V4_CELL_SD.zip`. Leave out the zip path and the script downloads the official software itself.
   Unzip it and copy everything inside `SD_card/` to the root of the CarPhone's SD card, replacing what's there.
3. On the CarPhone: **Settings > General > Update**. The phone copies the new files and restarts.
4. **Settings > Cellular > Network info** shows the modem's state: NO MODEM → MODEM STARTING → carrier name and bars.

On first contact the software automatically moves the modem from its factory 115200 baud to 9600.

## Using it

**Home screen**
- Dial a number and press **OK**. With line = Auto, the call goes over cellular when the modem has service and over Bluetooth otherwise.
- **MIC** opens **Messages**.

**Phonebook**
- **#** on a contact starts a text to them.

**Messages: inbox**
- **+ / −** to move, **OK** to open, **#** to call, **\*** to delete, **C** to go back.
- The first row, *New message*, asks for a number.

**Messages: conversation**
- **OK** to reply, **+ / −** to scroll, **#** to call, **\*** to delete.

**Compose (T9)**

| Key | Action |
|---|---|
| 2–9 | Type the word (one press per letter) |
| \* or − / + | Next / previous word suggestion |
| 0 | Space (hold for the digit 0) |
| 1 | Punctuation: . , ? ! ' - @ : ; / ( ) & |
| # | Mode: T9 Abc → T9 abc → T9 ABC → Abc (multi-tap) → 123 |
| Hold 2–9 | Type that digit |
| C | Delete (hold to delete faster). On an empty message, C leaves the editor |
| OK | Send (press OK again to confirm) |

Words you spell in **Abc** mode are learned (saved to `/t9user.txt`) and offered in T9 next time.

**During a cellular call:** OK answers, C hangs up or rejects, 0–9 \* # send tones, + / − change volume, MIC mutes.

**Call audio settings** (`cell_config.py`):
- `CALL_VOLUME`: starting earpiece level. The range is read from the modem at start-up (`AT+CLVL=?`), so any value is clamped to what your modem supports.
- `MIC_GAIN`, `OUT_GAIN`: leave as `None` to keep the modem's defaults. If the far end hears echo, lower the volume first, then try a lower `OUT_GAIN`; if they hear you too quietly, raise `MIC_GAIN`. Check the allowed range with `AT+CMICGAIN=?` / `AT+COUTGAIN=?` on your modem.

## Limits to know about

- **Calls on US networks require VoLTE.** SIMCom says the whole A7670 series supports it, but one user reported an A7670SA that only made calls on 2G. Test calling first with your SIM.
- Texts are **plain text, up to 160 characters**. Emoji and other characters outside ASCII show as `?`. Long incoming texts that arrive in several parts show up as separate messages. There's no MMS or group texting.
- Messages are kept on the phone's flash: 30 conversations, about 60 messages each.
- The CarPhone's Pico 2 (RP2350, 520 KB RAM) has far more room than an original Pico, but MicroPython still runs out if memory gets fragmented. To save memory, the modem code loads only if the adapter is found on the bus at startup, and message storage loads only when needed. The modem driver reads into fixed buffers allocated once, so its background polling doesn't fragment memory. To check headroom, run `import gc; gc.collect(); print(gc.mem_free())` from the USB serial console and compare against the stock software.
- The T9 word list comes from the [wordfreq](https://github.com/rspeer/wordfreq) project (data licensed CC BY-SA 4.0). `tools/build_t9_dict.py` rebuilds it.
- Wiring, parts and battery: see [hardware/README.md](hardware/README.md).

## Troubleshooting

| Screen says | Check |
|---|---|
| NO MODEM | Bridge wiring, I²C address and power. The serial console prints `CELL: no SC16IS750 bridge found`. |
| MODEM STARTING (stays) | TX/RX swapped, U3 buffer missing power, wrong `BRIDGE_XTAL`, no 5 V from U4, or the board doesn't auto-start with PWRKEY grounded (see the hardware guide) |
| Call connects but silent | Relays not clicking (VSYS, Q1, `AUDIO_GPIO`), or K1/K2 wired into the wrong trace |
| Echo on the other end | Lower the call volume, then `OUT_GAIN` |
| NO SERVICE | Antenna, SIM activated, band support, carrier |
| SIM ERROR | The SIM has a PIN lock. Remove it in a phone first |
| CALL FAILED | Probably no VoLTE (SIM7670NA, or VoLTE not active on your plan) |

