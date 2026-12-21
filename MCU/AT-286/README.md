# AT-286

A small 80286 board with real CPU, clock generator, bus controller, SRAM and flash, and a Spartan-6 FPGA as the AT chipset / video / I/O controller.  Real chips wherever they are still available; the FPGA replaces only the peripheral chipset (PIC, PIT, DMA, RTC, 8042, video, storage, serial).

**Status (2026-12-21):** FPGA changed from the ECP5 BGA to a Spartan-6 XC6SLX9 (TQFP-144) with 8 MB QSPI PSRAM.  Schematic done (one ERC error that predates the change: an undriven power pin on the chipset sheet).  PCB placed; routing of the parts and nets affected by the swap is **open** (324 ratsnest connections), the unaffected CPU / memory routing is kept.  Nothing has been built or tested.  The FPGA gateware and BIOS are not part of this hardware repo.

**PCB:** 4 layers (`F.Cu` signals / GND / power pours / `B.Cu` signals), parts on the top side (Q5 on the bottom).  `jlcpcb/` still holds previews of the old ECP5 board - do not order from it.  The previous ECP5 version is in `backup_ecp5/`.

## Parts

| Function | Ref | Part | LCSC | Notes |
|---|---|---|---|---|
| CPU, 12.5 MHz | U1 | N80C286-12 / CS80C286-12 | C3248101 (alt C3232876, C3232856) | PLCC-68 socket; 16 MHz part runs at 12.5 MHz too |
| Clock generator / READY | U2 | ID82C284-12 | C3607427 (alt D82C284-12 C3610375) | DIP-18 socket; 25 MHz crystal -> CLK25 25 MHz, PCLK 12.5 MHz |
| Bus controller | U3 | D82C288-12 | C3285517 | DIP-20 socket; MB=0, CENL=CEN=1, CMDLY=0 |
| Reset supervisor | U4 | APX809-44SAG-7 | C460663 | 4.38 V threshold, 200 ms; NRND, APX809S/810S is the replacement |
| SRAM, 1 MB (2 x 512K x 8) | U5, U6 | AS6C4008-55SIN | C1350086 | 5 V, 55 ns, SOP-32; 640 KB + 128 KB UMB |
| BIOS flash, 128K x 16 (2 x 128K x 8) | U7, U8 | SST39SF010A-55-4C-NHE | C645928 | 5 V, PLCC-32 sockets; lower 64K of each used (A16 tied low) |
| Address decode | U9-U11 | SN74AHCT138DR | C354153 | 3 x 3-to-8 decoders (1 MB, 128 KB blocks, high ROM window) |
| Glue logic | U12-U14 | SN74AHCT08DR | C7480 | quad AND for RAM/ROM selects, A20 gate, high-address match |
| Byte enables | U15 | SN74AHCT32D,118 | C554653 (alt C7490) | quad OR for SRAM low/high OE and WE |
| 5 V -> 3.3 V receivers | U16, U17, U19 | 74LVC245APW | C53552926 | A0-A16, IORC/IOWC/INTA/MRDC/MWTC/RESET, VGA_CS; 5 V tolerant inputs, DIR high |
| PCLK buffer | U20 | 74LVC1G125GV | C52140413 | PCLK 5 V -> 3.3 V clock for FPGA PLL input P6 |
| 3.3 V -> 5 V outputs | U21 | SN74AHCT125D | C155176 | SRDY, A20_EN, INTR, NMI |
| 16-bit data transceiver | U22 | SN74LVC16T245DGGR | C148170 | VCCA 3.3 V (FPGA) / VCCB 5 V (286 bus); DIR/OE from FPGA |
| PS/2 level shifters | Q1-Q4 | BSS138 | C40912 | 4 x open-drain bidirectional shifters for KBD/MSE CLK/DAT |
| FPGA chipset | U23 | XC6SLX9-2TQG144C | C27408 | 9k logic cells, 72 KB block RAM, TQFP-144 |
| PSRAM | U30 | APS6404L-3SQR-SN | C5333729 | 8 MB QSPI, 3.3 V; shares the flash clock/data pins |
| Config flash | U24 | W25Q32JVSSIQ | C179173 | 4 MB QSPI, master SPI boot |
| USB-JTAG + UART | U25 | CH347F | C18221627 | USB-C JTAG (`openFPGALoader -c ch347`) and UART0 |
| USB ESD | U26 | USBLC6-2SC6 | C2687116 | on D+/D- and VBUS |
| 3.3 V / 1.2 V bucks | U27, U28 | SY8089A1AAC | C479074 | from +5V; 2.2 uH |
| 8 MHz crystal | Y2 | X32258MSB4SI | C2682774 | CH347F |
| 25 MHz crystal | Y1 | X322525MSB4SI | C13740 | 82C284; 18 pF load caps |
| USB-C | J1 | TYPE-C-31-M-12 | C165948 | power + data; 2 A PTC F1 C20988 |
| HDMI (DVI-D) | J2 | HDMI-A | C138388 | 12-bit VGA is separate |
| VGA | J3 | DE-15 | C379814 | 4-4-4 resistor DAC, 75 R monitor load |
| Speaker | J4 | 1x02 header | C492401 | PC speaker PWM through 470 R |
| JTAG header | J5 | 1x06 header | C492405 | external programming cable |
| microSD | J6 | TF push | C393941 | standard Molex footprint |
| PS/2 keyboard/mouse | J7, J8 | DIN-603 | C7428703 | 5 V side, BSS138-shifted to 3.3 V FPGA |
| Expansion | J9 | 2x06 header | C492423 | 8 x FPGA I/O, 3.3 V only, +5V/+3V3/GND |
| Buttons | SW1-SW4 | TL3342 | C318884 | RESET, PROGRAMN, USER, NMI |
| LEDs | D1-D3 | 0603 | C2286 / C12624 | PWR, DONE, LED0 |

