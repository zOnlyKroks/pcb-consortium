# Lab PSU 0-120 V, 3 A, one channel

Status: schematic drawn and **simulated** (`sim/full_sim.py`), footprints assigned, board placed and routed (not bench-verified).

## Decisions
* 0-120 V, 3 A, one channel, mains transformer, MCU front panel with knobs and buttons (user).
* Defaults taken (not confirmed by the user): the pre-regulator has its own analog loop; separate power and control boards.

## Block diagram

```
 POWER BOARD
 mains -> fuse/switch/inrush limit -> toroid 2x55 V (series) -> bridge -> 2 x 2200 uF / 250 V (+bleeder)
                                                                              |  Vbus ~145-180 V
                                        analog PWM loop (holds Vpre = Vout + 10 V)
                                                  |
                                        buck: 1 x IRFP4229 + SiC diode (TL494 + UCC27714, 100 kHz, 470 uH)
                                                  |  Vpre
                                        linear pass stage (3 x NPN, emitter resistors)
                                                  |
                              current shunt -> output switch -> OVP crowbar -> terminals + sense

 CONTROL (floating, referenced to the output)           FRONT PANEL / USB
 CV and CC error amps (analog, TPA2672), own +/-12 V <-isolator-> STM32G431, DAC, ADC, TFT, encoders, isolated USB
 down-programmer (pulls the output down when the set-point drops)
```

## Transformer and bus (simulated)
Full load = 390 W taken from the bus; 5 % transformer regulation, 0.9 V per diode, 4700 uF.
The buck needs about 130 V out (120 V + 10 V headroom). The table's 6 V comments predate the headroom change:
at -10 % mains and full load the output is limited to about **113 V**; at nominal mains duty is about 0.9.

| secondary | mains | bus min at full load | no-load bus | secondary rms |
|---|---|---|---|---|
| 100 V | -10 % | 115 V (120 V out not reachable) | 132 V | 6.7 A |
| 100 V | nominal | 131 V (duty 0.96, no margin) | 147 V | 6.1 A |
| **110 V** | -10 % | 127 V (just short at full load) | 145 V | 6.1 A |
| **110 V** | nominal | 145 V (duty 0.87) | 162 V | 5.6 A |
| **110 V** | +10 % | 162 V | 178 V | 5.2 A |

* Choose **2 x 55 V**.
* 625 VA is at its current rating at full output (5.7 A); **800 VA** gives margin for continuous use.
* Up to 178 V on the bus: **250 V** MOSFETs and capacitors, not 200 V.
* 6800 uF changes almost nothing; capacitor ripple current is about 5 A rms.

## Buck: non-synchronous, 100 kHz
Changed from synchronous: the IRFP4229 body diode has Qrr 840 nC typ (1260 max). A low-side FET would add ~13-15 W of
recovery loss at 150-178 V. A SiC Schottky has essentially none and removes dead-time/shoot-through concerns.

* Switch: IRFP4229PBF (250 V, Rds(on) 46 mohm max at 25 C, Qg 72 nC). About 25 V headroom per 10 % at 178 V bus is
  not much for ringing: tight layout, RC snubber, check the switch-node overshoot.
* Diode: SiC 650 V / 10 A, e.g. LCSC C7435068 (GC3D10065A, 1704 in stock; datasheet not read).
* Inductor: 470 uH, saturation 6 A or more. LCSC C22447629 / C22447631 are candidates, ratings **not checked**.
* Output: 470 uF / 250 V (part not chosen yet).
* High side needs an isolated ~12 V supply (no bootstrap).

Losses (estimate: ~140 ns total switching, hot Rds(on) 1.7x, diode 1.5 V): 5-9 W over 150-178 V bus and 6-126 V out.

### Sense, protection and loop (simulated: `sim/prereg_sim.py`, `sim/prereg_loop.py`)
* **Headroom 10 V** (was 6 V) so a no-load to 3 A step never reaches dropout. Pass stage now 30 W at full load
  (7.5 W per transistor), not 18 W.
