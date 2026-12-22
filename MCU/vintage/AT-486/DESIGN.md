# AT-486 - design

## Status (2026-12-22)
- **Schematic:** drawn, 10 sheets.  ERC: 0 errors, 8 warnings (7 unused transceiver inputs and SUSPEND on GND, all intended).  Netlist checked against `docs/pins.json`, `docs/fpga_pins.json` and the AT-386 circuits.
- **Board:** all parts placed on 100 x 100 mm, both sides, **not routed**, no copper areas yet.  DRC: 0 errors apart from the missing connections.  The silkscreen texts still need tidying.
- **Routing:** the automatic trials did not finish.  Best results: about 110 connections open with 6 layers, about 130 with 4.  The bottleneck is the top layer under and left of the FPGA, so extra layers alone do not solve it.  The file is set to 6 layers; 4 is unproven.
- FPGA, transceiver and SRAM pins were chosen for short wiring with this placement.  They can still be swapped while routing: FPGA I/O except clock, HDMI and configuration pins; transceiver channels (data only within U2/U3); SRAM data bits within a byte; SRAM address lines, the same way on both chips.

486DX2-66 board, third in the series after AT-286 and AT-386.  Reuses the AT-386 FPGA, SDRAM, HDMI, USB/JTAG, PS/2, microSD and config flash circuits.  Built by hand, target 100 EUR for one board.

**Sourcing rule:** all parts from LCSC except the CPU and its heatsink and fan.

**Through-hole rule:** use through-hole parts wherever they work electrically and do not cost much more.  See Through-hole parts.