Passives are JLC basic 0603 R/C (0805 22 uF), 2.2 uH `FXL0420`/`C167825` inductors, 2 A 1206 PTC, B5819W Schottky.  `tools/parts.py` has the complete list.

Sourcing note (JLCPCB/LCSC check 2026-12-20): the 80286, 82C284 and 82C288 are listed but JLC stock is 0; buy tested NOS/surplus parts (Harris/Intersil CS80C286/ID82C284, AMD N80C286, Intel/AMD D82C288) and fit sockets.  `AS6C4008-55SIN` also showed 0 at JLC; the SOP-32 industrial part is the footprint-compatible choice.  SST39SF010A C645928 had 14 in stock, APX809-44SAG-7 362, SN74AHCT32 C554653 65, 74AHCT138 C354153 39.

## Design

### CPU and bus
- U1 (80286) runs from 82C284 U2.  25 MHz crystal Y1 -> CLK25 (25 MHz) to the 286 and 82C288; internal processor clock is 12.5 MHz.  PCLK (12.5 MHz) goes through U20 to FPGA pin P24 (global clock input), so the FPGA state machine is phase-locked to the CPU and video pixel clock can be PLL-multiplied from the same source.
- 82C284 reset comes from U4 push-pull active-low supervisor through 1 k to `RES_n`, with 10 k pull-up, 100 nF, and reset button SW1.  `READYn` is 82C284 open-drain with 1 k pull-up and drives U1 pin 63 and U3 pin 1.
- 82C288 U3 is strapped for local high-speed mode: MB (pin 6)=GND, CMDLY=GND, CENL (pin 14)=+5V, CEN/AEN (pin 15)=+5V.  Outputs: MRDC, MWTC, IORC, IOWC, INTA; MCE, ALE, DEN, DT/R left unconnected in v1.
- SRDY is driven by FPGA through U21 (5 V AHCT).  It is high before the FPGA is configured (10 k pull-up), so the CPU stays stalled until the chipset is alive.  A20_EN defaults high (10 k pull-up), INTR/NMI default low.
- 80286 PEREQ and HOLD are tied to GND; no 80287.

### Memory map
| Range | Device | Select |
|---|---|---|
| `0x000000-0x09FFFF` | 640 KB SRAM U5/U6 | `RAM_CSn` = blocks Y0-Y4 |
| `0x0A0000-0x0BFFFF` | 128 KB VGA window -> FPGA | `Y5_n` -> U19 -> `F_VGA_CSn` |
| `0x0C0000-0x0DFFFF` | 128 KB UMB SRAM | `RAM_CSn` includes Y6 |
| `0x0E0000-0x0FFFFF` | 128 KB BIOS ROM low window | `ROM_CSn` = Y7_n & ROM_HI_n |
| `0xFE0000-0xFFFFFF` | 128 KB BIOS ROM high alias (reset at `FFFFF0`) | `ROM_HI_n` from U11 |
| I/O | FPGA chipset decode | `IORC_n`/`IOWC_n`/`INTA_n` + `A0-A15` |