* **Sense, no extra IC:** Vpre and Vout each through 487k / 10k into the TL494 error amplifier, 243k from its 5 V REF to
  the + input. Vpre - Vout = 5 V x 487 / 243 = 10 V. Use 0.1 % resistors (2 x 243k in series for the top legs): estimated
  worst error about +/-1 V including the amplifier's 10 mV offset. A shorted output gives zero duty (safe direction).
* The Vout divider draws 0.25 mA: take it before the current shunt so it is not counted as load.
* **Cycle-by-cycle current limit, 6 A.** Without it a load step from no load drives the inductor to 12 A.
* **Switched bleeder** on Vpre, 1 kohm, on while the pass stage sees more than 20 V. Turning down with no load, the pass
  stage still holds ~120 V at first (97 V after 0.1 s, 23 V after 0.6 s). The output down-programmer must draw 0.2 A at
  most through the pass stage during that time. Resistor: ~15 W peak, ~3.4 J per event.
* **Compensation:** type III, zeros 250 / 350 Hz, poles 4 kHz / 50 kHz, integrator gain 100 (Vpre volts to ramp volts).
  Continuous conduction, bus 125-178 V, load 2 ohm to open: phase margin >= 58 deg, gain margin >= 13 dB, crossover
  1-6 kHz.

| simulated case (150 V bus) | result |
|---|---|
| 10 mA -> 3 A step at 60 V | headroom dips to about 4 V, no dropout; inductor limited at 6 A |
| output short at 120 V, limit folded to 1 A | pass voltage above 17 V for about 50 ms (0.25 A per device) |

Short-circuit SOA with 470 uF: 0.25 A per device for ~50 ms, inside the ~0.4 A (1 s, warm case) figure below, provided
the current limit folds back within ~100 us.

**Idealised in the model:** TL494 amplifier bandwidth and offset, integrator clamping, no parasitics or switching
spikes, pass stage as a current sink. The L, C and diode values are nominal.

## Pass stage: 3 x MJL4281A (checked against the onsemi datasheet, Rev. 4)
350 V, 15 A, 230 W at 25 C case, RthJC 0.54 C/W. Guaranteed second breakdown: 4.5 A at 50 V and 1.0 A at 100 V for 1 s.

* Normal: 10 V x 3 A = 30 W total (10 W each).
* Output short at 120 V: see the pre-regulator simulation above.

Figure 11 (SOA at 25 C), values at 126 V interpolated by eye:

| pulse | allowed per device, 25 C case | x 0.64 for a ~70 C case (assumed linear derating) |
|---|---|---|
| 10 ms | ~2.5 A | ~1.6 A |
| 100 ms | ~1.1 A | ~0.75 A |
| 1 s | ~0.63 A | ~0.4 A |

* No DC curve is published, so a high pass voltage must never persist: stop the buck on current limit, and fold the limit
  back to ~1 A total (0.33 A each, against ~0.4 A allowed for 1 s at a 70 C case) while the pass voltage is above ~20 V.
* Emitter resistors (~0.22 ohm) for current sharing.
* LCSC: genuine onsemi C223587 had 18 in stock; the cheaper clone's SOA is unknown.
* 2SC5200 is dropped (its datasheet link failed and the MJL4281A covers the case).

## Pre-regulator parts (datasheets)
* UCC27714: VDD 10-17 V recommended, high-side UVLO ~8.3 V, HS to 600 V. High side from an isolated ~12-15 V supply.
* TL494, single-ended: minimum dead time ~3 %, so maximum duty ~97 %. At -10 % mains and full load this limits the output
  to about 113 V with 10 V headroom; nominal mains has margin.
* MOSFET: IRFP4229PBF (250 V) is the candidate; datasheet in `datasheets/IRFP4229.pdf`.

