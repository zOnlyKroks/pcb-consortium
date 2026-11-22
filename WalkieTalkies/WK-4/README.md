# WK-4: digital-voice PMR446 walkie-talkie, 2 km+

Handheld, powered from a 5 V USB powerbank. Raw Si4463 + RFM01U7P PA, ESP32-S3 running Codec2.

**Status (2026-11-16):** schematic done (`WK4.kicad_sch`, 88 parts, ERC: 2 benign warnings). RF filters simulated. **PCB re-placed on the 100 x 40 mm outline, RF section routed** (`WK4.kicad_pcb`, 100.2 x 40.4 mm, 4 layers, DRC: 0 errors; digital/power left as ratsnest for the user, 60 unconnected items; full autoroute kept in `route/WK4.autorouted.kicad_pcb`). Firmware not started.
Both the sheet and the board are generated (`tools/build_lib.py`, `tools/gen_sch.py`, `tools/run_all.sh`). Once you edit either in KiCad, stop regenerating it.

> **Legal:** PMR446 = 446.0-446.2 MHz, 0.5 W ERP max, **integral antenna required**, no licence. The SMA connector here is for bring-up and range tests; a fixed (non-removable) antenna is needed for compliance.
> Spurious emissions still have to be measured on a real board.

## Key numbers

| | |
|---|---|
| Band / modulation | 446.1 MHz, 12.5 kHz channel, 2GFSK ~4.8 kbps raw, +-2.4 kHz deviation |
| Voice | Codec2 1300 bps + FEC, 40 ms frames, half-duplex PTT (firmware not written) |
| TX power | Si4463 +20 dBm -> RFM01U7P at Vds 7.9 V from an MT3608 boost (5 V -> 7.9 V; datasheet: 1.2 W typ / 1.0 W min at 7.2 V, ~1.35 W typ at 7.9 V) -> ~1.0 W typ (+30 dBm) at the SMA after ~1.1 dB filter/switch loss; worst case (PA min) ~0.8 W. PE4259 CW limit is 31.5 dBm, so do not raise Vboost much above 8 V. Supply draw in TX ~0.75 A from 5 V |
| Link at 2 km | plane-earth loss ~125 dB; +25.5 dBm, -3 dBi both ends, -115 dBm sensitivity -> ~9 dB margin |
| Supply | USB-C 5 V (CC 5.1k = sink). PA from the MT3608 boost (U6, VBOOST 7.9 V, 25 V caps) through a ferrite + 10u/1u/100n; AP2112K-3.3 for logic; ferrite-filtered 3.3 V for the radio |

## Architecture (as drawn)

```
ESP32-S3 --SPI--> Si4463 --TX--> AN648 class-E match + 2-section LPF --> RFM01U7P (gate bias = TXRAMP divider)
                                 --> 7-pole Chebyshev LPF --> PE4259 --RFC--> 3-pole pi LPF --> SMA
                  Si4463 <--RXp/RXn-- AN648 balun <--CC1-- PE4259 RF2
Si4463 GPIO3 (TX_STATE) --> PE4259 CTRL (and ESP32 IO18 for monitoring)
ESP32-S3 --I2S--> MAX98357A -> speaker ;  T3902 PDM mic -> ESP32-S3 (I2S PDM RX)
```

RF values: `tools/rf_design.py` (sources in its header).
- Si4463 TX network and RX balun: **AN648 Table 5, 460 MHz row**, used unchanged at 446 MHz.
- PA match: Toshiba 520 MHz test fixture scaled by 1.166 (same reactances at 446 MHz). Least certain part: tune on the first board.
- Harmonic filters: 7-pole Chebyshev (0.1 dB, fc 500 MHz) before the switch, 3-pole pi after it (AN648 sec. 4: switch in the middle of the low-pass).
- `tools/sim_lpf.py` (ngspice, inductor Q = 40, 0.3 dB switch loss): S21 at 446 MHz = -1.1 dB; 600 MHz -14 dB; 2nd harmonic (892 MHz) -61 dB; 3rd -99 dB.

## GPIO map (ESP32-S3-MINI-1-N8)
SPI: nSEL IO10, SDI IO11, SCLK IO12, SDO IO13; Si4463 SDN IO14, nIRQ IO15, GPIO0/1 IO16/IO17, TX_STATE IO18.
I2S out: BCLK IO4, LRCLK IO5, DIN IO6, amp SD IO7. PDM mic: CLK IO8, DATA IO9.
Buttons: PTT IO1, channel IO2, VOL+ IO21, VOL- IO38 (internal pull-ups). LED IO47. BOOT IO0, EN, USB IO19/IO20.

## Parts (all LCSC; BOM = `LCSC Part #` field on every symbol)
Si4463-C2A-GMR C476202, RFM01U7P C17561258, PE4259-63 C470892, ESP32-S3-MINI-1-N8 C2913206, MAX98357AETE+T C910544,
T3902 mic C3171752, 30 MHz crystal C5210648 (10 pF, +-10 ppm), AP2112K-3.3 C23380830, USB-C C165948, tact switch C318884,
SMA end-launch C7498154, speaker 28 mm 8 ohm C49246992 (wire to the J3 pads). RF inductors: Murata LQW18AN / FH / Sunltech 0603; RF caps C0G 0603.

