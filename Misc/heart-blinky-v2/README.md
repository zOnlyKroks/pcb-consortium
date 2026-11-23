
## Battery
- **Fits the free back zone:** 1S LiPo, 3.7 V, about 4 x 10 x 20 mm (type 401020, 60-80 mAh) with a protection board (PCM) and a JST-PH 2.0 plug. The empty area on the back is 25 x 10 mm (x 86.5-111.5, y 92-102 in board coordinates). Nothing taller than a flat pad sits there.
- **Charge current:** R3 = 4.7k gives 213 mA, which is about 3C for that cell. For a 60-80 mAh cell change R3 to 12k (about 83 mA, 1C). I did not touch R3.
- **Bigger option:** a 502030 (5 x 20 x 30 mm, about 250 mAh) fits at R3 = 4.7k (0.85C), but it has to lie over the low parts in the middle. Cover them with Kapton and keep it clear of J1, J2, SW1-SW4, the keyring hole and the buttons. Check the fit before ordering.
- **Fit check (current board, 2026-11-11):** a 20 x 10 mm cell fits in 42 positions on the back, 22 x 10 in 26 and 24 x 10 in 10, all with at least 0.3 mm to every part and clear of the keyring hole, SW4 and J2. Best spot is the middle of the zone, about x 88-110, y 92.3-102.3. A 401020 is 4 mm thick, so it stands about 1 mm above the tallest part under it. Stick it down with 1 mm foam tape.
- **Battery life** (70 mAh cell, 90 % usable, VDD about 3.7 V, 5 mA per lit LED at 1/5 row duty, MCU 2.2 mA at 8-16 MHz from datasheet table 3-6):

  | Mode | Average current | Runtime |
  |---|---|---|
  | Slow breathing, about 1.5 LEDs-worth lit | about 4 mA | about 16 h |
  | Heartbeat / normal patterns, about 6 LEDs-worth lit | about 8 mA | about 8 h |
  | Busy pattern, about 12 LEDs-worth lit | about 14 mA | about 4.5 h |
  | All 30 LEDs full on | about 32 mA | about 2 h |
  | Asleep, switch on (standby, wake on touch/button) | about 55 uA | about 50 days |
  | Switch off | a few uA (TP4054 leakage) | months |

  Capping LED brightness at 50 % about halves the LED part. A 250 mAh 502030 gives about 3.5 times these numbers.
- JST PH polarity is not standardised. J2 pin 1 = BAT+.
- SW1 is rated 50 mA at 12 V. The board stays well below that.

## Added features (additions only, nothing you moved was touched)
- **RESET button SW4** on NRST (PC3, TSSOP-20 has the reset function on it). Same TS-1187A as BOOT/USER.
- **Test pads TP4-TP6: VDD, GND, VBAT.** For current measurement and probing. VBAT is the cell side of the switch.
- Not added: buzzer, IR, IMU, light sensor. The back has no free area for the 8.5 mm buzzer next to the battery, and every GPIO is already used except PC18 (IO18 pad).
- `tools/add_features.py` made these changes. It refuses to run twice and keeps backups. Do not re-run it.

## Layers
4 copper layers, JLC04161H-7628 stackup: F.Cu signal, In1 GND plane, In2 VDD plane, B.Cu signal. Added with `tools/add_layers.py` (does not touch parts or tracks; do not re-run). Back up of the 2-layer board was kept outside the repo.

## Tools
`tools/build_lib.py` (symbols), `gen_sch.py` (schematic, **do not re-run once you have edited it in KiCad**), `check_netlist.py` (vs `design.py`), `make_pcb.py` (board + placement, refuses to overwrite without `--force`), `check_place.py`, `render.py`, `lcsc_find.py`.
