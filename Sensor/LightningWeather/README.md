# LightningWeather

Carryable lightning detector with a large screen and on-board weather sensors. Replaces the round LightningRound idea
(its 38 mm board cannot hold a large display).

**Status (2026-12-11): schematic done** (ERC: 0 errors, 7 pin-type warnings from imported symbols; netlist checked: all 25 ESP32-S3 to screen nets match).
**No PCB yet.** Generated with `tools/gen.py` (KiCad's python; do not re-run after you edit the sheets), libraries with `tools/build_lib.py`.

## Design

| Item | Choice |
|---|---|
| Screen | LCKFB 4.3 in 800x480 RGB touch module, LCSC C7380512, FFC to J3 (same pinout as Misc/Display43-V1) |
| MCU | ESP32-S3-WROOM-1-N16R8 (C2913202) |
| Lightning | AS3935 on **I2C** (SI = VDD, ADD0 high, ADD1 low = address 0x01), 3V3 direct, 500 kHz antenna tank |
| Weather | BME280 (T/RH/pressure, 0x76), BMP581 (pressure, 0x46), VEML6030 (ambient light, 0x10) |
| Motion | LIS2DW12 (0x18), INT1 -> IMU_INT |
| Power | USB-C (+ native USB flashing), **IP5306**: 2.1 A LiPo charger + 5 V boost + power path, 1S LiPo on J2 (JST-SH 1 mm) |
| Rails | +5V = IP5306 VOUT (screen), AMS1117-3.3 -> +3V3 |

Sheets: `power`, `mcu` (ESP32-S3, boot/reset, screen connector), `sensors`, `lightning`.

## Changes from the first plan (stock check, 2026-12-11)

- **BMP390 -> BMP581**: BMP390 (C5124834 / C2684802) has 0 stock at LCSC. The BMP581 (C5362283, 18k in stock) is a newer, better part and is already used in Display43-V1.
- **LTR390 (UV + light) -> VEML6030 (light only)**: LTR-390UV-01 (C492374) and VEML6075 (C75329) are both out of stock, so **there is no UV sensor**. VEML6030 is C132182.
- **AS3935 is not available at LCSC** (C3178344: stock 0, not orderable abroad). It is the only lightning IC; buy it elsewhere (Mouser / DigiKey, about $14) or the board has no detector.
- **No reverse-battery FET** (LightningRound had one): it would sit in the charge and boost path. Check the cell's JST polarity.

## GPIO map

RGB565: B3..B7 = 12,11,10,9,8; G2..G7 = 38,48,47,21,14,13; R3..R7 = 2,42,41,40,39; HSYNC/VSYNC/DE/PCLK = 17/16/15/18;
touch SDA/SCL/INT/RST = 4/5/6/7 (SDA/SCL are also the sensor bus); backlight BLK = 1; USB D-/D+ = 19/20.
New: VBAT_SENSE = 3 (ADC), AS_IRQ = 45, IMU_INT = 46. Dropped from Display43-V1: buzzer, UART header, RTC.

## Parts

| Ref | Part | LCSC | Notes |
|---|---|---|---|
| U4 | ESP32-S3-WROOM-1-N16R8 | C2913202 | Extended |
| J1 | USB-C TYPE-C-31-M-12 | C165948 | Extended |
| J3 | FPC 40P 0.5 mm, double-sided contacts | C54525347 | Extended; screen bought separately (C7380512) |
| U2 | IP5306 (eSOP-8) | C181692 | Extended, 30k stock |
| L1 | 1 uH 5.9 A XRCD54-1R0M | C5289411 | footprint IND-SMD_L5.8-W5.2 |
| U3 | AMS1117-3.3 | C6186 | Basic |
| U1 | USBLC6-2SC6 | C2687116 | |
| U6 | BME280 | C92489 | stock 479 |
| U7 | BMP581 | C5362283 | |
| U8 | VEML6030 | C132182 | |
| U9 | LIS2DW12 | C189624 | stock 840 |
| U5 | AS3935-BQFT | C3178344 | **not at LCSC** |
| L2 | 100 uH antenna (Coilcraft MA5532-AE) | none | |
| SW1-3 | tact switch 5.1 mm (PWR / RESET / BOOT) | C318884 | |

Passives: 0603 resistors and 10 uF / 1 uF caps, 0805 22 uF / 100 nF; LCSC numbers copied from Display43-V1's BOM where known (10k, 1k, 5.1k, 10 uF, 1 uF, 22 uF, 100 nF); 220k, 2R, 953 pF and the ferrite bead have none yet.

## Checks / open points

- **Power button:** IP5306 starts from battery only after a KEY press (SW1, short press on, long press off). It shuts the boost off if the load stays under about 45 mA; the screen alone draws more.
- **IP5306 LED pins are open:** the battery level is read on VBAT_SENSE (220k/220k divider on the battery node, IO3).
- **I2C:** the screen module adds 4.7 k pull-ups on both lines, the AS3935 10 k on SDA. The AS3935 datasheet allows 4.7 k only up to 100 kHz with 4+ devices: run the bus at 100 kHz.
- **AS3935 pins 8 (CS):** tied high in I2C mode (my choice, datasheet figure only shows CS going to the control unit). ADD0/ADD1 are pins 15/16 (the datasheet text says 5/6 by mistake).
- **Noise / layout:** the 16 MHz RGB bus is near the AS3935 band: put the AS3935 and its antenna at the far end of the board, no ground plane under the antenna. Put the BME280 at a board edge with a slot, away from the LiPo, LDO and backlight.
- **AMS1117 with 22 uF ceramics:** the datasheet asks for some ESR; same open check as Display43-V1.
- **Backlight:** about 0.25 A from the 5 V rail (IP5306 boost, 2.1 A), plus ESP32 WiFi peaks about 0.35 A: use a 1 A or larger USB source and a LiPo that can deliver about 2 A at 3.3 V.
- Sheets use real wires and power symbols; local labels only for EN, BOOT and the sensor I2C stubs. Layout is not tidied (cosmetics left to you).
- `lib/lcsc_tmp/` holds EasyEDA imports used to build the library; safe to delete.
