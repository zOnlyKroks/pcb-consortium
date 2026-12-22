# AT-386 - design plan (draft, nothing drawn yet)

386DX + 387DX board that reuses the video, USB/JTAG, PS/2, microSD and power circuits of the AT-286.

**Sourcing rule:** every part must be an LCSC part.  The 386DX and 387DX are the exceptions: they were not found at LCSC, so they are bought used or as old stock and plugged in.

## Blocks
| Block | Part | Notes |
|---|---|---|
| CPU | 386DX, PGA-132, socketed | 5 V; start at 20-25 MHz |
| Coprocessor | 387DX, PGA-68, socketed, optional | on the CPU bus: A2 = CMD0#, A31 = NPS2, M/IO# = NPS1#; CKM high (same clock as the CPU) |
| Bus transceivers | 5 x 74LVC16245A (C548160) | 2 for D0-D31, 3 for address, status and 387 outputs (45 of 48 channels used) |
| CLK2 driver | MC74ACT125 (C113254) at 5 V | the CPU needs 3.7 V or more on CLK2, which a 3.3 V FPGA cannot drive; one series resistor per chip |
| FPGA | XC6SLX16-2FTG256C (C39313) | bus control, SDRAM controller, AT chipset, video |
| RAM | 2 x W9825G6KH-6 (C62246), 64 MB | both on one 16-bit bus of their own, separate chip selects; not on the CPU data bus |
| BIOS | in the FPGA configuration flash | copied to SDRAM before the CPU leaves reset |

387 BUSY#, ERROR#, PEREQ and READYO# go through the FPGA, so the AT-style IRQ13 handling is done there.  Pull resistors give safe levels when no 387 is fitted.

## FPGA I/O budget (XC6SLX16-FTG256: 186)
| Group | Pins |
|---|---|
| CPU data through transceivers + DIR/OE | 34 |
| CPU address A2-A31 | 30 |
| BE0-BE3 | 4 |
| ADS, W/R, D/C, M/IO, LOCK, HLDA | 6 |
| 387 BUSY, ERROR, PEREQ, READYO | 4 |
| to CPU: READY, RESET, INTR, NMI, HOLD, NA, BUSY, ERROR, PEREQ | 9 |
| 387 reset | 1 |
| oscillator in, CLK2 out, CLK2 feedback | 3 |
| SDRAM: DQ16, A13, BA2, RAS, CAS, WE, 2x CS, CKE, CLK, 2x DQM | 40 |
| HDMI | 8 |
| microSD 4, PS/2 4, audio 1, UART 2, buttons 2, LED 1 | 14 |
| configuration flash | 6 |
| INIT, M0, M1, HSWAPEN | 4 |
| expansion header | 6 |
| **Total** | **169** |

## Sheets
Real wires inside each sheet, power symbols, and sheet pins wired on the root page.
1. root  2. cpu  3. fpu  4. bus (transceivers, CLK2 driver, pull resistors)  5. fpga  6. sdram  7. video  8. usb_jtag  9. periph  10. power

## Sockets (LCSC parts only)
Built from XFCN round-pin strips, body 2.54 mm wide and 7.0 mm high, 0.8 mm holes, arranged as a pinwheel:
- 386DX (132 pins): 12 x 11-pin MF254V-11-11-1000-H70, C2848412.
- 387DX (68 pins): 4 x 9-pin C2848410 + 4 x 8-pin C2848409, same series.
- The strips touch each other (width 2.54 +/-0.10 mm).  Plug all strips onto the chip or a dummy grid before soldering so they line up.
- Insertion force is that of a normal round-pin socket (no lever): use a PGA extraction tool.

## Sources
Pin tables in `docs/pins.json`: Intel386 DX datasheet 231630-011 (Table 1-1) and Intel387 DX datasheet 240448-005 (Table 3.2).
Maximum supply current from the same documents: 386DX 0.39 A at 33 MHz (up to 0.55 A for older chips at 25 MHz), 387DX 0.25 A at 33 MHz.

## Status 2026-12-22

Schematic drawn (10 pages), waiting for review. No PCB yet.
- ERC: 0 errors, 4 warnings (unused bidirectional pins tied to GND, intended).
- Netlist compared with `docs/pins.json` (386DX, 387DX) and `docs/fpga_pins.json` (FPGA): no differences.
- Socket footprints follow Intel's top view: column A on the right, row 1 at the top.
- The socket strips are order items only (XS1-XS3), not placed on the board.  The value field gives the number of strips per board.
- The FPGA pin order follows the symbol, not the layout.  Pins within a bank may be swapped during routing, except the configuration pins, the clock inputs (M9, P8) and the HDMI pairs.
