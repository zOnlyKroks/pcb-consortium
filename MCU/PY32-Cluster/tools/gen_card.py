"""Generate Card/PY32Card.kicad_sch (root) + Card/node.kicad_sch (one PY32F002B node, instantiated 16 times).

Card = 16 PY32F002B nodes in a 4x4 torus (N/E/S/W GPIO links, wrap-around at the edges), one PY32F030 card controller
(SWD master for all 16 nodes, I2C master, SPI slave to the backplane), XC6206 3.3 V LDO, 74LVC1G125 MISO buffer
(tri-stated while the card is not selected), 2x6 right-angle header.  Run check_netlist.py afterwards.
Regenerating makes new UUIDs: don't re-run after the sheets were edited in KiCad.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from design import NODE_NET, NODE_NC, CTRL_NET, SLOT

PRJ = os.path.join(TOP, "Card")
PROJECT = "PY32Card"
ROOT_UUID = "3f0b6c2e-1a7d-4c55-9e20-5b8a7d4c1e01"
NODE_FILE_UUID = "3f0b6c2e-1a7d-4c55-9e20-5b8a7d4c1e02"
SHEET_UUIDS = ["3f0b6c2e-1a7d-4c55-9e20-5b8a7d4c2%03d" % k for k in range(16)]

BW, BH = 25.4, 22.86                       # node sheet block
COLP, ROWP = 60.96, 43.18                  # block pitch
GX, GY = 40.64, 35.56                      # top-left block
LEFT_PINS = [("W", 2.54), ("SDA", 7.62), ("SCL", 10.16), ("SWCLK", 12.7), ("SWDIO", 15.24), ("NRST", 17.78),
             ("SYNC", 20.32)]
ROOT_BUS = {"SDA": "SDA", "SCL": "SCL", "SWCLK": "N_SWCLK", "NRST": "N_NRST", "SYNC": "SYNC"}


def node_refmap(k):
    def f(ref):
        if ref.startswith("#PWR"):
            return "#PWR%02d%s" % (k + 1, ref[4:])
        return ref.rstrip("0123456789") + str(k + 1)
    return f


def node_sheet():
    paths = [("/%s/%s" % (ROOT_UUID, SHEET_UUIDS[k]), node_refmap(k)) for k in range(16)]
    sh = Sheet(os.path.join(PRJ, "node.kicad_sch"), PROJECT, NODE_FILE_UUID, paths, paper="A4",
               title="PY32F002B node (x16)")
    sh.text("One cluster node: PY32F002B, SWD from the card controller, shared I2C / SYNC / NRST,", 25.4, 30.48)
    sh.text("N/E/S/W = GPIO links to the 4 torus neighbours, LED on PA5 (TIM1_CH1 / TIM14_CH1 PWM).", 25.4, 33.02)
    sh.text("PC0 must stay NRST (option byte default) - the line is shared by all 16 nodes.", 25.4, 35.56)
    U = sh.add("U0", "PY32Cluster:PY32F002BF15U6", 127.0, 99.06, value="PY32F002BF15U6TR",
               fp="Package_DFN_QFN:QFN-20-1EP_3x3mm_P0.4mm_EP1.65x1.65mm", lcsc="C7469099", fields="IC")
    for num, net in NODE_NET.items():
        if net in ("+3V3", "GND", "LED"):
            continue
        ux, _ = direction(sh, "U0", num)
        end = sh.stub("U0.%d" % num, ux * 5.08, 0)
        sh.hlabel(net, end, 0 if ux > 0 else 180)
    for num in NODE_NC:
        sh.nc("U0.%d" % num)
    # supply + decoupling
    top = sh.stub("U0.6", 0, -5.08)
    sh.power("+3V3", top)
    sh.wire(top, (top[0] + 7.62, top[1]))
    gnd_cap(sh, "C0", "100nF", top[0] + 7.62, top[1])
    a, b = sh.pin("U0", 4), sh.pin("U0", 21)
    sh.wire("U0.4", (a[0], a[1] + 2.54), (b[0], b[1] + 2.54), "U0.21")
    sh.power("GND", (r2((a[0] + b[0]) / 2), a[1] + 2.54))
    # LED
    p = sh.pin("U0", 18)
    sh.wire("U0.18", (p[0] + 5.08, p[1]))
    R(sh, "R0", "1k", p[0] + 8.89, p[1], rot=90, fields="T")
    sh.wire("R0.1" if sh.pin("R0", "1")[0] > p[0] + 6 else "R0.2", (p[0] + 15.24, p[1]))
    LED(sh, "D0", p[0] + 15.24, p[1] + 3.81)
    sh.power("GND", "D0.1")
    write(sh)


def root_sheet():
    sh = Sheet(os.path.join(PRJ, PROJECT + ".kicad_sch"), PROJECT, ROOT_UUID, [("/" + ROOT_UUID, lambda r: r)],
               paper="A3", title="PY32 cluster card: 16 x PY32F002B + PY32F030 controller")
    T = sh.text
    T("16 nodes, 4x4 torus (node k = row k/4, column k%4; edges wrap around)", 40.64, 25.4, 2, True)
    blocks = {}
    for k in range(16):
        r, c = divmod(k, 4)
        x, y = GX + c * COLP, GY + r * ROWP
        pins = [(n, "L", o) for n, o in LEFT_PINS] + [("E", "R", 2.54), ("N", "T", 12.7), ("S", "B", 12.7)]
        blocks[k] = sh.block("Node%d" % k, "node.kicad_sch", x, y, BW, BH, pins, page=str(k + 2),
                             sheet_uuid=SHEET_UUIDS[k])
        for n, o in LEFT_PINS[1:]:
            net = "SWDIO%d" % k if n == "SWDIO" else ROOT_BUS[n]
            sh.lstub("Node%d.%s" % (k, n), net, dx=-2.54)
    for k in range(16):
        r, c = divmod(k, 4)
        if c < 3:
            sh.wire("Node%d.E" % k, "Node%d.W" % (k + 1))
        else:
            sh.lstub("Node%d.E" % k, "WRAP_EW%d" % r, dx=2.54)
            sh.lstub("Node%d.W" % (k - 3), "WRAP_EW%d" % r, dx=-2.54)
        if r < 3:
            sh.wire("Node%d.S" % k, "Node%d.N" % (k + 4))
        else:
            sh.lstub("Node%d.S" % k, "WRAP_NS%d" % c, dy=2.54)
            sh.lstub("Node%d.N" % c, "WRAP_NS%d" % c, dy=-2.54)

    # ---------------------------------------------------------------- card controller
    T("Card controller PY32F030: SWD master for the 16 nodes, I2C master, SPI slave", 290.0, 66.04, 2, True)
    T("SPI1 slave (PA4-7) to the backplane, own SWD + NRST from the host", 290.0, 70.0)
    sh.add("U17", "PY32Cluster:PY32F030K28U6", 345.44, 109.22, value="PY32F030K28U6TR",
           fp="Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm", lcsc="C3018718", fields="IC")
    for num, net in CTRL_NET.items():
        if num in (1, 16, 33, 15, 31):
            continue
        pin_net(sh, "U17", num, net, L=5.08)
    top = sh.stub("U17.1", 0, -5.08)
    sh.power("+3V3", top)
    sh.wire(top, (top[0] + 7.62, top[1]))
    gnd_cap(sh, "C17", "100nF", top[0] + 7.62, top[1])
    a, b = sh.pin("U17", 16), sh.pin("U17", 33)
    sh.wire("U17.16", (a[0], a[1] + 2.54), (b[0], b[1] + 2.54), "U17.33")
    sh.power("GND", (r2((a[0] + b[0]) / 2), a[1] + 2.54))
    # status LED on PB1
    p = sh.pin("U17", 15)
    R(sh, "R17", "1k", p[0] - 8.89, p[1], rot=90, fields="T")
    sh.wire("U17.15", (p[0] - 5.08, p[1]))
    sh.wire((p[0] - 12.7, p[1]), (p[0] - 15.24, p[1]))
    LED(sh, "D17", p[0] - 15.24, p[1] + 3.81, fields="L")
    sh.power("GND", "D17.1")
    # BOOT0 pull-down (boot from main flash)
    p = sh.pin("U17", 31)
    sh.wire("U17.31", (p[0] - 5.08, p[1]))
    R(sh, "R18", "10k", p[0] - 5.08, p[1] + 3.81, fields="L")
    sh.power("GND", "R18.2")

    # ---------------------------------------------------------------- I2C pull-ups
    T("I2C pull-ups (16 nodes + controller)", 290.0, 160.02, 1.5, True)
    for i, (ref, net) in enumerate((("R19", "SCL"), ("R20", "SDA"))):
        x = 295.91 + 10.16 * i
        R(sh, ref, "2.2k", x, 172.72)
        sh.power("+3V3", "%s.1" % ref)
        sh.lstub("%s.2" % ref, net, dy=2.54)

    # ---------------------------------------------------------------- slot connector
    T("Backplane connector (2x6 right-angle header)", 30.48, 210.82, 2, True)
    T("pins k and 13-k swap if the card is turned round: power still lands on power", 30.48, 215.0)
    sh.add("J1", "Connector_Generic:Conn_02x06_Odd_Even", 60.96, 241.3, value="SLOT",
           fp="Connector_PinHeader_2.54mm:PinHeader_2x06_P2.54mm_Horizontal", lcsc="C60565",
           fields=((60.96, 228.6, None), (60.96, 231.14, None)))
    for num, net in SLOT.items():
        pin_net(sh, "J1", num, net, L=7.62)
    sh.power("FLAG", (45.72, 226.06))
    sh.wire((45.72, 226.06), (45.72, 228.6))
    # PWR_FLAGs: the card is fed through the header (passive pins)
    sh.power("+5V", (45.72, 228.6))
    sh.power("FLAG", (40.64, 262.89))
    sh.power("GND", (40.64, 262.89))

    # ---------------------------------------------------------------- 3.3 V LDO
    T("3.3 V: XC6206 (~45 mA per card)", 109.22, 210.82, 2, True)
    sh.add("U18", "Regulator_Linear:XC6206PxxxMR", 127.0, 233.68, value="XC6206P332MR",
           fp="Package_TO_SOT_SMD:SOT-23", lcsc="C347376", fields=((127.0, 226.06, None), (127.0, 228.6, None)))
    vi = sh.stub("U18.3", -7.62, 0)
    sh.power("+5V", vi)
    sh.wire(vi, (vi[0], vi[1] + 2.54))
    C(sh, "C18", "1uF", vi[0], vi[1] + 6.35)
    sh.power("GND", "C18.2")
    sh.power("GND", "U18.1")
    vo = sh.stub("U18.2", 7.62, 0)
    sh.power("+3V3", vo)
    sh.wire(vo, (vo[0] + 7.62, vo[1]))
    sh.wire(vo, (vo[0], vo[1] + 2.54))
    C(sh, "C19", "10uF", vo[0], vo[1] + 6.35)
    sh.power("GND", "C19.2")
    sh.wire((vo[0] + 7.62, vo[1]), (vo[0] + 7.62, vo[1] + 2.54))
    C(sh, "C20", "10uF", vo[0] + 7.62, vo[1] + 6.35)
    sh.power("GND", "C20.2")

    # ---------------------------------------------------------------- MISO buffer
    T("MISO driven only while this card's CS# is low", 190.5, 210.82, 2, True)
    sh.add("U19", "74xGxx:74LVC1G125", 215.9, 241.3, value="74LVC1G125", fp="Package_TO_SOT_SMD:SOT-23-5",
           lcsc="C52140413", fields=((228.6, 228.6, "left"), (228.6, 231.14, "left")))
    sh.lstub("U19.2", "MISO_C", dx=-5.08)
    sh.lstub("U19.4", "MISO", dx=5.08)
    sh.lstub("U19.1", "CS#", dy=-7.62)
    v = sh.stub("U19.5", 0, -5.08)
    sh.power("+3V3", v)
    sh.wire(v, (v[0] - 7.62, v[1]))
    gnd_cap(sh, "C21", "100nF", v[0] - 7.62, v[1])
    sh.power("GND", "U19.3")
    write(sh)


if __name__ == "__main__":
    node_sheet()
    root_sheet()
    print("wrote card sheets")
