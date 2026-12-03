"""Generate FXV1.kicad_sch (A2): ADAU1452 guitar-pedal effects board, USB-C powered, ESP32-S3 loads/updates the DSP over I2C.
Real wires + power symbols; labels only where a signal jumps between blocks.  Run check_nets.py afterwards."""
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
RAIL = {"3V3": "+3V3", "1V2": "+1V2", "3V3A": "+3.3VA", "5VA": "+5VA", "5V": "VBUS"}

_n = {"R": 0, "C": 0}


def R(sh, val, x, y, rot=0, fields="R"):
    _n["R"] += 1
    return sh.add("R%d" % _n["R"], "Device:R", x, y, rot, value=val, fp=R0603, lcsc=LCSC_R[val], fields=fields)


def C(sh, val, x, y, rot=0, fields="R"):
    _n["C"] += 1
    lc, fp = LCSC_C[val]
    return sh.add("C%d" % _n["C"], "Device:C", x, y, rot, value=val.split("/")[0], fp=fp, lcsc=lc, fields=fields)


def cap_rail(sh, val, rail, x, y, fields="R"):
    """Decoupling cap between a rail and GND, vertical, own power symbols."""
    c = C(sh, val, x, y, fields=fields)
    sh.power(RAIL[rail], "C%d.1" % _n["C"])
    sh.power("GND", "C%d.2" % _n["C"])


def cap_row(sh, items, x0, y, pitch=7.62):
    for i, (val, rail) in enumerate(items):
        cap_rail(sh, val, rail, x0 + pitch * i, y, fields="R")


def stubwire(sh, pin, dx):
    return sh.stub(pin, dx, 0)


def lab(sh, pin, name, left=None, L=5.08):
    """Short stub + label on an IC pin; side from the pin's position relative to the part."""
    ref = pin.split(".")[0]
    px = sh.pin(ref, pin.split(".")[1])[0]
    if left is None:
        left = px < sh.parts[ref]["x"]
    e = sh.stub(pin, -L if left else L, 0)
    sh.label(name, e, 180 if left else 0)
    return e


def gnd(sh, pin, L=2.54):
    ref = pin.split(".")[0]
    px, py = sh.pin(ref, pin.split(".")[1])
    left = px < sh.parts[ref]["x"]
    e = sh.stub(pin, -L if left else L, 0)
    sh.power("GND", e)


def rail_pin(sh, pin, rail, up=True):
    ref = pin.split(".")[0]
    e = sh.stub(pin, 0, -2.54 if up else 2.54)
    sh.power("GND" if rail == "GND" else RAIL[rail], e)