- U9 decodes the low 1 MB (`A23=0, A20G=0`); U10 splits it into eight 128 KB blocks (`Y0_n..Y7_n`).  U12/U13 AND the block selects into `RAM_CSn` (Y0-Y4 and Y6) and `ROM_CSn` (Y7 or high window).  U14 combines `A20 & A20_EN_5V` into `A20G`; U15 gates `MRDC/MWTC` with `A0` (low byte) and `BHE_n` (high byte) for the two SRAM byte lanes.
- 286 `A1-A19` go straight to SRAM `A0-A18`; `A1-A16` go to flash `A0-A15` with flash `A16=GND`.  SRAM and flash share the 5 V local data bus `D0-D15` directly; the FPGA data transceiver U22 is only enabled for FPGA-decoded I/O/VGA cycles, so it must stay Hi-Z while memory/ROM is driving.
- A20 gate default is enabled (FPGA pull-up); gateware can drive `A20_EN_5V` low for HMA/port 92h compatibility.  ROM high decode uses raw `A23..A20`, so reset works regardless of the gate.

### FPGA chipset
U23 is the AT peripheral chipset in RTL (not included): 2x8259 PIC, 8254 PIT, 8237 DMA (optional), MC146818 RTC/NVRAM, 8042 keyboard controller + PS/2 host, UART 16550, VGA/MDA from block RAM and/or PSRAM, microSD storage, READY/SRDY generator, port 92h.  Toolchain: Xilinx ISE 14.7.  Pins are in `constraints/AT-286.ucf` (generated by `tools/gen_ucf.py`; the assignment is `tools/fpga_pins.json`, made by `tools/assign_pins.py`).

- Clock: PCLK on P24 (global clock input).  HDMI uses TMDS_33 on bank 0 (only banks 0 and 2 have differential outputs).
- Boot: master SPI from U24 (M1:M0 = 01), HSWAPEN high (pull-ups off during configuration), SUSPEND to GND.
- PSRAM U30 shares CCLK/IO0-3 with the config flash: keep `flash_csn` high while selecting `psram_csn`, and set the flash QE bit for x4.
- microSD is wired for SPI mode (CLK, CMD/MOSI, D0/MISO, D3/CS); no card detect.  HDMI has no DDC or hot-plug connection to the FPGA.
- All 92 non-configuration I/O are used.

### Video, storage, input, USB
- VGA (J3): 4-bit DAC per colour, 510 R / 1 k / 2 k / 3.9 k from FPGA pins (VGA_R3..R0 etc.) summed into J3 pins 1/2/3.  HS/VS through 100 R.  The 75 R termination is in the monitor.  Pin numbers are in `constraints/AT-286.ucf`.
- HDMI (J2): DVI-D, four TMDS_33 pairs driven from FPGA bank 0, +5 V through B5819W Schottky.  No DDC, HPD, CEC; pairs not length-matched.
- microSD (J6) in SPI mode; audio PWM; PS/2 KBD/MSE pins per the UCF.  PS/2 5 V side has 10 k pull-ups to +5 V; 3.3 V side 10 k to +3V3.
- USB-C (J1): VBUS through F1 2 A PTC -> +5V rail; 5.1 k CC1/CC2; D+/D- to U26 USBLC6 and U25 CH347F; CH347F has its own 8 MHz crystal Y2, UART0 to FPGA `CH_TXD`/`CH_RXD`, JTAG to the FPGA JTAG pins and J5 header.  CH347F VCC and VIO on +3V3.
- FPGA configuration and JTAG: PROGRAM_B button SW2 and INIT_B with 5.1 k pull-ups, DONE with 470 R pull-up and LED through Q5, JTAG to U25 and J5.

### Power
- +5V from USB-C J1 through F1 (2 A PTC), bulk 10 uF + 22 uF; feeds 80286, SRAM, flash, 74AHCT logic, level shifters, bus side of U22, PS/2 +5 V.
- U27 SY8089 buck: +5V -> +3V3 (100 k/22 k = 3.33 V), also VCCAUX and all VCCO; U28: +5V -> +1V2 (10 k/10 k = 1.20 V), FPGA core.
- FPGA decoupling: one 100 nF per supply pin plus 10 uF / 22 uF bulk on each group.
- Estimate +5V load: 286 ~0.4-0.8 A, SRAM 2 x 30 mA, flash, AHCT/level shifters, FPGA I/O; use a USB-C supply capable of 5 V / 3 A.  If your port current-limits, add a dedicated 5 V input; the PTC is 2 A hold.

