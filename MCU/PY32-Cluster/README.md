# PY32-Cluster: 256 x PY32F002B

A 256-MCU cluster built from the cheapest MCU on LCSC, the Puya PY32F002B (Cortex-M0+, 24 MHz, 24 KB flash,
3 KB SRAM, about $0.11). It's built as 16 plug-in cards of 16 nodes each, plus a USB backplane.

```
PC --USB FS--> backplane host PY32F072 --SPI1 + CS0#..CS15# (2x 74HC138)--> 16 card controllers PY32F030
                    |                  --SWDIOk + shared SWCLK/NRST--------> (flashes the card controllers)
                    |
card controller PY32F030 --SWDIO0..15 + shared SWCLK/NRST--> 16 nodes PY32F002B (flashes the nodes)
                         --I2C (400 kHz) + SYNC------------> 16 nodes
nodes: 4x4 torus, one GPIO link per side (N/E/S/W), edges wrap around; LED on PA5 (PWM capable)
```

Nothing needs a programmer except the backplane host, which you flash once over its debug header. After that, the
PC sends images over USB, the host flashes the card controllers over SWD, and each card controller flashes its
16 nodes over SWD.

## Status (2026-11-21)

| | Card (`Card/PY32Card`) | Backplane (`Backplane/PY32Backplane`) |
|---|---|---|
| Schematic | done: ERC 0/0, netlist check 0 mismatches | done: ERC 0/0, netlist check 0 mismatches |
| PCB | placed, 50 x 58 mm, **4 layers** (F / In1 GND / In2 +3V3 / B, GND pour on B), not routed | placed, 155 x 116 mm, 2 layers (GND pour on B), not routed |
| DRC | only unrouted connections + silk cosmetics | same |

## Files

- `lib/PY32Cluster.kicad_sym`: the three Puya MCUs (pin tables from the datasheets, see `tools/design.py`) and SW_Tact_4P.
- `Card/node.kicad_sch`: one node. It is used 16 times (sheets Node0..Node15, refs U1-U16 / C1-C16 / R1-R16 / D1-D16).
- `tools/`: generators and checks. Run the PCB scripts with KiCad's python:
  - `build_lib.py`, `gen_card.py`, `gen_backplane.py`, `make_pro.py`: regenerate the library, sheets and projects.
    **Regenerating makes new UUIDs. Don't re-run after editing the sheets in KiCad.**
  - `check_netlist.py`: checks both netlists against `design.py`.
  - `make_pcb.py card|backplane --force`: rebuilds the placement. **This throws away manual board edits.**
  - `bom_cost.py [cards]`: live LCSC prices. `render.py`: PNG of a board.

## Card (16 nodes)

Node k sits at row k/4, column k%4 (U(k+1)), with a 10.5 x 11 mm cell pitch.

| Node PY32F002B (QFN-20) | Function |
|---|---|
| 1 PC0/NRST | N_NRST, shared by all 16 nodes; the controller drives it open-drain |
| 5 PB6/SWDIO, 15 PA2/SWCLK | SWDIOk from the controller, N_SWCLK shared |
| 9 PB3 / 8 PB4 | I2C SCL / SDA (AF), 2.2 k pull-ups on the card |
| 7 PB5 | SYNC broadcast from the controller (TIM3_CH3 on the controller side) |
| 13 PA0 / 14 PA1 / 16 PA3 / 17 PA4 | links N / E / S / W |
| 18 PA5 | LED (1 k, red 0603) |
| 2, 3, 10, 11, 12, 19, 20 | spare, left unconnected |
| 21 EP | GND. The EP isn't in Puya's pin table; grounding it is safe either way |

Controller PY32F030K28U6 (QFN-32):

| Pins | Function |
|---|---|
| SWDIO0..15 | PF0 PF1 PF3 PA0 PA1 PA2 PA3 PB2 PA9 PA10 PA11 PA12 PA15 PB3 PB4 PB5 |
| PA8 / PB8 | N_SWCLK / N_NRST |
| PA4 NSS, PA5 SCK, PA6 MISO, PA7 MOSI | SPI1 slave to the backplane. MISO goes through a 74LVC1G125 whose OE# is CS#, so a card only drives MISO while it is selected |
| PB6 / PB7 | I2C SCL / SDA |
| PB0 / PB1 | SYNC / status LED |
| PA13 / PA14 / PF2 | its own SWD + NRST, from the backplane |
| PF4 / BOOT0 | 10 k to GND |

Power: 5 V from the slot feeds an XC6206P332MR (200 mA). The card draws about 45 mA: 16 x 1.1 mA at 24 MHz (datasheet
table 5-7), plus the LEDs and the controller.

### Slot connector (2x6, 2.54 mm)

| pin | net | pin | net |
|---|---|---|---|
| 1 | +5V | 2 | GND |
| 3 | SCK | 4 | CS# |
| 5 | MISO | 6 | C_NRST |
| 7 | GND | 8 | C_SWDIO |
| 9 | C_SWCLK | 10 | MOSI |
| 11 | GND | 12 | +5V |

