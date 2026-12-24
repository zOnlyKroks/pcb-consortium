# BTBox-V2

Bluetooth (Classic, A2DP) speaker: ESP32 -> ADAU1701 DSP -> TAS5825M class D -> 2 x 4 ohm.
Input 12-24 V DC (barrel, 5.5x2.1), no boost converter.  Schematic only so far (no PCB).

## Sheets
| file | content |
|---|---|
| `BTBox-V2.kicad_sch` | root: 5 sheet blocks, signals on a wired bus, no labels |
| `power` | 12-24 V in, 5 A slow-blow fuse (Littelfuse 0452005, C66503), AOD409 reverse FET (15 V gate zener), SMBJ24A, AP63205 5 V, AMS1117-3.3 (JLC basic) 3.3 V, XC6206P332MR 3.3 V (ADAU analog, separate LDO from 5 V; JLC basic) |
| `esp32` | ESP32-WROOM-32E-N4, USB-C + CH340C + auto-reset (the only local labels), buttons PLAY / VOL+ / VOL-, LED |
| `dsp` | ADAU1701, 11.2896 MHz crystal, aux jack (10 uF + 18 k per channel), 1.8 V PNP regulator |
| `amp` | TAS5825M, bootstrap + 10 uH / 1 uF (JLC basic) LC filters, 2 speaker terminals, 2 x 470 uF |
| `ui` | pots header (4 x aux ADC), source-select jumper, USBi header |

Rails are global power symbols (PVDD, +5V, +3V3, +3V3A, +1V8); everything else crosses sheets as a hierarchical pin.

## How it works
* **Clocks:** the ADAU1701 is clock master (own crystal, 256 fs, 44.1 kHz). Its output LRCLK/BCLK (MP10/MP11) go to the
  ESP32 (I2S slave), the TAS5825M (3-wire, no MCLK) and back into its own input port (MP4/MP5, slave-only), tied in the root sheet.
* **Data:** ESP32 IO27 -> ADAU MP0 (SDATA_IN0); ADAU MP6 (SDATA_OUT0) -> TAS5825M SDIN. The ADAU analog DAC outputs are unused.
* **Control:** one I2C bus (ESP32 IO21/IO22, 4.7 k pull-ups on the amp sheet) to the ADAU1701 (I2C mode, SELFBOOT low) and the TAS5825M (0x4C).
  **The ESP32 must load the DSP program at boot**, and aux only plays after that (~1 s). `ADAU_RST` (IO23) is pulled low
  until the firmware releases it; `AMP_PDN` (IO19) is pulled low, so the amp is off until firmware enables it.
  `AMP_FAULT` (IO35, TAS GPIO0 = FAULTZ/WARNZ, needs the register set) is pulled up.
* **Tuning:** J4 = SigmaStudio USBi (SDA, SCL, RESET); hold the ESP32 idle (or its pins hi-Z) while the USBi is attached.
* **Pots:** J5 wipers POT0..3 = aux ADC0..3 (MP9, MP2, MP3, MP8). JP2 -> MP7 (source select, program decides).
* **SRC_SEL to ESP32:** also on IO32. With a jumper on JP2 use IO32 as input only (driving it would fight 3.3 V or GND); without a jumper the ESP32 may drive it.
* **Aux jack:** PJ-320D (C431535), tip -> ADC0 (left), ring -> ADC1 (right), 20 k + 10 uF each (2 Vrms full scale at 44.1 kHz; ADC_RES 20 k).

## ERC (2 notes, both expected)
* CH340C `V3` (power output) tied to +3V3 together with VCC: the datasheet's 3.3 V mode.
* ADAU `CLATCH/WP` tied to GND (unused input in I2C mode) shares the GND net with a PWR_FLAG.

## Open items / checks
* TAS5825M stereo 4 ohm: TI rates 2 x 30 W at 8 ohm / 24 V and 1 x 53 W at 4 ohm PBTL / 22 V; the stereo 4 ohm power and thermals at
  your supply voltage are **not verified** (curves not read). Min BTL load is 3.2 ohm. If it runs hot, use two chips in PBTL.
* TAS5825M PVDD: 4.5-26.4 V recommended, 30 V absolute max. The SMBJ24A only clamps ~39 V: use a regulated 12-24 V supply.
* 12 V gives roughly 15 W per speaker, ~30 W needs about 20 V+. A DSP limiter is advisable.
* Output inductors: Isat must exceed the amp's 7.5 A OCP (SRP1265A-100M assumed ~8 A, check).
* USB-only: the buck can back-feed PVDD to ~4.3 V through the high-side body diode (below the amp's 4.5 V UVLO); flash with the barrel supply for clean behaviour.
* Stock (LCSC, 2026-11-24): TAS5825MRHBR C471049 only 29, ADAU1701JSTZ C3001875 286, SRP1265A C840531 592, jack C20182914 234.
* Not done: PCB, mounting, firmware (DSP program load, TAS register init, AVRCP), SigmaStudio program.

## Tools (`tools/`)
`gen_sch.py` writes all six sheets (re-running makes new UUIDs: do not run it after editing in KiCad),
`check_netlist.py` verifies key nets, `bom.py [--price]` prints the BOM, `render_sch.py` / `crop_sch.py` render to PNG,
`lcsc_find.py` LCSC lookup, `build_lib.py` the 4-pad tact symbol, `make_pro.py` project settings (JLC standard tier).
Datasheets are in `datasheets/` (TAS5825M, ADAU1701, AP63205, ESP32-WROOM-32E).
