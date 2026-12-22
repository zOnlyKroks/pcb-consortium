# AT-286

A small 80286 board with real CPU, SRAM and flash, and a Spartan-6 FPGA as the bus controller, AT chipset, video and I/O controller.  Real chips wherever they are still available; the FPGA replaces only the peripheral chipset (82C288, 82C284 READY/RESET logic, PIC, PIT, DMA, RTC, 8042, video, storage, serial).

**Status (2026-12-22):** cost-reduced version.  The 82C284 and 82C288 moved into the FPGA, address latches were added, and the two out-of-stock AS6C4008 SRAMs were replaced by one 3.3 V 16-bit SRAM on the FPGA side of the data transceivers.  Reference numbers follow the re-annotated schematic, on the PCB too.  Schematic ERC clean.  PCB placed and autorouted, DRC clean, nothing unconnected.  Nothing has been built or tested.  The FPGA gateware and BIOS are not part of this hardware repo.

**PCB:** 100 x 100 mm, 4 layers (`F.Cu` signals / GND / +5V, +3V3, +1V2 planes / `B.Cu` signals), all parts on top, all vias 0.45/0.3 mm.  `jlcpcb/` holds the order files for this version.

## Parts

| Function | Ref | Part | LCSC | Notes |
|---|---|---|---|---|
| CPU, 12.5 MHz | U1 | N80C286-12 / CS80C286-12 | C3248101 (alt C3232876, C3232856) | PLCC-68 socket; 16 MHz part runs at 12.5 MHz too |
| SRAM, 1 MB (512K x 16) | U2 | CY62157EV30LL-45ZSXIT | C511140 | 3.3 V only (inputs max. 3.9 V), 45 ns, TSOP-II-44; 640 KB + 128 KB UMB used |
| BIOS flash, 128K x 16 (2 x 128K x 8) | U4, U5 | SST39SF010A-55-4C-NHE | C645928 | 5 V, PLCC-32 sockets; lower 64K of each used (A16 tied low) |
| Address decode | U6, U7 | SN74AHCT138DR | C354153 | SMD on purpose: the two are in series and HCT parts are too slow (about 126 ns worst case, about 88 ns available before ALE closes) |
| High ROM decode | U8 | SN74HCT138N | C67461 | DIP-16, socket C2326 |
| Glue logic | U9-U11 | SN74AHCT08N | C2865212 | DIP-14, sockets C2325; keep AHCT, U11 also drives the CPU clock |
| Address / select latches | U13-U15 | 74LVC573APW | C6096 | 3.3 V supply, 5 V tolerant inputs; latch A0-A19, BHE and the RAM/ROM/VGA selects on ALE; outputs feed memory and FPGA |
| CPU status receiver | U16 | 74LVC245APW | C6082 | S0, S1, M/IO to the FPGA |
| 16-bit data transceiver | U17, U18 | 74LVC245APW | C6082 | A = FPGA, B = 286 bus (5 V tolerant); DIR/OE from FPGA |
| PS/2 level shifters | Q1-Q4 | BSS138 | C40912 | 4 x open-drain bidirectional shifters for KBD/MSE CLK/DAT |
| FPGA chipset | U19 | XC6SLX9-2TQG144C | C27408 | 9k logic cells, 72 KB block RAM, TQFP-144 |
| PSRAM | U21 | APS6404L-3SQR-SN | C5333729 | 8 MB QSPI, 3.3 V; shares the flash clock/data pins |
| Config flash | U20 | W25Q32JVSSIQ | C179173 | 4 MB QSPI, master SPI boot |
| USB-JTAG + UART | U23 | CH347F | C18221627 | USB-C JTAG (`openFPGALoader -c ch347`) and UART0 |
| USB ESD | U22 | USBLC6-2SC6 | C2687116 | on D+/D- and VBUS |
| 3.3 V / 1.2 V bucks | U24, U25 | SY8089A1AAC | C479074 | from +5V; 2.2 uH |
| 8 MHz crystal | Y2 | X32258MSB4SI | C2682774 | CH347F |
| 25 MHz oscillator | Y1 | O3225000153350, 3.3 V | C390804 | FPGA global clock; via U11 and R1 (33 R) to the 5 V 286 CLK |
| USB-C | J4 | TYPE-C-31-M-12 | C165948 | power + data; 2 A PTC F1 C20988 |
| HDMI (DVI-D) | J1 | HDMI-A | C138388 | 12-bit VGA is separate |
| VGA | J2 | DE-15 | C379814 | 4-4-4 resistor DAC, 75 R monitor load |
| Speaker | J3 | 1x02 header | C492401 | PC speaker PWM through 470 R |
| JTAG header | J5 | 1x06 header | C492405 | external programming cable |
| microSD | J6 | TF push | C393941 | standard Molex footprint |
| PS/2 keyboard/mouse | J7, J8 | DIN-603 | C7428703 | 5 V side, BSS138-shifted to 3.3 V FPGA |
| Expansion | J9 | 2x06 header | C492423 | 5 x FPGA I/O (EXP0-EXP4), 3.3 V only, +5V/+3V3/GND |
| Buttons | SW1-SW3 | TL3342 | C318884 | PROGRAMN, RESET (to the FPGA), NMI |
| LEDs | D1, D3, D4 | 0603 | C2286 / C12624 | D4 = PWR, D1 = DONE, D3 = LED0 |

