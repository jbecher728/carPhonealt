# Hardware upgrade guide

This guide turns a stock 80s Engineering CarPhone into a standalone cell phone with its own LTE modem, plus an optional portable battery. Read it fully before you open the phone.

> ⚠️ **Status: design stage.** These schematics and parts haven't been built and tested on a real CarPhone yet. Treat this as a reference design, and check every connection against your own board before cutting or soldering. Li-ion packs can cause fires if they're built or charged badly.

![System overview](schematics/00_system.svg)

## Sheets

| Sheet | What it covers |
|---|---|
| [00 System](schematics/00_system.svg) | How the blocks connect |
| [01 Modem link](schematics/01_modem_link.svg) | CarPhone I²C bus → SC16IS750 bridge → A7670SA UART |
| [02 Power](schematics/02_power.svg) | Car 12 V and the 3S pack feeding a shared 12V_SYS rail, plus USB-C charging |
| [03 Audio switch](schematics/03_audio_switch.svg) | Two DPDT relays that move the handset speaker and mic to the modem during cellular calls |

Parts: [BOM.md](BOM.md) (also as [bom.csv](bom.csv)).

## Why it's wired this way

- **No free UART pins.** Every RP2040 GPIO is already used (display SPI, SD card SPI, Bluetooth UART, keypad I²C, RGB lights, speaker PWM, battery ADC, ignition sense). The SC16IS750 sits on the existing I²C bus (GP0/GP1) and gives the modem its own serial port. It also has 8 spare GPIOs; GPIO1 drives the audio relays.
- **One 12 V rail.** The 23-pin A7670SA core board accepts 5–16 V, so it runs from the same rail as the CarPhone and needs no extra regulator. A 3S Li-ion pack (9–12.6 V) sits in that same window, so going portable is just a second source on the rail through a diode-OR.
- **Relays for audio.** Signal relays switch differential speaker and mic lines cleanly with no bias or ground-loop worries, and they stay with the Bluetooth module when unpowered, so a firmware crash leaves Bluetooth calls working.

## Build order

1. **Bench-test the modem.** Connect the A7670SA board to a USB-serial adapter with a SIM and antenna, then check `AT`, `AT+CPIN?`, `AT+CEREG?` and a test call with `ATD<number>;`. Don't continue until calls and texts work.
2. **Add the bridge (sheet 01).** Tap SDA, SCL, 3V3 and GND at the TCA9555 or DS3231, strap A0 = A1 = GND, and wire TX→RXD and RX←TXD. Tie the modem's K/PWRKEY to GND.
3. **Install the firmware**: build it with `tools/build_firmware.py` (see [docs/INSTALL.md](../INSTALL.md)). **Settings > Cellular > Network info** should go from MODEM STARTING to the carrier name. Texts work at this point.
4. **Wire the audio switch (sheet 03).** Find where the Bluetooth module's speaker and mic lines reach the CarPhone's amplifier and mic. Cut them and route them through K1 and K2: COM to the handset side, NC to the Bluetooth module, NO to the A7670's SPK± and MIC±. Test Bluetooth calls first (relays off), then cellular calls.
5. **Car power (sheet 02, top).** Fuse, TVS, D1 and the 470 µF cap near the modem.
6. **Portable pack (sheet 02, bottom).** Build the 3S pack with a BMS, add SW1, F2 and D2, and connect the USB-C charger before the switch so the pack charges even when it's switched off.

## Using it on battery

- The ignition/ACC wire only exists in the car harness. Off the car, start the CarPhone with its **power button**.
- Set **Settings > General > Auto-Off timer** to `0` so it stays on, or to whatever standby time you want.
- The **Battery** app shows the pack (9.2–12.2 V scale) whenever ignition is off. Adjust `PACK_V_EMPTY` and `PACK_V_FULL` in `cell_config.py` if you use ideal diodes.
- Charge through the USB-C charger: from the car's USB port while driving, or from any USB charger.

## Checks before closing it up

- [ ] 12V_SYS stays within 9–15 V with both sources connected
- [ ] The modem's TXD idles at about 3.3 V (not 5 V or 1.8 V)
- [ ] The relays click only during cellular calls
- [ ] The pack can't back-feed the car (D1) and the car can't charge the pack directly (D2)
- [ ] No exposed cell terminals, and every pack wire is fused and strain-relieved