## What changes from the AT-386
| Item | AT-386 | AT-486 |
|---|---|---|
| CPU | 386DX, PGA-132 | A80486DX2-66, PGA-168, **5 V version** |
| Coprocessor | 387DX + socket | none, FPU is in the CPU |
| CPU clock driver | MC74ACT125 at 5 V | none: CLK needs only 2.0 V high, driven by the FPGA through a series resistor |
| Bus | CLK2, non-burst | 1x clock, 16-byte burst line fills (BRDY#, BLAST#), cache control (KEN#, FLUSH#) |
| L2 cache | none | 256 KB, two 3.3 V SRAMs |
| 5 V supply | USB-C through a 2 A PTC | USB-C PD at 9 V and two LM2596T converters, see Power |
| Cooling | none | heatsink and fan required |

## Blocks
| Block | Part | Notes |
|---|---|---|
| CPU | A80486DX2-66, socketed | start at 25 MHz bus (50 MHz core), then 33 MHz (66 MHz core) |
| Bus transceivers | 5 x 74LVC16245A (C548160) | 2 for D0-D31, 3 for address and status (41 of 48 channels used) |
| FPGA | XC6SLX16-2FTG256C (C39313) | bus control, SDRAM controller, AT chipset, video |
| RAM | 2 x W9825G6KH-6 (C62246), 64 MB | 16-bit bus as on the AT-386 |
| L2 cache | 2 x CY7C1041GN30-10ZSXI (C511134) | on the FPGA side of the transceivers, see L2 cache |
| BIOS | in the configuration flash W25Q32JV (C179173) | copied to SDRAM before the CPU leaves reset |

The SDRAM sits behind the FPGA, so disk and video transfers never need the CPU bus.  HOLD is tied low; AHOLD, BOFF# and EADS# stay inactive.  After writing RAM behind the CPU's back, the gateware must pulse FLUSH# or keep that range uncached with KEN#.

A 32-bit SDRAM bus would need 17 more pins, more than are free.  Not needed: 16 bits at 133 MHz give 266 MB/s peak, against 132 MB/s peak for the CPU bus at 33 MHz and about 37 MB/s for 640x480 16-bit video.

## FPGA I/O budget (XC6SLX16-FTG256: 186)
| Group | Pins |
|---|---|
| CPU data through transceivers + DIR/OE | 34 |
| CPU address A2-A31 | 30 |
| BE0-BE3 | 4 |
| ADS, M/IO, D/C, W/R, LOCK, BLAST, FERR | 7 |
| to CPU: RDY, BRDY, KEN, FLUSH, A20M, IGNNE, INTR, NMI, RESET | 9 |
| L2 cache: A2, A3, OE, CE, WE, 4 byte enables | 9 |
| oscillator in, CPU CLK out, CLK feedback | 3 |
| SDRAM | 40 |
| HDMI | 8 |
| microSD 4, PS/2 4, audio 1, UART 2, buttons 2, LED 1 | 14 |
| configuration flash | 6 |
| INIT, M0, M1, HSWAPEN | 4 |
| expansion header | 6 |
| **Total** | **174** (12 free) |

## L2 cache
256 KB, direct mapped, 16-byte lines, on the 3.3 V side of the bus transceivers.
- Chips: 2 x CY7C1041GN30-10ZSXI, 256K x 16, 3.3 V, 10 ns, TSOP-II-44, $4.41 each.  LCSC on 2026-12-22: C511134 68 in stock, C462529 (same chip on tape) 130.
- Data on FD0-FD31, address on FA4-FA19, both shared with the FPGA, so no extra pins for them.  The FPGA drives A2 and A3 (burst order), OE, CE, WE and four byte enables.
- The chips hold 1 MB, but only 256 KB is used because of the tags in FPGA block RAM: 16384 lines x 9 bits (8 tag bits for 64 MB, 1 valid bit) = 8 of 32 blocks.
- Target 2-1-1-1 line fills at 33 MHz.  Burst budget: 30 ns - 6 ns FPGA output (estimate) - 10 ns SRAM - 4.5 ns transceiver (check in datasheet) - 5 ns CPU setup = 4.5 ns left, before board delay.
- Only one of FPGA, SRAM and transceivers may drive FD0-FD31 at a time.
- The board must work with the chips not fitted: bring it up without L2 first.
- **No through-hole version:** the 5 V DIP and TSOP cache chips checked at LCSC (71256SA20TPGI, IS61C6416AL-12TLI, IS61C25616AL-10TLI) had zero stock, and buying elsewhere is ruled out.

Also planned in gateware: write buffer, open SDRAM rows, interleaved SDRAM bursts (same order as the 486).

## Through-hole parts
| Function | Through-hole part | LCSC (2026-12-22) |
|---|---|---|
| 5 V and 3.3 V converters | 2 x LM2596T-ADJ, TO-220-5 | C194355, 768 in stock, $0.78 |
| Converter inductors, diodes | 33 uH 3 A standing toroid; 1N5822 | C22358455 (400 in stock); C2476 |
| Input lockout | NPN 2N2222A TO-92, zener BZX55C6V2; the P-channel MOSFET is SMD (AO3401A, C15127), no TO-220 one found | C358533; C2514 (only 50 in stock) |
| 10k pull resistors | SIP-9 networks A09-103JP | C8692, 25800 in stock, $0.13 |
| 2k pull resistors | SIP-9 network A09-202JP | C84206, only 55 in stock |
| Single resistors | none, SMD 0603: no usable axial values found at LCSC | - |
| Bulk capacitors | radial electrolytic, 470 uF 16 V and 100 uF 16 V | C109066, C108735 |
| CPU decoupling | 100 nF disc, three of them in the open middle of the socket | C2836428 |
| 8 MHz crystal | HC-49S | C21263 |
| LEDs, buttons | 3 mm red LED, 6 x 6 mm button | C2895470, C393938 |

Stays SMD, with the reason:
- L2 cache: see L2 cache.
- USB-PD chip: only made as SMD.
- FPGA, SDRAM, CH347F, 74LVC16245A, USBLC6: no DIP version, or far too large (ten DIP-20 transceivers instead of five small ones).
- Decoupling of FPGA, SDRAM and cache: through-hole leads add too much inductance.
- Config flash: the only DIP-8 version found (W25Q64JVDAIQ) had no stock.
- 25 MHz oscillator: no 3.3 V DIP version found.
- BSS138 level shifters: the usual through-hole 2N7000 does not switch reliably from 3.3 V.
- 1.2 V converter SY8089A1AAC: a linear regulator from 5 V would waste about three quarters of the power.
- HDMI, microSD and USB-C as on the AT-386.

## CPU interface rules
- **Internal pull-ups:** BRDY#, KEN#, FLUSH#, A20M# and IGNNE# are pulled up to 5 V inside the CPU (up to 0.4 mA).  Whenever the FPGA pin is Hi-Z, for example before configuration, it would be pulled above 3.3 V.  Fit 2k from each to +3V3 (one SIP-9 network, A09-202JP, C84206), which holds the pin at about 3.6 V.  Spartan-6 limits seen in DS162 search excerpts: 4.0 V recommended, 4.1 V absolute maximum.  Confirm in the current DS162.
- RESET gets a pull-up so the CPU stays in reset until the FPGA is configured.  Cold reset: at least 1 ms after VCC and CLK are stable; warm reset: at least 15 clocks.
- Not used: BS8#, BS16#, EADS#, BOFF# (pulled up inside the CPU), AHOLD (pulled down inside).
- DP0-DP3 need pull-ups.  C11 gets 10k to 5 V.
- Pins S4, C13 and all INC pins stay open.  C10, G15, B10, C12 also stay open: they are SRESET, STPCLK#, SMI#, SMIACT# on later DX2 chips and no-connect or reserved on the 1992 ones, so both fit.
- Timing at 33 MHz (30 ns): outputs valid within 16 ns, BLAST# 20 ns, inputs need 5 ns setup and 3 ns hold.  Transceiver and FPGA delays have to fit in the rest.
- CLK must not vary by more than 250 ps between adjacent cycles.  The 25 MHz oscillator can be passed through for the first tests; 33 MHz comes from an FPGA PLL whose jitter must be checked against this limit.

## Power
- CPU: 1.2 A maximum at 66 MHz (0.95 A at 50 MHz), 5 V +/-0.25 V.  That is 6 W.
- 5 V rail: about 1.6 A worst case (CPU 1.2 A; 1.2 V converter, fan and PS/2 estimated at 0.4 A).
- 3.3 V rail: about 0.8 A (estimate), including 0.09 A for the cache.
- **Input:** a USB-C connector for power only (TYPE-C-31-M-12, C165948) with HUSB238_002DD (C7471904, 17696 in stock, $0.59) asking for 9 V / 2 A: VSET 6.04k, ISET 10k + 470 in series (10.5k is not stocked).  About 14 W, or 1.6 A at 9 V.  Needs a USB-PD charger with 9 V at 2 A or more; a 20 W phone charger is normally enough.
- **Lockout:** with a charger or PC port that has no 9 V, the HUSB238 falls back to 5 V, and its GATE output is on from the start by default.  So GATE is not used.  A P-channel MOSFET connects the converters only above about 7 V (zener and NPN), switched on slowly to limit the inrush into the bulk capacitors.  An LED shows that 9 V is present.
- 5.1 V and 3.3 V: one LM2596T-ADJ each, directly from the 9 V.  Small heatsinks.
- 1.2 V: SY8089A1AAC from the 5 V rail, as on the AT-386.
- The second USB-C is for JTAG and UART only and must not feed the 5 V rail.
- Cooling: with a heatsink but no airflow the limit is 19 C ambient at 66 MHz, with a light airflow (1 m/s) it is 48 C.  So a fan is needed; add a 2-pin 5 V fan header.

## Socket (LCSC parts only)
168 pins on a 17 x 17 grid, three rows deep.  Arranged as a pinwheel of four 3 x 14 blocks = 12 rows of 14 pins.  No 1x14 strip of this series was found, so each row is one 12-pin and one 2-pin strip:
- 12 x MF254V-11-12-1000-H70 (C2848413)
- 12 x MF254V-11-02-1000-H70 (C2848403)

Same series, height and hole size as the AT-386 socket.  Plug all strips onto the chip or a dummy grid before soldering.  There is no lever, so use a PGA extraction tool.  A 169-pin upgrade chip (DX2ODP) has an extra key pin at E5 and does not fit.

## PCB
Target 100 x 100 mm and 4 layers for cost; the AT-386 needed 6 layers.  The through-hole parts take much more area and block routing on every layer, so both targets are at risk.  The placement fits; for routing see Status.

## Cost for one board (EUR)
FPGA, SDRAM, sockets and other parts with an LCSC number above use live LCSC prices from 2026-12-22.  The rest are estimates.

| Item | Low | High |
|---|---|---|
| CPU, used, with shipping | 15 | 27 |
| FPGA | 7 | 8 |
| SDRAM, 2 pieces | 9 | 10 |
| Transceivers, flash, CH347F, small chips | 8 | 10 |
| Power input and converters | 6 | 9 |
| CPU socket strips | 5 | 6 |
| Connectors, passives | 10 | 15 |
| Heatsink and fan | 5 | 8 |
| 5 PCBs | 10 | 25 |
| Shipping and import VAT | 12 | 15 |
| **Total without L2** | **87** | **133** |
| L2: 2 chips | 8 | 9 |
| **Total with L2** | **95** | **142** |

Not included: USB-PD charger.  To stay under 100, start without L2 and add it later.

## Sheets
Real wires inside each sheet, power symbols, and sheet pins wired on the root page.
1. root  2. cpu  3. bus (transceivers, pull resistors)  4. fpga  5. sdram  6. video  7. usb_jtag  8. periph  9. power  10. cache

## Decisions
Decided on 2026-12-22: two USB-C ports, one for USB-PD power and one for JTAG and UART (a single shared port was considered and dropped); no barrel jack; cache chips only from LCSC; through-hole parts where they fit.

## Sources
- Pin table `docs/pins.json` and all CPU limits: Embedded IntelDX2 datasheet 272770-002, tables 7, 20-22 and 28 (5 V PGA version).
- 1992 pin differences and key pin: Intel486 DX2 data book 241245-002.
- Cache: Cypress CY7C1041GN datasheet.  USB-PD: Hynetek HUSB238 datasheet.
- Compare: M8SBC-486, an open-source 486 board with an FPGA chipset, https://github.com/maniekx86/M8SBC-486
