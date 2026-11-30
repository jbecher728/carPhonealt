# Parts list (BOM)

Prices are rough single-quantity figures (USD, November 2026) to help with budgeting. They change often. References such as **U1** and **K1** match the [schematics](schematics/).

## A. Cellular modem link

| Ref | Part | Qty | ≈ Price | Notes |
|---|---|---|---|---|
| U2 | **SIMCom A7670SA core board, 23-pin** (e.g. "CC-MCore-A7670SA-LASE") | 1 | $11–20 | Americas LTE Cat-1 with voice. Look for the 23-pin version: **5–16 V input**, 3.3 V TTL UART and **analog MIC/SPK pins on the header** (labelled SC/SD/SR…). The cheaper 7-pin "G R T K V G S" boards don't break out audio. |
| — | LTE antenna, IPEX/u.FL | 1 | $3–15 | A flexible PCB antenna inside the housing works. A glass- or roof-mount antenna through a u.FL→SMA pigtail is better in a car. |
| — | Nano SIM with **VoLTE** | 1 | plan | US: T-Mobile or AT&T networks. VoLTE is required for calls. |
| U1 | **SC16IS750 I²C/SPI-to-UART breakout**, 3.3 V, 14.7456 MHz crystal | 1 | $5–10 | Any generic board works. SparkFun's BOB-09981 is retired. Strap A0 = A1 = GND (I²C address 0x4D). If your crystal is different, set `BRIDGE_XTAL` in `cell_config.py`. |
| — | 30 AWG Kynar wire, heat-shrink | — | $5 | For the I²C tap and UART wires |

## B. Audio switch (calls through the handset)

| Ref | Part | Qty | ≈ Price | Notes |
|---|---|---|---|---|
| K1, K2 | **Omron G6K-2F-Y DC3**: DPDT signal relay, 3 V coil, 91 Ω | 2 | $4–7 ea | 10 × 6.5 × 5.2 mm, about 33 mA coil current each. K1 switches the speaker pair and K2 the mic pair. |
| Q1 | 2N7002 N-MOSFET, SOT-23 | 1 | $0.10 | Drives both relay coils |
| D3 | 1N4148W diode | 1 | $0.05 | Flyback diode across the coils |
| R1 | 220 Ω resistor, 0603/0805 | 1 | — | Gate resistor |
| R2 | 100 kΩ resistor, 0603/0805 | 1 | — | Gate pull-down, so the relays stay off at boot |
| — | Small proto PCB (~30 × 20 mm) | 1 | $1 | |

## C. Car power input

| Ref | Part | Qty | ≈ Price | Notes |
|---|---|---|---|---|
| F1 | 2 A fuse (inline mini-blade or PTC) | 1 | $2 | On the switched 12 V feed |
| TVS1 | SMBJ18A TVS diode | 1 | $0.30 | Clamps automotive voltage spikes |
| D1, D2 | SS54 Schottky diode (5 A, 40 V) | 2 | $0.20 | Diode-OR between car and pack. Optional upgrade: two **LM74700-Q1 ideal-diode** modules for about 20 mV drop instead of about 0.4 V. |
| C1 | 470 µF 25 V low-ESR electrolytic | 1 | $0.50 | Close to the modem's VIN, for its transmit bursts |

## D. Portable battery pack (3S Li-ion)

| Ref | Part | Qty | ≈ Price | Notes |
|---|---|---|---|---|
| B1–B3 | **Molicel P45B 21700**: 4.5 Ah, 3.6 V nominal, 4.2 V max | 3 | $6–7 ea | 3S1P gives 9.0–12.6 V and about 48 Wh. Buy from a reputable cell vendor; fakes are common. |
| BMS | **3S 10 A protection board** (HX-3S-01, 50 × 16 mm) | 1 | $2–5 | Over-charge, over-discharge, over-current and short-circuit protection. The 3S **balance** version is preferred. |
| CHG | **3S USB-C boost charger, 12.6 V** (IP2326-based, "4 A" version) | 1 | $3–6 | 5 V in, about 1.5 A into the pack. Charges from the car's USB port or any USB charger. |
| SW1 | Slide or toggle switch, ≥3 A | 1 | $1 | Pack on/off, so it doesn't drain in storage |
| F2 | 3 A fuse (PTC or blade) | 1 | $1 | On the pack output |
| — | 0.15 mm nickel strip, fish-paper rings, Kapton tape, 75 mm PVC heat-shrink | — | $8 | Spot-weld the pack; **don't solder directly to cells**. Holders are an alternative but bulkier. |
| — | XT30 pair or JST-VH 2-pin | 1 | $1 | Pack ↔ phone connector |
| — | 3D-printed battery base / sled | 1 | — | Pack footprint is about 66 × 72 × 22 mm (three 21700 cells side by side) plus the BMS and charger |

## E. Already in the CarPhone (no purchase)

Main board with a **Raspberry Pi Pico 2 (RP2350)**, ST7789 display, TCA9555 keypad expander (0x20), DS3231 RTC (0x68), **Feasycom FSC-BT10xx** Bluetooth module, 12 V buck regulator with TVS, SD card, **Visaton K 40 SQ 8 Ω** speaker and mic.

---

## Battery runtime estimate

The CarPhone's own current draw hasn't been measured yet. These figures use **assumed** numbers, so measure your unit and update them.

| State | Assumed draw | From a 48 Wh pack (~85 % usable after losses) |
|---|---|---|
| Standby: screen dim, modem registered | ~1.5 W | **~27 h** |
| Screen on, idle | ~2.5 W | ~16 h |
| On a cellular call | ~3.5 W | ~11 h |

To measure: put a USB-C power meter or bench supply on 12V_SYS and read the current at each state.

## Totals (rough)

| Group | ≈ Cost |
|---|---|
| A. Modem link | $25–45 + SIM plan |
| B. Audio switch | $10–15 |
| C. Car input | $5 |
| D. Portable pack | $35–50 |
| **All** | **≈ $75–115** |
