# Parts list (BOM)

Prices are rough single-quantity figures (USD, November 2026) to help with budgeting. They change often. References such as **U1** and **K1** match the [schematics](schematics/).

## A. Cellular modem link

| Ref | Part | Qty | ≈ Price | Notes |
|---|---|---|---|---|
| U2 | **SIMCom A7670SA core board, 23-pin** (e.g. "CC-MCore-A7670SA-LASE") | 1 | $11–20 | Americas LTE Cat-1 with voice. Look for the 23-pin version: **5–16 V input**, 3.3 V TTL UART and **analog MIC/SPK pins on the header** (labelled SC/SD/SR…). The cheaper 7-pin "G R T K V G S" boards don't break out audio. |
| — | LTE antenna, IPEX/u.FL | 1 | $3–15 | A flexible PCB antenna inside the housing works. A glass- or roof-mount antenna through a u.FL→SMA pigtail is better in a car. |
| — | Nano SIM with **VoLTE** | 1 | plan | US: T-Mobile or AT&T networks. VoLTE is required for calls. |
| U1 | **SC16IS750 I²C/SPI-to-UART breakout**, 3.3 V, 14.7456 MHz crystal | 1 | $5–10 | Any generic board works. SparkFun's BOB-09981 is retired. Strap A0 = A1 = GND (I²C address 0x4D). If your crystal is different, set `BRIDGE_XTAL` in `cell_config.py`. |
| U3 | **74LVC1G17** Schmitt buffer, SOT-23-5 (on a SOT-23 adapter board if hand-soldering) | 1 | $0.30 | Modem TXD → bridge RX. Runs from 3V3; its input tolerates 5.5 V, so the modem's 3.3–4.3 V TTL high can't overdrive the bridge. |
| C2 | 100 nF ceramic, 0603/0805 | 1 | — | Decoupling at U3 VCC |
| U4 | **Pololu D36V28F5** 5 V 3.2 A step-down (or any 5 V ≥2 A buck rated ≥30 V in) | 1 | $15 | 12V_SYS → **+5V_MDM** for the modem. Keeps car spikes off the modem board's 5–16 V input and still works at the pack's 9 V cut-off. |
| C1 | 470 µF 16 V low-ESR electrolytic | 1 | $0.50 | On +5V_MDM at the modem VIN, for its transmit bursts |
| — | 30 AWG Kynar wire, heat-shrink | — | $5 | For the I²C tap and UART wires |

## B. Audio switch (calls through the handset)

| Ref | Part | Qty | ≈ Price | Notes |
|---|---|---|---|---|
| K1, K2 | **Omron G6K-2F-Y DC4.5**: DPDT signal relay, 4.5 V coil | 2 | $4–7 ea | 10 × 6.5 × 5.2 mm, about 22 mA coil current each, powered from the Pico's VSYS (≈4.7–5 V). K1 switches the speaker pair and K2 the mic pair. Don't use the DC3 version on VSYS: it would be over-driven. |
| Q1 | **AO3400A** N-MOSFET, SOT-23 | 1 | $0.10 | Drives both coils. Fully on at 2.5 V gate, so the bridge's 3.3 V GPIO switches it cleanly. |
| D3 | 1N4148W diode | 1 | $0.05 | Flyback diode across the coils |
| R1 | 100 Ω resistor, 0603/0805 | 1 | — | Gate resistor |
| R2 | 100 kΩ resistor, 0603/0805 | 1 | — | Gate pull-down, so the relays stay off (Bluetooth path) at boot |
| R3, R4 | 0 Ω links (or a divider) | 2 | — | Modem SPK → amp input. Replace with a divider if call audio is too loud or distorts. |
| R5 | 2.2 kΩ | 1 | — | Mic bias resistor (electret capsule) |
| R6 + C3 | 470 Ω + 22 µF 6.3 V | 1 each | — | RC filter that makes a quiet bias supply (VBIAS) from 3V3 |
| C4, C5 | 1 µF X7R ceramic | 2 | — | AC-couple the biased mic into the modem's MIC± |
| C6, C7 | 33 pF ceramic (optional) | 2 | — | RF filter on MIC± against GSM/LTE buzz |
| — | Small proto PCB (~30 × 20 mm) | 1 | $1 | |

## C. Car power input

| Ref | Part | Qty | ≈ Price | Notes |
|---|---|---|---|---|
| F1 | 2 A fuse (inline mini-blade or PTC) | 1 | $2 | On the switched 12 V feed |
| TVS1 | SMBJ18A TVS diode | 1 | $0.30 | Clamps automotive voltage spikes |
| D1, D2 | SS54 Schottky diode (5 A, 40 V) | 2 | $0.20 | Diode-OR between car and pack. Optional upgrade: two **LM74700-Q1 ideal-diode** modules for about 20 mV drop instead of about 0.4 V. |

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
| A. Modem link | $40–60 + SIM plan |
| B. Audio switch | $10–16 |
| C. Car input | $5 |
| D. Portable pack | $35–50 |
| **All** | **≈ $90–130** |

## Option: three-way audio switch (for a new CarPhone board revision)

Sheet 05. Not needed for the relay add-on.

| Ref | Part | Qty | Notes |
|---|---|---|---|
| U10 | **TI TS3A5017** dual SP4T analog switch (TSSOP-16) | 1 | Selects Bluetooth, modem, MCU audio or mute for the amp input. Check the function table in the datasheet before laying out. |
| — | 1 µF X7R coupling capacitors | 2 | Output (1D, 2D) AC-coupled into the amp input |
| — | 2 × 10 kΩ divider + 10 µF | 1 set | Mid-rail reference (VMID) for mute and the MCU audio's unused leg |
| — | 100 nF ceramic | 1 | U10 V+ decoupling |