## Files and tools
- `AT-286.kicad_sch` (root) + `cpu`, `memory`, `chipset`, `fpga`, `video`, `usb_jtag`, `periph`, `power` sheets: first generated by `tools/gen_sch.py` from `tools/design.py`, then hand-tidied in KiCad (at least `cpu`): do not regenerate over them.
- `tools/design.py`: single source of the netlist.  `tools/pins.json`: pin names for all ICs (80286 from datasheet/EasyEDA, 82C284/82C288 from datasheets, 74LVC16T245 from TI datasheet, XC6SLX9 TQG144).
- `tools/check_pads.py <netlist.xml>`: every wired pin has a pad; every part has an LCSC number and existing footprint.
- `tools/make_pcb.py <netlist.xml>`: create PCB footprints/pad nets from netlist.  `tools/owners.py`: map every passive to the IC pins it serves.  `tools/place_pcb.py` (KiCad Python): 110 x 100 mm placement + planes/stackup/net classes.  `tools/silk_pcb.py`: reference silkscreen pass.  `tools/gen_bom.py`: JLC BOM/CPL.  `tools/gen_ucf.py`: `constraints/AT-286.ucf`.
- `lib/AT286.pretty`: local footprints (`CABGA-256_L14.0-W14.0-P0.80-TL`, `DIN-603_THT`).
- `jlcpcb/production_files/`: BOM, CPL; `jlcpcb/gerber/`: Gerber/drill preview.

`tools/make_pcb.py` and `tools/place_pcb.py` describe the old ECP5 layout; do not run them on the current board.

## Check before ordering / routing
- **Routing is incomplete.**  The FPGA area, U11, U21, J9 and every net they touch need routing, including power vias to the planes.  Route `+1V2` from L2 to the FPGA; the old `+1V1` pours were removed.  A 0.45/0.2 mm via is enough now that there is no BGA.
- **CPU decoupling C1-C3 sit in the strip just above U1**, about 19 mm from the socket power-pin pads; single-sided placement is denser (passive-to-owner-pad median 9 mm), so nudge critical decoupling closer to U1, U7/U8 and the FPGA pins during routing where there is room.
- **82C284/82C288/80286 timing:** SRDY must meet 82C284 setup/hold relative to CLK25.  Generate SRDY in a PCLK/CLK25-synchronous register (not a raw combinational signal from 100 MHz fabric); verify with a scope.  READYn pull-up R1 is required.  `82C288` READY/CLK/S0/S1/MIO wiring follows the datasheet pinout; check against your actual chip's datasheet before power-up.
- **Bus contention:** U22 OE is pulled up (Hi-Z) and FPGA must only drive it during I/O or VGA cycles, never during SRAM/ROM reads.  `LVL_DIR` defaults low (CPU -> FPGA).  U21 AHCT125 inputs are pulled to safe inactive levels before configuration.
- **No open-source AT BIOS is included.**  You need a licensed legacy AT BIOS image or a custom monitor/BIOS.  Linux/coreboot/SeaBIOS need a 386+; FreeDOS or protected-mode 286 test code is realistic.  The FPGA chipset register model (PIC/PIT/RTC/KBC/8042 port 92h etc.) must match whichever BIOS you use.
- **Flash U7/U8:** WE# tied to +5V; no in-circuit programming.  Program both PLCC-32 chips externally, low=even byte D0-D7, high=odd byte D8-D15, CPU A1-A16 -> flash A0-A15, flash A16=0.
- **Sourcing:** U1/U2/U3 are surplus/NOS parts and should be socketed; buy spares and check for relabelled/fake 286s.  U4 APX809-44 is NRND; verify stock or use APX809S-44SA-7/MAX809 equivalent pinout.  U5/U6 AS6C4008-55SIN not stocked at JLC in the last check; alternates are the same SOP-32 part from another distributor.  Some 74AHCT parts have low stock (C554653 65, C354153 39, C7490 7).
- **PS/2:** DIN-603 footprint is the LCSC/EasyEDA footprint and was not checked against a mechanical datasheet; verify pin 1/5 (data/CLK) and shield holes.  PS/2 +5 V is direct (no PTC); do not hot-plug.  PS/2 is 5 V open-collector with BSS138 shifters, 10 k pull-ups on both sides.
- **Video/HDMI:** VGA DAC assumes a 75 R termination in the monitor (full scale ~0.7 V).  HDMI +5 V has only D501 (no current limit).  HDMI pairs are not impedance-controlled or length-matched; 640x480 DVI is the intended mode.
- **Power:** +5V load is dominated by the 286; USB-C 5 V / 3 A supply recommended.  No reverse-polarity protection on VBUS; F1 is a PTC, not a precision fuse.  RTC/NVRAM has no battery in v1.
- **Expansion J9** is 3.3 V FPGA I/O only; +5V and +3V3 are on pins 1/2.
- **Not included:** ISA slots, 80287, battery-backed RTC, floppy controller, Sound Blaster, USB HID (PS/2 only), on-board BIOS image, FPGA gateware.
