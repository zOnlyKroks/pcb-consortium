# Display43-V1

ESP32-S3 driving the **LCKFB 4.3" 800x480 IPS RGB touch screen module (LCSC C7380512, ~$14.79)**. USB-C powers the
board and flashes it (native USB). Gift project: a programmable colour screen (clock, weather, photos, games, ...).

Status (2026-11-13): schematic done (ERC 0 errors / 0 warnings, netlist = `tools/design.py`, 39 nets, 0 mismatches),
board outlined (105 x 55 mm), all parts placed on F.Cu, no overlaps. **Not routed** (DRC: only unconnected pads and a few
silkscreen warnings).

## Board: 4 layers, one track width, one via

JLC04161H-7628 stackup: **F.Cu signal / In1 GND plane / In2 +3V3 plane ("PWR") / B.Cu signal** (added with `tools/add_layers.py`, nothing placed was moved).
Default net class (the only one): track **0.30 mm**, via **0.70 / 0.30 mm** (0.2 mm annular ring, JLC standard tier), clearance 0.15 mm. The same sizes are the predefined track-width / via-size presets (Board Setup > Pre-defined Sizes; the via list needs its leading 0/0 placeholder entry or KiCad hides the preset).
- +3V3 and GND come from the planes (drop a via next to each pad). **VBUS (5 V) is not a plane**: route it on the signal layers; about 0.6 A peak
  (screen 0.25 A + buzzer ~0.1 A + LDO input), which 0.3 mm handles on the short runs.
- No copper of any layer under the module's PCB antenna (rule area `antenna all layers`, plus the original F/B rule area off the top edge).
- DRC shows one `lib_footprint_mismatch` warning on the ESP32 module footprint (its thermal-via pads are expanded for 4 layers); harmless.
- Fine-pitch parts (FPC 0.5 mm pitch with 0.3 mm pads, the LGA sensors) need narrower stubs where they leave the pads; 0.2 mm is fine there.

## 3D models

All footprints have a 3D model. The stock ones use KiCad's library; the custom ones (SHT40, BH1750, BMP581, LIS2DW12, DS3231M, CR1220 holder,
buzzer, FPC connector, tact switches) use STEP/WRL files from LCSC/EasyEDA in `lib/Display43V1.3dshapes`, referenced as `${KIPRJMOD}/lib/Display43V1.3dshapes/...`
(added with `tools/add_3d.py`, which checks that no footprint moved). The models are EasyEDA's: check the buzzer height (model 8.5 mm, datasheet 9.6 mm).

## Parts (JLCPCB assembly, everything on the top side)

| Ref | Part | LCSC | Class |
|---|---|---|---|
| U1 | ESP32-S3-WROOM-1-N16R8 (16 MB flash, 8 MB octal PSRAM) | C2913202 | **Extended** |
| J1 | USB-C receptacle TYPE-C-31-M-12 | C165948 | **Extended** (no basic USB-C exists) |
| J2 | FPC 40P 0.5 mm, flip-top, contacts on BOTH sides (MLD-FPC-0.5RG-H20-40P) | C54525347 | **Extended** (no basic FPC exists) |
| U2 | AMS1117-3.3 (SOT-223) | C6186 | Basic |
| C1 C3 C9 | 22 uF 0805 | C45783 | Basic |
| C2 C4 C6 | 10 uF 0603 | C19702 | Basic |
| C5 C8 | 100 nF 0805 | C49678 | Basic |
| C7 | 1 uF 0603 | C15849 | Basic |
| R1 R2 | 5.1 k 0603 | C23186 | Basic |
| R3 | 10 k 0603 | C25804 | Basic |
| R4 | 1 k 0603 | C21190 | Basic |
| D1 | LED 0603 | C2286 | Basic |
| SW1 SW2 | tact switch 5.1 x 5.1 | C318884 | Basic |
| U3 | SHT40-N-NF temperature + humidity (DFN-4) | C54946589 | **Extended** |
| U4 | BH1750FVI ambient light | C78960 | **Extended** |
| U5 | BMP581 pressure | C5362283 | **Extended** |
| U6 | LIS2DW12 accelerometer (LGA-12) | C189624 | **Extended** |
| U7 | DS3231MZ+ RTC (SOIC-8, only 170 in stock at LCSC) | C722467 | **Extended** |
| BT1 | CR1220 SMD holder XDCR-1220-006 | C7498147 | **Extended** |
| Q1 | S8050 (SOT-23) buzzer driver | C2146 | Basic |
| D2 | SS34 flyback diode | C8678 | Basic |
| D3 | 1N4148W (RTC backup-cell series diode) | C81598 | Basic |
| C10-C15 | 100 nF 0805 (sensor decoupling, BH1750 DVI RC) | C49678 | Basic |
| R5 R7 / R6 | 10 k / 1 k 0603 | C25804 / C21190 | Basic |
| UART header | 1x4 header (pads only, no LCSC part, hand-solder) | | not assembled |
| BZ1 | SEA-1295Y-0520-42R buzzer, 12 mm, 5 V passive electromagnetic, through-hole (hand-solder or JLC THT) | C2687681 | Extended |

