"""Generate WK4.kicad_sch (A2, explicit coordinates, real wires, power symbols; labels only for cross-block signals).
All coordinates are in 1.27 mm grid units (u()).  RF values live in rf_design.py (AN648 + RFM01U7P datasheet)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schgen
from schgen import *
import rf_design as RFD

G = 1.27
def u(n):
    return round(n * G, 3)

R_FP, C_FP, L_FP = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric", "Inductor_SMD:L_0603_1608Metric"
C8_FP = "Capacitor_SMD:C_0805_2012Metric"
# value -> LCSC part (stock + price checked 2026-11-16 with lcsc_find.py)
LCSC = {
    ("R", "2.2k"): "C325591", ("R", "2.7k"): "C325595", ("R", "51"): "C269718", ("R", "5.1k"): "C23186",
    ("R", "10k"): "C25804", ("R", "680"): "C23228", ("R", "1k"): "C21190", ("R", "100k"): "C2073721",
    ("C", "2.2p"): "C20069344", ("C", "3.9p"): "C54824741", ("C", "6.8p"): "C48642907", ("C", "7.5p"): "C53424",
    ("C", "8.2p"): "C1685", ("C", "9.1p"): "C513588", ("C", "10p"): "C48579250", ("C", "12p"): "C48579254",
    ("C", "13p"): "C519488", ("C", "18p"): "C18220909", ("C", "27p"): "C42371680", ("C", "100p"): "C41361113",
    ("C", "1n"): "C53084516", ("C", "10n"): "C48579278", ("C", "100n"): "C49678", ("C", "1u"): "C15849",
    ("C", "10u"): "C19702", ("C", "22u"): "C45783", ("C", "47u"): "C6119970",
    ("L", "6.8n"): "C86136", ("L", "18n"): "C48886690", ("L", "22n"): "C560049", ("L", "24n"): "C701183",
    ("L", "27n"): "C412037", ("L", "30n"): "C54952006", ("L", "51n"): "C162648", ("L", "56n"): "C48886687",
    ("L", "100n"): "C394965", ("L", "220n"): "C525691", ("L", "270n"): "C18221242",
    ("FB", "600R"): "C304319",
    ("R", "8.2k"): "C25981", ("C", "10u/25V"): "C669099",
}
CFP = {"100n": C8_FP, "22u": C8_FP, "47u": "Capacitor_SMD:C_1206_3216Metric", "10u/25V": C8_FP}

sh = Sheet()
T = sh.text
_n = {}


def nxt(p):
    _n[p] = _n.get(p, 0) + 1
    return "%s%d" % (p, _n[p])


def part(kind, val, x, y, rot=0, fields="R", ref=None):
    """Two-terminal passive; (x, y) is the centre.  rot 0: pin1 top / pin2 bottom.  rot 90: pin1 left / pin2 right."""
    pre = {"R": "R", "C": "C", "L": "L", "FB": "FB"}[kind]
    ref = ref or nxt(pre)
    lib = {"R": "Device:R", "C": "Device:C", "L": "Device:L", "FB": "Device:FerriteBead"}[kind]
    fp = {"R": R_FP, "C": CFP.get(val, C_FP), "L": L_FP, "FB": R_FP.replace("Resistor", "Inductor").replace("R_0603", "L_0603")}[kind]
    sh.add(ref, lib, x, y, rot, value=val, fp=fp, lcsc=LCSC[(kind, val)], fields=fields)
    return ref


def shunt(kind, val, x, y, gnd=True, up=False):
    """Vertical part hanging from (x, y) (pin1 there).  Returns ref; bottom pin goes to GND."""
    ref = part(kind, val, x, y + 3.81, 0)
    if gnd:
        sh.power("GND", ref + ".2")
    return ref


def vrail(kind, val, x, y, rail):
    """Vertical part with pin1 at the rail symbol (above) and pin2 at (x,y)."""
    ref = part(kind, val, x, y - 3.81, 0)
    sh.power(rail, ref + ".1")
    return ref


ROWS = {}


class Row:
    """Horizontal signal row: series parts left->right (dir=+1) or right->left (dir=-1)."""
    def __init__(self, x, y, d=1, tag=None):
        self.x, self.y, self.d = x, y, d
        self.nodes = {}
        self.refs = []                  # [('s'|'p', ref)] in drawing order (used by make_pcb.py)
        if tag:
            ROWS[tag] = self

    def series(self, kind, val, name=None, gap=4):
        a = self.x
        b = a + self.d * u(gap)
        sh.wire((a, self.y), (b, self.y))
        cx = b + self.d * 3.81
        ref = part(kind, val, cx, self.y, 90, fields="T")
        self.x = cx + self.d * 3.81
        self.refs.append(("s", ref))
        if name:
            self.nodes[name] = (self.x, self.y)
        return ref

    def shunt(self, kind, val, name=None):
        ref = shunt(kind, val, self.x, self.y)
        self.refs.append(("p", ref))
        return ref


def build():
    # ============================================================ USB-C + power
    T("USB-C: 5 V from a powerbank (CC 5.1k = sink) + native USB for flashing the ESP32-S3", u(10), u(12), 2, True)
    J1X, J1Y = u(32), u(55)
    sh.add("J1", "Connector:USB_C_Receptacle_USB2.0_16P", J1X, J1Y, value="USB-C",
           fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", lcsc="C165948",
           fields=((J1X, J1Y - 22, None), (J1X, J1Y - 19, None)))
    # VBUS (A4/A9/B4/B9 are the same point), CC, D+/D-
    vb = sh.pin("J1", "A4")
    sh.wire("J1.A4", (vb[0] + u(4), vb[1]))
    sh.power("VBUS", (vb[0] + u(4), vb[1]), 0)
    sh.power("FLAG", (vb[0] + u(2), vb[1]))
    cc1 = sh.pin("J1", "A5")
    sh.wire("J1.A5", (cc1[0] + u(4), cc1[1]))
    ref = part("R", "5.1k", cc1[0] + u(4), cc1[1] + 3.81, 0)
    sh.wire((cc1[0] + u(4), cc1[1]), (cc1[0] + u(4), cc1[1]))
    sh.power("GND", ref + ".2")
    cc2 = sh.pin("J1", "B5")
    sh.wire("J1.B5", (cc2[0] + u(8), cc2[1]))
    ref = part("R", "5.1k", cc2[0] + u(8), cc2[1] + 3.81, 0)
    sh.power("GND", ref + ".2")
    for a, b, net in (("A7", "B7", "USB_DN"), ("A6", "B6", "USB_DP")):
        pa, pb = sh.pin("J1", a), sh.pin("J1", b)
        sh.wire(pa, (pa[0] + u(3), pa[1]), (pa[0] + u(3), pb[1]), pb)
        sh.label(net, (pa[0] + u(3), (pa[1] + pb[1]) / 2 if False else pb[1]), 0)
    sh.nc("J1.A8"); sh.nc("J1.B8")
    sh.power("GND", "J1.A1")
    sh.power("GND", "J1.SH")

    # 5 V rail -> bulk, LDO
    X0 = u(90)
    Y5 = vb[1]
    sh.wire((vb[0] + u(4), vb[1]), (X0 + u(40), Y5))
    sh.power("VBUS", (X0 + u(40), Y5))
    ref = part("C", "22u", X0, Y5 + 3.81, 0)
    sh.wire((X0, Y5), (X0, Y5))
    sh.power("GND", ref + ".2")
    sh.power("FLAG", ref + ".2")
    ref = part("C", "10u", X0 + u(6), Y5 + 3.81, 0)
    sh.power("GND", ref + ".2")
    # 3.3 V LDO (digital): AP2112K-3.3
    T("3.3 V (digital): AP2112K-3.3, 600 mA", u(75), u(22), 1.27)
    sh.add("U1", "Regulator_Linear:AP2112K-3.3", u(125), u(42), value="AP2112K-3.3",
           fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C23380830", fields="IC")
    sh.wire("U1.1", (sh.pin("U1", "1")[0] - u(6), sh.pin("U1", "1")[1]), (sh.pin("U1", "1")[0] - u(6), Y5 - 0.0))
    sh.wire((X0 + u(40), Y5), (sh.pin("U1", "1")[0] - u(6), Y5))
    sh.wire("U1.3", (sh.pin("U1", "1")[0] - u(6), sh.pin("U1", "3")[1]))
    sh.power("GND", "U1.2")
    sh.nc("U1.4")
    o = sh.pin("U1", "5")
    sh.wire("U1.5", (o[0] + u(14), o[1]))
    sh.power("+3V3", (o[0] + u(10), o[1]))
    ref = part("C", "1u", o[0] + u(4), o[1] + u(3), 0)
    sh.wire((o[0] + u(4), o[1]), (o[0] + u(4), o[1]))
    sh.power("GND", ref + ".2")
    ref = part("C", "10u", o[0] + u(8), o[1] + u(3), 0)
    sh.power("GND", ref + ".2")
    r3 = (o[0] + u(14), o[1])
    # quiet 3.3 V for the radio: ferrite + caps
    rr = Row(r3[0], r3[1], 1, "fb3")
    rr.series("FB", "600R")
    sh.wire((rr.x, rr.y), (rr.x + u(2), rr.y))
    sh.power("+3V3_RF", (rr.x + u(2), rr.y))
    shunt("C", "10u", rr.x + u(2), rr.y)
    sh.power("FLAG", (rr.x + u(2), rr.y))

    # ============================================================ Si4463 radio
    T("Si4463 (raw chip): SPI from the ESP32-S3, 30 MHz crystal, AN648 class-E TX match (Table 5, 460 MHz row) and RX balun", u(200), u(12), 2, True)
    CX, CY = u(236), u(94)
    sh.add("U3", "RF:Si4463", CX, CY, value="Si4463-C2A-GMR", fp="Package_DFN_QFN:QFN-20-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_ThermalVias",
           lcsc="C476202", fields="IC")
    # supply: VDD6 + VDD8 from +3V3_RF with 100n + 1u (datasheet Fig. 2/AN648)
    v6, v8 = sh.pin("U3", "6"), sh.pin("U3", "8")
    sh.wire(v6, (v6[0], v6[1] - u(3)), (v8[0], v6[1] - u(3)), v8)
    sh.wire((v6[0], v6[1] - u(3)), (v6[0] - u(6), v6[1] - u(3)))
    sh.power("+3V3_RF", (v6[0] - u(6), v6[1] - u(3)))
    ref = part("C", "100n", v6[0] - u(3), v6[1] - u(3) + 3.81 + 0, 0)
    sh.power("GND", ref + ".2")
    ref = part("C", "1u", v6[0] + u(6), v6[1] - u(3) + 3.81, 0)
    sh.wire((v8[0], v6[1] - u(3)), (v6[0] + u(6), v6[1] - u(3)))
    sh.power("GND", ref + ".2")
    sh.power("GND", "U3.18")
    sh.wire("U3.5", (sh.pin("U3", "5")[0], sh.pin("U3", "5")[1] + u(3)))
    sh.power("GND", (sh.pin("U3", "5")[0], sh.pin("U3", "5")[1] + u(3)))
    # crystal
    sh.add("Y1", "Device:Crystal_GND24", u(210), u(94), 270, value="30 MHz", fp="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
           lcsc="C5210648", fields="L")
    xin, xout = sh.pin("U3", "17"), sh.pin("U3", "16")
    y1, y3 = sh.pin("Y1", "1"), sh.pin("Y1", "3")
    sh.wire(xin, (u(220), xin[1]), (u(220), y1[1]), (y1[0], y1[1]))
    sh.wire(xout, (u(222), xout[1]), (u(222), y3[1]), (y3[0], y3[1]))
    sh.power("GND", "Y1.2")
    sh.wire("Y1.4", "Y1.2")
    # SPI + control labels on the left pins
    for pin, net in (("1", "SI_SDN"), ("12", "SI_SCLK"), ("14", "SI_SDI"), ("13", "SI_SDO"), ("15", "SI_NSEL"), ("11", "SI_NIRQ")):
        sh.label(net, sh.stub("U3." + pin, -u(5), 0), 180)
    # right: GPIOs
    sh.label("TX_STATE", sh.stub("U3.20", u(5), 0), 0)       # GPIO3 -> PE4259 CTRL + ESP32
    sh.nc("U3.19")                                           # GPIO2 unused (RX_STATE)
    sh.nc("U3.9")                                            # GPIO0 unused (its escape is boxed in by the VDD pins on the PCB)
    sh.label("SI_GPIO1", sh.stub("U3.10", u(5), 0), 0)
    sh.label("TXRAMP", sh.stub("U3.7", u(5), 0), 0)

    # TX path: TX pin -- Lchoke -- +3V3_RF ; C0 - L0 - (CM) - LM1 - (CM1) - LM2 - CIN - (C1) - L1 -> gate
    txp = sh.pin("U3", "4")
    sh.wire(txp, (txp[0] + u(6), txp[1]))
    bx = txp[0] + u(6)
    lch = part("L", RFD.TX["Lchoke"], bx, txp[1] - 3.81 - u(1), 0)      # pin2 at txp.y - 1 unit
    sh.wire((bx, txp[1]), (bx, txp[1] - u(1)))
    sh.wire(lch + ".1", (lch and sh.pin(lch, "1")[0], sh.pin(lch, "1")[1] - u(2)))
    rail = (bx, sh.pin(lch, "1")[1] - u(2))
    sh.power("+3V3_RF", rail)
    ref = part("C", "100p", bx + u(4), rail[1] + u(2) + 3.81, 0)         # decoupling on the choke's cold end
    sh.wire(rail, (bx + u(4), rail[1]), (bx + u(4), rail[1] + u(2)))
    sh.power("GND", ref + ".2")
    row = Row(txp[0] + u(6), txp[1], 1, "tx")
    row.series("C", RFD.TX["C0"])
    row.series("L", RFD.TX["L0"])
    row.shunt("C", RFD.TX["CM"])
    row.series("L", RFD.TX["LM1"])
    row.shunt("C", RFD.TX["CM1"])
    row.series("L", RFD.TX["LM2"])
    row.series("C", RFD.PA_IN["CIN_DC"])
    row.shunt("C", RFD.PA_IN["C1"])
    row.series("L", RFD.PA_IN["L1"])
    gx, gy = row.x, row.y

    # ============================================================ RFM01U7P PA
    T("PA: Toshiba RFM01U7P straight from 5 V; gate biased from the Si4463 TXRAMP pin (0 V in RX, ramps up in TX)", u(250), u(52), 2, True)
    sh.add("Q1", "Transistor_FET:Q_NMOS_GSD", gx + u(4), gy, value="RFM01U7P", fp="Package_TO_SOT_SMD:SOT-89-3",
           lcsc="C17561258", fields="R")
    g, s_, d = sh.pin("Q1", "1"), sh.pin("Q1", "2"), sh.pin("Q1", "3")
    sh.wire((gx, gy), g)
    sh.power("GND", s_)
    # gate damping (fixture R2 + C11) above the gate, choke L3 down to the bias node VG
    r2 = part("R", RFD.PA_BIAS["R2"], g[0], g[1] - 3.81, 0)
    c11 = part("C", RFD.PA_BIAS["C11"], g[0], g[1] - 7.62 - 3.81, 0)
    sh.power("GND", c11 + ".1", 180)
    l3 = part("L", RFD.PA_BIAS["L3"], g[0], g[1] + 3.81, 0)
    vg = (g[0], g[1] + 7.62 + u(5))
    sh.wire((g[0], g[1] + 7.62), vg)
    # bias divider from TXRAMP: Rtop (TXRAMP -> VG), Rbot (VG -> GND), RF bypass at VG
    sh.wire(vg, (vg[0] - u(9), vg[1]))
    shunt("C", RFD.PA_BIAS["Cb2"], vg[0] - u(3), vg[1])
    shunt("C", RFD.PA_BIAS["Cb1"], vg[0] - u(6), vg[1])
    shunt("R", RFD.PA_BIAS["Rbot"], vg[0] - u(9), vg[1])
    rb = Row(vg[0] - u(9), vg[1], -1, "bias")
    rb.series("R", RFD.PA_BIAS["Rtop"])
    sh.label("TXRAMP", (rb.x, rb.y), 180)
    # drain: node D, choke L4 up to PA_VDD, output row to the right
    D = (d[0], d[1] - u(2))
    sh.wire(d, D)
    l4 = part("L", RFD.PA_OUT["L4"], D[0], D[1] - 3.81, 0)
    sh.wire(D, D)
    sh.power("PA_VDD", l4 + ".1")
    out = Row(D[0], D[1], 1, "out")
    out.series("L", RFD.PA_OUT["L2"])
    out.shunt("C", RFD.PA_OUT["C3"])
    out.series("C", RFD.PA_OUT["C6"])
    out.shunt("C", RFD.LPF_PRE["C1"])
    out.series("L", RFD.LPF_PRE["L2"])
    out.shunt("C", RFD.LPF_PRE["C3"])
    out.series("L", RFD.LPF_PRE["L4"])
    out.shunt("C", RFD.LPF_PRE["C5"])
    out.series("L", RFD.LPF_PRE["L6"])
    out.shunt("C", RFD.LPF_PRE["C7"])
    out.series("C", RFD.CBLOCK)
    # PA supply: 5 V -> ferrite -> PA_VDD with bulk
    px, py = u(330), u(24)
    fb1 = part("FB", "600R", px, py, 0, fields="R", ref="FB2")
    sh.label("VBOOST", sh.stub(fb1 + ".1", 0, -u(2)), 90)      # PA drain supply: 7.9 V boost (U6), see boost block
    nodev = sh.pin(fb1, "2")
    sh.wire(nodev, (nodev[0], nodev[1] + u(2)))
    sh.power("PA_VDD", (nodev[0] + u(4), nodev[1] + u(2)))
    sh.power("FLAG", (nodev[0] + u(4), nodev[1] + u(2)))
    sh.wire((nodev[0], nodev[1] + u(2)), (nodev[0] + u(4), nodev[1] + u(2)))
    for k, (val, dx) in enumerate((("10u/25V", 6), ("1u", 10), ("100n", 14))):
        sh.wire((nodev[0] + u(4), nodev[1] + u(2)), (nodev[0] + u(dx), nodev[1] + u(2)))
        shunt("C", val, nodev[0] + u(dx), nodev[1] + u(2))

    # ============================================================ T/R switch + antenna
    T("T/R switch PE4259 between the two halves of the harmonic filter (AN648 sec. 4): CTRL = Si4463 GPIO3 (TX_STATE)", u(380), u(52), 2, True)
    SX, SY = out.x + u(10), out.y + 2.54
    sh.add("U2", "WK4:PE4259", SX, SY, value="PE4259-63", fp="Package_TO_SOT_SMD:SOT-363_SC-70-6", lcsc="C470892", fields="IC")
    sh.wire((out.x, out.y), "U2.1")
    sh.wire("U2.3", (sh.pin("U2", "3")[0] - u(3), sh.pin("U2", "3")[1]), (sh.pin("U2", "3")[0] - u(3), sh.pin("U2", "3")[1] + u(8)))
    rx = Row(sh.pin("U2", "3")[0] - u(3), sh.pin("U2", "3")[1] + u(8), -1, "rxsw")
    rx.series("C", RFD.CBLOCK)
    sh.label("RX_ANT", (rx.x, rx.y), 180)
    sh.power("GND", "U2.2")
    sh.label("TX_STATE", sh.stub("U2.4", u(4), 0), 0)
    sh.power("+3V3", sh.stub("U2.6", u(4), 0))
    ref = part("C", "100n", sh.pin("U2", "6")[0] + u(2), sh.pin("U2", "6")[1] + u(2) + 3.81, 0)
    sh.wire((sh.pin("U2", "6")[0] + u(4), sh.pin("U2", "6")[1]), (sh.pin("U2", "6")[0] + u(2), sh.pin("U2", "6")[1]))
    sh.wire((sh.pin("U2", "6")[0] + u(2), sh.pin("U2", "6")[1]), (sh.pin("U2", "6")[0] + u(2), sh.pin("U2", "6")[1] + u(2)))
    sh.power("GND", ref + ".2")
    ant = Row(sh.pin("U2", "5")[0], sh.pin("U2", "5")[1], 1, "ant")
    ant.series("C", RFD.CBLOCK)
    ant.shunt("C", RFD.LPF_POST["C1"])
    ant.series("L", RFD.LPF_POST["L2"])
    ant.shunt("C", RFD.LPF_POST["C3"])
    sh.add("J2", "Connector:Conn_Coaxial", ant.x + u(5), ant.y, value="SMA", fp="Connector_Coaxial:SMA_Amphenol_132289_EdgeMount",
           lcsc="C7498154", fields="R")
    sh.wire((ant.x, ant.y), "J2.1")
    sh.power("GND", "J2.2")

    # ============================================================ RX balun (AN648 Fig. 3 / AN643 4-element match)
    T("RX match: CC1 - N; N-CR2-RXp; N-LR2-RXn; RXp-LR1-RXn; RXn-CR1-GND (AN648 Table 5, 460 MHz row)", u(180), u(130), 2, True)
    xl, yP = u(200), u(140)
    yN = yP + u(6)
    sh.label("RXP", (xl - u(4), yP), 180)
    sh.wire((xl - u(4), yP), (xl, yP))
    sh.label("RXN", (xl - u(4), yN), 180)
    sh.wire((xl - u(4), yN), (xl, yN))
    part("L", RFD.RX["LR1"], xl, yP + u(3), 0)
    shunt("C", RFD.RX["CR1"], xl, yN)
    cr2 = Row(xl, yP, 1, "cr2")
    cr2.series("C", RFD.RX["CR2"])
    lr2 = Row(xl, yN, 1, "lr2")
    lr2.series("L", RFD.RX["LR2"])
    sh.wire((cr2.x, yP), (lr2.x, yN))
    cc1 = Row(cr2.x, yP + u(3), 1, "cc1")
    cc1.series("C", RFD.CBLOCK)
    sh.label("RX_ANT", (cc1.x, cc1.y), 0)
    for pin, net in (("3", "RXN"), ("2", "RXP")):
        sh.label(net, sh.stub("U3." + pin, u(5), 0), 0)

    # ============================================================ ESP32-S3
    T("MCU: ESP32-S3-MINI-1-N8 (USB flashing, Codec2, SPI to the Si4463, I2S out, PDM mic in)", u(95), u(96), 2, True)
    EX, EY = u(110), u(138)
    sh.add("U4", "RF_Module:ESP32-S3-MINI-1", EX, EY, value="ESP32-S3-MINI-1-N8", fp="RF_Module:ESP32-S2-MINI-1", lcsc="C2913206",
           fields=((EX, EY - 34, None), (EX, EY + 34, None)))
    sh.power("+3V3", sh.stub("U4.3", 0, -u(2)))
    p3 = sh.pin("U4", "3")
    sh.wire((p3[0], p3[1] - u(2)), (p3[0] + u(4), p3[1] - u(2)))
    sh.wire((p3[0] + u(4), p3[1] - u(2)), (p3[0] + u(4), p3[1] - u(1)))
    ref = part("C", "10u", p3[0] + u(4), p3[1] - u(1) + 3.81, 0)
    sh.power("GND", ref + ".2")
    sh.wire((p3[0] + u(4), p3[1] - u(2)), (p3[0] + u(8), p3[1] - u(2)), (p3[0] + u(8), p3[1] - u(1)))
    ref = part("C", "100n", p3[0] + u(8), p3[1] - u(1) + 3.81, 0)
    sh.power("GND", ref + ".2")
    sh.power("GND", "U4.1")
    left = {"4": "BOOT", "5": "PTT", "6": "CH_BTN", "8": "I2S_BCLK", "9": "I2S_LRCLK", "10": "I2S_DIN", "11": "AMP_SD",
            "12": "PDM_CLK", "13": "PDM_DATA", "14": "SI_NSEL", "15": "SI_SDI", "16": "SI_SCLK", "17": "SI_SDO",
            "18": "SI_SDN", "19": "SI_NIRQ", "21": "SI_GPIO1", "22": "TX_STATE", "45": "EN"}
    right = {"23": "USB_DN", "24": "USB_DP", "25": "VOL_UP", "34": "VOL_DN", "27": "LED_IO", "30": "LOAD_EN"}
    for pin, net in left.items():
        sh.label(net, sh.stub("U4." + pin, -u(5), 0), 180)
    for pin, net in right.items():
        sh.label(net, sh.stub("U4." + pin, u(5), 0), 0)
    sh.nc("U4.7")
    sh.nc("U4.20")
    for pin in ("26", "28", "29", "31", "32", "33", "35", "36", "37", "38", "39", "40", "41", "44"):
        sh.nc("U4." + pin)
    # reset + boot
    T("Reset / boot: hold BOOT, tap RESET, release -> USB bootloader", u(10), u(106), 1.27)
    r = part("R", "10k", u(14), u(116), 0)
    sh.power("+3V3", r + ".1")
    nrst = sh.pin(r, "2")
    sh.wire(nrst, (nrst[0], nrst[1] + u(3)), (nrst[0] + u(5), nrst[1] + u(3)))
    sh.label("EN", (nrst[0], nrst[1] + u(3)), 180)
    ref = part("C", "1u", nrst[0] + u(5), nrst[1] + u(3) + 3.81, 0)
    sh.wire((nrst[0] + u(5), nrst[1] + u(3)), (nrst[0] + u(5), nrst[1] + u(3)))
    sh.power("GND", ref + ".2")
    swfp = "WK4:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5"

    def button(ref, name, net, x, y):
        sh.add(ref, "WK4:SW_Tact_4P", x, y, value=name, fp=swfp, lcsc="C318884", fields="T")
        a, b = sh.pin(ref, "1"), sh.pin(ref, "3")
        sh.wire(a, (a[0] - u(4), a[1]))
        sh.label(net, (a[0] - u(4), a[1]), 180)
        sh.power("GND", sh.stub(ref + ".3", u(2), 0), 270)
    button("SW1", "RESET", "EN", u(30), u(126))
    button("SW2", "BOOT", "BOOT", u(30), u(134))
    button("SW3", "PTT", "PTT", u(30), u(150))
    button("SW4", "CHANNEL", "CH_BTN", u(30), u(158))
    button("SW5", "VOL+", "VOL_UP", u(30), u(166))
    button("SW6", "VOL-", "VOL_DN", u(30), u(174))
    T("Buttons: internal ESP32 pull-ups; PTT = IO1", u(8), u(144), 1.27)
    # status LED
    rl = part("R", "1k", u(60), u(182), 0)
    sh.label("LED_IO", sh.stub(rl + ".1", 0, -u(3)), 90)
    sh.add("D1", "Device:LED", u(60), u(193), 90, value="LED", fp="LED_SMD:LED_0603_1608Metric", lcsc="C2286", fields="R")
    sh.wire(rl + ".2", "D1.2")                               # anode (pin 2) up, cathode (pin 1) down to GND
    sh.power("GND", "D1.1")

    # ============================================================ powerbank keep-alive load
    T("Keep-alive load: ~30 mA from 5 V (4 x 680R) so a powerbank sees >= 100 mA in RX; firmware switches it with LOAD_EN (IO48)", u(72), u(56), 1.27)
    ly = u(62)
    sh.power("VBUS", (u(76), ly))
    sh.wire((u(76), ly), (u(91), ly))
    for x in (82, 85, 88, 91):
        part("R", "680", u(x), ly + 3.81, 0)
    sh.wire((u(82), ly + 7.62), (u(91), ly + 7.62))
    sh.wire((u(91), ly + 7.62), (u(91), u(70)))
    sh.add("Q2", "Transistor_FET:Q_NMOS_GSD", u(89), u(74), value="2N7002", fp="Package_TO_SOT_SMD:SOT-23", lcsc="C8545", fields="R")
    sh.power("GND", "Q2.2")
    sh.wire("Q2.3", (u(91), u(70)))
    sh.wire("Q2.1", (u(83), u(74)))
    sh.label("LOAD_EN", (u(79), u(74)), 180)
    sh.wire((u(83), u(74)), (u(79), u(74)))
    rg = part("R", "100k", u(83), u(74) + 3.81, 0)
    sh.power("GND", rg + ".2")

    # ============================================================ audio out + PDM mic
    T("Audio: MAX98357A I2S class-D (5 V, 3 W) -> 8 ohm 28 mm speaker; T3902 PDM microphone straight into the ESP32-S3", u(165), u(160), 2, True)
    AX, AY = u(190), u(186)
    sh.add("U5", "Audio:MAX98357A", AX, AY, value="MAX98357AETE+T", fp="Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm",
           lcsc="C910544", fields="IC")
    sh.label("I2S_DIN", sh.stub("U5.1", -u(5), 0), 180)
    sh.label("I2S_LRCLK", sh.stub("U5.14", -u(5), 0), 180)
    sh.label("I2S_BCLK", sh.stub("U5.16", -u(5), 0), 180)
    sh.label("AMP_SD", sh.stub("U5.4", -u(5), 0), 180)
    sdp = sh.pin("U5", "4")
    rsd = part("R", "100k", sdp[0] - u(3), sdp[1] + u(3) + 3.81, 0)
    sh.wire((sdp[0] - u(3), sdp[1]), (sdp[0] - u(3), sdp[1] + u(3)))
    sh.power("GND", rsd + ".2")
    sh.nc("U5.2")
    for p in ("5", "6", "12", "13"):
        sh.nc("U5." + p)
    sh.power("GND", "U5.3")
    sh.power("GND", "U5.17")
    v7 = sh.pin("U5", "7")
    sh.wire("U5.7", (v7[0], v7[1] - u(3)))
    sh.power("VBUS", (v7[0], v7[1] - u(3)))
    sh.wire((v7[0], v7[1] - u(3)), (v7[0] + u(6), v7[1] - u(3)), (v7[0] + u(6), v7[1] - u(1)))
    ref = part("C", "10u", v7[0] + u(6), v7[1] - u(1) + 3.81, 0)
    sh.power("GND", ref + ".2")
    sh.wire((v7[0] + u(6), v7[1] - u(3)), (v7[0] + u(11), v7[1] - u(3)), (v7[0] + u(11), v7[1] - u(1)))
    ref = part("C", "47u", v7[0] + u(11), v7[1] - u(1) + 3.81, 0)
    sh.power("GND", ref + ".2")
    sh.add("J3", "Connector_Generic:Conn_01x02", AX + u(22), AY - u(6), value="SPEAKER", fp="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
           lcsc="C49246992", fields="R", extra={"Note": "LCSC C49246992 is the 28 mm 8 ohm speaker; solder its leads to the 2 pads"})
    sh.wire("U5.9", "J3.1")
    sh.wire("U5.10", "J3.2")
    MX, MY = u(190), u(222)
    sh.add("MK1", "WK4:T3902", MX, MY, value="T3902", fp="WK4:MIC-SMD_5P-L3.5-W2.7-TL_MMICT390200012", lcsc="C3171752", fields="IC")
    sh.label("PDM_CLK", sh.stub("MK1.4", -u(5), 0), 180)
    sel = sh.pin("MK1", "2")
    sh.wire("MK1.2", (sel[0] - u(3), sel[1]), (sel[0] - u(3), sel[1] + u(3)))
    sh.power("GND", (sel[0] - u(3), sel[1] + u(3)))
    sh.wire("MK1.3", (sh.pin("MK1", "3")[0] - u(3), sh.pin("MK1", "3")[1]), (sel[0] - u(3), sh.pin("MK1", "3")[1]))
    sh.label("PDM_DATA", sh.stub("MK1.1", u(5), 0), 0)
    sh.power("+3V3", sh.stub("MK1.5", u(4), 0))
    mv = sh.pin("MK1", "5")
    sh.wire((mv[0] + u(4), mv[1]), (mv[0] + u(2), mv[1]), (mv[0] + u(2), mv[1] + u(2)))
    ref = part("C", "100n", mv[0] + u(2), mv[1] + u(2) + 3.81, 0)
    sh.power("GND", ref + ".2")

    # ============================================================ PA supply boost 5 V -> 7.9 V (>= 1 W out of the RFM01U7P)
    T("PA supply: MT3608 boost 5 V -> 7.9 V (Vout = 0.6 x (1 + 100k/8.2k)); RFM01U7P: 1.2 W typ at 7.2 V, ~1.35 W at 7.9 V (PE4259 limit 1.4 W CW)", u(292), u(34), 1.27)
    sh.add("U6", "Regulator_Switching:MT3608", u(320), u(50), value="MT3608", fp="Package_TO_SOT_SMD:SOT-23-6", lcsc="C84817", fields="IC")
    pin_, pen, psw, pfb = sh.pin("U6", "5"), sh.pin("U6", "4"), sh.pin("U6", "1"), sh.pin("U6", "3")
    sh.power("GND", "U6.2")
    xa = pin_[0] - u(6)
    sh.wire("U6.5", (xa, pin_[1]))
    sh.wire("U6.4", (xa, pen[1]), (xa, pin_[1]))                  # EN tied to VIN
    sh.wire((xa, pin_[1]), (xa - u(10), pin_[1]))
    sh.power("VBUS", (xa - u(10), pin_[1]))
    for dx in (4, 8):
        ref = part("C", "10u/25V", xa - u(dx), pin_[1] + 3.81, 0)
        sh.wire((xa - u(dx), pin_[1]), (xa - u(dx), pin_[1]))
        sh.power("GND", ref + ".2")
    # inductor from VIN up and over to SW
    yl = pin_[1] - u(8)
    sh.wire((xa, pin_[1]), (xa, yl))
    sh.add("L15", "Device:L", xa + u(8), yl, 90, value="10u", fp="Inductor_SMD:L_Taiyo-Yuden_NR-50xx", lcsc="C2826662", fields="R")
    sh.wire((xa, yl), "L15.1")
    xn = psw[0] + u(5)
    sh.wire("U6.1", (xn, psw[1]))
    sh.wire("L15.2", (xn, yl), (xn, psw[1]))
    # Schottky: anode at the switch node, cathode to the output rail
    sh.add("D2", "Device:D_Schottky", xn + u(5), psw[1], 180, value="SS34", fp="Diode_SMD:D_SMB", lcsc="C50176384", fields="R")
    if not sh.pin("D2", "2")[0] < sh.pin("D2", "1")[0]:
        raise SystemExit("D2 orientation")
    sh.wire((xn, psw[1]), "D2.2")
    xk = sh.pin("D2", "1")[0]
    xr = xk + u(14)
    sh.wire("D2.1", (xr, psw[1]))
    for dx in (3, 6, 9):
        ref = part("C", "10u/25V", xk + u(dx), psw[1] + 3.81, 0)
        sh.power("GND", ref + ".2")
    sh.label("VBOOST", (xr, psw[1]), 0)
    # feedback divider
    yd = psw[1] + 3.81
    r1 = part("R", "100k", xr, yd + 0.0, 0)
    sh.wire((xr, psw[1]), (xr, psw[1]))
    yf = psw[1] + 7.62 + 3.81
    sh.wire(pfb, (pfb[0] + u(3), pfb[1]), (pfb[0] + u(3), yf), (xr, yf))
    sh.wire(r1 + ".2", (xr, yf))
    shunt("R", "8.2k", xr, yf)
    return sh


if __name__ == "__main__":
    build()
    tb = ["title_block", ["title", q("WK-4")], ["date", q("2026-11-16")], ["rev", q("1")],
          ["comment", "1", q("PMR446 digital-voice walkie-talkie: Si4463 + RFM01U7P PA, ESP32-S3, Codec2")]]
    write(sh, tb)
    print("wrote", schgen.SCH, "-", len([r for r in sh.order if not r.startswith("#")]), "parts")