Passives are JLC basic 0603 R/C (0805 22 uF), 2.2 uH `FXL0420`/`C167825` inductors, 2 A 1206 PTC, B5819W Schottky.  `tools/parts.py` has the complete list.

Sourcing note (LCSC, 2026-12-22): the 80286 has 0 stock, so buy it as tested surplus.  Low stock: SST39SF010A C645928 14, SN74AHCT138DR C354153 39, SN74AHCT08N C2865212 71, SN74HCT138N C67461 70, CY62157EV30LL C511140 101.

## Design

### CPU and bus
- Y1 is a 25 MHz 3.3 V oscillator.  It feeds FPGA pin P24 (global clock) and a spare gate of U11 (74AHCT08, 5 V output), which drives the 286 `CLK25` through R1.  The internal processor clock is 12.5 MHz.
- The FPGA replaces the 82C284 and 82C288.  Inputs: `F_S0_n`, `F_S1_n`, `F_MIO` (through U16).  Outputs: `ALE`, `MRDC_n`, `MWTC_n`, `READYn`, `RESET`.  I/O and INTA commands stay inside the FPGA.  These outputs are 3.3 V, which meets the TTL input levels of the 286, 74AHCT logic, SRAM and flash.
- **Address latches:** the 286 pipelines its address, so A0-A19, BHE and the selects are latched by U13-U15 on `ALE`.  The gateware must drive ALE like an 82C288 (high in phase 2 of Ts, low for Tc) and finish each command before the next ALE.
- Before configuration, pull resistors hold `RESET` high, `READYn`, `MRDC_n`, `MWTC_n` and `LVL_OE_n` high, and `ALE`, `INTR`, `NMI` and `LVL_DIR` low, so the CPU stays in reset.  The gateware must hold RESET for at least 16 CLK cycles and release it synchronously to CLK25.  SW2 is the reset button.  There is no separate 5 V supervisor.
- 80286 PEREQ and HOLD are tied to GND; no 80287.

### Memory map
| Range | Device | Select |
|---|---|---|
| `0x000000-0x09FFFF` | 640 KB SRAM U2 | `RAM_CSn` = blocks Y0-Y4 |
| `0x0A0000-0x0BFFFF` | 128 KB VGA window -> FPGA | `Y5_n` -> U15 -> `VGA_CSn` |
| `0x0C0000-0x0DFFFF` | 128 KB UMB SRAM | `RAM_CSn` includes Y6 |
| `0x0E0000-0x0FFFFF` | 128 KB BIOS ROM low window | `ROM_CSn` = Y7_n & ROM_HI_n |
| `0xFE0000-0xFFFFFF` | 128 KB BIOS ROM high alias (reset at `FFFFF0`) | `ROM_HI_n` from U8 |
| I/O | FPGA chipset decode | S0/S1/M/IO + `LA0-LA15` |