Ten extended parts (ESP32-S3 module, USB-C, FPC connector, the six sensor/RTC parts and the buzzer), so about ten JLC extended-part fees (about $3 each). The screen module is bought separately at LCSC
(it comes with its own 40-pin FFC); it is not assembled by JLCPCB.

## Screen connection (verified from LCKFB's schematic, user screenshot 2026-11-13)

`RGB_FPC` on the module, straight FFC, pin N to pin N: 1 CT_SDA, 2 CT_SCL, 3 CT_INT, 4 CT_RST (same net as the panel
reset), 5-8 MOSI/MISO/SCK/CS (panel config SPI, left open), 9 DE, 10 VSYNC, 11 HSYNC, 12 PCLK, 13-17 B7..B3, 18-20 GND,
21-26 G7..G2, 27-28 GND, 29-33 R7..R3, 34-37 GND, 38 BLK (backlight enable, module has a 10 k pull-down), 39 GND, 40 5 V.
RGB565. The module makes its own 3.3 V (and the touch pull-ups), so only 5 V goes over the cable.
J2 is a double-sided-contact connector, so it does not matter which face of the FFC the module's connector wants.

## ESP32-S3 pin map

| Signal | GPIO | | Signal | GPIO |
|---|---|---|---|---|
| B3..B7 | 12, 11, 10, 9, 8 | | R3..R7 | 2, 42, 41, 40, 39 |
| G2..G7 | 38, 48, 47, 21, 14, 13 | | HSYNC / VSYNC | 17 / 16 |
| DE / PCLK | 15 / 18 | | touch SDA / SCL / INT / RST | 4 / 5 / 6 / 7 |
| backlight (PWM, high = on) | 1 | | USB D- / D+ | 19 / 20 |
| BOOT / EN | 0 / EN | | unused | 3, 45, 46 (strapping), 35-37 (octal PSRAM) |

esp_lcd RGB panel `data_gpio_nums` (16-bit, LSB first): `{12,11,10,9,8, 38,48,47,21,14,13, 2,42,41,40,39}` = B3..B7, G2..G7, R3..R7.
hsync 17, vsync 16, de 15, pclk 18, no disp pin. Starting timings (unverified for this panel, copied from similar 4.3"
800x480 panels): pclk 16 MHz, hsync pw 4 / bp 8 / fp 8, vsync pw 4 / bp 8 / fp 8, pclk active on the falling edge.
Use PSRAM for the framebuffer (octal PSRAM, `CONFIG_SPIRAM_MODE_OCT`) and bounce buffers.
No panel pin is on GPIO0 or another strapping pin because the module pulls the data lines low (GPIO0 low = download mode).
Touch IC is probably an FT5x46 (I2C 0x38); the touch reset is the same net as the panel reset (GPIO7).

## Sensors, RTC, buzzer, UART (added 2026-11-13 with tools/add_sensors.py, spliced into the user-edited sheet)

All I2C parts share the touch bus `TP_SDA` / `TP_SCL` (GPIO4/5; the screen module has the 4.7 k pull-ups, the touch IC is at
0x38). Pin tables of every part were checked against the datasheets (LCSC PDFs), not copied from another project.