Pins k and 13-k swap when a card is plugged in turned round. Power still lands on power (5V-5V, GND-GND), and the
signals swap only with other host-driven inputs, so a reversed card does no harm (it just doesn't work).

Mechanics: the card has a right-angle male header (C60565) at 270 deg on its bottom edge. Its pins leave the board
downward and go into a vertical 2x6 female socket (C2897407) on the backplane. With the card's **component side
facing the socket's pin-1 row (+x on the backplane)**, card pin n lands in socket pin n. The back silkscreen of the
card and the "->" next to each socket on the backplane say so. Slot pitch is 12.7 mm (2 rows x 8), and every card's component side faces the next-higher slot.

## Backplane

- USB-C (HRO TYPE-C-31-M-12) with 5.1 k Rd on CC1/CC2, then a 1.5 A polyfuse, then +5V to all slots. USBLC6-2SC6 ESD.
  A 3 A port has plenty of headroom: the full stack draws about 0.75 A with every LED on.
- Host PY32F072C1BT6 (LQFP-48, 3.3 V from its own XC6206):
  - USB FS on PA11/PA12, 16 MHz HSE (PLL x3 = 48 MHz; the CTC can also run crystal-less from USB SOF).
  - D+ pull-up: 1.5 k from PA15. The datasheet doesn't say whether the USB block has an internal pull-up. If it
    does, leave PA15 Hi-Z; otherwise drive it high to attach.
  - SPI1 master PA5/6/7, with 33 R series resistors on SCK/MOSI/C_SWCLK and a 10 k pull-down on MISO.
  - Card select: PA0-PA3 = A0-A3 and PA4 = CS_EN#, through U4 (slots 0-7) and U5 (slots 8-15), both 74HC138.
    Change the address only while CS_EN# is high.
  - C_SWDIO0..15 = PB0 PB1 PB2 PB10 PB11 PB12 PB13 PB14 PB15 PB3 PB4 PB5 PB6 PB7 PB8 PB9; PA8 = C_SWCLK.
  - PC13 = CARD_NRST (open-drain, 10 k pull-up); PC14 = LED.
  - Debug header J18: 3V3, SWDIO, SWCLK, NRST, TX (PA9), RX (PA10), GND. RESET and BOOT0 buttons.

## Firmware outline (not written yet)

1. Host: USB CDC/bulk device, and an SWD master (bit-banged) for the 16 card controllers.
2. Card controller: SPI slave protocol (command + payload, with CRC), SWD master for 16 nodes (bit-banged, one SWDIO
   per node). Images are streamed page by page; the 8 KB SRAM doesn't hold a full 24 KB node image. Also the I2C
   master and SYNC.
3. Node: tiny runtime with an I2C slave (address = node id, which the controller writes into the last flash page
   when it programs the node), neighbour links on N/E/S/W, and the LED.
4. SWD flashing of PY32 parts needs Puya's flash algorithm (the pyOCD/Keil packs): port it to the card controller.

Firmware rules:
- Never reconfigure node PC0 away from NRST. The line is shared, so one node holding it low resets the whole card.
- Keep the PB6/PA2 SWD pins enabled. If a node disables them, recover it by connect-under-reset on N_NRST.

## BOM and cost (LCSC, 2026-11-21, `python tools/bom_cost.py 16`)

Parts for 16 cards plus the backplane cost **about $56**, excluding PCBs, assembly and shipping.

| Part | LCSC | Qty | Unit | Line |
|---|---|---|---|---|
| PY32F002BF15U6TR | C7469099 | 256 | $0.112 | $28.77 |
| PY32F030K28U6TR | C3018718 | 16 | $0.413 | $6.60 |
| PM254-2-06-Z-8.5 socket | C2897407 | 16 | $0.238 | $3.81 |
| 0603 red LED | C2286 | 274 | $0.0077 | $2.11 |
| right-angle 2x6 header | C60565 | 16 | $0.089 | $1.42 |
| 74LVC1G125 | C52140413 | 16 | $0.071 | $1.14 |
| PY32F072C1BT6 | C22439087 | 1 | $1.13 | $1.13 |
| rest: XC6206 x17, 74HC138 x2, passives, USB-C, ESD, crystal, switches | | | | ~$9 |

The cards have 256 QFN-20s: use JLC PCBA for them (every MCU is an Extended part, about $3 per unique part type).
The backplane is hand-solderable: LQFP-48, SOIC-16, SOT, 0402.

## Open checks

- **Right-angle header C60565**: confirm it is a 2x6 male header whose row spacing and pin-exit height match KiCad's
  PinHeader_2x06_P2.54mm_Horizontal, and that its plastic body clears the card edge (the body sits on the edge).
- **Card pitch 12.7 mm**: the tallest thing on the component side is the header body, about 5 mm. Check against the
  real parts before ordering the backplane.
- PY32F002B EP grounded: Puya's pin table doesn't list the EP.
- PY32F002B PC0 defaults to NRST (option bytes). The datasheet only says it's selectable; check on the first board.
- PY32F072 USB: whether there's an internal D+ pull-up (see above), and whether the ROM bootloader speaks USART1 only.
- PY32F030 SPI slave MISO without the buffer: the buffer makes this a non-issue, but it means the controller's PA6
  never needs to be tri-stated.
- Nothing is routed. The zones are defined but not filled. The card needs 16 SWDIO traces fanned out from U17 plus
  8 wrap-around torus links (row/column 0 to 3).
