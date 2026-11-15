"""Generate HeartBlinkyV2.kicad_sch (explicit coordinates, real wires, power symbols, labels only for MCU <-> matrix).
Run check_netlist.py afterwards."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schgen import *

R0603, C0603 = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric"
LED0805 = "LED_SMD:LED_0805_2012Metric"
SOT23, SOT235, SOT236 = "Package_TO_SOT_SMD:SOT-23", "Package_TO_SOT_SMD:SOT-23-5", "Package_TO_SOT_SMD:SOT-23-6"
SWFP = "HeartBlinkyV2:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5"
TPFP = "TestPoint:TestPoint_Pad_D1.5mm"
LC = {"5.1k": "C23186", "4.7k": "C23162", "1k": "C21190", "100k": "C25803", "330": "C23138",
      "10uF": "C19702", "100nF": "C1591"}


def R(sh, ref, val, x, y, rot=0, fields="R"):
    return sh.add(ref, "Device:R", x, y, rot, value=val, fp=R0603, lcsc=LC[val], fields=fields)


def C(sh, ref, val, x, y, rot=0, fields="R"):
    return sh.add(ref, "Device:C", x, y, rot, value=val, fp=C0603, lcsc=LC[val], fields=fields)


def build():
    sh = Sheet()
    T = sh.text

    # ------------------------------------------------ USB-C, ESD, CC
    T("USB-C: charge + flash (D+/D- to MCU)", 17.78, 43.18, 2, True)
    sh.add("J1", "Connector:USB_C_Receptacle_USB2.0_16P", 30.48, 71.12, value="USB-C",
           fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", lcsc="C165948",
           fields=((30.48, 45.72, None), (30.48, 48.26, None)))
    sh.wire("J1.A4", (134.62, 55.88), (134.62, 63.5))                      # VBUS rail -> charger VCC
    sh.power("FLAG", (78.74, 55.88))
    sh.power("VBUS", (101.6, 55.88))
    sh.wire("J1.A5", (68.58, 60.96), (68.58, 63.5))                        # CC1
    R(sh, "R1", "5.1k", 68.58, 67.31)
    sh.power("GND", "R1.2")
    sh.wire("J1.B5", (58.42, 63.5))                                        # CC2
    R(sh, "R2", "5.1k", 58.42, 67.31)
    sh.power("GND", "R2.2")
    sh.wire("J1.A7", (53.34, 68.58))
    sh.wire("J1.B7", (53.34, 71.12))
    sh.wire((53.34, 68.58), (53.34, 99.06))
    sh.wire("J1.A6", (48.26, 73.66))
    sh.wire("J1.B6", (48.26, 76.2))
    sh.wire((48.26, 73.66), (48.26, 101.6))
    sh.add("U2", "Power_Protection:USBLC6-2SC6", 66.04, 99.06, value="USBLC6-2SC6", fp=SOT236, lcsc="C7519",
           fields=((71.12, 91.44, "left"), (71.12, 109.22, "left")))
    sh.wire((53.34, 99.06), "U2.1")
    sh.wire((48.26, 101.6), "U2.3")
    sh.label("USB_DN", (53.34, 88.9), 90)
    sh.label("USB_DP", (48.26, 88.9), 90)
    sh.power("VBUS", "U2.5")
    sh.power("GND", "U2.2")
    sh.label("USB_DN", sh.stub("U2.6", 7.62, 0))
    sh.label("USB_DP", sh.stub("U2.4", 7.62, 0))
    sh.nc("J1.A8")
    sh.nc("J1.B8")
    sh.wire("J1.A1", (30.48, 99.06))
    sh.power("GND", (30.48, 99.06))
    sh.wire("J1.SH", (22.86, 96.52), (30.48, 96.52))
    sh.wire((30.48, 96.52), (35.56, 96.52))
    sh.power("FLAG", (35.56, 96.52))

    # ------------------------------------------------ Li-ion charger
    T("Li-ion charger", 101.6, 43.18, 2, True)
    T("213 mA (I = 1000 V / R3)", 101.6, 100.33)
    C(sh, "C1", "10uF", 88.9, 59.69)
    sh.power("GND", "C1.2")
    R(sh, "R4", "1k", 116.84, 59.69, fields="L")
    sh.add("D32", "Device:LED", 116.84, 67.31, rot=90, value="RED", fp=LED0805, lcsc="C84256", fields="L",
           extra={"Note": "lit while charging"})
    sh.add("U3", "Battery_Management:LTC4054ES5-4.2", 134.62, 71.12, value="TP4054", fp=SOT235, lcsc="C382138",
           fields=((137.16, 59.69, "left"), (137.16, 87.63, "left")),
           extra={"MPN": "TP4054 (LTC4054 pinout)"})
    sh.wire("D32.1", "U3.1")
    sh.wire("U3.5", (121.92, 73.66))
    R(sh, "R3", "4.7k", 121.92, 77.47, fields="L")
    sh.power("GND", "R3.2")
    sh.power("GND", "U3.2")

    # ------------------------------------------------ battery, power switch, VBUS->VDD diode
    T("Battery + power switch", 152.4, 43.18, 2, True)
    T("Slide off = battery disconnected; USB still powers the MCU through D31.", 152.4, 106.68)
    sh.wire("U3.3", (195.58, 71.12))                                       # VBAT rail
    sh.power("VBAT", (160.02, 71.12))
    C(sh, "C2", "10uF", 172.72, 74.93)
    sh.power("GND", "C2.2")
    sh.add("J2", "Connector_Generic:Conn_01x02", 177.8, 83.82, mirror="y", value="LiPo 1S",
           fp="Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal", lcsc="C295747",
           fields=((177.8, 78.74, None), (177.8, 92.71, None)),
           extra={"Pinout": "1 = BAT+, 2 = GND (check pack polarity!)"})
    sh.wire("J2.1", (182.88, 71.12))
    sh.stub("J2.2", 0, 2.54)
    sh.power("GND", (182.88, 88.9))
    sh.add("SW1", "Switch:SW_SPDT", 200.66, 73.66, mirror="y", value="POWER", fp="Button_Switch_SMD:SW_SPDT_Shouhan_MSK12C02",
           lcsc="C431540", fields=((200.66, 66.04, None), (200.66, 81.28, None)))
    sh.nc("SW1.3")
    sh.wire("SW1.2", (215.9, 73.66), (248.92, 73.66))                      # VDD rail
    sh.add("D31", "Device:D_Schottky", 223.52, 67.31, rot=90, value="B5819W", fp="Diode_SMD:D_SOD-123", lcsc="C8598",
           fields="R")
    sh.wire("D31.1", (223.52, 73.66))
    sh.power("VBUS", "D31.2")
    C(sh, "C3", "10uF", 233.68, 77.47)
    sh.power("GND", "C3.2")
    sh.power("FLAG", (240.03, 73.66))
    sh.power("VDD", (248.92, 73.66))
    T("VDD = VBAT (switch on) or VBUS - 0.3 V (USB plugged). MCU range 3.0-5.3 V with USB.", 152.4, 111.76)

    # ------------------------------------------------ MCU
    T("MCU: CH32X035F7P6 (native USB, ROM USB bootloader)", 25.4, 160.02, 2, True)
    sh.add("U1", "HeartBlinkyV2:CH32X035F7P6", 111.76, 190.5, value="CH32X035F7P6",
           fp="Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", lcsc="C56121189",
           fields=((111.76, 172.72, None), (111.76, 208.28, None)))
    left = {1: "G2", 2: "G3", 3: "G4", 7: "C0", 8: "C1", 9: "C2", 10: "C3", 6: "BTN"}
    for pn, net in left.items():
        sh.label(net, sh.stub(f"U1.{pn}", -5.08, 0), 180)
    # PC3 / NRST -> test pad
    e = sh.stub("U1.4", -5.08, 0)
    sh.add("TP1", "Connector:TestPoint", e[0], e[1], fp=TPFP, value="NRST", fields="L")
    right = {20: "VBUS_DET", 18: "USB_DP", 17: "USB_DN", 14: "G1", 13: "G0", 12: "C5", 11: "C4"}
    for pn, net in right.items():
        sh.label(net, sh.stub(f"U1.{pn}", 5.08, 0), 0)
    e = sh.stub("U1.19", 5.08, 0)
    sh.add("TP2", "Connector:TestPoint", e[0], e[1], fp=TPFP, value="IO18", fields="R")
    sh.power("VDD", sh.stub("U1.16", 2.54, 0))
    sh.power("GND", sh.stub("U1.15", 2.54, 0))
    # touch: PC1 -> 1k -> bare copper heart pad on the front
    R(sh, "R6", "1k", 83.82, 189.23, rot=90, fields="T")
    sh.wire("U1.5", "R6.2")
    sh.add("TP3", "Connector:TestPoint", 73.66, 189.23, fp="HeartBlinkyV2:TouchPad_Heart", value="TOUCH", fields="L")
    sh.wire("R6.1", "TP3.1")
    C(sh, "C4", "100nF", 152.4, 190.5, fields="R")
    sh.power("VDD", "C4.1")
    sh.power("GND", "C4.2")

    # ------------------------------------------------ BOOT / USER / VBUS sense
    T("BOOT: hold while plugging USB (PC17 high at power-on enters the ROM bootloader)", 25.4, 228.6, 2, True)
    R(sh, "R5", "4.7k", 40.64, 245.11)
    sh.power("VDD", "R5.1")
    sh.add("SW2", "HeartBlinkyV2:SW_Tact_4P", 45.72, 251.46, value="BOOT", fp=SWFP, lcsc="C318884",
           fields=((45.72, 245.11, None), (45.72, 257.81, None)))
    sh.wire("R5.2", (40.64, 251.46))
    sh.label("USB_DP", sh.stub("SW2.3", 5.08, 0), 0)
    sh.add("SW3", "HeartBlinkyV2:SW_Tact_4P", 45.72, 269.24, value="USER", fp=SWFP, lcsc="C318884",
           fields=((45.72, 262.89, None), (45.72, 275.59, None)))
    sh.label("BTN", sh.stub("SW3.1", -5.08, 0), 180)
    sh.power("GND", sh.stub("SW3.3", 2.54, 0))
    T("USER: wake / mode (PA0)", 25.4, 281.94)
    R(sh, "R7", "100k", 83.82, 245.11)
    sh.power("VBUS", "R7.1")
    R(sh, "R8", "100k", 83.82, 252.73)
    sh.power("GND", "R8.2")
    sh.label("VBUS_DET", sh.stub((83.82, 248.92), 5.08, 0), 0)
    T("USB plugged?", 78.74, 235.0)

    # ------------------------------------------------ LED matrix: 5 rows (P-FET) x 6 columns (R to GPIO)
    T("LED matrix 5 x 6: row = P-FET to VDD (gate low = on), column = GPIO sink through 330 R", 200.66, 124.46, 2, True)
    X0, DX = 271.78, 22.86
    Y0, DY = 144.78, 22.86
    XQ = 246.38
    for r in range(5):
        yc = Y0 + DY * r
        ya = yc - 3.81
        sh.add(f"Q{r + 1}", "Transistor_FET:Q_PMOS_GSD", XQ, ya - 5.08, mirror="x", value="SI2301CDS", fp=SOT23,
                   lcsc="C10487", fields=((XQ + 5.08, ya - 7.62, "left"), (XQ + 5.08, ya - 5.08, "left")))
        sh.power("VDD", f"Q{r + 1}.2")
        sh.label(f"G{r}", sh.stub(f"Q{r + 1}.1", -5.08, 0), 180)
        sh.wire(f"Q{r + 1}.3", (X0 + 5 * DX, ya))                          # row anode bus
        for c in range(6):
            k = r * 6 + c + 1
            xc = X0 + DX * c
            sh.add(f"D{k}", "Device:LED", xc, yc, rot=90, value="RED", fp=LED0805, lcsc="C84256",
                   fields=((xc + 2.54, yc - 1.27, "left"), (xc + 2.54, yc + 1.27, "left")), extra={"hide_value": True})
            sh.wire(f"D{k}.1", (xc, yc + 6.35), (xc + 7.62, yc + 6.35))     # cathode -> column bus
    for c in range(6):
        xb = X0 + DX * c + 7.62
        R(sh, f"R{9 + c}", "330", xb, Y0 + DY * 4 + 6.35 + 3.81 + 2.54, fields="R")
        sh.wire((xb, Y0 + 6.35), f"R{9 + c}.1")
        sh.label(f"C{c}", sh.stub(f"R{9 + c}.2", 0, 5.08), 0)
    T("Rows are scanned one at a time; each column pin sinks one LED (about 5 mA at 3.7 V).", 200.66, 292.1)

    tb = ["title_block", ["title", q("Heart Blinky V2")], ["date", q("2026-11-11")], ["rev", q("1")],
          ["comment", "1", q("CH32X035 USB-programmable, 30-LED heart, LiPo + USB-C charging")],
          ["comment", "2", q("Hold BOOT while plugging USB to enter the ROM bootloader")]]
    return sh, tb


if __name__ == "__main__":
    sh, tb = build()
    write(sh, tb)
    print("wrote", SCH, "-", len([r for r in sh.order if not r.startswith("#")]), "parts,", len(sh.wires), "wires,",
          len(sh.labels), "labels,", len(sh.junctions), "junctions")