| Part | I2C address | Notes |
|---|---|---|
| SHT40-N-NF | 0x44 | temperature + humidity. **Nyfea part with its own pinout** (1 SDA, 2 SCL, 3 VDD, 4 VSS), not Sensirion's. Exposed pad left open. Keep it away from U1/U2 heat (it sits in the bottom right corner); a slot in the board next to it helps. |
| BH1750FVI | 0x23 | ADDR low. DVI (reset / I2C reference) is held low at power-up by R5 10 k + C12 100 nF (rises ~1 ms after VCC, datasheet needs >= 1 us). Exposed pad left open. Needs a clear view of the front: it is in the top right corner. |
| BMP581 | 0x46 | SDO low, CSB high (= I2C), VDD = VDDIO = 3.3 V, INT tied to GND as the datasheet recommends. |
| LIS2DW12 | 0x18 | SA0 low, CS high (= I2C), RES to GND. INT1 -> GPIO3 (`ACC_INT`) for tap-to-wake. GPIO3 is a strapping pin (JTAG source): INT1 idles low, which is the default, so booting is not affected. |
| DS3231MZ+ | 0x68 | VBAT through D3 from the CR1220 holder. 32 kHz, INT/SQW and RST are unused (RST has an internal pull-up). If no cell is fitted the RTC still runs from 3.3 V. |

- **Buzzer BZ1 (C2687681, SEA-1295Y-0520-42R):** 12 mm passive electromagnetic buzzer, rated 5 V (operating 4-7 V, coil 42 ohm, resonant 2 kHz,
  <= 50 mA, pins D0.6 at 6.5 mm pitch, height 9.6 mm). It runs from **VBUS** (5 V), not 3.3 V (below its 4 V minimum): GPIO46 (`BUZZER`, active high)
  -> 1 k -> Q1 (S8050) pulls it low-side, the SS34 flyback diode goes from VBUS to the collector. Drive it with LEDC/PWM near 2 kHz. Polarity does not matter (coil).
  GPIO46 is a strapping pin (ROM log level); the 10 k on Q1's base pulls it low, so boot is not affected.
- **UART header:** 1 = 3V3, 2 = TX (GPIO43 `UART_TX`), 3 = RX (GPIO44 `UART_RX`), 4 = GND. Normal console / UART0 settings.
- **No extra GPIO header and no expander** (user decision). Free GPIOs left: IO45 only.

Open checks for this part:
- **CR1220 polarity is assumed** (BT1 pad 1 = +); the holder datasheet marks no polarity. D3 keeps a reversed cell from doing damage,
  but the RTC would then not hold time without USB: check with a meter on first install and swap the two pad nets if wrong.
- I2C bus load: 7 devices plus the FFC to the screen; use 100 kHz (400 kHz may need the screen module's pull-ups to be stiff enough).
- DS3231MZ+ has only 170 pieces at LCSC; check stock before ordering two boards.

## Flashing

USB-C is the programming port. Hold BOOT, tap RESET, release BOOT, then flash (or plug USB with BOOT held). Once
firmware with USB-CDC is on, `idf.py flash` / Arduino auto-reset also works.

## Open checks (nothing here was verified on hardware)

- **Backlight current:** the module's backlight boost runs from the 5 V rail; the board has no inrush limiting. USB 5 V
  must supply about 0.25 A for the screen plus 0.35 A WiFi peaks, so use a >= 1 A charger.
- **AMS1117 + ceramic caps:** 22 uF 0805 X5R on the output is usually stable but the AMS1117 datasheet asks for some ESR.
  If the 3.3 V rail rings or the board resets, add 1 ohm in series with C3 or swap C3 for a tantalum.
- **Panel SPI pins (FPC 5-8)** are left open. If the panel stays black with correct timing, they may need to be driven
  (give them GPIOs: 43/44 on the module are free if the UART0 pads are not used).
- **No USB ESD protection** (USBLC6 is extended, so left out to save a fee).
- **Mounting:** no holes yet. The module's posts/hole pattern are not in its datasheet; measure before drilling.
- **FFC length / routing:** J2's cable enters from +y (bottom edge). The included cable is short; check it reaches.
- Unverified: whether the module's backlight enable is active-high with a PWM frequency limit (LN2220 EN pin, try 1-20 kHz).

## Tools

`tools/gen_sch.py` writes the schematic (new symbol UUIDs: do not re-run after editing in KiCad), `check_netlist.py`
compares the KiCad netlist with `design.py`, `make_pcb.py --force` rebuilds the board (discards manual edits),
`build_lib.py` writes the FPC symbol/footprint, `render.py` exports PNGs.
