Display: LCSC C7380512

Board: 100 x 67 mm (the left 5 mm were trimmed to stay within the 100 mm limit), matching the screen module.
Four 3.2 mm NPTH M3 clearance holes match the module's SMTSO3050CTJ standoffs at (x, y) =
(60.4, 26.7), (60.4, 62.3), (95.2, 4.9), (95.2, 62.3) mm from the new board's top-left corner.
The 40-pin screen FPC (J3) is on the right edge, same side as the module's RGB_FPC; USB-C is on the bottom edge.
Hole positions were measured from the expansion-board PCB render - check them against the actual screen before
ordering. H4-H7 are `Mechanical:MountingHole` symbols in the root schematic, so updating the PCB from the
schematic keeps the 3.2 mm holes instead of deleting them.

## Power

- **J1 USB-C -> U1 USBLC6 -> U2 IP5306**: charger + battery protection only. The IP5306 boost,
  L1, SW1 and its 5 V output are no longer used.
- **J2 LiPo -> U3 TPS63031** (3.3 V / 1 A buck-boost): always-on +3V3 for the ESP32-S3, sensors
  and screen logic. `FB` is tied to `VOUT` for the fixed 3.3 V version.
- **J2 LiPo -> U10 TPS61023** (5 V / 0.5 A boost, `EN = BL_EN`): screen backlight only.
- **SW4** is a low-current slide switch on the TPS63031 `EN` pin. Off shuts both regulators down;
  the IP5306 charger still works.
- The AMS1117 LDO and the IP5306 boost components are removed. VBAT_SENSE (R6/R7) remains for the
  battery voltage readout.
- Keep the backlight off when not needed: the TPS61023 `EN` is driven by the MCU; the screen
  controller stays on +3V3 and can be put to sleep over its interface.

## Sensors

| Ref | Part | Function | I2C |
|---|---|---|---|
| U5 | AS3935 + L2 antenna | Lightning detection/distance | 0x01 |
| U6 | DPS368 | Pressure + temperature; pressure trend | 0x77 |
| U9 | SHT40 | Temperature + humidity; dew point | 0x44 |
| U8 | VEML6030 | Ambient light / auto-brightness | 0x10 |

The BME280 (U6) and LIS2DW12 (U9) were removed; both are JLCPCB Standard-only and the BME280 is
expensive. The new DPS368/SHT40 are Economic. There is no accelerometer or UV sensor.

## Alert buzzer (MCU sheet)

The buzzer is on **IO43/TXD0** through R11 (100 R) with R12 (10 k) pulldown; Q2 (AO3400A) sinks the
3.0 V buzzer from +3V3 and D1 (1N4148W) is the flyback diode. Drive IO43 with LEDC at ~4 kHz, 50%
duty. The serial console must use the native USB CDC (IO19/IO20); IO43 is no longer a UART TX.

`BL_EN` is **IO46**; drive it high to enable the TPS61023 5 V backlight rail.

## 3D models

All placed components have working 3D models. The antenna (L2) uses a simple STEP body model of the
11.7 x 3.5 x 2.6 mm MA5532-AE ferrite bar; the buzzer (BZ1) uses the EasyEDA/LCSC model for the
MLT-5020 (C94598). The new DPS368, SHT40, TPS61023, MSK12C02 and 2.2 uH inductors use their
EasyEDA/LCSC models in `lib/LightningWeather.3dshapes`; the remaining models are in the bundled
Display43/HeartBlinky/lcsc_tmp folders. The four M3 clearance holes (H4-H7) are bare holes and
intentionally have no model.

## ESP32 footprint

U4 uses the project-local `LightningWeather:ESP32-S3-WROOM-1` footprint. It is KiCad's stock
`RF_Module:ESP32-S3-WROOM-1` footprint with the 12 thermal-via pads in the exposed GND pad removed
(via-less exposed pad); the pad is tied to GND with a short top-layer track to the GND via at the
module's ground pin.

## Before ordering

- **U5 / AS3935 is not available from LCSC/JLC.** C3178344 is out of stock. Mouser and DigiKey list
  AS3935-BQFT (2,000+ and 1,200+ respectively). Leave U5 unplaced in the JLC BOM and reflow it
  yourself, or use an assembly service that accepts consigned parts. The footprint is QFN-16 4x4 mm,
  0.65 mm pitch.
- **L2 is Coilcraft MA5532-AED**, 100 uH +/-2% (LCSC C49640956, 67 in stock). The custom land pattern
  is still marked UNVERIFIED - check it against the actual part or the Coilcraft drawing.
- The tank is three 330 pF C0G 0603 capacitors in parallel, C21+C29+C30 (LCSC C1664, basic): 990 pF
  total, about 491 kHz with the 100 uH coil.
- The new parts are: TPS63031 (C15516), TPS61023 (C919459), DPS368 (C55090144), SHT40 (C2848306),
  MSK12C02 slide switch (C431540), 2.2 uH inductors (C96891). All are JLC Economic-classified.
  The ESP32-S3 module remains the only Standard/Advanced part due to its castellations.
- The display module C7380512 has 516 in stock.
- Verify the four M3 hole positions and the 40-pin FPC pinout against the actual screen module; the
  holes were measured from a PCB render. The screen module is 105 mm wide, so it overhangs 5 mm on the
  left and H1-H3 are gone; support that edge in the enclosure. J2 is JST SH 1.0 mm - check the battery
  pack's connector and polarity.
- The PCB is deliberately **placed but not routed**. Route the new power section, the DPS368/SHT40
  I2C stubs, and the rest of the board; then run DRC. The old left-edge routing was removed with the
  100 mm trim.
- Generate the Gerbers, BOM and CPL with the JLCPCB Fabrication Toolkit; `jlcpcb/production_files`
  contains the updated BOM but the Gerber/CPL files still need regenerating.