## Heat at full load (estimate)
Pass 30 W + buck 5-9 W + bridge ~6 W: one heatsink with a fan. Transformer losses are extra.

## Safety
Up to ~180 V DC with large capacitors: bleeders, earthed metal enclosure, shrouded terminals, creepage on both boards,
certified mains-side parts.

## Schematic (`LabPSU.kicad_pro`)
Sheets (one function each): `mains`, `supplies`, `prereg_control`, `prereg_power`, `pass_stage`, `output`, `cv_cc`,
`foldback`, `digital`. The root is a wired block diagram.
Placement is in `tools/layout.py`.  Generate: `python tools/gen_sch.py` (not after editing in KiCad; it overwrites), verify: `python tools/check_netlist.py`.

* Grounds: GND = power ground = OUT-, CGND = floating control ground = OUT+, GNDD = front panel.
* CV: DAC A (0-4.096 V) x 30 = 0-122.8 V (16k in, 4 x 120k from OUT-). CC: DAC B 0-4.096 V = 0-3.05 A.
  Both amplifiers pull the common base node down through diodes; 3 mA current source feeds it.
* Fold-back: pass voltage above ~60 V pulls the current set-point to about 1/3; the bleeder turns on above ~20 V.
* I2C: DAC 0x48, ADC 0x49.
* Interlock: the TL494 stays off (DTC at REF) until the floating +/-12 V are both up (D12, U11); C13 gives soft start.
* Pre-regulator network as drawn (ideal amplifier): phase margin 65 deg, gain margin 9 dB (`sim/prereg_comp_check.py`).

## Simulation (`python sim/full_sim.py`)
Built from `tools/design.py`, so resistor and capacitor values are the drawn ones. The buck switch is **averaged**
(no ripple, spikes or switching loss), semiconductor models are generic, op-amps / comparators / optocouplers are
behavioural, mains and rectifier are a 150 V source.

| test | result |
|---|---|
| power-up (5, 60, 120 V) | no overshoot |
| load step 0.1 -> 2.7 A at 60 V | 0.37 V dip |
| current limit 0.1-3 A, incl. 1000 uF | holds the setting, no oscillation |
| CV <-> CC transitions | no overshoot |
| set-point steps, 10 load cases up to 4700 uF | < 0.02 V overshoot, no ringing |
| hard short at 60 / 120 V | folds to 0.95 A; > 5 A for ~1 us; <= 48 W per transistor |
| mains off | output does not rise |
| 60 -> 5 V with no load | slow: ~140 ms |
| accuracy | reads 0.5 % low (59.69 V for 60 V): calibrate in firmware |

The output capacitor (C24, 100 uF) discharges into a dead short with several hundred amps: that is the capacitor, not
the pass stage, and is not limited by the current limit.

## Faults found and fixed by this check
1. B1212S input pins swapped (would have destroyed the module).
2. DAC and ADC both at I2C 0x48.
3. DAC powers up at gain 2: set-point scaling would have commanded twice the voltage.
4. No interlock: output could run up to the bus at switch-on/off; the first soft start also did not work.
5. Pre-regulator sense dividers unequal: headroom drifted from 10 V to 5 V (added R71).
6. Down-programmer transistor base-emitter reverse-broken by a high DRV (added D13).
7. Light-load ringing (C25 220 pF, lead capacitor C37).
8. Fold-back triggered by ordinary overloads (threshold separated: R73/R74).
9. Module capacitors above datasheet values, no B1212S minimum load.

## Not verified - check before ordering
1. Switching behaviour of the buck: switch-node ringing on the 250 V MOSFET, snubber, layout. **Bench test with a
   current-limited, lower bus voltage first.**
2. Real transistor SOA at temperature; down-programmer and driver SOA.
3. Footprints chosen without datasheets: C1, C2 (LCSC only had 200 V snap-ins), C22, C24, power resistors, fuse holders.
4. L1: footprint is LCSC C22447629; its current and saturation rating are still not checked.
6. Footprints verified against LCSC or datasheet: HLK-PM12, B1212S, A1212S pinout, GBJ bridge, L1.
5. Not included: panel controls (knobs, output button), firmware, output relay, over-voltage crowbar, remote sense, fan control, inrush limiter.

