# ECG12: 12-lead ECG (ADS1298)

A battery-powered 12-lead ECG at diagnostic bandwidth, designed to be built cheaply (JLC PCBA, 0805 parts, mostly
basic parts) and used without an app. It takes a standard 10-electrode ECG trunk cable (DB15). Any phone joins its
Wi-Fi and shows the 12 leads live in the browser. It records 10 s strips and saves them as CSV + PNG.

It replaces the ADS1293 3-lead breakout in `Misc/ADS1293CISQ`. The ADS1293 was no longer in stock, and 3 leads
cannot see most heart conditions: ischaemia/infarct localisation, axis, bundle branch blocks and hypertrophy all
need 12 leads.

| | |
|---|---|
| AFE | TI ADS1298IPAGR: 8 ch, 24 bit, 500 SPS high-resolution, gain 6, internal WCT, RLD, lead-off detection |
| MCU | ESP32-S3-WROOM-1-N8R2: Wi-Fi access point + web server |
| Cable | Philips/HP-compatible 10-lead ECG trunk cable, DB15 male (socket J3 on the board) |
| Power | 1S LiPo (JST-PH 2.0, J2), TP4056 charger 580 mA over USB-C, DW01A + FS8205A protection, slide switch |
| PCB | 100 x 65 mm, 4 layers (F.Cu / In1 solid GND / In2 signals + GND / B.Cu), JLC standard rules (0.3/0.7 mm vias) |
| Parts | 0805 passives and LEDs only, 13 extended parts (see BOM) |

## Safety (read first)

* **The ECG never measures while USB is plugged in.** Firmware interlock: when VBUS is present, conversions stop,
  the right-leg driver and the lead-off current sources switch off, and the web page shows a red "unplug USB"
  screen. A person connected to a mains-powered charger or PC is the classic ECG hazard. Charge first, then measure.
* Every electrode, including RL (the right-leg driver output), goes through **100 k + 10 k** series resistance.
  Even if the ADS1298 fails short to its 3 V supply, the patient current stays below 30 uA. IEC 60601-1 allows
  50 uA patient auxiliary current under a single fault.
* **Not defibrillation-proof.** Disconnect the cable before a defibrillator is used. Defib protection needs
  neon/gas tubes, high-voltage resistors and a certified design.
* **Not a certified medical device.** Before clinical use: compare against a certified 12-lead ECG on volunteers,
  check with an ECG patient simulator (amplitude, frequency response, CMRR), and get local regulatory approval.
  Interpretation needs a trained person, either locally or by tele-ECG. The PNG/CSV export exists for that. The
  page prints "Not a diagnosis" on every recording.

## Cable

Philips / HP / Agilent / M1949A-style 10-lead trunk cables (DB15 male) fit directly. Examples:

* Biometric Cables 010302013 (snap) / 010303013A (clip)
* eBay "Philips compatible 10 lead EKG cable" about USD 33 (Dec 2026)
* AliExpress has the same cable for less (not verified)

The pinout follows the TI ADS1298ECG-FE (SBAU171, J1):

| DB15 pin | 1 | 2 | 3 | 4 | 5 | 6 | 8 | 9 | 10 | 11 | 14 | 7, 12, 13, 15 | shell |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| electrode | V2 | V3 | V4 | V5 | V6 | shield | RA | LA | LL | V1 | RL | n.c. | GND |

Check a new cable model with an ohmmeter (electrode clip to DB15 pin) before trusting it. Pinouts differ between
brands.

Electrode placement: RA/LA on the inner wrists or below the collarbones, LL/RL on the lower abdomen or ankles.
V1: 4th intercostal space, right sternal border. V2: 4th intercostal space, left sternal border. V4: 5th
intercostal space, mid-clavicular line. V3: halfway between V2 and V4. V5: anterior axillary line, level with V4.
V6: mid-axillary line, level with V4.

## Signal chain

* Each electrode: DB15 -> **100 k** -> 100 pF C0G to GND -> 10 k -> 100 pF C0G -> ADS1298 pin. This is the TI EVM
  topology with a larger first resistor for patient safety. The RC filters keep RF and Wi-Fi out.
* ADS1298 channels (TI EVM mapping):

| CH1 | CH2 | CH3 | CH4 | CH5 | CH6 | CH7 | CH8 |
|---|---|---|---|---|---|---|---|
| V6-WCT | I = LA-RA | II = LL-RA | V2-WCT | V3-WCT | V4-WCT | V5-WCT | V1-WCT |

  WCT = (RA+LA+LL)/3 is generated inside the ADS1298 and fed back to the CH1 and CH4-CH8 negative inputs.
  III = II-I, aVR = -(I+II)/2, aVL = I-II/2 and aVF = II-I/2 are computed in the browser.
* RLD: driven from RA/LA/LL, feedback 1 M || 1.5 nF, RLDREF = AVDD/2 internal.
* Lead-off: DC, 6 nA current source on every electrode except RL. Shown per electrode on the page and on the
  green LED. RL cannot be monitored. A loose RL shows up as RA/LA/LL drifting off.
