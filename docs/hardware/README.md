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

- **No free UART pins.** The CarPhone runs on a **Raspberry Pi Pico 2 (RP2350)**, and every one of its GPIOs is already used (display SPI, SD card SPI, Bluetooth UART, keypad I²C, RGB lights, speaker PWM, battery ADC, ignition sense). The SC16IS750 sits on the existing I²C bus (GP0/GP1) and gives the modem its own serial port. It also has 8 spare GPIOs; GPIO1 drives the audio relays.
- **One 12 V rail.** The 23-pin A7670SA core board accepts 5–16 V, so it runs from the same rail as the CarPhone and needs no extra regulator. A 3S Li-ion pack (9–12.6 V) sits in that same window, so going portable is just a second source on the rail through a diode-OR.
- **Relays for audio.** Signal relays switch differential speaker and mic lines cleanly with no bias or ground-loop worries, and they stay with the Bluetooth module when unpowered, so a firmware crash leaves Bluetooth calls working.

## What's on the stock board

Taken from 80s Engineering's build photos (board rev. Dec 2025):

| Part | Notes for this upgrade |
|---|---|
| **Raspberry Pi Pico 2** (RP2350, 520 KB RAM), soldered along the top edge | Its pins are exposed on the top side, which makes the easiest tap point: **pin 1 = GP0/SDA, pin 2 = GP1/SCL, pin 3 = GND, pin 36 = 3V3(OUT)**. Solder the bridge's four wires there. |
| **Feasycom FSC-BT10xx** Bluetooth module (lower right) | Calls, phonebook and AVRCP over AT commands, with no texting (MAP) support. Its speaker and mic lines are what the audio relays intercept. |
| **12 V input:** TVS, 680 µF/25 V + 220 µF caps, buck regulator (68 µH inductor) | Confirms the 12 V supply design. The modem shares the same 12V_SYS. |
| **Visaton K 40 SQ** loudspeaker, **8 Ω**, in the back shell | ⚠️ **Never connect the modem's SPK± straight to this speaker.** The A7670's output is meant for a ≥32 Ω earpiece. Switch the modem in at the **amplifier's input** (sheet 03) so the CarPhone's own amp drives the speaker. |
| Coiled cord, 4-pad connection at the bottom edge | Car power/ignition. It's too long and has too few wires to carry I²C, so the modem should live inside the handset. |

### Pico 2 pin map (from 80s Engineering's schematic)

| Pico pin | GPIO | Net | Used by |
|---|---|---|---|
| 1 / 2 | GP0 / GP1 | SDA / SCL (4.7 kΩ pull-ups to 3V3OUT) | TCA9555, DS3231, **+ SC16IS750 (this upgrade)** |
| 4 / 5 / 7 | GP2 / GP3 / GP5 | SCK_0 / MOSI_0 / LCD_CS | Display SPI |
| 6 | GP4 | SYS_CTRL | Power control |
| 9 | GP6 | VIBRATION | Firmware reads it as **ACC/ignition** (low = power down, high = wake) |
| 10 / 11 / 12 | GP7 / GP8 / GP9 | LCD_RS / LCD_RESET / LCD_BL | Display |
| 14 | GP10 | LATCH (10 kΩ pull-down) | Power latch |
| 15 | GP11 | SD_CD | SD card detect |
| 16 / 17 / 19 / 20 | GP12–GP15 | MISO_1 / SD_CS / SCK_1 / MOSI_1 | SD card SPI |
| 21 / 22 | GP16 / GP17 | UART_TX / UART_RX | Bluetooth module |
| 24 / 25 / 26 | GP18 / GP19 / GP20 | R / G / B_PWM | Key lights |
| 27 | GP21 | O/I_BUTTON | Power button |
| 29 | GP22 | SOUND_PWM | MCU audio |
| 31 | GP26 | I/O_INT | TCA9555 interrupt |
| 32 | GP27 | LIGHTS_ON | Lights |
| 34 | GP28 | ADC_BAT | 12 V supply sense |
| 36 / 39 / 40 | — | 3V3(OUT) / VSYS / VBUS | VSYS is fed from the board's 5 V rail (5VC) through D6 |

Every usable GPIO is taken, which is why the modem connects through the I²C bridge. The bus already has pull-ups, so the bridge board's own pull-ups can stay off or be removed.

**Space is the main open question.** The main board fills the shell and the speaker sits in the back half. A store-bought A7670SA core board plus the bridge and relays may not fit. A small custom daughterboard (bare A7670 module 24 × 24 mm + SC16IS750 + relays, roughly 30 × 50 mm) is the likely end state. 80s Engineering have offered to help with a custom board.

## Build order

1. **Bench-test the modem.** Connect the A7670SA board to a USB-serial adapter with a SIM and antenna, then check `AT`, `AT+CPIN?`, `AT+CEREG?` and a test call with `ATD<number>;`. Don't continue until calls and texts work.
2. **Add the bridge (sheet 01).** Tap SDA, SCL, GND and 3V3 at the Pico 2's pins 1, 2, 3 and 36, strap A0 = A1 = GND, and wire TX→RXD and RX←TXD. Tie the modem's K/PWRKEY to GND.
3. **Install the firmware**: build it with `tools/build_firmware.py` (see [docs/INSTALL.md](../INSTALL.md)). **Settings > Cellular > Network info** should go from MODEM STARTING to the carrier name. Texts work at this point.
4. **Wire the audio switch (sheet 03).** Find where the Bluetooth module's speaker output reaches the **amplifier input** (not the 8 Ω speaker wires) and where the mic reaches the Bluetooth module. Cut them and route them through K1 and K2: COM to the handset side, NC to the Bluetooth module, NO to the A7670's SPK± and MIC±. Test Bluetooth calls first (relays off), then cellular calls.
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