## Parts
Every part has an "LCSC Part #" field (`tools/lcsc.py`). JLC Basic where one fits and was in stock.

* Q1/Q8 are `C386339` (IRFP4229PBF). The earlier `C2690` was a 200 V IRFP4227.
* Low stock when checked: R33 (`C20166275`, 6), MJL4281A (18), B1212S (22).
* Not on the BOM: the two fuses (F1 T8A, F2 T500mA, 5x20; the LCSC numbers are for the holders), transformer,
  heatsinks, insulating pads.
* R29 is 5 %: calibrate current in firmware.
* Check the body against the footprint before routing: C1, C2, C22, R19, R29, R32, R33.

## Front panel (`panel.kicad_sch`) - AT32F415, changed 2026-11-30
AT32F415CBT7 (C528427, 144 MHz Cortex-M4, STM32F103-style but pins 35/36 differ) with 8 MHz crystal Y1, USB-C with
USBLC6 protection, AMS1117-3.3, in the isolated GNDD domain.

* Power: PS4 -> 78L05, diode-ORed with USB VBUS into +5D, then +3V3D. ISO1540 side 2, OLED, fan tach and NTC pull-ups
  are all on +3V3D.
* Flashing over USB-C: ROM DFU bootloader. Hold BOOT (SW1), tap RESET (SW2). PA9 is tied high (datasheet note 9).
* ENC1 volts, ENC2 amps (push = coarse/fine), SW3 output on/off, D19 output LED, J9 SWD (SWCLK, GND, SWDIO, 3V3),
  J4 OLED (GND, VCC 3.3 V, SCL, SDA).
* Pins: SCL/SDA PB6/PB7, fan PWM PA6/PA7, fan switch PB12/PB13, tach PA0/PA1, NTC PA4, ENC1 PB0/PB1/PB10,
  ENC2 PB15/PA8/PB5, button PB11, LED PB14.
* Firmware: `firmware/` (see its README). Compiles, never run on hardware.
* Check: crystal traces came out about 12 mm long (autorouted); shorten by hand if the oscillator is unreliable.
* Datasheet used: https://www.arterychip.com/download/DS/DS_AT32F415_V2.02_EN.pdf


## Placement (`tools/place_pcb.py`, 250 x 180 mm, M3 holes H1-H4)
* Top edge: heatsink row BR1, Q1, D1, Q3-Q5, Q2, Q7, Q8, mounting faces 3.5 mm inside the edge. Every tab needs an
  insulator. BR1's face position is assumed.
* Bottom left: mains (> 20 mm to other copper). Bottom right: isolated panel (marked on User.Comments).
* Left to right: transformer input, bulk capacitors, buck, pass stage, output; floating control below the pass stage.
* Tight spots: PS2 and PS4 have 0.7 mm between input and output pads (module pin pitch with this footprint).

Routing: 4 layers, JLC04161H-7628, 1 oz outer (`tools/setup_4layer.py`). CGND (= OUT+), GND (= OUT-) and GNDD are
different nets: never one common pour, on any layer.

Routed: high-current and mains paths are wide locked tracks, signals autorouted (Freerouting), In1/In2 are split
GND / CGND / GNDD planes. U3, C19, C20, R17 and R18 were moved next to Q1 (R1 and R2 shifted for L1) (gate on F.Cu, source return under it on
B.Cu); a placement script that does not know this would undo it. Kelvin taps: R29 (E and CGND), R14 pad 1 (R15).
Open: PS2 is still far from U3 (long VB trace at switch-node potential); TL494 feedback routing not reviewed; no
thermal calculation for the copper widths.
Net classes: MAINS, POWER (3 mm track), HV, RETURN (GND/CGND, 1 mm), PANEL; rules in `LabPSU.kicad_dru` (mains 8 mm,
panel 2.5 mm). Net-class widths are only starting points: widen the high-current paths with pours.
Take R29's sense connections from its pads (Kelvin). HV clearance is 0.6 mm (assumes solder mask / coating).


