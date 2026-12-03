"""Generate the FX-V1 schematic: root + 5 sub-sheets (power, esp32, dsp, audio, ui).
Hierarchical pins joined by real wires in the root, power symbols for rails, NO net labels for jumping signals.
Run with KiCad's python (-I), then check_nets.py / kicad-cli ERC."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schgen
from schgen import *

R0603, C0603, C0805 = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric"
LCSC_R = {"10k": "C25804", "1k": "C21190", "5.1k": "C23186", "47R": "C101069", "100R": "C881316", "470R": "C881392",
          "2.2k": "C325591", "4.3k": "C325618", "100k": "C2073721", "1M": "C22935", "62k": "C3016379",
          "75k": "C3016383", "24k": "C3016356", "30.9k": "C3016362"}
LCSC_C = {"100nF": ("C14663", C0603), "1uF": ("C15849", C0603), "10uF": ("C19702", C0603), "22uF": ("C45783", C0805),
          "22pF": ("C49326310", C0603), "100pF": ("C49326289", C0603), "150pF": ("C49326296", C0603),
          "1nF": ("C48579253", C0603), "2.2nF": ("C49326312", C0603), "5.6nF": ("C22409008", C0603),
          "2.2uF": ("C513691", C0603), "10uF/16V": ("C48579580", C0805)}
SWFP = "FXV1:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5"
JACKFP = "Connector_Audio:Jack_6.35mm_Neutrik_NJ3FD-V_Vertical"
JACKNOTE = {"Note": "not stocked at LCSC: any T/R/S 1/4 in PCB jack (Neutrik NJ3FD-V footprint)"}
RAIL = {"3V3": "+3V3", "1V2": "+1V2", "3V3A": "+3.3VA", "5VA": "+5VA", "5V": "VBUS"}
_n = {"R": 0, "C": 0}


def R(sh, val, x, y, rot=0, fields="R"):
    _n["R"] += 1
    return sh.add("R%d" % _n["R"], "Device:R", x, y, rot, value=val, fp=R0603, lcsc=LCSC_R[val], fields=fields)


def C(sh, val, x, y, rot=0, fields="R"):
    _n["C"] += 1
    lc, fp = LCSC_C[val]
    return sh.add("C%d" % _n["C"], "Device:C", x, y, rot, value=val.split("/")[0], fp=fp, lcsc=lc, fields=fields)


def rr():
    return "R%d" % _n["R"]


def cc():
    return "C%d" % _n["C"]


def cap_rail(sh, val, rail, x, y):
    C(sh, val, x, y)
    sh.power(RAIL[rail], cc() + ".1")
    sh.power("GND", cc() + ".2")


def cap_row(sh, items, x0, y, pitch=7.62):
    for i, (val, rail) in enumerate(items):
        cap_rail(sh, val, rail, x0 + pitch * i, y)


def side_left(sh, pin):
    ref, num = pin.split(".")
    return sh.pin(ref, num)[0] < sh.parts[ref]["x"]


def hl(sh, pin, name, L=5.08):
    """Stub + hierarchical label on an IC pin (the signal leaves this sheet)."""
    left = side_left(sh, pin)
    e = sh.stub(pin, -L if left else L, 0)
    sh.hlabel(name, e, 180 if left else 0)
    return e


def gnd(sh, pin, L=2.54):
    left = side_left(sh, pin)
    sh.power("GND", sh.stub(pin, -L if left else L, 0))


def title(name):
    return ["title_block", ["title", q("FX-V1 - " + name)], ["date", q("2026-12-03")], ["rev", q("1")]]


# ======================================================================= POWER
def power_sheet():
    sh = Sheet()
    T = sh.text
    T("USB-C: 5 V power + native USB to the ESP32-S3", 25.4, 30, 2, True)
    sh.add("J1", "Connector:USB_C_Receptacle_USB2.0_16P", 50.8, 66.04, value="USB-C",
           fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", lcsc="C165948",
           fields=((50.8, 40.64, None), (50.8, 43.18, None)))
    sh.wire("J1.A4", (73.66, 50.8))
    sh.power("FLAG", (73.66, 50.8))
    sh.power("VBUS", (73.66, 50.8))
    # CC pull-downs hang upwards from the CC rows (GND symbols flipped)
    sh.wire("J1.A5", (81.28, 55.88))
    R(sh, "5.1k", 81.28, 52.07)
    sh.power("GND", rr() + ".1", rot=180)
    sh.wire("J1.B5", (91.44, 58.42))
    R(sh, "5.1k", 91.44, 54.61)
    sh.power("GND", rr() + ".1", rot=180)
    # D-/D+ pass straight through the USBLC6 (pin 1->6, 3->4)
    sh.wire("J1.A7", (71.12, 63.5), (71.12, 66.04))
    sh.wire("J1.B7", (71.12, 66.04))
    sh.wire("J1.A6", (71.12, 68.58), (71.12, 71.12))
    sh.wire("J1.B6", (71.12, 71.12))
    sh.nc("J1.A8")
    sh.nc("J1.B8")
    sh.power("GND", "J1.A1")
    sh.wire("J1.SH", (50.8, 88.9))
    sh.power("FLAG", (46.99, 88.9))
    sh.power("GND", (50.8, 88.9))
    sh.add("U1", "Power_Protection:USBLC6-2SC6", 101.6, 66.04, value="USBLC6-2SC6", fp="Package_TO_SOT_SMD:SOT-23-6",
           lcsc="C2827654", fields=((101.6, 56, None), (101.6, 78, None)))
    sh.wire((71.12, 66.04), "U1.1")
    sh.wire((71.12, 68.58), "U1.3")
    sh.power("GND", sh.stub("U1.2", 0, 2.54))
    sh.power("VBUS", sh.stub("U1.5", 0, -2.54))
    hl(sh, "U1.6", "USB_DN", 7.62)
    hl(sh, "U1.4", "USB_DP", 7.62)

    T("Rails: VBUS -> buck 3.3 V + buck 1.2 V (DSP core); ferrite-filtered +5VA / +3.3VA for the analog parts", 135, 30, 2, True)
    cap_row(sh, [("22uF", "5V"), ("10uF", "5V")], 125.73, 62)
    for x, rail_in, rail_out, key, nm in ((153, "VBUS", "+5VA", "5VA", "FB1"), (193, "+3V3", "+3.3VA", "3V3A", "FB2")):
        sh.add(nm, "Device:FerriteBead", x, 62, value="600R@100MHz", fp="Inductor_SMD:L_0603_1608Metric", lcsc="C19633887")
        sh.power(rail_in, nm + ".1")
        sh.wire(nm + ".2", (x, 70))
        sh.power(rail_out, (x, 70))
        sh.power("FLAG", (x, 70))
        cap_row(sh, [("10uF", key), ("100nF", key)], x + 10, 66)

    def buck(ref, x, y, rail, r1, r2, txt):
        T(txt, x - 12, y - 22, 1.5)
        sh.add(ref, "FXV1:AP63200", x, y, value="AP63200WU-7", fp="Package_TO_SOT_SMD:TSOT-23-6", lcsc="C2071868",
               fields=((x, y - 20.32, None), (x, y + 13, None)))
        sh.power("VBUS", sh.stub(ref + ".3", -2.54, 0))
        sh.power("VBUS", sh.stub(ref + ".2", -2.54, 0))
        sh.power("GND", sh.stub(ref + ".4", 0, 2.54))
        C(sh, "10uF", x - 15.24, y - 5.08)
        sh.power("VBUS", cc() + ".1")
        sh.power("GND", cc() + ".2")
        b0 = sh.stub(ref + ".6", 0, -2.54)
        swx, swy = sh.stub(ref + ".5", 5.08, 0)
        C(sh, "100nF", b0[0] + 3.81, b0[1], rot=90, fields="T")
        sh.wire(b0, cc() + ".1")
        sh.wire(cc() + ".2", (swx, b0[1]), (swx, swy))
        lname = ref.replace("U", "L")
        sh.add(lname, "Device:L", swx + 3.81, swy, rot=90, value="2.2uH", fp="Inductor_SMD:L_1008_2520Metric",
               lcsc="C42455362", fields="T")
        sh.power(RAIL[rail], (swx + 7.62, swy))
        sh.power("FLAG", (swx + 7.62, swy))
        fb = sh.stub(ref + ".1", 15.24, 0)
        R(sh, r1, fb[0], fb[1] - 3.81)
        ra = rr()
        R(sh, r2, fb[0], fb[1] + 3.81)
        rb = rr()
        sh.wire(ref + ".1", fb)
        sh.power(RAIL[rail], ra + ".1")
        sh.power("GND", rb + ".2")
        for i in range(2):
            C(sh, "22uF", fb[0] + 10.16 + 7.62 * i, fb[1] - 3.81)
            sh.power(RAIL[rail], cc() + ".1")
            sh.power("GND", cc() + ".2")

    buck("U2", 150, 118, "3V3", "75k", "24k", "3.3 V buck (Vfb 0.8 V: 75k/24k = 3.30 V), 2.2 uH, 2x22 uF - datasheet Table 1")
    buck("U3", 150, 158, "1V2", "30.9k", "62k", "1.2 V DSP core buck (30.9k/62k = 1.20 V), same parts as Table 1")
    return sh


# ======================================================================= ESP32
def esp_sheet():
    sh = Sheet()
    T = sh.text
    T("ESP32-S3-WROOM-1-N8: USB device; loads the DSP program/parameters over I2C and takes updates over USB", 25.4, 20, 2, True)
    UX, UY = 120, 90
    sh.add("U4", "RF_Module:ESP32-S3-WROOM-1", UX, UY, value="ESP32-S3-WROOM-1-N8", fp="RF_Module:ESP32-S3-WROOM-1",
           lcsc="C2913198", fields=((UX, UY - 33.02, None), (UX, UY + 33.02, None)))
    sh.power("+3V3", sh.stub("U4.2", 0, -2.54))
    sh.power("GND", "U4.1")
    cap_row(sh, [("10uF", "3V3"), ("100nF", "3V3")], UX + 20, UY - 30)
    used = {"1", "2", "3", "27", "13", "14", "40", "41"}
    hl(sh, "U4.13", "USB_DN", 7.62)
    hl(sh, "U4.14", "USB_DP", 7.62)
    # I2C to the DSP + DSP reset, each with a pull-up hanging down (pins >= 12.7 mm apart so nothing touches)
    for pin, net in (("39", "SDA"), ("6", "SCL"), ("19", "ADAU_RST")):
        node = sh.stub("U4." + pin, -7.62, 0)
        sh.hlabel(net, sh.stub(node, -5.08, 0), 180)
        val = "10k" if net == "ADAU_RST" else "2.2k"
        R(sh, val, node[0], node[1] + 3.81)
        sh.power("+3V3", rr() + ".2", rot=180)
        used.add(pin)
    # status LED on IO15
    e = sh.stub("U4.8", -5.08, 0)
    R(sh, "1k", e[0] - 3.81, e[1], rot=270, fields="T")
    sh.add("D1", "Device:LED", e[0] - 7.62 - 3.81, e[1], value="STATUS", fp="LED_SMD:LED_0603_1608Metric", lcsc="C2286", fields="T")
    sh.wire(e, rr() + ".1")
    sh.wire(rr() + ".2", "D1.2")
    sh.power("GND", "D1.1")
    used.add("8")
    # reset / boot: two columns far to the left, circuit below the module
    pen, pio = sh.pin("U4", "3"), sh.pin("U4", "27")
    xen, xio = pen[0] - 58.42, pen[0] - 53.34
    yen, yio = UY + 48, UY + 66
    sh.wire("U4.3", (xen, pen[1]), (xen, yen))
    sh.wire("U4.27", (xio, pio[1]), (xio, yio))
    T("Reset + boot: hold BOOT, tap RESET -> USB bootloader", xen - 28, yen - 14, 1.5, True)
    sh.wire((xen, yen), (xen - 25.4, yen))
    R(sh, "10k", xen - 6.35, yen - 3.81)
    sh.power("+3V3", rr() + ".1")
    sh.wire(rr() + ".2", (xen - 6.35, yen))
    C(sh, "1uF", xen - 12.7, yen + 3.81)
    sh.wire(cc() + ".1", (xen - 12.7, yen))
    sh.power("GND", cc() + ".2")
    sh.add("SW1", "FXV1:SW_Tact_4P", xen - 25.4, yen + 5.08, rot=90, value="RESET", fp=SWFP, lcsc="C318884",
           fields=((xen - 21, yen + 2.5, "left"), (xen - 21, yen + 7.5, "left")))
    sh.power("GND", "SW1.1")
    sh.add("SW2", "FXV1:SW_Tact_4P", xio, yio + 5.08, rot=90, value="BOOT", fp=SWFP, lcsc="C318884",
           fields=((xio + 4, yio + 2.5, "left"), (xio + 4, yio + 7.5, "left")))
    sh.power("GND", "SW2.1")
    for n in sh.parts["U4"]["pins"]:
        if n not in used:
            sh.nc("U4." + n)
    return sh


# ======================================================================= DSP
def dsp_sheet():
    sh = Sheet()
    T = sh.text
    T("ADAU1452 SigmaDSP: 12.288 MHz crystal -> PLL, 48 kHz audio; I2C slave port from the ESP32; no self-boot", 25.4, 20, 2, True)
    DX, DY = 150, 150
    sh.add("U5", "FXV1:ADAU1452", DX, DY, value="ADAU1452WBCPZ-RL", fp="FXV1:LFCSP-72_10x10_P0.5_EP5.3", lcsc="C462188",
           fields=((DX, DY - 58.5, None), (DX, DY + 58.5, None)))
    sh.power("+1V2", sh.stub("U5.20", 0, -2.54))
    sh.power("+3V3", sh.stub("U5.2", 0, -2.54))
    sh.power("+3.3VA", sh.stub("U5.7", 0, -2.54))
    sh.power("+3.3VA", sh.stub("U5.15", 0, -2.54))
    for p in ("1", "6", "14"):
        sh.power("GND", sh.stub("U5." + p, 0, 2.54))
    DY0 = DY - 80
    cap_row(sh, [("100nF", "1V2")] * 4 + [("1uF", "1V2")] * 2 + [("10uF", "1V2")], DX - 30, DY0)
    cap_row(sh, [("100nF", "3V3")] * 4 + [("10uF", "3V3")], DX - 30, DY0 - 15)
    cap_row(sh, [("100nF", "3V3A"), ("10uF", "3V3A"), ("100nF", "3V3A"), ("10uF", "3V3A")], DX + 28, DY0 - 15)
    T("DVDD 1.2 V: 4x100 nF + 2x1 uF + 10 uF   IOVDD: 4x100 nF + 10 uF   AVDD / PVDD: 100 nF + 10 uF each", DX - 30, DY0 - 28, 1.27)
    LP = lambda n: sh.pin("U5", n)
    xin, xout = LP("21"), LP("22")
    xc = xin[0] - 17.78 - 3.81
    yY = xin[1] + 20.32
    sh.add("Y1", "Device:Crystal", xc, yY, rot=0, value="12.288MHz", fp="Crystal:Crystal_SMD_HC49-SD", lcsc="C1986730", fields="T")
    sh.wire("U5.21", (xc - 3.81, xin[1]), (xc - 3.81, yY))
    R(sh, "100R", xout[0] - 2.54 - 3.81, xout[1], rot=90, fields="T")
    sh.wire("U5.22", rr() + ".2")
    sh.wire(rr() + ".1", (xc + 3.81, xout[1]), (xc + 3.81, yY))
    for dx in (-3.81, 3.81):
        C(sh, "22pF", xc + dx, yY + 3.81)
        sh.power("GND", cc() + ".2")
    hl(sh, "U5.23", "MCLK")
    hl(sh, "U5.24", "ADAU_RST")
    gnd(sh, "U5.34")
    hl(sh, "U5.30", "SDA")
    hl(sh, "U5.31", "SCL")
    gnd(sh, "U5.33")
    gnd(sh, "U5.32")
    for i in range(6):
        hl(sh, "U5.%d" % (8 + i), "POT%d" % i)
    pf = LP("16")
    nx, ny = pf[0] - 5.08, pf[1]
    sh.wire("U5.16", (nx, ny))
    x1 = nx - 5.08
    C(sh, "150pF", x1, ny - 3.81)
    sh.power("+3.3VA", cc() + ".1")
    c150 = cc()
    sh.wire((nx, ny), (x1, ny))
    x2 = x1 - 7.62
    sh.wire((x1, ny), (x2, ny))
    R(sh, "4.3k", x2, ny + 3.81)
    r43 = rr()
    sh.wire(c150 + ".2", (x1, ny))
    sh.wire((x2, ny), r43 + ".1")
    C(sh, "5.6nF", x2, ny + 11.43)
    sh.power("+3.3VA", cc() + ".2")
    sh.wire(r43 + ".2", cc() + ".1")
    gnd(sh, "U5.3")
    gnd(sh, "U5.4")
    for pin, net in (("57", "I2S_IN_BCK"), ("58", "I2S_IN_WS"), ("59", "I2S_IN_DAT"), ("40", "I2S_OUT_BCK"),
                     ("39", "I2S_OUT_WS"), ("41", "I2S_OUT_DAT"), ("42", "EXP_MP5"), ("45", "FSW1"), ("46", "FSW2"),
                     ("47", "LED1"), ("50", "LED2"), ("61", "EXP_MP11"), ("66", "EXP_MP12"), ("69", "EXP_MP13")):
        hl(sh, "U5." + pin, net)
    return sh


# ======================================================================= AUDIO
def audio_sheet():
    sh = Sheet()
    T = sh.text
    T("Audio: instrument in -> TLV9062 buffer -> PCM1808 ADC (5 V analog, slave, I2S) | PCM5102A DAC -> /2 + VBIAS -> buffer -> line out", -25, -8, 2, True)
    sh.add("J2", "FXV1:Jack_6.35_TS", -20, 30, value="IN", fp=JACKFP, fields=((-20, 22, None), (-20, 38, None)), extra=JACKNOTE)
    sh.nc("J2.R")
    sh.power("GND", sh.stub("J2.S", 2.54, 0))
    tip = sh.pin("J2", "T")
    C(sh, "1uF", tip[0] + 3.81, tip[1], rot=90, fields="T")
    cin = cc()
    nA = sh.pin(cin, "2")
    sh.wire(tip, cin + ".1")
    R(sh, "1M", nA[0], nA[1] - 3.81)
    sh.wire(nA, rr() + ".2")
    sh.power("VBIAS", rr() + ".1")
    R(sh, "10k", nA[0] + 3.81, nA[1], rot=90, fields="T")
    sh.wire(nA, rr() + ".1")
    nB = sh.pin(rr(), "2")
    C(sh, "100pF", nB[0], nB[1] + 3.81)
    sh.wire(nB, cc() + ".1")
    sh.power("GND", cc() + ".2")
    yA = tip[1]
    OPX = 108.0
    OPY = yA + 7.62
    sh.add("U6", "FXV1:TLV9062", OPX, OPY, value="TLV9062IDR", fp="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", lcsc="C398355",
           fields=((OPX, OPY - 16, None), (OPX, OPY + 16, None)))
    sh.power("+5VA", sh.stub("U6.8", 0, -2.54))
    sh.power("GND", sh.stub("U6.4", 0, 2.54))
    cap_rail(sh, "100nF", "5VA", OPX + 10, OPY - 26)
    sh.wire(nB, "U6.3")
    oa = sh.stub("U6.1", 5.08, 0)
    ia = sh.stub("U6.2", 5.08, 0)
    sh.wire(oa, ia)
    R(sh, "470R", oa[0] + 3.81, oa[1], rot=90, fields="T")
    sh.wire(oa, rr() + ".1")
    nX = sh.pin(rr(), "2")
    C(sh, "1nF", nX[0], nX[1] + 3.81)
    sh.wire(nX, cc() + ".1")
    sh.power("GND", cc() + ".2")
    C(sh, "1uF", nX[0] + 3.81, nX[1], rot=90, fields="T")
    sh.wire(nX, cc() + ".1")
    cadc = cc()
    # ---- PCM1808
    adc_in = sh.pin(cadc, "2")
    PX = adc_in[0] + 12.7 + 10.16
    PY = oa[1] + 10.16
    sh.add("U7", "FXV1:PCM1808", PX, PY, value="PCM1808PWR", fp="Package_SO:TSSOP-14_4.4x5mm_P0.65mm", lcsc="C55513",
           fields=((PX, PY - 19, None), (PX, PY + 19, None)))
    vl = sh.stub("U7.13", -2.54, 0)
    vr = sh.stub("U7.14", -2.54, 0)
    sh.wire(vl, vr)
    sh.wire(cadc + ".2", vl)
    for p in ("12", "10", "11"):
        gnd(sh, "U7." + p)
    vf = sh.stub("U7.1", -2.54, 0)
    C(sh, "100nF", vf[0], vf[1] + 3.81)
    sh.wire(vf, cc() + ".1")
    sh.power("GND", cc() + ".2")
    C(sh, "10uF", vf[0] - 7.62, vf[1] + 3.81)
    sh.wire(vf, (vf[0] - 7.62, vf[1]), cc() + ".1")
    sh.power("GND", cc() + ".2")
    sh.power("+5VA", sh.stub("U7.3", 0, -2.54))
    sh.power("+3V3", sh.stub("U7.4", 0, -2.54))
    sh.power("GND", sh.stub("U7.2", 0, 2.54))
    sh.power("GND", sh.stub("U7.5", 0, 2.54))
    cap_row(sh, [("100nF", "5VA"), ("10uF", "5VA"), ("100nF", "3V3"), ("10uF", "3V3")], PX - 15, PY - 28)
    sc = sh.stub("U7.6", 2.54, 0)
    R(sh, "47R", sc[0] + 3.81, sc[1], rot=90, fields="T")
    sh.wire(sc, rr() + ".1")
    sh.hlabel("MCLK", sh.stub(rr() + ".2", 2.54, 0), 0)
    hl(sh, "U7.7", "I2S_IN_WS")
    hl(sh, "U7.8", "I2S_IN_BCK")
    hl(sh, "U7.9", "I2S_IN_DAT")
    # ---- DAC: OUTL row == op amp +IN B row
    yB = sh.pin("U6", "5")[1]
    QX = 34
    QY = yB + 12.7
    sh.add("U8", "FXV1:PCM5102A", QX, QY, value="PCM5102APWR", fp="Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", lcsc="C107671",
           fields=((QX, QY - 24, None), (QX, QY + 24, None)))
    hl(sh, "U8.14", "I2S_OUT_DAT")
    hl(sh, "U8.13", "I2S_OUT_BCK")
    hl(sh, "U8.15", "I2S_OUT_WS")
    for p in ("12", "16", "11", "10"):
        gnd(sh, "U8." + p)
    sh.power("+3V3", sh.stub("U8.17", -2.54, 0))
    sh.power("+3.3VA", sh.stub("U8.8", 0, -2.54))
    sh.power("+3.3VA", sh.stub("U8.1", 0, -2.54))
    sh.power("+3V3", sh.stub("U8.20", 0, -2.54))
    for p in ("9", "3", "19"):
        sh.power("GND", sh.stub("U8." + p, 0, 2.54))
    cap_row(sh, [("100nF", "3V3A"), ("10uF", "3V3A"), ("100nF", "3V3A"), ("10uF", "3V3A"), ("100nF", "3V3"),
                 ("10uF", "3V3")], QX - 23, QY + 32)
    cp, cm = sh.stub("U8.2", 5.08, 0), sh.stub("U8.4", 5.08, 0)
    C(sh, "2.2uF", cp[0], cp[1] + 3.81)
    sh.wire(cp, cc() + ".1")
    sh.wire(cm, cc() + ".2")
    vn = sh.stub("U8.5", 5.08, 0)
    C(sh, "2.2uF", vn[0], vn[1] + 3.81)
    sh.wire(vn, cc() + ".1")
    sh.power("GND", cc() + ".2")
    ld = sh.stub("U8.18", 5.08, 0)
    C(sh, "100nF", ld[0], ld[1] + 3.81)
    sh.wire(ld, cc() + ".1")
    sh.power("GND", cc() + ".2")
    sh.nc("U8.7")
    ol = sh.pin("U8", "6")
    x0 = 70.0
    sh.wire("U8.6", (x0, ol[1]))
    R(sh, "470R", x0 + 3.81, ol[1], rot=90, fields="T")
    sh.wire((x0, ol[1]), rr() + ".1")
    y1 = sh.pin(rr(), "2")
    C(sh, "2.2nF", y1[0], y1[1] + 3.81)
    sh.wire(y1, cc() + ".1")
    sh.power("GND", cc() + ".2")
    C(sh, "10uF/16V", y1[0] + 3.81, y1[1], rot=90, fields="T")
    sh.wire(y1, cc() + ".1")
    z = sh.pin(cc(), "2")
    R(sh, "10k", z[0] + 3.81, z[1], rot=90, fields="T")
    sh.wire(z, rr() + ".1")
    q_ = sh.pin(rr(), "2")
    R(sh, "10k", q_[0], q_[1] + 3.81)
    sh.wire(q_, rr() + ".1")
    sh.power("VBIAS", rr() + ".2", rot=180)
    sh.wire(q_, "U6.5")
    # ---- output buffer B -> coupling -> jack
    ob = sh.stub("U6.7", 5.08, 0)
    ib = sh.stub("U6.6", 5.08, 0)
    sh.wire(ob, ib)
    yO = sh.pin("U7", "5")[1] + 14
    sh.wire(ib, (ib[0], yO))
    C(sh, "10uF/16V", ib[0] + 3.81, yO, rot=90, fields="T")
    sh.wire((ib[0], yO), cc() + ".1")
    oc = sh.pin(cc(), "2")
    R(sh, "100R", oc[0] + 3.81, oc[1], rot=90, fields="T")
    sh.wire(oc, rr() + ".1")
    tipo = sh.pin(rr(), "2")
    R(sh, "100k", tipo[0] + 3.81, tipo[1] + 3.81)
    sh.wire(tipo, (tipo[0] + 3.81, tipo[1]), rr() + ".1")
    sh.power("GND", rr() + ".2")
    sh.add("J3", "FXV1:Jack_6.35_TS", tipo[0] + 20, tipo[1] + 2.54, mirror="y", value="OUT", fp=JACKFP,
           fields=((tipo[0] + 20, tipo[1] - 6, None), (tipo[0] + 20, tipo[1] + 12, None)), extra=JACKNOTE)
    sh.wire(tipo, "J3.T")
    sh.nc("J3.R")
    sh.power("GND", sh.stub("J3.S", -2.54, 0))
    # ---- VBIAS generator (power symbol net)
    T("VBIAS = +5VA / 2 (2x10k, filtered)", 30, yO + 22, 1.27)
    R(sh, "10k", 40, yO + 32)
    sh.power("+5VA", rr() + ".1")
    r_top = rr()
    R(sh, "10k", 40, yO + 32 + 7.62)
    sh.wire(r_top + ".2", rr() + ".1")
    sh.power("GND", rr() + ".2")
    mid = sh.pin(r_top, "2")
    sh.wire(mid, (mid[0] + 16, mid[1]))
    C(sh, "10uF", mid[0] + 8, mid[1] + 3.81)
    sh.power("GND", cc() + ".2")
    C(sh, "100nF", mid[0] + 16, mid[1] + 3.81)
    sh.power("GND", cc() + ".2")
    sh.power("VBIAS", (mid[0] + 16, mid[1]))
    sh.power("FLAG", (mid[0] + 16, mid[1]))
    return sh


# ======================================================================= UI
def ui_sheet():
    sh = Sheet()
    T = sh.text
    T("Controls: 6 pots on the ADAU1452 aux ADCs (3.3 V analog), 2 footswitch / button inputs, 2 LEDs, expansion header", 25.4, 14, 2, True)
    for i in range(6):
        x = 40 + 24 * i
        nm = "RV%d" % (i + 1)
        sh.add(nm, "Device:R_Potentiometer", x, 40, value="10k B", fp="Potentiometer_THT:Potentiometer_Alps_RK09L_Single_Vertical",
               lcsc="C7471751", fields=((x - 3, 30, "left"), (x - 3, 50, "left")))
        sh.power("+3.3VA", nm + ".1")
        sh.power("GND", nm + ".3")
        w = sh.pin(nm, "2")
        R(sh, "1k", w[0] + 3.81, w[1], rot=90, fields="T")
        n = sh.pin(rr(), "2")
        sh.wire(w, rr() + ".1")
        C(sh, "100nF", n[0], n[1] + 3.81)
        sh.wire(n, cc() + ".1")
        sh.power("GND", cc() + ".2")
        sh.hlabel("POT%d" % i, sh.stub(n, 5.08, 0), 0)
    # footswitch inputs: button + pull-up, external footswitch header (mirrored, pins face the node) on the left
    for i, net in enumerate(("FSW1", "FSW2")):
        x = 70
        y = 85 + 28 * i
        R(sh, "10k", x, y - 7.62)
        sh.power("+3V3", rr() + ".1")
        sh.wire(rr() + ".2", (x, y))
        sw = "SW%d" % (i + 3)
        sh.add(sw, "FXV1:SW_Tact_4P", x, y + 5.08, rot=90, value="BTN%d" % (i + 1), fp=SWFP, lcsc="C318884",
               fields=((x + 4, y + 2.5, "left"), (x + 4, y + 7.5, "left")))
        sh.wire((x, y), sw + ".3")
        sh.power("GND", sw + ".1")
        jn = "J%d" % (4 + i)
        sh.add(jn, "Connector_Generic:Conn_01x02", x - 25, y, mirror="y", value="FOOTSW%d" % (i + 1),
               fp="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", fields=((x - 25, y - 6, None), (x - 25, y + 6, None)),
               extra={"Note": "1=signal 2=GND: external footswitch in parallel with the button"})
        sh.wire(jn + ".1", (x, y))
        sh.power("GND", sh.stub(jn + ".2", -2.54, 0))
        sh.hlabel(net, sh.stub((x, y), 10.16, 0), 0)
    for i, net in enumerate(("LED1", "LED2")):
        y = 150 + 12 * i
        R(sh, "1k", 70, y, rot=270, fields="T")
        sh.add("D%d" % (i + 2), "Device:LED", 58.38, y, value="LED%d" % (i + 1), fp="LED_SMD:LED_0603_1608Metric", lcsc="C2286", fields="T")
        sh.wire(rr() + ".2", "D%d.2" % (i + 2))
        sh.power("GND", "D%d.1" % (i + 2))
        sh.hlabel(net, sh.stub(rr() + ".1", 5.08, 0), 0)
    sh.add("J6", "Connector_Generic:Conn_01x06", 140, 160, value="EXPANSION",
           fp="Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", fields=((140, 148, None), (140, 175, None)))
    sh.power("+3V3", sh.stub("J6.1", -2.54, 0), 90)
    sh.power("GND", sh.stub("J6.2", -2.54, 0), 90)
    for k, net in enumerate(("EXP_MP5", "EXP_MP11", "EXP_MP12", "EXP_MP13")):
        sh.hlabel(net, sh.stub("J6.%d" % (k + 3), -5.08, 0), 180)
    return sh


# ======================================================================= root
SIG_ESP_R = ["SDA", "SCL", "ADAU_RST"]
AUDIO_SIGS = ["MCLK", "I2S_IN_BCK", "I2S_IN_WS", "I2S_IN_DAT", "I2S_OUT_BCK", "I2S_OUT_WS", "I2S_OUT_DAT"]
UI_SIGS = ["POT0", "POT1", "POT2", "POT3", "POT4", "POT5", "FSW1", "FSW2", "LED1", "LED2", "EXP_MP5", "EXP_MP11",
           "EXP_MP12", "EXP_MP13"]
UUID = {"POWER": "6a1f0c10-0000-4000-8000-000000000001", "ESP32": "6a1f0c10-0000-4000-8000-000000000002",
        "DSP": "6a1f0c10-0000-4000-8000-000000000003", "AUDIO": "6a1f0c10-0000-4000-8000-000000000004",
        "UI": "6a1f0c10-0000-4000-8000-000000000005"}


def root(out):
    st = 5.08
    y0 = 50.8
    usb = [("USB_DN", y0), ("USB_DP", y0 + st)]
    i2c = [(n, y0 + st * i) for i, n in enumerate(SIG_ESP_R)]
    aud = [(n, y0 + st * i) for i, n in enumerate(AUDIO_SIGS)]
    ui_y0 = y0 + st * (len(AUDIO_SIGS) + 2)
    ui = [(n, ui_y0 + st * i) for i, n in enumerate(UI_SIGS)]
    X = {"POWER": 20, "ESP32": 110, "DSP": 210, "AUDIO": 330, "UI": 330}
    W = {"POWER": 50, "ESP32": 55, "DSP": 60, "AUDIO": 50, "UI": 50}
    Y = {"POWER": 40, "ESP32": 40, "DSP": 40, "AUDIO": 40, "UI": ui_y0 - 6.35}
    H = {"POWER": 30, "ESP32": 40, "DSP": ui[-1][1] - 40 + 12.7, "AUDIO": aud[-1][1] - 40 + 6.35,
         "UI": ui[-1][1] - (ui_y0 - 6.35) + 6.35}
    sheets = [
        dict(name="POWER", file="power.kicad_sch", uuid=UUID["POWER"], page=2, pins=[(n, "R", y) for n, y in usb]),
        dict(name="ESP32", file="esp32.kicad_sch", uuid=UUID["ESP32"], page=3,
             pins=[(n, "L", y) for n, y in usb] + [(n, "R", y) for n, y in i2c]),
        dict(name="DSP", file="dsp.kicad_sch", uuid=UUID["DSP"], page=4,
             pins=[(n, "L", y) for n, y in i2c] + [(n, "R", y) for n, y in aud + ui]),
        dict(name="AUDIO", file="audio.kicad_sch", uuid=UUID["AUDIO"], page=5, pins=[(n, "L", y) for n, y in aud]),
        dict(name="UI", file="ui.kicad_sch", uuid=UUID["UI"], page=6, pins=[(n, "L", y) for n, y in ui]),
    ]
    for s in sheets:
        s["x"], s["y"], s["w"], s["h"] = snap(X[s["name"]]), snap(Y[s["name"]]), snap(W[s["name"]]), snap(H[s["name"]])
    S = {s["name"]: s for s in sheets}
    right = lambda nm: S[nm]["x"] + S[nm]["w"]
    wires = []
    for n, y in usb:
        wires.append((right("POWER"), y, S["ESP32"]["x"], y))
    for n, y in i2c:
        wires.append((right("ESP32"), y, S["DSP"]["x"], y))
    for n, y in aud:
        wires.append((right("DSP"), y, S["AUDIO"]["x"], y))
    for n, y in ui:
        wires.append((right("DSP"), y, S["UI"]["x"], y))
    tb = ["title_block", ["title", q("FX-V1")], ["date", q("2026-12-03")], ["rev", q("1")],
          ["comment", "1", q("ADAU1452 programmable effects board (reverb etc.), 6.35 mm in/out, USB-C + ESP32-S3 loader")],
          ["comment", "2", q("PCM1808 ADC + PCM5102A DAC, 48 kHz, 5 V USB powered")]]
    write_root(out, tb, sheets, wires)


if __name__ == "__main__":
    prj = schgen.PRJ
    for name, fn, fname in (("POWER", power_sheet, "power"), ("ESP32", esp_sheet, "esp32"), ("DSP", dsp_sheet, "dsp"),
                            ("AUDIO", audio_sheet, "audio"), ("UI", ui_sheet, "ui")):
        sh = fn()
        write(sh, title(name), os.path.join(prj, fname + ".kicad_sch"), "/" + schgen.ROOT_UUID + "/" + UUID[name],
              "7b2e5d00-0000-4000-8000-00000000000" + str(list(UUID).index(name) + 1))
        print(name, len([r for r in sh.order if not r.startswith("#")]), "parts", len(sh.wires), "wires",
              len(sh.hlabels), "hier labels", len(sh.labels), "labels")
    root(schgen.SCH)
    print("root written")