* Supplies: AVDD 3.0 V from an LP5907 (low noise), DVDD 3.3 V from an ME6211. Internal 2.4 V reference.
* Resolution: 0.048 uV/LSB. Noise is 4 uVpp typical (datasheet) plus about 3 uVpp from the 110 k resistors. That is
  well inside the 30 uVpp limit of IEC 60601-2-25.

## Using it

1. Charge: plug in USB-C. Red LED next to USB = charging, green = full. Unplug when done.
2. Connect the cable, place the electrodes, slide the power switch on.
3. On a phone, join Wi-Fi **ECG12-xxxx**, password **12leadecg** (change `WIFI_PASS` in `firmware/src/main.cpp`
   per deployment). Then open **http://192.168.4.1**.
4. Wait until all electrode chips are green and the trace is calm (diagnostic mode: allow about 10 s for the
   0.05 Hz high-pass to settle). Press **Record 10 s** on the page or the **MEASURE** button on the board.
5. Download the CSV (raw 8 channels + 12 filtered leads, uV, 500 SPS) and/or the PNG (standard 4x3 + rhythm
   layout, 25 mm/s, 10 mm/mV, header with patient ID, time, HR, filter).

Filters (in the browser, the raw data is never altered): monitor 0.5-40 Hz or diagnostic 0.05-150 Hz, plus a
50/60 Hz notch.

| LED | meaning |
|---|---|
| green on | measuring, all electrodes connected |
| green blinking | measuring, an electrode is off |
| red slow flash | USB plugged in, not measuring |
| red fast blink | battery low, not measuring (charge it) |
| red on | ADS1298 not found |
| red short flash every second while green | boot self-test failed: do not use for diagnosis |

Boot self-test: with the inputs shorted inside the chip it checks the noise per channel (limit 25 uVpp). It then
applies the internal test square wave and checks that all 8 channels agree within 5 %. Results appear on the page
footer and on the USB serial port at boot.

## Firmware

`firmware/`: PlatformIO, Arduino core 3.x (pioarduino 53.03.13).

    cd firmware
    pio run -t upload        # over the board's USB-C; if no port appears: hold BOOT, tap RESET
    pio device monitor       # 's' status, 't' rerun self-test

Serial output while USB is plugged in is status only. Measuring over USB is blocked on purpose. For bench work
with a **patient simulator only**, build with `-DECG_BENCH_ALLOW_USB=1` (see platformio.ini).

| ESP32-S3 | IO12 | IO11 | IO13 | IO10 | IO9 | IO14 | IO8 | IO7 | IO1 | IO2 | IO39 | IO42 | IO47 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| function | SCLK | DIN | DOUT | CS | DRDY | START | RESET | PWDN | VBAT/2 | VBUS/2 | MEASURE | red LED | green LED |

## BOM / cost (LCSC, Dec 2026)

About **USD 27 per board in parts at 10 boards** (USD 29 at 5). The ADS1298 alone is about USD 20 and the
ESP32-S3 module about USD 4.7. Add JLC assembly, the PCB, a 1S LiPo (1000-2000 mAh, about 8-15 h) and the cable.

Extended parts (JLC charges about USD 3 setup fee each per order): ADS1298IPAGR C527440, ESP32-S3-WROOM-1-N8R2
C2913204, DB15 socket C19077338, USB-C C165948, JST-PH C131337, TP4056 C725790, DW01A C351410, FS8205A C2830320,
ME6211C33 C82942, LP5907MFX-3.0 C475492, USBLC6-2SC6 C2827654, MSK12C02 C431540, 1.5 nF 0805 C1717.
All other parts are JLC basic parts.

## Status (2026-12-06)

* Schematic: hierarchical (POWER / MCU / AFE / INPUTS), ERC 0. Netlist checked by script against the datasheet
  pin table, the TI EVM channel map and every electrode chain.
* PCB: placed by script and autorouted (Freerouting). GND pours on all 4 layers (In1 = solid plane). DRC: 0 errors,
  0 unconnected, schematic parity 0. Remaining warnings: silkscreen only (refs over pads), plus a library mismatch on U6
  because the ESP32 ground-pad vias were enlarged from 0.2 to 0.3 mm drill for JLC standard tier. Do not "update
  footprint from library" on U6. No gerbers yet: review the board first.
* Firmware: builds. The web page was tested against a simulated device (synthetic 12-lead ECG with electrode
  offset and mains hum). **Not yet tested on hardware.**

## Open points / check before ordering

* **Battery polarity**: JST-PH LiPo packs come with both polarities. J2 pin 1 = +BATT. Check every pack with a
  meter, and add a "+" on the silkscreen.
* MSK12C02 slide switch: check which lever position is ON (pin 2 common, pin 1 = VSYS) and label it on the silk.
* FS8205A pinout taken from the LCSC/EasyEDA symbol (1 S1, 2/5 D, 3 S2, 4 G2, 6 G1). Compare with the datasheet.
* TS-1187A buttons are wired on diagonal pads 1-4, which is correct whichever way the contacts are paired.
* Self-test limits (test-signal amplitude 0.5-4 mVpp, noise 25 uVpp) are from the datasheet, not yet measured.
  Adjust after the first boards.
* Silkscreen is unpolished (references over pads). Tidy in KiCad.