- U6 decodes the low 1 MB (`A23=0, A20G=0`); U7 splits it into eight 128 KB blocks (`Y0_n..Y7_n`).  U9/U10 AND the block selects into `RAM_CSn` (Y0-Y4 and Y6) and `ROM_CSn` (Y7 or high window).  U11 combines `A20 & A20_EN_5V` into `A20G`.  The SRAM selects its own byte lanes: `BLE` = latched `LA0`, `BHE` = `LBHE_n`; `OE` = `MRDC_n`, `WE` = `MWTC_n`.
- Latched `LA1-LA19` go to SRAM `A0-A18`; `LA1-LA16` go to flash `A0-A15` with flash `A16=GND`.  The flash sits on the 5 V bus `D0-D15`.  The SRAM is a 3.3 V part and sits on the FPGA side, on `FD0-FD15`, behind the data transceivers U17/U18.  **The gateware must therefore enable U17/U18 for every SRAM, VGA and I/O cycle** (`LVL_DIR` high = towards the CPU for reads, low for writes), keep its own `FD` pins Hi-Z during SRAM reads, and leave U17/U18 off for ROM reads.  `LRAM_CSn` on FPGA pin P40 (formerly EXP5) tells it which memory cycles are SRAM.
- A20 gate default is enabled (FPGA pull-up); gateware can drive `A20_EN` low for HMA/port 92h compatibility.  ROM high decode uses raw `A23..A20`, so reset works regardless of the gate.

### FPGA chipset
U19 is the AT peripheral chipset in RTL (not included): 2x8259 PIC, 8254 PIT, 8237 DMA (optional), MC146818 RTC/NVRAM, 8042 keyboard controller + PS/2 host, UART 16550, VGA/MDA from block RAM and/or PSRAM, microSD storage, READY/SRDY generator, port 92h.  Toolchain: Xilinx ISE 14.7.  Pins are in `constraints/AT-286.ucf` (generated by `tools/gen_ucf.py`; the assignment is `tools/fpga_pins.json`, made by `tools/assign_pins.py`).

- Clock: 25 MHz (`CLK25_3V3`) on P24 (global clock input).  HDMI uses TMDS_33 on bank 0 (only banks 0 and 2 have differential outputs).
- Boot: master SPI from U20 (M1:M0 = 01), HSWAPEN high (pull-ups off during configuration), SUSPEND to GND.
- PSRAM U21 shares CCLK/IO0-3 with the config flash: keep `flash_csn` high while selecting `psram_csn`, and set the flash QE bit for x4.
- microSD is wired for SPI mode (CLK, CMD/MOSI, D0/MISO, D3/CS); no card detect.  HDMI has no DDC or hot-plug connection to the FPGA.
- All 92 non-configuration I/O are used.

### Video, storage, input, USB
- VGA (J2): 4-bit DAC per colour, 510 R / 1 k / 2 k / 3.9 k from FPGA pins (VGA_R3..R0 etc.) summed into J2 pins 1/2/3.  HS/VS through 100 R.  The 75 R termination is in the monitor.  Pin numbers are in `constraints/AT-286.ucf`.
- HDMI (J1): DVI-D, four TMDS_33 pairs driven from FPGA bank 0, +5 V through B5819W Schottky.  No DDC, HPD, CEC; pairs matched to about 1 mm by the router, not impedance-controlled.
- microSD (J6) in SPI mode; audio PWM; PS/2 KBD/MSE pins per the UCF.  PS/2 5 V side has 10 k pull-ups to +5 V; 3.3 V side 10 k to +3V3.
- USB-C (J4): VBUS through F1 2 A PTC -> +5V rail; 5.1 k CC1/CC2; D+/D- to U22 USBLC6 and U23 CH347F; CH347F has its own 8 MHz crystal Y2, UART0 to FPGA `CH_TXD`/`CH_RXD`, JTAG to the FPGA JTAG pins and J5 header.  CH347F VCC and VIO on +3V3.
- FPGA configuration and JTAG: PROGRAM_B button SW1 and INIT_B with 5.1 k pull-ups, DONE with 470 R pull-up and LED through Q5, JTAG to U23 and J5.

### Power
- +5V from USB-C J4 through F1 (2 A PTC), bulk 10 uF + 22 uF; feeds 80286, flash, 74AHCT logic, level shifters, PS/2 +5 V.
- U24 SY8089 buck: +5V -> +3V3 (100 k/22 k = 3.33 V), also VCCAUX and all VCCO; U25: +5V -> +1V2 (10 k/10 k = 1.20 V), FPGA core.
- FPGA decoupling: one 100 nF per supply pin plus 10 uF / 22 uF bulk on each group.
- Estimate +5V load: 286 ~0.4-0.8 A, flash, AHCT/level shifters, FPGA I/O; use a USB-C supply capable of 5 V / 3 A.  If your port current-limits, add a dedicated 5 V input; the PTC is 2 A hold.

