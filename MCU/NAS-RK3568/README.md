# NAS-RK3568

Four-bay NAS on our own RK3568 board. No ready-made modules.

**Status (2026-12-14):** schematic drawn (502 parts, ERC 0, netlist matches `tools/design.py`, every pin has a pad,
every part has an LCSC number).
The sheets were reordered by hand in KiCad: **do not rerun `tools/gen_sch.py`.**

**PCB (2026-12-14, re-placed late evening):** placed, not routed. 104 x 97 mm, 6 layers (F sig / In1 GND / In2 sig /
In3 power (VCC3V3_SYS base) / In4 GND / B sig), ENIG, two-sided (JLC double-sided assembly). `tools/place_pcb.py` moves the footprints only (schematic links kept) and
sets outline, planes, stackup and rules; `tools/owners.py` maps each passive to the IC pins it serves.
- Inductors are placed first, 1.7-4 mm from their switch pins (`tools/check_loops.py` measures it); output caps
  aim at the inductor's output pad.
- Re-placed with all 521 parts: RAM on top, left of the SoC (DDR balls are on its left). ICs on the bottom: eMMC
  (under the USB-A's back), SPI NOR U17, USB-A VBUS switch U18, PCIe clock buffer U10, 88SE9215 flash U8. USB-A ESD
  (U19/U20) and SSTX caps sit right below the USB-A pins. A script-written route attempt (307 tracks, old power
  islands) was discarded.
- Bottom: passives - all of the SoC, RAM, eMMC, 88SE9215, RTL8125BG and PCIe clock passives, plus the RK809's
  LDO / reference / I2C / divider parts. Top: regulators with inductor, SW-node and input caps (one side per
  switching loop), connectors, buttons, LEDs. Passives sit 4.8 mm (median) from their pins; SoC 4.8, RAM 4.9.
- Board size is set by the four SATA receptacles (two per edge), not by the parts.
- Caps under the BGAs will need nudging during fan-out (vias between the balls).
- 0.65 mm BGA fan-out needs 0.2 / 0.35 mm vias: a JLC surcharge (pad below 0.45 mm).
- Drives cannot plug in side by side: the right-angle receptacles face outward on two edges, so use 22-pin SATA
  extension cables, or switch to vertical receptacles on a backplane.
- Footprint fixes on the board only (lib_footprint_mismatch): U3/U9 thermal vias joined to their GND pad, J2/J7
  plastic pegs made NPTH.
- The 12 V terminal's wire-entry side is not checked.

## Parts
| Function | Part | LCSC |
|---|---|---|
| SoC | RK3568, BGA-636, 0.65 mm | C2938930 |
| RAM, 2 GB | K4U6E3S4AA-MGCL (LPDDR4X) | C2920249 |
| RAM, 4 GB | K4UBE3D4AB-MGCL (same 200-ball layout) | C5827966 |
| PMIC | RK809-5 | C2939628 |
| eMMC 8 GB | KLM8G1GETF-B041 | C499918 |
| SATA, 4 ports | 88SE9215A1 (PCIe 2.0 x1) | C713244 |
| 2.5 GbE | RTL8125BG | C3013605 |
| SPI NOR 16 MB, 1.8 V | W25Q128JWSIQ (SOIC-8 208 mil) | C7150045 |
| USB-A 3.0 receptacle | HC-USB3.0-L168-WP (THT right angle) | C7501850 |
| USB-A VBUS switch, 1 A | AP2171WG-7 | C110466 |
| ESD, USB 3 pairs / USB 2 + VBUS | TPD4E05U06DQAR / SRV05-4 | C138714 / C7420376 |
| NOR jumper: header / shunt (shunt not assembled, buy loose) | PZ254V-11-02P / 2.54 mm cap | C492401 / C100114 |

RAM option: one footprint. The 4 GB part adds CS1_a/b, CKE1_a/b and ZQ1, wired to the SoC as on ROCK 3A
(NC on the 2 GB part). Both imported footprints have identical ball positions; pads 0.28 vs 0.32 mm.

Passives and small parts (`tools/parts.py`): KiCad standard symbols and footprints, JLC basic parts in 0603 as on
our other boards (100n C14663, 10u C19702, 22u 0805 C45783, 10k C25804, LEDs C2286, beads C14709,
25 MHz crystals C9006, buttons KH-6X6X5H C2837531, headers PZ254V). 0402 only for 100n/1u at BGA balls.
Extended exceptions: 1.62k, 2.49k, 6.04k precision resistors, FXL inductors, 470u electrolytic.
Divider values use basic resistors: 5.00 V (110k/15k), 3.32 V (68k/15k), 0.948 V (3.6k/6.2k), EN 220k/47k.
SATA receptacles: XUTS-2201-042 (C7498164), 22-pin right angle; footprint from EasyEDA, not checked.

## References
| Block | Source |
|---|---|
| SoC power, DDR, clocks, IO domains, PMIC, eMMC, PCIe clock | Radxa ROCK 3A schematic V1.31, pages 4-7, 9-11, 15, 17, 21, 23, 25 |
| SATA controller | Marvell 88SE9215 datasheet MV-S108451-U0 Rev. D, Figure 4-1 |
| 2.5 GbE | RTL8125BG datasheet Rev 1.5 (pinout; public mirror) |
| 5 V and 3.3 V regulators | TI TPS56637 datasheet, Figure 17 |

## Design
- 12 V in: 12 A fuse, P-FET reverse protection, TVS. Drives' 12 V is direct.
- TPS56637 x2: 5 V (drives, CPU buck) and 3.3 V. SYR827: CPU core. RK809: other SoC rails.
- SY8089 x3: 0.6 V (LPDDR4X), 1.0 V (88SE9215), 0.95 V (RTL8125BG). AP2112: 1.8 V for the RAM.
- 88SE9215 on PCIe3 x1 lane 0, 100 MHz from PI6C557-03. RTL8125BG on the PCIe2 x1 port, clocked by the SoC.
- Four 22-pin SATA receptacles (XUTS-2201-042): drives plug into the board.
- USB-C for flashing, 3-pin UART, power/reset/recovery/maskrom buttons, 12 V fan header.
- Boot: eMMC, plus a 16 MB 1.8 V SPI NOR (U17) behind jumper JP1 in its chip select. JP1 fitted: the BootROM sees
  the NOR first and boots from it. JP1 open: NOR CS# held high (R95), boot as before (eMMC, then USB maskrom), which
  is also the recovery path for a bad NOR image. FSPI_D2 is the EMMC_RSTn ball, so the NOR runs 1/2-bit (D0, D1,
  CLK, CS0; WP#/HOLD# pulled up). To flash it: maskrom with JP1 open, fit JP1, `rkdeveloptool` to SPI NOR.
- USB-C (J7) is only for flashing (OTG0, USB 2). USB-A 3.0 (J10) is the host port for a stick: USB3_HOST1 (USB 2 on
  P24/P25, SuperSpeed on MULTI_PHY1), 100n 0402 coupling caps on SSTX, ESD at the connector, VBUS from +5V
  through AP2171 (always on, FLG unused). Device tree: MULTI_PHY1 as USB3, fixed 5 V regulator for VBUS.
- Added 2026-12-14 by `tools/add_nor_usb.py` into the hand-tidied sheets (boot: new block on the right;
  soc_unused: ten balls got labels instead of no-connect flags). Do not run it again.
- HDMI output (sheet `hdmi`, added 2026-12-15 by `tools/add_hdmi.py`, one-shot, do not run again): SoC HDMI 2.0 TX
  after ROCK 3A V1.31 p.19. J11 Amphenol 10029449-111RLF, TMDS pairs straight to the connector (100 R diff, no
  series parts) through 2x TPD4E05U06 flow-through ESD; HPD 100k pull-down + 1k into HDMI_TX_HPDIN; +5V via B5819WS
  (D8) + 1u; DDC on GPIO4_C7/D0 (VCCIO7 = 3.3 V) through BSS138 shifters (Q2/Q3), 2k to HDMI 5 V, 4.7k to 3.3 V;
  SRV05-4 on HPD/SCL/SDA. CEC and utility pin open. Differences from ROCK 3A: BSS138 pair instead of UM3204H,
  TPD4E05U06/SRV05-4 instead of ESD5344D/BTR04G02. Device tree: enable vop + hdmi + hdmi_in_vp0, pinctrl hdmitx_scl/sda.
- No camera, display panel, audio or Wi-Fi.

## Check before ordering
- HDMI: HPD reaches HDMI_TX_HPDIN through 1k only, as on ROCK 3A (ball's 5 V tolerance not in the datasheet).
  HDMI 5 V has no current limit (also as ROCK 3A); a shorted cable loads +5V through D8.
- RJ45 jack (DGUK111Q340AB2A1D2): centre-tap and LED pin use not checked against its datasheet.
- RTL8125BG: pinout is from datasheet 1.5; RSET, ISOLATEB divider, GPI pull-down and crystal caps are
  customary values, not from a Realtek reference schematic.
- SYR827 replaces the reference's TCS4525 (same ball names). Needs its own device-tree entry.
- Power sequencing and current budget of the added rails (1.0, 0.95, 1.8 V) not analysed.
- Imported footprints (ICs, SATA receptacle, RJ45, inductors) not checked against datasheets.
- LCSC retail shows 0 stock today for C14663, C57112, C23350, C22939; JLC holds plenty (assembly is fine).
- eMMC C499918: only 75 in stock.
- SPI NOR boot: not checked against the RK3568 TRM whether the BootROM reads NOR in 1-bit mode (needed: D2/D3
  are not wired) and how it treats FSPI_D2 = EMMC_RSTn while probing (eMMC ignores RST_n unless enabled).
- USB-A footprint (EasyEDA, C7501850) not checked against its datasheet. NOR, AP2171 and ESD pinouts match the
  EasyEDA symbols.
- U17-U20, J10, JP1 and their passives are not on the PCB yet (Update PCB, then place).
- Routability is judged from the ball map only: 0.2/0.35 mm through vias, probably 8 layers.
- No official Rockchip hardware design guide found.