## Over-voltage latch (`protect.kicad_sch`, added 2026-11-30)
* Trips when VMON > 0.512 x VSET + 0.116 V (output above set-point + about 5.6 V) **and** VPS < 0.19 V (pass stage below
  about 4 V). That is a shorted pass or driver transistor, or an external source above the set-point. Down-steps and
  dropout do not meet both.
* Latch (Q10/Q11) drives U15, which pulls U3 EN low: the buck stops. Reset by cycling the mains.
* Simulated once (generic transistors, ideal comparators): no trip at 20 us, 2 ms, 15 ms power-up; trips in ~40 us and
  stays latched. **Bench test it**: with a low set-point and low bus, short one pass transistor C-E.
* Does not cover a shorted Q1, and the output stays at set-point + ~6 V until the load or down-programmer discharges it.
* Connecting an already charged capacitor or battery above the set-point before power-up will also trip it.

## Firmware
`firmware/` (AT32F415): knobs, button, OLED, USB serial, fans; output off at power-up. Compiles; never run on hardware.

## Supply wiring and fans (changed 2026-11-30)
* **No mains on the board.** J2 is gone. PS1 (12 V aux) and PS5 (HLK-5M12, fan supply) run from the transformer secondary
  on J1 through F2; RV1 is now 10D241K. The secondary is about 99-127 V rms and still hazardous. HLK input range is
  listed as 85-265 V AC: check the margin at low mains and full load on the bench.
* The transformer primary still needs, off the board: fuse, 2-pole switch, soft start (NTC + bypass), earth.
* PS5 output ground is GNDD (MCU / USB ground).
* J6, J7 fan headers (1 GND, 2 +12 V switched, 3 tach, 4 PWM), 2/3/4-pin fans; about 450 mA total from PS5.
  J8: 10k NTC (B3435) on the heatsink. Both fans run fully on while the MCU is in reset.

## Cost-down swaps (2026-11-30, prices and stock from the JLC database)
Q1, Q8 back to IRFP4229PBF (C386339, in stock again); R29 now 0.1R 3W 1% (C714162, about 0.9 W at 3 A);
C1, C2 C47325512; C22 C51979127; 10k C98220; 330R C2933198; 1uF 0805 C344178. Parts for one board: about USD 84
(excluding PCB, transformer, heatsink, fans and enclosure). This supersedes earlier notes on Q1/Q8 and R29.
After the changes in the next section: about USD 76, not counting PS3.

## Three pass transistors, MCP4728, output relay (2026-11-30)
* Q6, R26, R27 removed. Less margin in a short: bench test it with the heatsink hot.
* U6 is now MCP4728 (C108207, I2C 0x60, `datasheets/MCP4728.pdf`), internal reference x2 = 4.096 V. Channel A voltage
  (30 x, 122.8 V full scale), channel B current (3.05 A full scale). R36 16k, R43 124k, R82 18k, R83 270k.
  Power-up output of a new part is 0 (factory EEPROM).
* U5, U7: TPA2672 (C19189460, `datasheets/TPA2672.pdf`). Offset up to 3 mV (OPA2192: 25 uV). Error from that alone,
  typ / max: output voltage 16 / 93 mV, current limit 5 / 30 mA, voltage readback 25 / 147 mV, current readback
  5 / 30 mA. The firmware has no calibration.
* ENC1, ENC2: EC11E18244AU (C202365), 36 detents / 18 pulses; `encoder()` counts at both rest states.
* K1: Hongfa HF158F-V/12-H2T (C461626, `datasheets/Hongfa_HF158F-V.pdf`) in the OUT- lead, 12 V coil (33 mA) from
  +12FAN, Q16 driven by PF6, D20 (SMAJ24CA) clamps the coil. Open at power-up and reset. C24 stays on the supply side.