def build():
    sh = Sheet()
    T = sh.text

    # ======================================================== USB-C
    T("USB-C: 5 V power + native USB to the ESP32-S3 (loads / updates the DSP)", 25.4, 30, 2, True)
    sh.add("J1", "Connector:USB_C_Receptacle_USB2.0_16P", 50.8, 66.04, value="USB-C",
           fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", lcsc="C165948",
           fields=((50.8, 40.64, None), (50.8, 43.18, None)))
    sh.wire("J1.A4", (121.92, 50.8))
    sh.power("VBUS", (121.92, 50.8))
    sh.power("FLAG", (71.12, 50.8))
    sh.power("VBUS", (76.2, 50.8))
    sh.wire("J1.A5", (91.44, 55.88), (91.44, 58.42))
    R(sh, "5.1k", 91.44, 62.23)
    sh.power("GND", "R1.2")
    sh.wire("J1.B5", (81.28, 58.42))
    R(sh, "5.1k", 81.28, 62.23)
    sh.power("GND", "R2.2")
    sh.wire("J1.A7", (71.12, 63.5), (71.12, 66.04))
    sh.wire("J1.B7", (71.12, 66.04))
    sh.label("USB_DN", (71.12, 63.5), 0)
    sh.wire("J1.A6", (71.12, 68.58), (71.12, 71.12))
    sh.wire("J1.B6", (71.12, 71.12))
    sh.label("USB_DP", (71.12, 71.12), 0)
    sh.nc("J1.A8")
    sh.nc("J1.B8")
    sh.power("GND", "J1.A1")
    sh.wire("J1.SH", (50.8, 88.9))
    sh.power("FLAG", (46.99, 88.9))
    sh.power("GND", (50.8, 88.9))
    # ESD on D+/D-
    sh.add("U1", "Power_Protection:USBLC6-2SC6", 99.06, 74, value="USBLC6-2SC6",
           fp="Package_TO_SOT_SMD:SOT-23-6", lcsc="C2827654", fields=((99.06, 66.5, None), (99.06, 81.5, None)))
    for p, n in (("1", "USB_DN"), ("6", "USB_DN"), ("3", "USB_DP"), ("4", "USB_DP")):
        px = sh.pin("U1", p)[0]
        e = sh.stub("U1." + p, -5.08 if px < 99.06 else 5.08, 0)
        sh.label(n, e, 180 if px < 99.06 else 0)
    sh.power("GND", sh.stub("U1.2", 0, 2.54))
    sh.power("VBUS", sh.stub("U1.5", 0, -2.54))

    # ======================================================== rails
    T("Rails: VBUS 5 V -> buck 3.3 V + buck 1.2 V (DSP core); ferrite-filtered 5 V / 3.3 V for the analog parts", 135, 30, 2, True)
    cap_row(sh, [("22uF", "5V"), ("10uF", "5V")], 125.73, 62)
    # +5VA
    sh.add("FB1", "Device:FerriteBead", 153, 62, value="600R@100MHz", fp="Inductor_SMD:L_0603_1608Metric",
           lcsc="C19633887", fields="R")
    sh.power("VBUS", "FB1.1")
    sh.wire("FB1.2", (153, 70))
    sh.power("+5VA", (153, 70))
    sh.power("FLAG", (153, 70))
    cap_row(sh, [("10uF", "5VA"), ("100nF", "5VA")], 163, 66)
    # +3.3VA
    sh.add("FB2", "Device:FerriteBead", 193, 62, value="600R@100MHz", fp="Inductor_SMD:L_0603_1608Metric",
           lcsc="C19633887", fields="R")
    sh.power("+3V3", "FB2.1")
    sh.wire("FB2.2", (193, 70))
    sh.power("+3.3VA", (193, 70))
    sh.power("FLAG", (193, 70))
    cap_row(sh, [("10uF", "3V3A"), ("100nF", "3V3A")], 203, 66)

    def buck(ref, x, y, rail, r1, r2, title):
        T(title, x - 12, y - 22, 1.5)
        sh.add(ref, "FXV1:AP63200", x, y, value="AP63200WU-7", fp="Package_TO_SOT_SMD:TSOT-23-6", lcsc="C2071868",
               fields=((x, y - 20.32, None), (x, y + 13, None)))
        sh.power("VBUS", sh.stub(ref + ".3", -2.54, 0))
        sh.power("VBUS", sh.stub(ref + ".2", -2.54, 0))
        sh.power("GND", sh.stub(ref + ".4", 0, 2.54))
        # input cap
        C(sh, "10uF", x - 15.24, y - 5.08)
        sh.power("VBUS", "C%d.1" % _n["C"])
        sh.power("GND", "C%d.2" % _n["C"])
        # bootstrap cap: BST (top) -> right -> down to SW stub
        b0 = sh.stub(ref + ".6", 0, -2.54)
        swx, swy = sh.stub(ref + ".5", 5.08, 0)
        cb = C(sh, "100nF", b0[0] + 3.81, b0[1], rot=90, fields="T")
        sh.wire(b0, "C%d.1" % _n["C"])
        sh.wire("C%d.2" % _n["C"], (swx, b0[1]), (swx, swy))
        # inductor
        _n_l = ref.replace("U", "L")
        sh.add(_n_l, "Device:L", swx + 3.81, swy, rot=90, value="2.2uH", fp="Inductor_SMD:L_1008_2520Metric",
               lcsc="C42455362", fields="T")
        sh.power(RAIL[rail], (swx + 7.62, swy))
        # feedback divider
        fb = sh.stub(ref + ".1", 15.24, 0)
        ra = R(sh, r1, fb[0], fb[1] - 3.81)
        ra_ref = "R%d" % _n["R"]
        rb = R(sh, r2, fb[0], fb[1] + 3.81)
        rb_ref = "R%d" % _n["R"]
        sh.wire(ref + ".1", fb)
        sh.power(RAIL[rail], ra_ref + ".1")
        sh.power("GND", rb_ref + ".2")
        # output caps
        for i in range(2):
            C(sh, "22uF", fb[0] + 10.16 + 7.62 * i, fb[1] - 3.81)
            sh.power(RAIL[rail], "C%d.1" % _n["C"])
            sh.power("GND", "C%d.2" % _n["C"])
        sh.power("FLAG", (swx + 7.62, swy))

    buck("U2", 150, 118, "3V3", "75k", "24k", "3.3 V buck (Vfb 0.8 V: 75k/24k = 3.30 V), 2.2 uH, 2x22 uF - datasheet Table 1")
    buck("U3", 150, 158, "1V2", "30.9k", "62k", "1.2 V DSP core buck (30.9k/62k = 1.20 V), same parts as Table 1")

    # ======================================================== ESP32-S3
    T("ESP32-S3-WROOM-1-N8: USB device, loads the DSP program/parameters over I2C and takes updates over USB", 25.4, 108, 2, True)
    UX, UY = 66, 190
    sh.add("U4", "RF_Module:ESP32-S3-WROOM-1", UX, UY, value="ESP32-S3-WROOM-1-N8",
           fp="RF_Module:ESP32-S3-WROOM-1", lcsc="C2913198",
           fields=((UX, UY - 33.02, None), (UX, UY + 33.02, None)))
    sh.power("+3V3", sh.stub("U4.2", 0, -2.54))
    sh.power("GND", "U4.1")
    cap_row(sh, [("10uF", "3V3"), ("100nF", "3V3")], UX + 20, UY - 30)
    sh.label("EN", sh.stub("U4.3", -7.62, 0), 180)
    sh.label("IO0", sh.stub("U4.27", -7.62, 0), 180)
    used = {"2", "1", "3", "27"}
    for pin, net in (("13", "USB_DN"), ("14", "USB_DP")):
        sh.label(net, sh.stub("U4." + pin, 7.62, 0), 0)
        used.add(pin)
    # GPIO map: IO4 SDA, IO5 SCL, IO6 ADAU reset, IO7 status LED
    for pin, net in (("4", "ADAU_SDA"), ("5", "ADAU_SCL"), ("6", "ADAU_RST"), ("7", "LED_STATUS")):
        sh.label(net, sh.stub("U4." + pin, -7.62, 0), 180)
        used.add(pin)
    for n in sh.parts["U4"]["pins"]:
        if n not in used and n not in ("40", "41"):
            sh.nc("U4." + n)
    # EN / BOOT
    T("Reset + boot: hold BOOT, tap RESET -> USB bootloader", 25.4, 236, 1.5, True)
    R(sh, "10k", 30, 246)
    sh.power("+3V3", "R%d.1" % _n["R"])
    sh.wire("R%d.2" % _n["R"], (30, 253))
    sh.label("EN", (22, 253), 180)
    sh.wire((22, 253), (52, 253))
    C(sh, "1uF", 40, 257)
    sh.wire("C%d.1" % _n["C"], (40, 253))
    sh.power("GND", "C%d.2" % _n["C"])
    sh.add("SW1", "FXV1:SW_Tact_4P", 52, 258.08, rot=90, value="RESET", fp=SWFP, lcsc="C318884",
           fields=((56, 255.5, "left"), (56, 260.5, "left")))
    sh.power("GND", "SW1.1")
    sh.label("IO0", (22, 270), 180)
    sh.wire((22, 270), (52, 270))
    sh.add("SW2", "FXV1:SW_Tact_4P", 52, 275.08, rot=90, value="BOOT", fp=SWFP, lcsc="C318884",
           fields=((56, 272.5, "left"), (56, 277.5, "left")))
    sh.power("GND", "SW2.1")
    # I2C pull-ups, ADAU reset pull-up, status LED (ESP32 side so the ADAU block stays label-only)
    T("I2C pull-ups + ADAU reset pull-up (DSP boots even if the ESP32 is still asleep) + status LED", 100, 236, 1.5, True)
    for i, (val, net) in enumerate((("2.2k", "ADAU_SDA"), ("2.2k", "ADAU_SCL"), ("10k", "ADAU_RST"))):
        x = 106 + 12 * i
        R(sh, val, x, 247)
        sh.power("+3V3", "R%d.1" % _n["R"])
        sh.wire("R%d.2" % _n["R"], (x, 254))
        sh.label(net, (x, 254), 0)
    R(sh, "1k", 150, 247)
    sh.label("LED_STATUS", sh.stub("R%d.1" % _n["R"], 0, -3.81), 90)
    sh.add("D1", "Device:LED", 150, 258, rot=270, value="STATUS", fp="LED_SMD:LED_0603_1608Metric", lcsc="C2286", fields="R")
    sh.wire("R%d.2" % _n["R"], "D1.2")
    sh.power("GND", "D1.1")

    # ======================================================== ADAU1452
    T("ADAU1452 SigmaDSP: 12.288 MHz crystal -> PLL, 48 kHz audio; I2C slave port from the ESP32; no self-boot", 255, 108, 2, True)
    DX, DY = 335, 215
    sh.add("U5", "FXV1:ADAU1452", DX, DY, value="ADAU1452WBCPZ-RL", fp="FXV1:LFCSP-72_10x10_P0.5_EP5.3", lcsc="C462188",
           fields=((DX, DY - 58.5, None), (DX, DY + 58.5, None)))
    # power pins
    sh.power("+1V2", sh.stub("U5.20", 0, -2.54))
    sh.power("+3V3", sh.stub("U5.2", 0, -2.54))
    sh.power("+3.3VA", sh.stub("U5.7", 0, -2.54))
    sh.power("+3.3VA", sh.stub("U5.15", 0, -2.54))
    for p in ("1", "6", "14"):
        sh.power("GND", sh.stub("U5." + p, 0, 2.54))
    # decoupling: 100 nF per power pin, 1 uF on the core, 10 uF bulk per rail (datasheet "PCB design considerations")
    DY0 = DY - 80
    cap_row(sh, [("100nF", "1V2")] * 4 + [("1uF", "1V2")] * 2 + [("10uF", "1V2")], DX - 30, DY0)
    cap_row(sh, [("100nF", "3V3")] * 4 + [("10uF", "3V3")], DX - 30, DY0 - 15)
    cap_row(sh, [("100nF", "3V3A"), ("10uF", "3V3A"), ("100nF", "3V3A"), ("10uF", "3V3A")], DX + 28, DY0 - 15)
    T("DVDD 1.2 V: 4x100 nF + 2x1 uF + 10 uF   IOVDD: 4x100 nF + 10 uF   AVDD / PVDD: 100 nF + 10 uF each", DX - 30, DY0 - 28, 1.27)
    # left side
    LP = lambda n: sh.pin("U5", n)
    # crystal
    xin, xout = LP("21"), LP("22")
    xc = xin[0] - 17.78 - 3.81
    yY = xin[1] + 20.32
    sh.add("Y1", "Device:Crystal", xc, yY, rot=0, value="12.288MHz", fp="Crystal:Crystal_SMD_HC49-SD", lcsc="C1986730", fields="T")
    sh.wire("U5.21", (xc - 3.81, xin[1]), (xc - 3.81, yY))
    R(sh, "100R", xout[0] - 2.54 - 3.81, xout[1], rot=90, fields="T")
    sh.wire("U5.22", "R%d.2" % _n["R"])
    sh.wire("R%d.1" % _n["R"], (xc + 3.81, xout[1]), (xc + 3.81, yY))
    for dx in (-3.81, 3.81):
        C(sh, "22pF", xc + dx, yY + 3.81)
        sh.power("GND", "C%d.2" % _n["C"])
    lab(sh, "U5.23", "MCLK")
    lab(sh, "U5.24", "ADAU_RST")
    gnd(sh, "U5.34")
    lab(sh, "U5.30", "ADAU_SDA")
    lab(sh, "U5.31", "ADAU_SCL")
    gnd(sh, "U5.33")
    gnd(sh, "U5.32")
    for i in range(6):
        lab(sh, "U5.%d" % (8 + i), "POT%d" % i)
    # PLL filter (datasheet Fig. 17): PLLFILT-150pF-PVDD, PLLFILT-4.3k-5.6nF-PVDD
    pf = LP("16")
    nx, ny = pf[0] - 5.08, pf[1]
    sh.wire("U5.16", (nx, ny))
    x1 = nx - 5.08
    C(sh, "150pF", x1, ny - 3.81)
    sh.power("+3.3VA", "C%d.1" % _n["C"])
    sh.wire((nx, ny), (x1, ny))
    x2 = x1 - 7.62
    sh.wire((x1, ny), (x2, ny))
    R(sh, "4.3k", x2, ny + 3.81)
    cx = "C%d" % _n["C"]
    rr = "R%d" % _n["R"]
    sh.wire(cx + ".2", (x1, ny))
    sh.wire((x2, ny), rr + ".1")
    C(sh, "5.6nF", x2, ny + 11.43)
    sh.power("+3.3VA", "C%d.2" % _n["C"])
    sh.wire(rr + ".2", "C%d.1" % _n["C"])
    gnd(sh, "U5.3")      # VDRIVE -> GND (external 1.2 V supply)
    gnd(sh, "U5.4")      # SPDIFIN
    # right side
    for pin, net in (("57", "I2S_IN_BCK"), ("58", "I2S_IN_WS"), ("59", "I2S_IN_DAT"), ("40", "I2S_OUT_BCK"),
                     ("39", "I2S_OUT_WS"), ("41", "I2S_OUT_DAT"), ("42", "EXP_MP5"), ("45", "FSW1"), ("46", "FSW2"),
                     ("47", "LED1"), ("50", "LED2"), ("61", "EXP_MP11"), ("66", "EXP_MP12"), ("69", "EXP_MP13")):
        lab(sh, "U5." + pin, net)

    # ======================================================== analog input
    T("Instrument input: 6.35 mm jack -> 1 uF -> 1 M to VBIAS -> TLV9062 buffer -> 1 uF -> PCM1808 (5 V analog, slave, I2S)", 440, 30, 2, True)
    sh.add("J2", "FXV1:Jack_6.35_TS", 440, 60, value="IN", fp="Connector_Audio:Jack_6.35mm_Neutrik_NJ3FD-V_Vertical",
           fields=((440, 50, None), (440, 70, None)),
           extra={"Note": "not stocked at LCSC: any T/R/S 1/4 in PCB jack (Neutrik NJ3FD-V footprint)"})
    sh.nc("J2.R")
    sh.power("GND", sh.stub("J2.S", 2.54, 0))
    tip = sh.pin("J2", "T")
    C(sh, "1uF", tip[0] + 3.81, tip[1], rot=90, fields="T")
    cin = "C%d" % _n["C"]
    nA = sh.pin(cin, "2")
    R(sh, "1M", nA[0], nA[1] - 3.81)
    sh.wire(nA, "R%d.2" % _n["R"])
    sh.label("VBIAS", sh.stub("R%d.1" % _n["R"], 0, -2.54), 90)
    R(sh, "10k", nA[0] + 3.81, nA[1], rot=90, fields="T")
    sh.wire(nA, "R%d.1" % _n["R"])
    nB = sh.pin("R%d" % _n["R"], "2")
    C(sh, "100pF", nB[0], nB[1] + 3.81)
    sh.wire(nB, "C%d.1" % _n["C"])
    sh.power("GND", "C%d.2" % _n["C"])
    OPX, OPY = 490, 62.54
    sh.add("U6", "FXV1:TLV9062", OPX, OPY, value="TLV9062IDR", fp="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", lcsc="C398355",
           fields=((OPX, OPY - 14, None), (OPX, OPY + 14, None)))
    sh.power("+5VA", sh.stub("U6.8", 0, -2.54))
    sh.power("GND", sh.stub("U6.4", 0, 2.54))
    cap_rail(sh, "100nF", "5VA", OPX + 14, OPY - 10)
    sh.wire(nB, "U6.3")
    # follower A: OUT A and -IN A on the same side, joined
    oa = sh.stub("U6.1", 5.08, 0)
    ia = sh.stub("U6.2", 5.08, 0)
    sh.wire(oa, ia)
    R(sh, "470R", oa[0] + 3.81, oa[1], rot=90, fields="T")
    ra = "R%d" % _n["R"]
    sh.wire(oa, ra + ".1")
    nX = sh.pin(ra, "2")
    C(sh, "1nF", nX[0], nX[1] + 3.81)
    sh.wire(nX, "C%d.1" % _n["C"])
    sh.power("GND", "C%d.2" % _n["C"])
    C(sh, "1uF", nX[0] + 3.81, nX[1], rot=90, fields="T")
    sh.wire(nX, "C%d.1" % _n["C"])
    cadc = "C%d" % _n["C"]
    # follower B (output buffer): +IN B from the DAC block, OUT B to the DAC block
    sh.label("DAC_OUT", sh.stub("U6.5", -5.08, 0), 180)
    ob = sh.stub("U6.7", 5.08, 0)
    ib = sh.stub("U6.6", 5.08, 0)
    sh.wire(ob, ib)
    sh.label("BUF_OUT", ob, 0)
    sh.nc("U6.2") if False else None

    # VBIAS: 2.5 V mid-rail for the op-amps (2x10k from +5VA, filtered)
    T("VBIAS = +5VA / 2", 440, 86, 1.27)
    R(sh, "10k", 450, 92)
    sh.power("+5VA", "R%d.1" % _n["R"])
    r1 = "R%d" % _n["R"]
    R(sh, "10k", 450, 99.62)
    sh.wire(r1 + ".2", "R%d.1" % _n["R"])
    sh.power("GND", "R%d.2" % _n["R"])
    nb = sh.pin(r1, "2")
    sh.wire(nb, (nb[0] + 16, nb[1]))
    C(sh, "10uF", nb[0] + 8, nb[1] + 3.81)
    sh.power("GND", "C%d.2" % _n["C"])
    C(sh, "100nF", nb[0] + 16, nb[1] + 3.81)
    sh.power("GND", "C%d.2" % _n["C"])
    sh.label("VBIAS", (nb[0] + 16, nb[1]), 0)

    # ======================================================== PCM1808
    PX, PY = 545, 67.62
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
    sh.wire(vf, "C%d.1" % _n["C"])
    sh.power("GND", "C%d.2" % _n["C"])
    C(sh, "10uF", vf[0] - 7.62, vf[1] + 3.81)
    sh.wire(vf, (vf[0] - 7.62, vf[1]), "C%d.1" % _n["C"])
    sh.power("GND", "C%d.2" % _n["C"])
    sh.power("+5VA", sh.stub("U7.3", 0, -2.54))
    sh.power("+3V3", sh.stub("U7.4", 0, -2.54))
    sh.power("GND", sh.stub("U7.2", 0, 2.54))
    sh.power("GND", sh.stub("U7.5", 0, 2.54))
    cap_row(sh, [("100nF", "5VA"), ("10uF", "5VA"), ("100nF", "3V3"), ("10uF", "3V3")], PX - 15, PY - 28)
    sc = sh.stub("U7.6", 2.54, 0)
    R(sh, "47R", sc[0] + 3.81, sc[1], rot=90, fields="T")
    sh.wire(sc, "R%d.1" % _n["R"])
    sh.label("MCLK", sh.stub("R%d.2" % _n["R"], 2.54, 0), 0)
    lab(sh, "U7.7", "I2S_IN_WS")
    lab(sh, "U7.8", "I2S_IN_BCK")
    lab(sh, "U7.9", "I2S_IN_DAT")

    # ======================================================== DAC + output
    T("Output: PCM5102A (3.3 V, 3-wire I2S from BCK) -> 470R/2.2n -> 10 uF -> /2 + VBIAS -> TLV9062 buffer -> 10 uF -> 6.35 mm jack", 440, 120, 2, True)
    QX, QY = 500, 160
    sh.add("U8", "FXV1:PCM5102A", QX, QY, value="PCM5102APWR", fp="Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", lcsc="C107671",
           fields=((QX, QY - 19, None), (QX, QY + 19, None)))
    lab(sh, "U8.14", "I2S_OUT_DAT")
    lab(sh, "U8.13", "I2S_OUT_BCK")
    lab(sh, "U8.15", "I2S_OUT_WS")
    for p in ("12", "16", "11", "10"):
        gnd(sh, "U8." + p)
    sh.power("+3V3", sh.stub("U8.17", -2.54, 0))
    sh.power("+3.3VA", sh.stub("U8.8", 0, -2.54))
    sh.power("+3.3VA", sh.stub("U8.1", 0, -2.54))
    sh.power("+3V3", sh.stub("U8.20", 0, -2.54))
    for p in ("9", "3", "19"):
        sh.power("GND", sh.stub("U8." + p, 0, 2.54))
    cap_row(sh, [("100nF", "3V3A"), ("10uF", "3V3A"), ("100nF", "3V3A"), ("10uF", "3V3A"), ("100nF", "3V3"),
                 ("10uF", "3V3")], QX - 23, QY - 30)
    # charge pump: CAPP-CAPM 2.2 uF, VNEG 2.2 uF to GND, LDOO 100 nF to GND (datasheet Fig. 33)
    cp, cm = sh.stub("U8.2", 5.08, 0), sh.stub("U8.4", 5.08, 0)
    C(sh, "2.2uF", cp[0], cp[1] + 3.81)
    sh.wire(cp, "C%d.1" % _n["C"])
    sh.wire(cm, "C%d.2" % _n["C"])
    vn = sh.stub("U8.5", 5.08, 0)
    C(sh, "2.2uF", vn[0], vn[1] + 3.81)
    sh.wire(vn, "C%d.1" % _n["C"])
    sh.power("GND", "C%d.2" % _n["C"])
    ld = sh.stub("U8.18", 5.08, 0)
    C(sh, "100nF", ld[0], ld[1] + 3.81)
    sh.wire(ld, "C%d.1" % _n["C"])
    sh.power("GND", "C%d.2" % _n["C"])
    sh.nc("U8.7")
    # OUTL -> 470R + 2.2 nF (datasheet RC) -> 10 uF -> label DAC_OUT (divider /2 + bias are on the op-amp side)
    ol = sh.stub("U8.6", 5.08, 0)
    R(sh, "470R", ol[0] + 3.81, ol[1], rot=90, fields="T")
    sh.wire(ol, "R%d.1" % _n["R"])
    y1 = sh.pin("R%d" % _n["R"], "2")
    C(sh, "2.2nF", y1[0], y1[1] + 3.81)
    sh.wire(y1, "C%d.1" % _n["C"])
    sh.power("GND", "C%d.2" % _n["C"])
    C(sh, "10uF/16V", y1[0] + 3.81, y1[1], rot=90, fields="T")
    sh.wire(y1, "C%d.1" % _n["C"])
    z = sh.pin("C%d" % _n["C"], "2")
    R(sh, "10k", z[0] + 3.81, z[1], rot=90, fields="T")
    sh.wire(z, "R%d.1" % _n["R"])
    q_ = sh.pin("R%d" % _n["R"], "2")
    R(sh, "10k", q_[0], q_[1] - 3.81)
    sh.wire(q_, "R%d.2" % _n["R"])
    sh.label("VBIAS", sh.stub("R%d.1" % _n["R"], 0, -2.54), 90)
    sh.label("DAC_OUT", sh.stub(q_, 5.08, 0), 0)
    # buffered signal -> 10 uF -> 100R -> jack, 100k bleed
    T("Output buffer (U6B) result -> line out", 440, 200, 1.5, True)
    sh.label("BUF_OUT", (445, 212), 180)
    sh.wire((445, 212), (448, 212))
    C(sh, "10uF/16V", 451.81, 212, rot=90, fields="T")
    sh.wire((448, 212), "C%d.1" % _n["C"])
    oc = sh.pin("C%d" % _n["C"], "2")
    R(sh, "100R", oc[0] + 3.81, oc[1], rot=90, fields="T")
    sh.wire(oc, "R%d.1" % _n["R"])
    tipo = sh.pin("R%d" % _n["R"], "2")
    R(sh, "100k", tipo[0] + 3.81, tipo[1] + 3.81)
    sh.wire(tipo, (tipo[0] + 3.81, tipo[1]), "R%d.1" % _n["R"])
    sh.power("GND", "R%d.2" % _n["R"])
    sh.add("J3", "FXV1:Jack_6.35_TS", tipo[0] + 20, tipo[1] + 2.54, value="OUT",
           fp="Connector_Audio:Jack_6.35mm_Neutrik_NJ3FD-V_Vertical",
           fields=((tipo[0] + 20, 202, None), (tipo[0] + 20, 222, None)),
           extra={"Note": "not stocked at LCSC: any T/R/S 1/4 in PCB jack (Neutrik NJ3FD-V footprint)"})
    sh.wire(tipo, "J3.T")
    sh.nc("J3.R")
    sh.power("GND", sh.stub("J3.S", 2.54, 0))

    # ======================================================== controls
    T("Controls: 6 pots on the ADAU1452 aux ADCs (3.3 V analog), 2 footswitch / button inputs, 2 LEDs, expansion header", 440, 235, 2, True)
    for i in range(6):
        x = 452 + 22 * i
        sh.add("RV%d" % (i + 1), "Device:R_Potentiometer", x, 262, value="10k B", fp="Potentiometer_THT:Potentiometer_Alps_RK09L_Single_Vertical",
               lcsc="C7471751", fields=((x - 3, 252, "left"), (x - 3, 272, "left")))
        sh.power("+3.3VA", "RV%d.1" % (i + 1))
        sh.power("GND", "RV%d.3" % (i + 1))
        w = sh.pin("RV%d" % (i + 1), "2")
        R(sh, "1k", w[0] + 3.81, w[1], rot=90, fields="T")
        n = sh.pin("R%d" % _n["R"], "2")
        sh.wire(w, "R%d.1" % _n["R"])
        C(sh, "100nF", n[0], n[1] + 3.81)
        sh.wire(n, "C%d.1" % _n["C"])
        sh.power("GND", "C%d.2" % _n["C"])
        sh.label("POT%d" % i, sh.stub(n, 2.54, 0), 0)
    for i, net in enumerate(("FSW1", "FSW2")):
        x = 452 + 22 * i
        y = 295
        R(sh, "10k", x, y - 7.62)
        sh.power("+3V3", "R%d.1" % _n["R"])
        sh.wire("R%d.2" % _n["R"], (x, y))
        sh.label(net, (x, y), 0)
        sh.add("SW%d" % (i + 3), "FXV1:SW_Tact_4P", x, y + 5.08, rot=90, value="BTN%d" % (i + 1), fp=SWFP, lcsc="C318884",
               fields=((x + 4, y + 2.5, "left"), (x + 4, y + 7.5, "left")))
        sh.wire((x, y), "SW%d.3" % (i + 3))
        sh.power("GND", "SW%d.1" % (i + 3))
    sh.add("J4", "Connector_Generic:Conn_01x04", 500, 300, value="FOOTSWITCH", fp="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
           fields=((500, 291, None), (500, 312, None)),
           extra={"Note": "1=FSW1 2=GND 3=FSW2 4=GND: external footswitches in parallel with BTN1/BTN2"})
    sh.label("FSW1", sh.stub("J4.1", -5.08, 0), 180)
    sh.power("GND", sh.stub("J4.2", -2.54, 0))
    sh.label("FSW2", sh.stub("J4.3", -5.08, 0), 180)
    sh.power("GND", sh.stub("J4.4", -2.54, 0))
    for i, net in enumerate(("LED1", "LED2")):
        y = 335 + 12 * i
        sh.label(net, (448, y), 180)
        sh.wire((448, y), (452, y))
        R(sh, "1k", 455.81, y, rot=90, fields="T")
        sh.wire((452, y), "R%d.1" % _n["R"])
        a = sh.pin("R%d" % _n["R"], "2")
        sh.add("D%d" % (i + 2), "Device:LED", a[0] + 3.81, y, rot=180, value="LED%d" % (i + 1), fp="LED_SMD:LED_0603_1608Metric",
               lcsc="C2286", fields="T")
        sh.wire(a, "D%d.2" % (i + 2))
        sh.power("GND", "D%d.1" % (i + 2))
    sh.add("J5", "Connector_Generic:Conn_01x06", 540, 330, value="EXPANSION", fp="Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical",
           fields=((540, 318, None), (540, 345, None)))
    sh.power("+3V3", sh.stub("J5.1", -2.54, 0), 90)
    sh.power("GND", sh.stub("J5.2", -2.54, 0), 90)
    for k, net in enumerate(("EXP_MP5", "EXP_MP11", "EXP_MP12", "EXP_MP13")):
        sh.label(net, sh.stub("J5.%d" % (k + 3), -5.08, 0), 180)
    return sh, None


if __name__ == "__main__":
    sh, tb = build()
    tb = ["title_block", ["title", q("FX-V1")], ["date", q("2026-12-03")], ["rev", q("1")],
          ["comment", "1", q("ADAU1452 programmable effects board (reverb etc.), 6.35 mm in/out, USB-C + ESP32-S3 loader")],
          ["comment", "2", q("PCM1808 ADC + PCM5102A DAC, 48 kHz, 5 V USB powered")]]
    write(sh, tb)
    print("wrote", schgen.SCH, "-", len([r for r in sh.order if not r.startswith("#")]), "parts,", len(sh.wires), "wires,",
          len(sh.labels), "labels,", len(sh.junctions), "junctions")