## Open items / things to check
1. **Footprints:** SMA uses the stock Amphenol 132289 edge-mount footprint but the part is the KWE end-launch (C7498154): compare pads. ESP32 symbol's stock footprint name is the S2-MINI-1 (pin-compatible). RFM01U7P uses SOT-89-3 (pin 2 = tab = source): verify against the Toshiba PW-Mini drawing. T3902 footprint comes from EasyEDA (check the acoustic-port hole).
2. **PA stability and match:** simulate or tune on the board; keep the 51 ohm + 1 nF gate damping (from the Toshiba fixture). Idle current spread (Vth 0.6-1.6 V) with the fixed divider: expect 0-250 mA idle, saturated output is insensitive.
3. **Powerbank:** some shut off below ~50-100 mA load; receive current is ~70 mA.
4. **Si4463 firmware:** TXRAMP must be enabled (PA_MODE[7] = 1), GPIO3 = TX_STATE, GPIO2 spare; modem config from WDS for 446.1 MHz, 4.8 kbps 2GFSK.
5. **PCB:** 4-layer, RF row with continuous ground, keep the PA/filter away from the audio amp, copper pour under the RFM01U7P tab (it dissipates ~0.5 W).
6. RFM01U7P is end-of-life (193 in stock 2026-11-16).

## Datasheets (`datasheets/`)
AN648 (class-E match, user-supplied; silabs.com blocks scripted downloads), Si4463-C datasheet, RFM01U7P, PE4259, MAX98357A, ESP32-S3-MINI-1, T3902, plus the superseded Silicontra module sheet.

## PCB (generated by `tools/run_all.sh`; takes ~2 min)
`make_pcb.py` (placement, stackup, planes) -> `route_rf.py` (hand-routed 0.38 mm RF trunk, locked) -> `fanout.py` (JLC-standard rules, locked GND/+3V3 fan-out vias) -> `route_prep.py` (DSN for Freerouting 2.5.0, 2 routing layers, plane copper as keepouts) -> Freerouting -> `route_import.py` -> DRC.
- **Stack-up:** F.Cu signal + RF, In1 = GND plane, In2 = +3V3 plane, B.Cu signal. Order **JLC04161H-7628** (4 layers, 1.6 mm): the 0.38 mm RF line is ~50 ohm over In1 at 0.21 mm dielectric (check with JLC's impedance calculator).
- **JLC standard tier:** vias 0.3/0.7 (0.2 ring), copper >= 0.2 mm from the edge, silkscreen >= 1.0 mm, clearance 0.12 (JLC allows 0.09).
- **RF layout:** SMA on the east edge -> pi filter -> PE4259 -> 7-pole filter (row 1, flows west) -> RFM01U7P; gate match -> Si4463 TX (row 2, flows east). Shunt caps have their ground via right next to the pad.
- **Autorouted, not optimised:** the digital/power traces wander (long diagonals, a long 0.5 mm VBUS run to the PA). RF nets and the Si4463 neighbourhood are what matter; tidy the rest in KiCad.
- **Si4463 GPIO0** is left unconnected: its pad is boxed in by the two VDD pins (0.5 mm pitch). CTS is polled over SPI.
- The ESP32 module's antenna keep-out was removed (WiFi/BLE unused); put it back if you ever use them.
- **Check before ordering:** SMA footprint vs the KWE end-launch part, RFM01U7P SOT-89 pad 2 = source tab, T3902 port hole (NPTH 0.5 mm; hole clearance rule relaxed to 0.19), courtyard overlaps in the RF rows (0603s at 4.2 mm pitch), thermal: the RFM01U7P tab has GND vias but only a ~2 mm tab of copper.

- **RF-only routing (current board):** `tools/keep_rf_only.py` keeps the hand-routed RF trunk plus the autorouted RF/bias nets (RX balun, RX_ANT, PA_VDD, +3V3_RF, TXRAMP bias, crystal) and strips the other autorouted tracks. GND/+3V3 plane vias remain. Do not rerun `run_all.sh` (it autoroutes everything). If the `.kicad_pro` rules reset to defaults, rerun `fanout.write_rules()`.

## Re-place (100 x 40 mm) + 1 W PA supply (2026-11-16)
- Outline from the user's edit (x 79.99..180.22, y 40.11..80.5). `tools/make_pcb2.py` places (west: USB, ESP32, audio, buttons along the top; east: RF chain with SMA on the east edge, two RF rows y = 52.5 / 68.5; boost next to the PA); `tools/run_rf.sh` runs place -> RF trunk (0.38 mm) -> fan-out -> autoroute -> keep only RF/PA-supply nets. Your previous edit is in `backup/`.
- New: MT3608 boost U6 + L15 10u (CD54, footprint is a generic 5x5 -> check) + D2 SS34 + C41-45 + R14/R15 divider (100k/8.2k -> 7.9 V). PA_VDD bulk caps are now 25 V parts. Not routed (VBUS input to the boost, and all digital).
- Check: MT3608 pinout (1 SW, 2 GND, 3 FB, 4 EN, 5 IN, pin 6 NC); PA dissipates ~0.7 W -> add copper under the SOT-89 tab; PMR446 is 0.5 W ERP max - 1 W needs the user's licence.