* Relay current comes out of PS5: keep each fan below about 200 mA.
* Short protection is in firmware: output off and relay open after about 0.1 s (up to about 0.6 s just after switching
  on or changing a set-point; not while a knob keeps turning). The analog current limit and fold-back act first.
* **Batteries / charged capacitors:** the relay closes with the set-points at zero. Closing onto a live source surges
  into C24 and may trip the over-voltage latch. Not simulated; do not use for charging until tested.

## Loop compensation fault fixed, analog simulation (2026-11-30)
* `sim/analog_sim.py` builds the analog circuit from the netlist KiCad exports (macOS, KiCad's ngspice): `ac`, `dc`,
  and the transient scenarios of `full_sim.py`. Behavioural op-amps, generic transistors, averaged buck.
* **Found:** the current loop oscillated (about 1.4 App at a 1 A limit; phase margin below 0 with either op-amp).
  The old transient run used 2 us steps and could not show it. C25 and C26 returned from /cv_cc/DRV, behind R42/R46.
  **Fixed:** C25.1 now on U5 pin 1, C26.1 on U5 pin 7. Values unchanged.
* After the change: phase margin 60 deg (current) / 64 deg (voltage), no oscillation in any transient scenario.
* Hard short: pass-stage current peaks at 20-25 A total for about 10 us (C24 and the pass stage, 3 devices) before
  the limit acts, then folds back to about 1 A. Not checked against SOA at that pulse width: bench test.
* Power-up: the latch stays off if the LM393 outputs work from 2.5 V rail or lower (specified from 2 V). With a
  3 V model it trips. **Check on the bench that power-up does not latch.**
* Down-programming 60 -> 5 V with no load takes about 0.2-0.3 s. Load step 0.1 -> 2.7 A at 60 V dips about 11 V
  (pre-regulator, see the open compensation item below).
* DRC: Q3-Q5 use `TO-264-3_Vertical_EdgePads` (pads 4.2 mm long, 0.34 mm to the edge, positions unchanged); J5 uses
  `..._Ring` (shield pads 0.02 mm larger). Remaining DRC items are silkscreen warnings.

## Order readiness (2026-11-30): NOT ready to buy
Open:
1. Stock (database of 2 Nov): PS3 (C22749794) not listed (R29 is now C2614297, SW3 C110153). A1212S-2WR3 (C5369434) may replace PS3 but
   its pinout and size are not checked.
2. No bench test of the buck, loops, protection, firmware or thermal design. No remote sense.

Inductor: L1 is now Bourns 2319-V-RC (C3349955, `datasheets/Bourns_2300.pdf`): 390 uH, 5 A, about 200 uH at 5 A.
Compensation changed to R13 5.6k, C17 68 nF, C18 10 nF, C15/C16 680 pF. Loop analysis (idealised): at 200 uH PM 73 deg /
GM 22 dB, at 390 uH PM 51 deg / GM 20 dB.
**Known cost:** in a switching simulation with this network, a 10 mA -> 3 A step at 60 V sags the output about 13 V
(0.3 A -> 3 A: no sag). R13 8.2k, C17 47 nF, C18 6.8 nF sags about 8 V with GM >= 14 dB; R13 18k, C17 22 nF, C18 2.2 nF
(with 680 pF) does not sag but has only 4 dB GM at 200 uH. Not yet resolved.
`sim/prereg_sim.py`, `sim/full_sim.py` and `tools/design.py` still describe the old values and have no protection;
use `sim/analog_sim.py` for the analog circuit.

Changed on 2026-11-30: C1, C2 to 250 V (C350254, same footprint); Q1, Q8 to IRFP4332 (C386341; higher gate charge,
33 mohm; losses and switching not re-simulated); over-voltage latch added; firmware written.
