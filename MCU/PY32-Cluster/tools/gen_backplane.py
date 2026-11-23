"""Generate Backplane/PY32Backplane.kicad_sch.

USB-C (5 V in + USB FS to the host), polyfuse, USBLC6 ESD, XC6206 3.3 V for the host, PY32F072 host MCU
(SPI1 master, 4->16 card select through 2x 74HC138, one SWDIO per slot + shared SWCLK to flash the card controllers,
shared CARD_NRST), 16 card slots (2x6 sockets).  Run check_netlist.py afterwards.
Regenerating makes new UUIDs: don't re-run after the sheet was edited in KiCad.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from design import HOST_NET, HOST_NC, SLOT

PRJ = os.path.join(TOP, "Backplane")
PROJECT = "PY32Backplane"
ROOT_UUID = "5d2e8a41-7c3b-4f0e-8a6d-2b9c1e4f7a01"
SW = "PY32Cluster:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5"


def build():
    sh = Sheet(os.path.join(PRJ, PROJECT + ".kicad_sch"), PROJECT, ROOT_UUID, [("/" + ROOT_UUID, lambda r: r)],
               paper="A2", title="PY32 cluster backplane: PY32F072 USB host + 16 card slots")
    T = sh.text
    # ---------------------------------------------------------------- USB-C power + data
    T("USB-C: 5 V in (5.1k Rd = sink) + USB FS to the host", 25.4, 40.64, 2, True)
    sh.add("J1", "Connector:USB_C_Receptacle_USB2.0_16P", 45.72, 78.74, value="USB-C",
           fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", lcsc="C165948",
           fields=((45.72, 50.8, None), (45.72, 53.34, None)))
    vb = sh.wire("J1.A4", (71.12, 63.5))
    sh.power("VBUS", vb)
    sh.power("FLAG", (66.04, 63.5))
    sh.wire("J1.A5", (76.2, 68.58), (76.2, 71.12))
    R(sh, "R1", "5.1k", 76.2, 74.93)
    sh.power("GND", "R1.2")
    sh.wire("J1.B5", (83.82, 71.12), (83.82, 73.66))
    R(sh, "R2", "5.1k", 83.82, 77.47)
    sh.power("GND", "R2.2")
    sh.wire("J1.A7", (66.04, 76.2))
    sh.wire("J1.B7", (66.04, 78.74))
    sh.wire((66.04, 76.2), (66.04, 78.74))
    sh.label("USB_DM", (66.04, 76.2), 0)
    sh.wire("J1.A6", (63.5, 81.28))
    sh.wire("J1.B6", (63.5, 83.82))
    sh.wire((63.5, 81.28), (63.5, 83.82))
    sh.label("USB_DP", (63.5, 83.82), 0)
    sh.nc("J1.A8")
    sh.nc("J1.B8")
    sh.power("GND", "J1.A1")
    sh.wire("J1.SH", (38.1, 104.14))
    sh.power("GND", (38.1, 104.14))
    sh.power("FLAG", (33.02, 104.14))
    sh.wire((33.02, 104.14), (38.1, 104.14))

    T("ESD", 101.6, 93.98, 1.5, True)
    sh.add("U2", "Power_Protection:USBLC6-2SC6", 109.22, 106.68, value="USBLC6-2SC6", fp="Package_TO_SOT_SMD:SOT-23-6",
           lcsc="C2827654", fields=((119.38, 99.06, "left"), (119.38, 101.6, "left")))
    for num, net in (("1", "USB_DM"), ("6", "USB_DM"), ("3", "USB_DP"), ("4", "USB_DP"), ("5", "VBUS"), ("2", "GND")):
        pin_net(sh, "U2", num, net, L=2.54)

    # ---------------------------------------------------------------- 5 V rail
    T("5 V rail: 1.5 A polyfuse, feeds all 16 cards", 101.6, 48.26, 2, True)
    sh.add("F1", "Device:Polyfuse", 111.76, 55.88, rot=90, value="1.5A", fp="Fuse:Fuse_1206_3216Metric",
           lcsc="C135341", fields="T")
    a, b = sh.pin("F1", "1"), sh.pin("F1", "2")
    left, right = ("F1.1", "F1.2") if a[0] < b[0] else ("F1.2", "F1.1")
    sh.power("VBUS", sh.stub(left, -2.54, 0))
    p5 = sh.stub(right, 5.08, 0)
    sh.power("+5V", p5)
    sh.power("FLAG", (p5[0], p5[1] + 2.54))
    sh.wire(p5, (p5[0], p5[1] + 2.54))
    sh.wire(p5, (p5[0] + 22.86, p5[1]))
    for i, (rf, v) in enumerate((("C1", "22uF"), ("C2", "22uF"), ("C3", "100nF"))):
        x = p5[0] + 7.62 + 7.62 * i
        gnd_cap(sh, rf, v, x, p5[1])
    x = p5[0] + 22.86 + 7.62
    sh.wire((p5[0] + 22.86, p5[1]), (x, p5[1]))
    R(sh, "R3", "1k", x, p5[1] + 3.81)
    LED(sh, "D1", x, p5[1] + 11.43)
    sh.power("GND", "D1.1")

    # ---------------------------------------------------------------- 3.3 V for the host
    T("3.3 V (host + decoders): XC6206", 101.6, 128.27, 2, True)
    sh.add("U3", "Regulator_Linear:XC6206PxxxMR", 124.46, 146.05, value="XC6206P332MR", fp="Package_TO_SOT_SMD:SOT-23",
           lcsc="C347376", fields=((124.46, 138.43, None), (124.46, 140.97, None)))
    vi = sh.stub("U3.3", -7.62, 0)
    sh.power("+5V", vi)
    gnd_cap(sh, "C4", "1uF", vi[0], vi[1])
    sh.power("GND", "U3.1")
    vo = sh.stub("U3.2", 7.62, 0)
    sh.power("+3V3", vo)
    sh.wire(vo, (vo[0] + 30.48, vo[1]))
    for i, (rf, v) in enumerate((("C5", "10uF"), ("C6", "100nF"), ("C7", "100nF"), ("C8", "100nF"), ("C9", "1uF"))):
        gnd_cap(sh, rf, v, vo[0] + 7.62 * i, vo[1])
    T("C6-C8 at host VCC pins 24/48 + VCCA, C9 at VCCA", vo[0] - 2.54, vo[1] + 15.24, 1.0)

    # ---------------------------------------------------------------- host MCU
    T("Host PY32F072: USB FS device, SPI1 master to the cards, SWD master for the 16 card controllers", 190.5, 40.64,
      2, True)
    sh.add("U1", "PY32Cluster:PY32F072C1BT6", 228.6, 114.3, value="PY32F072C1BT6",
           fp="Package_QFP:LQFP-48_7x7mm_P0.5mm", lcsc="C22439087", fields="IC")
    for num, net in HOST_NET.items():
        if net in ("+3V3", "GND"):
            continue
        pin_net(sh, "U1", num, net, L=5.08)
    for num in HOST_NC:
        sh.nc("U1.%d" % num)
    pts = [sh.pin("U1", n) for n in (24, 48, 9)]
    y = pts[0][1] - 5.08
    for pnum, pt in zip((24, 48, 9), pts):
        sh.wire(pt, (pt[0], y))
    sh.wire((pts[0][0], y), (pts[-1][0], y))
    sh.power("+3V3", (pts[1][0], y))
    pts = [sh.pin("U1", n) for n in (23, 47, 8)]
    y = pts[0][1] + 5.08
    for pt in pts:
        sh.wire(pt, (pt[0], y))
    sh.wire((pts[0][0], y), (pts[-1][0], y))
    sh.power("GND", (pts[1][0], y))

    # ---------------------------------------------------------------- clock, reset, boot, LED, USB pull-up, debug
    T("16 MHz HSE (USB clock = PLL x3; CTC crystal-less also possible)", 25.4, 170.18, 1.5, True)
    sh.add("Y1", "Device:Crystal_GND24", 50.8, 190.5, value="16MHz", fp="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
           lcsc="C13738", fields=((50.8, 182.88, None), (50.8, 185.42, None)))
    a = sh.stub("Y1.1", -5.08, 0)
    sh.label("OSC_IN", a, 180)
    sh.wire(a, (a[0], a[1] + 2.54))
    gnd_cap(sh, "C10", "12pF", a[0], a[1] + 2.54)
    b = sh.stub("Y1.3", 5.08, 0)
    sh.label("OSC_OUT", b, 0)
    sh.wire(b, (b[0], b[1] + 2.54))
    gnd_cap(sh, "C11", "12pF", b[0], b[1] + 2.54)
    sh.power("GND", "Y1.2")

    T("Reset / BOOT0 / status LED / USB D+ pull-up", 25.4, 215.9, 1.5, True)
    sh.add("SW1", "PY32Cluster:SW_Tact_4P", 50.8, 231.14, value="RESET", fp=SW, lcsc="C318887", fields="T")
    sh.lstub("SW1.1", "NRST", dx=-5.08)
    sh.power("GND", sh.stub("SW1.3", 5.08, 0))
    vpart(sh, "C", "C12", "100nF", 38.1, 241.3, "NRST", "GND")
    sh.add("SW2", "PY32Cluster:SW_Tact_4P", 50.8, 256.54, value="BOOT0", fp=SW, lcsc="C318887", fields="T")
    sh.lstub("SW2.1", "BOOT0", dx=-5.08)
    sh.power("+3V3", sh.stub("SW2.3", 5.08, 0))
    vpart(sh, "R", "R4", "10k", 38.1, 266.7, "BOOT0", "GND")
    hpart(sh, "R", "R5", "1k", 81.28, 231.14, "HLED", None)
    p = sh.pin("R5", "2") if sh.pin("R5", "2")[0] > 81.28 else sh.pin("R5", "1")
    sh.wire(p, (p[0] + 2.54, p[1]))
    LED(sh, "D2", p[0] + 2.54, p[1] + 3.81)
    sh.power("GND", "D2.1")
    hpart(sh, "R", "R6", "1.5k", 81.28, 256.54, "USB_PU", "USB_DP")

    T("Debug: host SWD + USART1 (ROM bootloader)", 119.38, 215.9, 1.5, True)
    sh.add("J18", "Connector_Generic:Conn_01x07", 139.7, 241.3, value="DEBUG",
           fp="Connector_PinHeader_2.54mm:PinHeader_1x07_P2.54mm_Vertical", lcsc="C32713273",
           fields=((139.7, 228.6, None), (139.7, 231.14, None)))
    for num, net in ((1, "+3V3"), (2, "H_SWDIO"), (3, "H_SWCLK"), (4, "NRST"), (5, "H_TX"), (6, "H_RX"), (7, "GND")):
        pin_net(sh, "J18", num, net, L=5.08)

    # ---------------------------------------------------------------- card select decoder
    T("Card select: CS_EN# low + A3..A0 -> CSk# low (slots 0-7: U4, 8-15: U5)", 302.26, 50.8, 2, True)
    for i, rf in enumerate(("U4", "U5")):
        x, y = 330.2, 76.2 + 60.96 * i
        sh.add(rf, "74xx:74HC138", x, y, value="74HC138", fp="Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
               lcsc="C5205140", fields=((x + 5.08, y - 20.32, "left"), (x + 5.08, y - 17.78, "left")))
        nets = {1: "A0", 2: "A1", 3: "A2", 4: "CS_EN#", 5: "A3" if i == 0 else "GND", 6: "+3V3" if i == 0 else "A3",
                8: "GND"}
        outs = {15: 0, 14: 1, 13: 2, 12: 3, 11: 4, 10: 5, 9: 6, 7: 7}
        for num, net in nets.items():
            pin_net(sh, rf, num, net, L=5.08)
        for num, k in outs.items():
            pin_net(sh, rf, num, "CS%d#" % (k + 8 * i), L=5.08)
        v = sh.stub("%s.16" % rf, 0, -2.54)
        sh.power("+3V3", v)
        sh.wire(v, (v[0] + 7.62, v[1]))
        gnd_cap(sh, "C%d" % (13 + i), "100nF", v[0] + 7.62, v[1])

    # ---------------------------------------------------------------- bus conditioning
    T("Shared card bus: series R at the host, MISO pull-down, CARD_NRST pull-up", 302.26, 190.5, 1.5, True)
    hpart(sh, "R", "R7", "33R", 337.82, 203.2, "SCK_H", "SCK")
    hpart(sh, "R", "R8", "33R", 337.82, 213.36, "MOSI_H", "MOSI")
    hpart(sh, "R", "R9", "33R", 337.82, 223.52, "C_SWCLK_H", "C_SWCLK")
    vpart(sh, "R", "R10", "10k", 381.0, 210.82, "MISO", "GND")
    vpart(sh, "R", "R11", "10k", 396.24, 210.82, "+3V3", "CARD_NRST")

    # ---------------------------------------------------------------- 16 card slots
    T("Card slots 0-15 (2x6 sockets; card k = SPI CSk#, SWD C_SWDIOk)", 25.4, 297.18, 2, True)
    for k in range(16):
        r, c = divmod(k, 8)
        x, y = 45.72 + 66.04 * c, 322.58 + 45.72 * r
        rf = "J%d" % (k + 2)
        sh.add(rf, "Connector_Generic:Conn_02x06_Odd_Even", x, y, value="SLOT%d" % k,
               fp="Connector_PinSocket_2.54mm:PinSocket_2x06_P2.54mm_Vertical", lcsc="C2897407",
               fields=((x + 1.27, y - 10.16, None), (x + 1.27, y + 12.7, None)))
        for num, net in SLOT.items():
            net = {"CS#": "CS%d#" % k, "C_SWDIO": "C_SWDIO%d" % k, "C_NRST": "CARD_NRST"}.get(net, net)
            pin_net(sh, rf, num, net, L=5.08)
    write(sh)


if __name__ == "__main__":
    build()
    print("wrote backplane sheet")
