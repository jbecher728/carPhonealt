# Changelog

## V4-CELL 0.3: 2026-11-28

- The repo now holds **add-ons only**: no 80s Engineering files
- New `tools/build_firmware.py`: builds a ready-to-install SD card from the official V4 zip. It verifies stock checksums, applies the recorded edits, adds the add-ons, compile-checks for the RP2040 and zips the result.
- New `tools/make_patches.py` to re-record the edits
- Tests run against the built output

## V4-CELL 0.2: 2026-11-28

### Hardware
- Reference design: SC16IS750 I²C-UART bridge, A7670SA 23-pin core board, two-relay audio switch, diode-OR power with a portable 3S 21700 pack and USB-C charging
- Schematic sheets 00–03 (SVG), BOM, build guide

### Firmware
- Battery app uses the portable pack's voltage range when ignition is off (`PACK_V_EMPTY` / `PACK_V_FULL` in `cell_config.py`)
- Modem code loads only if the adapter is found. Message storage loads on demand.
- Modem driver uses a preallocated ring buffer and line buffer (no allocation in the 15 ms poll)

## V4-CELL 0.1: 2026-11-28

- Cellular line through an A7670/SIM7670 modem: calls (ATD/ATA/AT+CHUP, CLCC polling), texts (CMGS, CMTI→CMGR, stored-message sweep, UCS2 decode), signal and carrier
- Messages app: inbox, conversation, recipient entry, T9 compose with send confirmation
- T9 engine: SD-card dictionary with binary search, candidate cycling, sentence case, multi-tap and 123 modes, learning of spelled words
- Settings > Cellular: call line (Auto/Cellular/Bluetooth) and network info
- Phonebook **#** texts a contact; Home **MIC** opens Messages; missed calls logged
- Based on stock 80s Engineering V4 software (2026-11-04)