## Files and tools
- `AT-286.kicad_sch` (root) + `cpu`, `memory`, `chipset`, `fpga`, `video`, `usb_jtag`, `periph`, `power` sheets: first generated by `tools/gen_sch.py` from `tools/design.py`, then hand-tidied in KiCad (at least `cpu`): do not regenerate over them.
- `tools/design.py`: single source of the netlist.  `tools/pins.json`: pin names for all ICs (80286 from datasheet/EasyEDA, 82C284/82C288 from datasheets, 74LVC16T245 from TI datasheet, XC6SLX9 TQG144).
- `tools/check_pads.py <netlist.xml>`: every wired pin has a pad; every part has an LCSC number and existing footprint.
- `tools/make_pcb.py <netlist.xml>`: create PCB footprints/pad nets from netlist.  `tools/owners.py`: map every passive to the IC pins it serves.  `tools/place_pcb.py` (KiCad Python): 110 x 100 mm placement + planes/stackup/net classes.  `tools/silk_pcb.py`: reference silkscreen pass.  `tools/gen_bom.py`: JLC BOM/CPL.  `tools/gen_ucf.py`: `constraints/AT-286.ucf`.
- `lib/AT286.pretty`: local footprints (`CABGA-256_L14.0-W14.0-P0.80-TL`, `DIN-603_THT`).
- `jlcpcb/production_files/`: BOM, CPL; `jlcpcb/gerber/`: Gerber/drill preview.

`tools/make_pcb.py` and `tools/place_pcb.py` and the schematic generators describe older versions; do not run them on the current files.

## Check before ordering / routing
- **Assembly order:** C13-C16 sit inside the DIP sockets U8-U11.  Fit the SMD parts first and use open-frame sockets.
- **Decoupling:** single-sided placement leaves some capacitors far from their pin: about 16 mm for FPGA VCCINT pin 52 and about 10 mm for U1, U5, U6 and U7.  The planes help, but check the supplies with a scope.
- **Bus timing:** READYn must meet the 286 setup/hold relative to CLK25; generate READYn, ALE and the commands in CLK25-synchronous registers and check them with a scope.  R1 and U11 add delay between the FPGA clock and the 286 CLK; allow for it in the gateware (PLL phase).
- **Bus contention:** U17/U18 OE is pulled up (Hi-Z).  The FPGA may enable them for SRAM, VGA and I/O cycles, never for ROM reads.  `FD0-FD15` has three possible drivers: FPGA, SRAM (`LRAM_CSn` and `MRDC_n` low) and U17/U18 (`LVL_DIR` low); only one may drive at a time.  `LVL_DIR` defaults low (CPU -> FPGA).
- **No open-source AT BIOS is included.**  You need a licensed legacy AT BIOS image or a custom monitor/BIOS.  Linux/coreboot/SeaBIOS need a 386+; FreeDOS or protected-mode 286 test code is realistic.  The FPGA chipset register model (PIC/PIT/RTC/KBC/8042 port 92h etc.) must match whichever BIOS you use.
- **Flash U4/U5:** WE# tied to +5V; no in-circuit programming.  Program both PLCC-32 chips externally, low=even byte D0-D7, high=odd byte D8-D15, CPU A1-A16 -> flash A0-A15, flash A16=0.
- **Sourcing:** U1 is a surplus/NOS part and should be socketed; buy spares and check for relabelled/fake 286s.
- **PS/2:** DIN-603 footprint is the LCSC/EasyEDA footprint and was not checked against a mechanical datasheet; verify pin 1/5 (data/CLK) and shield holes.  PS/2 +5 V is direct (no PTC); do not hot-plug.  PS/2 is 5 V open-collector with BSS138 shifters, 10 k pull-ups on both sides.
- **Video/HDMI:** VGA DAC assumes a 75 R termination in the monitor (full scale ~0.7 V).  HDMI +5 V has only D2 (no current limit).  HDMI pairs are not impedance-controlled (autorouted, matched to about 1 mm, two vias per line); 640x480 DVI is the intended mode.
- **Power:** +5V load is dominated by the 286; USB-C 5 V / 3 A supply recommended.  No reverse-polarity protection on VBUS; F1 is a PTC, not a precision fuse.  RTC/NVRAM has no battery in v1.
- **Expansion J9** is 3.3 V FPGA I/O only; +5V and +3V3 are on pins 1/2.
- **Not included:** ISA slots, 80287, battery-backed RTC, floppy controller, Sound Blaster, USB HID (PS/2 only), on-board BIOS image, FPGA gateware.
