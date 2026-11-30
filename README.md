# CarPhone-alt 📞

**Add-ons and a hardware upgrade for the [80s Engineering CarPhone](https://80s.engineering/products/the-carphone).** They give the phone its own LTE line, so it can make calls and send texts **without a phone in the car**, with old-school **T9 texting** and an optional **portable battery**.

This repo has a **complete, ready-to-install SD card build** (`firmware/SD_card/`), the **add-ons** it's made from, and a **builder** that rebuilds it from the official V4 software. 80s Engineering, who make the CarPhone, have given permission to open-source the software; see [NOTICE.md](NOTICE.md).

![System overview](docs/hardware/schematics/00_system.svg)

> **Status:** the built firmware compiles for the CarPhone's Raspberry Pi Pico 2 (RP2350) and passes simulated tests (modem, T9, screens). It **hasn't run on real hardware yet**, and the hardware is a reference design. Expect bugs and please report them.

## Downloads

| Package | What it is | Use it if |
|---|---|---|
| **[CarPhone_V4_CELL_full_SD.zip](https://github.com/jbecher728/carphonealt/raw/main/dist/CarPhone_V4_CELL_full_SD.zip)** | Complete SD card: stock V4 software + CarPhone-alt, ready to copy | You just want to install it |
| **[carPhonealt_addons_builder.zip](https://github.com/jbecher728/carphonealt/raw/main/dist/carPhonealt_addons_builder.zip)** | Add-ons, recorded edits and the builder (no stock files) | You want to change `cell_config.py`, build against a newer stock release, or develop |

Both are built from the same source and produce byte-identical firmware. The same files are also browsable in [`firmware/SD_card/`](firmware/SD_card/) and [`addons/`](addons/).

## Install

**Option A: ready to install.** Download **CarPhone_V4_CELL_full_SD.zip**, copy everything inside `SD_card/` onto the CarPhone's SD card, then run **Settings > General > Update** on the phone.

**Option B: build it yourself**, for example after editing `addons/Update/cell_config.py` or on a newer stock release:

```bash
python tools/build_firmware.py V4_software.zip      # → CarPhone_V4_CELL_SD.zip
# leave out the zip and it downloads the official V4 software
# optional: pip install mpy-cross   (adds a Pico 2 / RP2350 compile check)
```

Full guide: **[docs/INSTALL.md](docs/INSTALL.md)**

The builder checks that your stock files are the V4 release from **2026-11-04**, applies the recorded edits ([patches/](patches/)), adds the files from [addons/](addons/), verifies every checksum and compile-checks the result. If 80s Engineering releases a newer version, the edits may need refreshing; `--force` tries anyway.

## Features

| | |
|---|---|
| 📶 **Standalone cellular line** | Calls and texts through a SIMCom A7670SA LTE modem. Bluetooth calling through your phone still works, and you choose the line: **Auto / Cellular / Bluetooth**. |
| ✉️ **Messages app** | Inbox, conversations, new message, reply, call back and delete. Missed calls are logged too. |
| 🔢 **T9 predictive text** | 20,000-word dictionary read from the SD card, with next-word cycling, multi-tap ABC and 123 modes, hold-for-digit, and learning of words you spell out. |
| 👤 **Caller names** | Taken from the phonebook downloaded over Bluetooth |
| 🔋 **Portable mode** | 3S 21700 pack (~48 Wh) with USB-C charging. The Battery app switches to the pack's voltage scale off ignition. |
| 🧠 **Memory-conscious** | The modem code loads only if its adapter is present. The modem driver reads into fixed buffers, so it doesn't fragment the Pico 2's heap. |

## Keys at a glance

| Where | Key | Does |
|---|---|---|
| Home | **MIC** | Open Messages |
| Home | number + **OK** | Call (cellular or Bluetooth, per the line setting) |
| Phonebook | **#** | Text this contact |
| Compose | **2–9** / **\*** / **0** / **1** / **#** | T9 letters / next word / space / punctuation / mode |
| Compose | **OK** ×2 | Send |
| Cellular call | **OK** / **C** / **+ −** / **MIC** | Answer / hang up / volume / mute |

## Hardware

| Block | Part |
|---|---|
| LTE modem | SIMCom **A7670SA** 23-pin core board (analog audio), fed by its own **5 V buck** |
| Serial port | **SC16IS750** I²C-to-UART bridge on the existing I²C bus (the Pico 2 has no free UART pins), with a 74LVC1G17 level buffer |
| Audio switch | 2 × **Omron G6K-2F-Y DC4.5** DPDT relays + AO3400A, between the Bluetooth module and the CarPhone's amp, with its own mic bias. Option for a new board: one TS3A5017 three-way switch |
| Power | Diode-OR of car 12 V and a **3S Molicel P45B** pack with a BMS and USB-C 12.6 V charger |

📐 Schematics (6 sheets incl. a full pin-by-pin add-on board and net list), build order and safety notes: **[docs/hardware/README.md](docs/hardware/README.md)**
🧾 Parts list with costs (≈ $90–130 total): **[docs/hardware/BOM.md](docs/hardware/BOM.md)**

## Repo layout

```
dist/                   The two download zips (full SD card · add-ons + builder)
firmware/SD_card/       Complete SD card build, ready to copy onto the card
addons/Update/          New CarPhone files (MicroPython)
  modem.py              A7670/SIM7670 driver: calls, texts, network
  sc16is7xx.py          I²C-to-UART bridge driver
  cell_app.py           Glue: call line, call keys, incoming texts, Messages actions
  cell_config.py        Hardware settings (edit to match your build)
  t9.py, sms_store.py   T9 engine, message storage
  Views/messages.py     Messages screens
addons/T9/en.t9         T9 dictionary (binary-searched from the SD card)
patches/                Edits to 4 stock files (main.py, settings, battery, translations)
tools/build_firmware.py The builder: official V4 zip + add-ons → ready-to-install SD card
tools/                  Also: patch recorder, dictionary builder, schematic generator
docs/                   Install guide, hardware guide, BOM, schematics (SVG)
tests/                  CPython tests with a simulated modem and display
```

## Development

```bash
pip install mpy-cross wordfreq
python tools/build_firmware.py V4_software.zip --dir firmware/SD_card --out dist/CarPhone_V4_CELL_full_SD.zip
python tools/make_dist.py            # refresh dist/carPhonealt_addons_builder.zip
python tests/test_t9.py && python tests/test_modem.py && python tests/test_ui.py
python tools/draw_schematics.py docs/hardware/schematics
python tools/build_t9_dict.py addons/T9/en.t9 20000
# after editing stock files in a build, re-record the edits:
python tools/make_patches.py <stock Update dir> firmware/SD_card/Update patches/stock_v4_2026-11-04.json
```

## Credits & notice

- The CarPhone, its V4 software and hardware are © **80s Engineering**, who kindly gave permission to open-source this modified software. See [NOTICE.md](NOTICE.md).
- T9 word frequencies come from [wordfreq](https://github.com/rspeer/wordfreq) (data CC BY-SA 4.0).
- Not affiliated with or endorsed by 80s Engineering or SIMCom. Modifying your CarPhone may void its warranty.
