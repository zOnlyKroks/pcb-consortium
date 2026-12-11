"""Generate the LightningWeather schematic: root + power / mcu (ESP32-S3 + screen) / sensors / lightning sheets.

Do NOT re-run once the user has edited the project in KiCad (they tidy the sheets by hand).
Run with KiCad's python.  Pin positions are asserted against intended coordinates where wires depend on them.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import *

R0603, C0603, C0805 = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric"
SOT23, SOT235, SOT236 = "Package_TO_SOT_SMD:SOT-23", "Package_TO_SOT_SMD:SOT-23-5", "Package_TO_SOT_SMD:SOT-23-6"
LCSC_R = {"10k": "C25804", "1k": "C21190", "5.1k": "C23186"}
LCSC_C = {"10uF": "C19702", "1uF": "C15849", "22uF": "C45783", "100nF": "C49678"}


def at(sh, spec, xy):
    got = sh.P(spec)
    assert (abs(got[0] - xy[0]) < 1e-6 and abs(got[1] - xy[1]) < 1e-6), "%s: %s is at %s, expected %s" % (sh.name, spec, got, xy)


def Rr(sh, ref, val, x, y, rot=0, fields="R", **kw):
    return sh.add(ref, "Device:R", x, y, rot, value=val, fp=R0603, lcsc=LCSC_R.get(val, ""), fields=fields, **kw)


def Cc(sh, ref, val, x, y, rot=0, fields="R", fp=None, **kw):
    fp = fp or {"22uF": C0805, "100nF": C0805}.get(val, C0603)
    return sh.add(ref, "Device:C", x, y, rot, value=val, fp=fp, lcsc=LCSC_C.get(val, ""), fields=fields, **kw)


def cap_rail(sh, ref, val, x, y, rail="+3V3", fields="R", **kw):
    """Capacitor with its own power symbols directly on both pins (pin 1 up)."""
    Cc(sh, ref, val, x, y, fields=fields, **kw)
    sh.power(rail, ref + ".1")
    sh.power("GND", ref + ".2")


def connect(sh, ref, num, kind, arg=None, shape=None, L=2.54):
    """Short stub from a pin (outward direction from the symbol-local pin position), ended by a power symbol / label /
    hierarchical label.  kind: pwr | lbl | hl | nc."""
    p = sh.parts[ref]
    lx, ly = p["pins"][str(num)]
    if kind == "nc":
        sh.nc(ref + "." + str(num))
        return
    if abs(lx) > abs(ly):
        d, ang = (1 if lx > 0 else -1, 0), (0 if lx > 0 else 180)
    else:
        d, ang = (0, -1 if ly > 0 else 1), (90 if ly > 0 else 270)
    a = sh.pin(ref, num)
    end = sh.stub(ref + "." + str(num), d[0] * L, d[1] * L)
    if kind == "pwr":
        rot = 0
        if arg in ("GND",) and d[1] < 0:
            rot = 180
        if arg not in ("GND",) and d[1] > 0:
            rot = 180
        sh.power(arg, end, rot=rot)
    elif kind == "lbl":
        sh.label(arg, end, ang)
    elif kind == "hl":
        sh.hlabel(arg, end, ang, shape)


# ============================================================ power / USB-C / IP5306 / 3V3
def build_power():
    sh = Sheet("USB-C and power", "power.kicad_sch", 2, title="LightningWeather - USB-C, IP5306 charger + 5 V boost, 3V3")
    T = sh.text
    T("USB-C (charge + native USB programming)", 38.1, 40.64, 2, True)
    sh.add("J1", "Connector:USB_C_Receptacle_USB2.0_16P", 50.8, 76.2, value="USB-C",
           fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", lcsc="C165948",
           fields=((50.8, 50.8, None), (50.8, 53.34, None)))
    at(sh, "J1.A4", (66.04, 60.96))
    sh.wire("J1.A4", (91.44, 60.96))
    sh.power("VBUS", (91.44, 60.96))
    sh.power("PWR_FLAG", (78.74, 60.96))
    Rr(sh, "R1", "5.1k", 76.2, 63.5, rot=90, fields=((76.2, 66.04, None), (76.2, 67.94, None)))
    at(sh, "R1.1", (72.39, 63.5))
    sh.wire("J1.A5", (71.12, 66.04), (71.12, 63.5), "R1.1")
    sh.power("GND", "R1.2")
    Rr(sh, "R2", "5.1k", 91.44, 68.58, rot=90, fields=((91.44, 73.0, None), (91.44, 74.9, None)))
    at(sh, "R2.1", (87.63, 68.58))
    sh.wire("J1.B5", "R2.1")
    sh.power("GND", "R2.2")
    sh.wire("J1.A7", (71.12, 73.66), (71.12, 76.2))
    sh.wire("J1.B7", (71.12, 76.2))
    sh.wire((71.12, 76.2), (101.6, 76.2), (101.6, 83.82), (106.68, 83.82))
    sh.wire("J1.A6", (76.2, 78.74), (76.2, 81.28))
    sh.wire("J1.B6", (76.2, 81.28))
    sh.wire((76.2, 81.28), (96.52, 81.28), (96.52, 86.36), (106.68, 86.36))
    sh.nc("J1.A8")
    sh.nc("J1.B8")
    sh.wire("J1.A1", (50.8, 101.6), (50.8, 104.14))
    sh.power("GND", (50.8, 104.14))
    sh.wire((50.8, 101.6), (55.88, 101.6))
    sh.power("PWR_FLAG", (55.88, 101.6))
    sh.power("GND", "J1.SH")

    sh.add("U1", "Power_Protection:USBLC6-2SC6", 111.76, 83.82, value="USBLC6-2SC6", fp=SOT236, lcsc="C2687116",
           fields=((116.84, 91.44, "left"), (116.84, 93.98, "left")))
    at(sh, "U1.1", (106.68, 83.82))
    at(sh, "U1.3", (106.68, 86.36))
    sh.power("VBUS", "U1.5")
    sh.power("GND", "U1.2")
    sh.wire("U1.6", (121.92, 83.82))
    sh.hlabel("USB_DN", (121.92, 83.82), 0, "bidirectional")
    sh.wire("U1.4", (121.92, 86.36))
    sh.hlabel("USB_DP", (121.92, 86.36), 0, "bidirectional")

    # ---- IP5306: charger + 5 V boost + power path (datasheet V1.10, typical application)
    T("IP5306: 2.1 A charger, 5 V / 2.1 A boost (VOUT), power path. KEY = power button (short press on, long press off)", 127.0, 40.64, 2, True)
    sh.add("U2", "LightningWeather:IP5306", 160.02, 76.2, value="IP5306", lcsc="C181692",
           fields=((160.02, 62.23, None), (160.02, 93.98, None)),
           extra={"Note": "Injoinic IP5306 (4.20 V battery version), eSOP-8. Needs a KEY press to start from battery only."})
    at(sh, "U2.1", (149.86, 71.12))
    at(sh, "U2.5", (149.86, 73.66))
    at(sh, "U2.8", (149.86, 76.2))
    at(sh, "U2.7", (149.86, 78.74))
    at(sh, "U2.6", (170.18, 71.12))
    sh.power("GND", "U2.9")
    for n in (2, 3, 4):
        sh.nc("U2.%d" % n)
    # VIN from VBUS + input caps
    sh.wire((91.44, 60.96), (139.7, 60.96), (139.7, 71.12), "U2.1")
    sh.wire((139.7, 66.04), (134.62, 66.04))
    sh.wire((134.62, 66.04), (127.0, 66.04))
    Cc(sh, "C1", "10uF", 134.62, 69.85, fields="L")
    at(sh, "C1.1", (134.62, 66.04))
    sh.power("GND", "C1.2")
    Rr(sh, "R3", "2R", 127.0, 69.85, fields="L")
    at(sh, "R3.1", (127.0, 66.04))
    Cc(sh, "C6", "10uF", 127.0, 77.47, fields="L")
    at(sh, "C6.1", (127.0, 73.66))
    sh.power("GND", "C6.2")
    # SW -> L1 -> battery node
    sh.wire("U2.7", (147.32, 78.74), (147.32, 96.52), (153.67, 96.52))
    sh.add("L1", "Device:L", 157.48, 96.52, rot=90, value="1uH", fp="LightningWeather:IND-SMD_L5.8-W5.2", lcsc="C5289411",
           fields=((157.48, 91.44, None), (157.48, 101.6, None)), extra={"Note": "XR XRCD54-1R0M, 5.9 A; datasheet asks for 1 uH"})
    at(sh, "L1.1", (153.67, 96.52))
    at(sh, "L1.2", (161.29, 96.52))
    sh.wire("L1.2", (177.8, 96.52))
    # VOUT = +5V rail with 3 x 22 uF
    sh.wire("U2.8", (144.78, 76.2), (144.78, 106.68), (167.64, 106.68))
    sh.power("+5V", (144.78, 106.68))
    for ref, x in (("C2", 152.4), ("C3", 160.02), ("C4", 167.64)):
        Cc(sh, ref, "22uF", x, 110.49, fields="R", extra={"hide_value": False})
        at(sh, ref + ".1", (x, 106.68))
        sh.power("GND", ref + ".2")
    # KEY button
    sh.wire("U2.5", (142.24, 73.66), (142.24, 124.46), (143.51, 124.46))
    sh.add("R4", "Device:R", 147.32, 124.46, rot=90, value="10k", fp=R0603, lcsc="C25804",
           fields=((147.32, 121.0, None), (147.32, 122.9, None)))
    at(sh, "R4.1", (143.51, 124.46))
    at(sh, "R4.2", (151.13, 124.46))
    sh.add("SW1", "LightningWeather:SW_Tact_4P", 156.21, 124.46, value="PWR", lcsc="C318884",
           fields=((156.21, 119.38, None), (156.21, 129.54, None)))
    at(sh, "SW1.1", (151.13, 124.46))
    sh.power("GND", "SW1.3")
    # battery node: x = 177.8
    sh.wire("U2.6", (177.8, 71.12))
    sh.wire((177.8, 71.12), (177.8, 101.6))
    sh.power("VBAT", (177.8, 71.12), rot=180)
    sh.power("PWR_FLAG", (177.8, 83.82))
    sh.wire((177.8, 101.6), (228.6, 101.6))
    Cc(sh, "C5", "22uF", 185.42, 105.41, fields="R")
    at(sh, "C5.1", (185.42, 101.6))
    sh.power("GND", "C5.2")
    Rr(sh, "R5", "2R", 193.04, 105.41, fields="R")
    at(sh, "R5.1", (193.04, 101.6))
    Cc(sh, "C7", "10uF", 193.04, 116.84, fields="R")
    at(sh, "C7.1", (193.04, 113.03))
    sh.wire("R5.2", "C7.1")
    sh.power("GND", "C7.2")
    T("R5 + C7: 2R / 10uF snubber on BAT as in the datasheet", 187.0, 125.0)
    # reverse-battery protection: P-FET, source on the load side, drain on the battery connector, gate to GND.
    # Right polarity: body diode conducts, then Vgs = -Vbat turns the FET on (works both ways, so charging is fine).
    sh.add("Q1", "Transistor_FET:Q_PMOS_GSD", 226.06, 96.52, value="AO3401A", fp=SOT23, lcsc="C15127",
           fields=((231.14, 94.0, "left"), (231.14, 96.52, "left")),
           extra={"Note": "reverse-battery protection, Rds(on) about 50 mOhm"})
    at(sh, "Q1.2", (228.6, 101.6))
    at(sh, "Q1.3", (228.6, 91.44))
    g = sh.P("Q1.1")
    sh.wire("Q1.1", (g[0] - 2.54, g[1]))
    sh.power("GND", (g[0] - 2.54, g[1]))
    sh.add("J2", "Connector_Generic:Conn_01x02", 238.76, 91.44, value="LiPo 1S",
           fp="Connector_JST:JST_SH_SM02B-SRSS-TB_1x02-1MP_P1.00mm_Horizontal",
           fields=((238.76, 84.0, None), (238.76, 99.0, None)),
           extra={"Note": "1 = BAT+, 2 = GND. Q1 blocks a reversed cell; still check the cell's JST pinout"})
    at(sh, "J2.1", (233.68, 91.44))
    sh.wire("Q1.3", "J2.1")
    sh.power("GND", "J2.2")
    # battery sense -> ADC
    Rr(sh, "R6", "220k", 200.66, 105.41, fields="R")
    at(sh, "R6.1", (200.66, 101.6))
    Rr(sh, "R7", "220k", 200.66, 116.84, fields="R")
    at(sh, "R7.1", (200.66, 113.03))
    sh.wire("R6.2", "R7.1")
    sh.power("GND", "R7.2")
    Cc(sh, "C8", "100nF", 208.28, 115.57, fields="R")
    at(sh, "C8.1", (208.28, 111.76))
    sh.wire((200.66, 111.76), (213.36, 111.76))
    sh.power("GND", "C8.2")
    sh.hlabel("VBAT_SENSE", (213.36, 111.76), 0, "output")
    # 3V3 LDO
    T("3V3 LDO from the +5V rail (ESP32-S3 + sensors)", 220.0, 129.54, 2, True)
    sh.add("U3", "Regulator_Linear:AMS1117-3.3", 236.22, 139.7, value="AMS1117-3.3", fp="Package_TO_SOT_SMD:SOT-223-3_TabPin2",
           lcsc="C6186", fields=((236.22, 132.08, None), (236.22, 150.0, None)))
    at(sh, "U3.3", (228.6, 139.7))
    sh.power("+5V", (223.52, 139.7))
    sh.wire((223.52, 139.7), "U3.3")
    Cc(sh, "C9", "22uF", 223.52, 143.51, fields="L")
    at(sh, "C9.1", (223.52, 139.7))
    sh.power("GND", "C9.2")
    sh.power("GND", "U3.1")
    at(sh, "U3.2", (243.84, 139.7))
    sh.wire("U3.2", (251.46, 139.7))
    sh.power("+3V3", (251.46, 139.7))
    Cc(sh, "C10", "22uF", 251.46, 143.51, fields="R")
    at(sh, "C10.1", (251.46, 139.7))
    sh.power("GND", "C10.2")
    T("No LED fuel gauge (LED1-3 open): the ESP32 reads the battery on VBAT_SENSE. Q1 (P-FET) blocks a reversed battery.", 127.0, 140.0)
    return sh


# ============================================================ ESP32-S3 + screen
FPC_NETS = {  # FPC pin -> ESP GPIO name (None = not an ESP signal here)
    1: "IO4", 2: "IO5", 3: "IO6", 4: "IO7", 9: "IO15", 10: "IO16", 11: "IO17", 12: "IO18",
    13: "IO8", 14: "IO9", 15: "IO10", 16: "IO11", 17: "IO12",
    21: "IO13", 22: "IO14", 23: "IO21", 24: "IO47", 25: "IO48", 26: "IO38",
    29: "IO39", 30: "IO40", 31: "IO41", 32: "IO42", 33: "IO2", 38: "IO1"}
NET_NAME = {1: "I2C_SDA", 2: "I2C_SCL"}
RIGHT_GPIO = {"IO17", "IO18", "IO21", "IO38", "IO39", "IO40", "IO41", "IO42", "IO47", "IO48"}


def build_mcu():
    sh = Sheet("ESP32-S3 + screen", "mcu.kicad_sch", 3, title="LightningWeather - ESP32-S3-WROOM-1-N16R8, 4.3in RGB screen (C7380512)")
    T = sh.text
    T("ESP32-S3-WROOM-1-N16R8 drives the LCKFB 4.3in 800x480 RGB screen (RGB565 + I2C touch); pin map as in Misc/Display43-V1", 76.2, 63.5, 2, True)
    X, Y = 198.12, 152.4
    sh.add("U4", "RF_Module:ESP32-S3-WROOM-1", X, Y, value="ESP32-S3-WROOM-1-N16R8", lcsc="C2913202",
           fields=((X + 20.0, Y - 30.0, "left"), (X + 20.0, Y - 27.5, "left")))
    names = {v: k for k, v in pin_names(sh.parts["U4"]["sym"]).items() if v.startswith("IO")}
    # power
    sh.wire("U4.2", (X, 116.84))
    sh.power("+3V3", (X, 116.84))
    cap_rail(sh, "C11", "10uF", X - 7.62, 120.65, fields="L")
    cap_rail(sh, "C12", "100nF", X + 7.62, 120.65, fields="R")
    sh.wire((X - 7.62, 116.84), (X + 7.62, 116.84))
    sh.power("GND", "U4.1")
    # strapping / boot / reset (local labels, circuits drawn on the left)
    sh.wire("U4.3", (179.07, 129.54))
    sh.label("EN", (179.07, 129.54), 180)
    sh.wire("U4.27", (179.07, 134.62))
    sh.label("BOOT", (179.07, 134.62), 180)
    sh.label("EN", (96.52, 111.76), 0)
    Rr(sh, "R8", "10k", 96.52, 107.95, fields="R")
    at(sh, "R8.2", (96.52, 111.76))
    sh.power("+3V3", "R8.1")
    Cc(sh, "C13", "1uF", 106.68, 115.57, fields="R")
    sh.wire((96.52, 111.76), (106.68, 111.76))
    at(sh, "C13.1", (106.68, 111.76))
    sh.power("GND", "C13.2")
    sh.add("SW2", "LightningWeather:SW_Tact_4P", 91.44, 119.38, value="RESET", lcsc="C318884",
           fields=((91.44, 114.3, None), (91.44, 124.46, None)))
    sh.wire("SW2.3", (96.52, 119.38), (96.52, 111.76))
    sh.power("GND", "SW2.1")
    sh.label("BOOT", (96.52, 134.62), 0)
    Rr(sh, "R9", "10k", 96.52, 130.81, fields="R")
    at(sh, "R9.2", (96.52, 134.62))
    sh.power("+3V3", "R9.1")
    sh.add("SW3", "LightningWeather:SW_Tact_4P", 91.44, 142.24, value="BOOT", lcsc="C318884",
           fields=((91.44, 137.16, None), (91.44, 147.32, None)))
    sh.wire("SW3.3", (96.52, 142.24), (96.52, 134.62))
    sh.power("GND", "SW3.1")
    T("EN: 10k + 1uF + RESET.  IO0: 10k + BOOT (hold BOOT, tap RESET for download mode)", 76.2, 100.0)

    # signals to the sheet edge
    for gpio, net, shape in (("IO3", "VBAT_SENSE", "input"), ("IO45", "AS_IRQ", "input"), ("IO46", "IMU_INT", "input")):
        n = names[gpio]
        p = sh.P("U4." + n)
        out = (p[0] - 2.54, p[1]) if p[0] < X else (p[0] + 2.54, p[1])
        sh.wire("U4." + n, out)
        sh.hlabel(net, out, 180 if p[0] < X else 0, shape)
    for n, net in (("13", "USB_DN"), ("14", "USB_DP")):
        p = sh.P("U4." + n)
        sh.wire("U4." + n, (p[0] + 2.54, p[1]))
        sh.hlabel(net, (p[0] + 2.54, p[1]), 0, "bidirectional")
    used = {names[g] for g in ("IO3", "IO45", "IO46")} | {"13", "14", "3", "27", "2", "1", "40", "41"}
    used |= {names[g] for g in FPC_NETS.values()}
    for n in range(1, 42):
        if str(n) not in used:
            sh.nc("U4.%d" % n)

    # ---- screen connector
    XF, YF = 299.72, 152.4
    sh.add("J3", "LightningWeather:FPC_40P_RGB", XF, YF, value="FPC 40P RGB", lcsc="C54525347",
           fields=((XF + 7.62, 96.0, None), (XF + 7.62, 214.0, None)),
           extra={"Note": "straight FFC to the LCKFB module RGB_FPC, pin N to pin N; module needs 5 V only"})
    fpc_names = pin_names(sh.parts["J3"]["sym"])
    fx = sh.pin("J3", "1")[0]
    nets = []
    for fpin, gpio in FPC_NETS.items():
        n = names[gpio]
        nets.append(dict(fpin=str(fpin), epin=n, gpio=gpio, name=NET_NAME.get(fpin, fpc_names[str(fpin)]),
                         fy=sh.pin("J3", str(fpin))[1], ey=sh.pin("U4", n)[1], right=gpio in RIGHT_GPIO))
    # columns (see README of the routing scheme): right region xd, left region xc / corridor yt
    left = sorted([n for n in nets if not n["right"]], key=lambda n: n["ey"])
    for i, n in enumerate(left):
        n["xc"] = 157.48 - 2.54 * i
        n["yt"] = 104.14 - 2.54 * i
    order = sorted(nets, key=lambda n: -n["fy"])
    for k, n in enumerate(order):
        n["xd"] = 233.68 + 2.54 * k
    ex_l, ex_r = X - 15.24, X + 15.24
    for n in nets:
        if n["right"]:
            sh.wire(("U4." + n["epin"]), (n["xd"], n["ey"]), (n["xd"], n["fy"]), (fx, n["fy"]))
        else:
            sh.wire(("U4." + n["epin"]), (n["xc"], n["ey"]), (n["xc"], n["yt"]), (n["xd"], n["yt"]), (n["xd"], n["fy"]), (fx, n["fy"]))
        # J3 pin is at (fx, fy): the last point above is exactly that pin
        at(sh, "J3." + n["fpin"], (fx, n["fy"]))
        if n["name"] in ("I2C_SDA", "I2C_SCL"):
            hx = ex_l - 2.54
            sh.hlabel(n["name"], (hx, n["ey"]), 180, "bidirectional")
    # unused panel SPI + NC
    for fpin in (5, 6, 7, 8):
        sh.nc("J3.%d" % fpin)
    # 5 V and grounds
    p40 = sh.pin("J3", "40")
    sh.wire("J3.40", (fx - 2.54, p40[1]))
    sh.power("+5V", (fx - 2.54, p40[1]))
    groups = [(18, 19, 20), (27, 28), (34, 35, 36, 37), (39,)]
    for g in groups:
        ys = [sh.pin("J3", str(p))[1] for p in g]
        for p, y in zip(g, ys):
            sh.wire("J3.%d" % p, (fx - 2.54, y))
        if len(g) > 1:
            sh.wire((fx - 2.54, ys[0]), (fx - 2.54, ys[-1]))
        sh.power("GND", (fx - 2.54, ys[-1]))
    sh.power("GND", "J3.41")
    sh.power("GND", "J3.42")
    T("Screen module has its own 3V3 + 4.7k touch pull-ups; BLK (IO1) high = backlight on (10k pull-down on the module)", 245.0, 96.0)
    return sh


# ============================================================ sensors
def build_sensors():
    sh = Sheet("Weather sensors", "sensors.kicad_sch", 4, title="LightningWeather - BME280, BMP581, VEML6030, LIS2DW12 (I2C)")
    T = sh.text
    T("I2C sensors on the touch bus (I2C_SDA / I2C_SCL): BME280 0x76, BMP581 0x46, VEML6030 0x10, LIS2DW12 0x18; screen touch IC 0x38, AS3935 0x01", 40.64, 40.64, 1.5, True)
    # BME280
    sh.add("U6", "Sensor:BME280", 101.6, 88.9, value="BME280", fp="Package_LGA:Bosch_LGA-8_2.5x2.5mm_P0.65mm_ClockwisePinNumbering",
           lcsc="C92489", fields=((121.92, 71.12, "left"), (121.92, 73.66, "left")),
           extra={"Note": "SDO low = 0x76; CSB high = I2C. Keep away from heat (LiPo, LDO, backlight): edge + slot on the board"})
    for n, kind, arg in (("1", "pwr", "GND"), ("7", "pwr", "GND"), ("6", "pwr", "+3V3"), ("8", "pwr", "+3V3"),
                         ("2", "pwr", "+3V3"), ("5", "pwr", "GND"), ("3", "lbl", "I2C_SDA"), ("4", "lbl", "I2C_SCL")):
        connect(sh, "U6", n, kind, arg)
    cap_rail(sh, "C14", "100nF", 119.38, 99.06, fields="R")
    # BMP581 (pressure, precise; replaces the BMP390 that has no LCSC stock)
    sh.add("U7", "LightningWeather:BMP581", 200.66, 88.9, value="BMP581", lcsc="C5362283",
           fields=((210.82, 78.74, "left"), (210.82, 81.28, "left")),
           extra={"Note": "SDO low = 0x46, CSB high = I2C, VDD = VDDIO = 3V3, INT tied to GND as the datasheet suggests"})
    for n, kind, arg in (("1", "pwr", "+3V3"), ("10", "pwr", "+3V3"), ("6", "pwr", "+3V3"), ("3", "pwr", "GND"),
                         ("8", "pwr", "GND"), ("9", "pwr", "GND"), ("5", "pwr", "GND"), ("7", "pwr", "GND"),
                         ("4", "lbl", "I2C_SDA"), ("2", "lbl", "I2C_SCL")):
        connect(sh, "U7", n, kind, arg)
    cap_rail(sh, "C15", "100nF", 218.44, 99.06, fields="R")
    # VEML6030 (ambient light; the LTR-390 UV sensor has no LCSC stock)
    sh.add("U8", "LightningWeather:VEML6030", 101.6, 162.56, value="VEML6030", lcsc="C132182",
           fields=((116.84, 149.86, "left"), (116.84, 152.4, "left")),
           extra={"Note": "ADDR low = 0x10; INT open-drain, unused"})
    for n, kind, arg in (("1", "pwr", "GND"), ("6", "pwr", "+3V3"), ("4", "pwr", "GND"), ("2", "lbl", "I2C_SDA"),
                         ("5", "lbl", "I2C_SCL"), ("3", "nc", None)):
        connect(sh, "U8", n, kind, arg)
    cap_rail(sh, "C16", "100nF", 119.38, 172.72, fields="R")
    # LIS2DW12
    sh.add("U9", "LightningWeather:LIS2DW12", 200.66, 162.56, value="LIS2DW12", lcsc="C189624",
           fields=((213.36, 149.86, "left"), (213.36, 152.4, "left")),
           extra={"Note": "SA0 low = 0x18, CS high = I2C, RES to GND; INT1 -> IMU_INT (tilt / tap-to-wake)"})
    for n, kind, arg in (("9", "pwr", "+3V3"), ("10", "pwr", "+3V3"), ("2", "pwr", "+3V3"), ("6", "pwr", "GND"),
                         ("8", "pwr", "GND"), ("7", "pwr", "GND"), ("3", "pwr", "GND"), ("4", "lbl", "I2C_SDA"),
                         ("1", "lbl", "I2C_SCL"), ("12", "hl", "IMU_INT"), ("11", "nc", None), ("5", "nc", None)):
        connect(sh, "U9", n, kind, arg, shape="output")
    cap_rail(sh, "C17", "100nF", 218.44, 172.72, fields="R")
    # bus hlabels: a label stub placed on the sheet edge (the bus nets are joined by name)
    sh.hlabel("I2C_SDA", (40.64, 60.96), 180, "bidirectional")
    sh.wire((40.64, 60.96), (50.8, 60.96))
    sh.label("I2C_SDA", (50.8, 60.96), 0)
    sh.hlabel("I2C_SCL", (40.64, 66.04), 180, "input")
    sh.wire((40.64, 66.04), (50.8, 66.04))
    sh.label("I2C_SCL", (50.8, 66.04), 0)
    T("I2C_SDA / I2C_SCL hierarchical pins connect to the same-named labels at each sensor.", 40.64, 76.2)
    return sh


# ============================================================ AS3935
def build_lightning():
    sh = Sheet("AS3935", "lightning.kicad_sch", 5, title="LightningWeather - AS3935 lightning sensor (I2C, 3V3 direct)")
    T = sh.text
    T("AS3935 Franklin lightning sensor on I2C (SI = VDD), supplied directly from 3V3 (internal regulator off)", 76.2, 63.5, 2, True)
    sh.add("U5", "LightningWeather:AS3935", 152.4, 127.0, value="AS3935", fields=((152.4, 106.68, None), (152.4, 149.86, None)),
           extra={"Note": "ScioSense/ams AS3935-BQFT (C3178344, NOT in stock at LCSC), MLPQ-16 4x4"})
    at(sh, "U5.3", (139.7, 121.92))
    at(sh, "U5.2", (139.7, 124.46))
    sh.add("FB1", "Device:FerriteBead", 149.86, 95.25, value="600R@100MHz", fp="Inductor_SMD:L_0402_1005Metric", fields="L")
    sh.power("+3V3", "FB1.1")
    sh.wire("FB1.2", (149.86, 101.6), (149.86, 109.22))
    sh.wire((149.86, 101.6), (154.94, 101.6))
    sh.power("+3.3VA", (154.94, 101.6))
    sh.wire((149.86, 101.6), (144.78, 101.6))
    sh.power("PWR_FLAG", (144.78, 101.6))
    sh.wire("U5.5", (149.86, 109.22))
    sh.wire("U5.6", (152.4, 109.22), (149.86, 109.22))
    sh.nc("U5.14")
    Cc(sh, "C18", "1uF", 144.78, 110.49, fields="L")
    at(sh, "C18.1", (144.78, 106.68))
    sh.wire("C18.1", (149.86, 106.68))
    sh.power("GND", "C18.2")
    # straps: SI + ADD0 high (I2C, address 0x01), ADD1 low, EN_VREG low, CS high
    for n, arg in (("9", "+3.3VA"), ("15", "+3.3VA"), ("16", "GND"), ("7", "GND"), ("4", "GND")):
        connect(sh, "U5", n, "pwr", arg)
    sh.nc("U5.12")
    # ACG cap
    Cc(sh, "C20", "10uF", 144.78, 143.51)
    at(sh, "C20.1", (144.78, 139.7))
    sh.wire("U5.1", "C20.1")
    sh.power("GND", "C20.2")
    # antenna tank
    T("500 kHz antenna tank: L1 100 uH, C1 953 pF (1013 pF - 60 pF internal), R1 10k for Q ~ 15", 99.06, 108.0)
    sh.wire("U5.3", (134.62, 121.92), (134.62, 118.11), (109.22, 118.11))
    sh.wire("U5.2", (137.16, 124.46), (137.16, 125.73), (109.22, 125.73))
    Rr(sh, "R10", "10k", 109.22, 121.92, fields="L")
    Cc(sh, "C21", "953pF", 114.3, 121.92, fields="R", fp="Capacitor_SMD:C_0402_1005Metric",
       extra={"Note": "C0G 1 %; 1 nF is the nearest standard value (+/- internal trim)"})
    sh.add("L2", "Device:L", 119.38, 121.92, value="100uH", fp="LightningWeather:Antenna_MA5532-AE", fields="R",
           extra={"Note": "Coilcraft MA5532-AE or Premo SDTR1103-HF1-0100J, 100 uH"})
    for ref in ("R10", "C21", "L2"):
        at(sh, ref + ".1", (sh.parts[ref]["x"], 118.11))
        at(sh, ref + ".2", (sh.parts[ref]["x"], 125.73))
    # CS high (I2C: CS unused), I2C + IRQ out
    p = sh.P("U5.8")
    sh.wire("U5.8", (175.26, p[1]))
    sh.power("+3.3VA", (175.26, p[1]))
    for spec, name, shape in (("U5.11", "I2C_SCL", "input"), ("U5.13", "I2C_SDA", "bidirectional"), ("U5.10", "AS_IRQ", "output")):
        p = sh.P(spec)
        sh.wire(spec, (175.26, p[1]))
        sh.hlabel(name, (175.26, p[1]), 0, shape)
    T("No ground plane under the antenna. Keep the screen RGB bus away from INP/INN. I2C at 100 kHz: the AS3935 has 10k on SDA, the screen 4.7k on both lines.", 76.2, 165.1)
    return sh


# ============================================================ root
def main():
    shs = [build_power(), build_mcu(), build_sensors(), build_lightning()]
    for sh in shs:
        write_sheet(sh)
        print(sh.file, len(sh.parts), "parts", len(sh.wires), "wires")
    power, mcu, sens, light = shs
    y0, y1 = 38.1, 88.9
    b_power = Block(power, 30.48, y0, 50.8, [("USB_DN", "R", "bidirectional"), ("USB_DP", "R", "bidirectional"),
                                             ("VBAT_SENSE", "R", "output")])
    mcu_pins = [("USB_DN", "L", "bidirectional"), ("USB_DP", "L", "bidirectional"), ("VBAT_SENSE", "L", "input"),
                ("I2C_SDA", "R", "bidirectional"), ("I2C_SCL", "R", "bidirectional"), ("IMU_INT", "R", "input"),
                ("AS_IRQ", "R", "input")]
    b_mcu = Block(mcu, 129.54, y0, 60.96, mcu_pins)
    b_sens = Block(sens, 259.08, y0, 50.8, [("I2C_SDA", "L", "bidirectional"), ("I2C_SCL", "L", "input"), ("IMU_INT", "L", "output")])
    b_light = Block(light, 259.08, y1, 50.8, [("I2C_SDA", "L", "bidirectional"), ("I2C_SCL", "L", "input"), ("AS_IRQ", "L", "output")])
    wires, junctions = [], []
    for n in ("USB_DN", "USB_DP", "VBAT_SENSE"):
        a, b = b_power.pt(n), b_mcu.pt(n)
        assert a[1] == b[1]
        wires.append((a[0], a[1], b[0], b[1]))
    for n in ("I2C_SDA", "I2C_SCL", "IMU_INT"):
        a, b = b_mcu.pt(n), b_sens.pt(n)
        assert a[1] == b[1], n
        wires.append((a[0], a[1], b[0], b[1]))
    xcol = {"I2C_SDA": 233.68, "I2C_SCL": 236.22, "AS_IRQ": 238.76}
    for n in ("I2C_SDA", "I2C_SCL", "AS_IRQ"):
        a, b = b_mcu.pt(n), b_light.pt(n)
        x = xcol[n]
        if n == "AS_IRQ":
            wires.append((a[0], a[1], x, a[1]))
        else:
            junctions.append((x, a[1]))
        wires += [(x, a[1], x, b[1]), (x, b[1], b[0], b[1])]
    texts = [("LightningWeather - carryable lightning detector + weather station, 4.3in RGB screen, ESP32-S3, LiPo", 30.48, 25.4, 3, True),
             ("Hierarchy: power (USB-C, IP5306 charger/5 V boost, 3V3) | mcu + screen | sensors (BME280, BMP581, VEML6030, LIS2DW12) | AS3935. Rails are global power symbols.", 30.48, 30.48, 1.5, False)]
    write_root([b_power, b_mcu, b_sens, b_light], wires, texts, "LightningWeather", junctions)
    print("root written")


if __name__ == "__main__":
    main()
