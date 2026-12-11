"""Generate the LightningRound schematic (root + power / mcu / lightning / display sheets).

First hand-over generator: do NOT re-run once the user has edited the project in KiCad
(see memory dont-overwrite-user-edits).  Pin positions are asserted against intended coordinates.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import *

R0402, C0402 = "Resistor_SMD:R_0402_1005Metric", "Capacitor_SMD:C_0402_1005Metric"
R0603, C0603 = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric"
LED0603 = "LED_SMD:LED_0603_1608Metric"
SOT23, SOT235, SOT236 = "Package_TO_SOT_SMD:SOT-23", "Package_TO_SOT_SMD:SOT-23-5", "Package_TO_SOT_SMD:SOT-23-6"


def at(sh, spec, xy):
    got = sh.P(spec)
    assert (abs(got[0] - xy[0]) < 1e-6 and abs(got[1] - xy[1]) < 1e-6), "%s: %s is at %s, expected %s" % (sh.name, spec, got, xy)


def Rr(sh, ref, val, x, y, rot=0, fields="R", fp=None, **kw):
    return sh.add(ref, "Device:R", x, y, rot, value=val, fp=fp or R0402, fields=fields, **kw)


def Cc(sh, ref, val, x, y, rot=0, fields="R", fp=None, **kw):
    fp = fp or (C0603 if val in ("10uF", "4.7uF") else C0402)
    return sh.add(ref, "Device:C", x, y, rot, value=val, fp=fp, fields=fields, **kw)


# ============================================================ power / USB-C / charger / LDO
def build_power():
    sh = Sheet("USB-C and power", "power.kicad_sch", 2, title="LightningRound - USB-C, LiPo charger, 3V3")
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

    # ---- charger
    T("LiPo charger, 256 mA (I = 1000 V / R3)", 139.7, 40.64, 2, True)
    sh.add("U2", "Battery_Management:MCP73831-2-OT", 160.02, 76.2, value="MCP73831T-2ACI/OT", fp=SOT235,
           fields=((160.02, 58.42, None), (160.02, 90.17, None)),
           extra={"Note": "4.20 V, 2ACI option; check LCSC/JLC stock before ordering"})
    sh.wire("U2.4", (160.02, 63.5), (152.4, 63.5))
    sh.power("VBUS", (160.02, 63.5))
    Cc(sh, "C1", "10uF", 152.4, 67.31)
    at(sh, "C1.1", (152.4, 63.5))
    sh.power("GND", "C1.2")
    sh.power("GND", "U2.2")
    Rr(sh, "R3", "3.9k", 144.78, 82.55, fields="L")
    at(sh, "R3.1", (144.78, 78.74))
    sh.wire("U2.5", "R3.1")
    sh.power("GND", "R3.2")
    sh.wire("U2.3", (175.26, 73.66))
    sh.power("VBAT", (172.72, 73.66))
    Cc(sh, "C2", "10uF", 175.26, 77.47)
    at(sh, "C2.1", (175.26, 73.66))
    sh.power("GND", "C2.2")
    sh.wire("U2.1", (170.18, 86.36))
    sh.add("D1", "Device:LED", 170.18, 90.17, rot=270, value="RED", fp=LED0603, fields="L",
           extra={"Note": "lit while charging (STAT low)"})
    at(sh, "D1.1", (170.18, 86.36))
    at(sh, "D1.2", (170.18, 93.98))
    Rr(sh, "R4", "1k", 181.61, 93.98, rot=90, fields=((181.61, 90.17, None), (181.61, 92.075, None)))
    at(sh, "R4.1", (177.8, 93.98))
    sh.wire("D1.2", "R4.1")
    sh.power("VBUS", "R4.2", rot=270)

    # ---- battery, reverse-polarity FET, sense, LDO
    T("LiPo 1S, reverse-battery FET, sense, 3V3 LDO", 195.58, 55.88, 2, True)
    sh.add("J2", "Connector_Generic:Conn_01x02", 205.74, 76.2, mirror="y", value="LiPo 1S",
           fp="Connector_JST:JST_SH_SM02B-SRSS-TB_1x02-1MP_P1.00mm_Horizontal",
           fields=((205.74, 68.58, None), (205.74, 83.82, None)),
           extra={"Note": "1 = BAT+, 2 = GND. Check the cell's JST pinout before connecting"})
    sh.add("Q1", "Transistor_FET:Q_PMOS_GSD", 226.06, 76.2, value="AO3401A", fp=SOT23,
           fields=((231.14, 73.66, "left"), (231.14, 76.2, "left")), extra={"Note": "reverse-battery protection"})
    at(sh, "Q1.3", (228.6, 71.12))
    at(sh, "Q1.2", (228.6, 81.28))
    sh.wire("J2.1", (213.36, 76.2), (213.36, 71.12), "Q1.3")
    sh.power("GND", "J2.2")
    sh.power("GND", "Q1.1")
    sh.wire("Q1.2", (228.6, 86.36))
    sh.power("VBAT", (228.6, 86.36), rot=180)

    Rr(sh, "R8", "220k", 248.92, 73.66)
    Rr(sh, "R9", "220k", 248.92, 88.9)
    sh.power("VBAT", "R8.1")
    sh.wire("R8.2", "R9.1")
    sh.power("GND", "R9.2")
    Cc(sh, "C5", "100nF", 256.54, 85.09)
    sh.wire((248.92, 81.28), (261.62, 81.28))
    at(sh, "C5.1", (256.54, 81.28))
    sh.power("GND", "C5.2")
    sh.hlabel("VBAT_SENSE", (261.62, 81.28), 0, "output")

    sh.add("U3", "Regulator_Linear:AP2112K-3.3", 292.1, 76.2, value="AP2112K-3.3", fp=SOT235,
           fields=((292.1, 63.5, None), (292.1, 66.04, None)))
    at(sh, "U3.1", (284.48, 73.66))
    at(sh, "U3.3", (284.48, 76.2))
    sh.wire((274.32, 73.66), "U3.1")
    sh.power("VBAT", (279.4, 73.66))
    sh.wire("U3.3", (281.94, 76.2), (281.94, 73.66))
    Cc(sh, "C3", "10uF", 274.32, 77.47)
    at(sh, "C3.1", (274.32, 73.66))
    sh.power("GND", "C3.2")
    sh.power("GND", "U3.2")
    sh.nc("U3.4")
    sh.wire("U3.5", (309.88, 73.66))
    sh.power("+3V3", (304.8, 73.66))
    Cc(sh, "C4", "10uF", 309.88, 77.47)
    at(sh, "C4.1", (309.88, 73.66))
    sh.power("GND", "C4.2")
    return sh


# ============================================================ MCU
def build_mcu():
    sh = Sheet("ESP32-S3", "mcu.kicad_sch", 3, title="LightningRound - ESP32-S3FN8 (radio unused), clock, boot")
    T = sh.text
    T("ESP32-S3FN8: 8 MB flash in package, WiFi/BLE unused (LNA_IN left open)", 76.2, 63.5, 2, True)
    sh.add("U4", "MCU_Espressif:ESP32-S3", 127.0, 127.0, value="ESP32-S3FN8", lcsc="C2913196",
           fp="Package_DFN_QFN:QFN-56-1EP_7x7mm_P0.4mm_EP4x4mm", fields=((160.02, 124.46, "left"), (160.02, 127.0, "left")))
    x0, x1 = 104.14, 149.86
    left = {"U4.6": ("VBAT_SENSE", "input"), "U4.7": ("AS_IRQ", "input"), "U4.9": ("AS_CS", "output"),
            "U4.10": ("AS_SCK", "output"), "U4.11": ("AS_MOSI", "output"), "U4.12": ("AS_MISO", "input"),
            "U4.13": ("DISP_RST", "output"), "U4.14": ("DISP_DC", "output"), "U4.15": ("DISP_CS", "output"),
            "U4.16": ("DISP_MOSI", "output"), "U4.17": ("DISP_SCK", "output"),
            "U4.25": ("USB_DN", "bidirectional"), "U4.26": ("USB_DP", "bidirectional")}
    for spec, (name, shape) in left.items():
        p = sh.P(spec)
        assert p[0] == x0
        sh.wire(spec, (96.52, p[1]))
        sh.hlabel(name, (96.52, p[1]), 180, shape)

    # BOOT (GPIO0)
    sh.wire("U4.5", (78.74, 96.52))
    Rr(sh, "R5", "10k", 78.74, 92.71)
    at(sh, "R5.2", (78.74, 96.52))
    sh.power("+3V3", "R5.1")
    sh.add("SW2", "Switch:SW_Push", 68.58, 96.52, value="BOOT", fp="Button_Switch_SMD:SW_SPST_PTS810",
           fields=((68.58, 91.44, None), (68.58, 93.98, None)))
    sh.wire("SW2.2", (78.74, 96.52))
    sh.power("GND", "SW2.1")

    # status LED (GPIO21)
    Rr(sh, "R7", "1k", 96.52, 144.78, rot=90, fields=((96.52, 148.0, None), (96.52, 149.9, None)))
    at(sh, "R7.2", (100.33, 144.78))
    sh.wire("U4.27", "R7.2")
    sh.add("D2", "Device:LED", 85.09, 144.78, value="GREEN", fp=LED0603, fields=((85.09, 148.0, None), (85.09, 149.9, None)))
    at(sh, "D2.2", (88.9, 144.78))
    sh.wire("R7.1", "D2.2")
    sh.power("GND", "D2.1")

    # crystal
    sh.add("Y1", "Device:Crystal_GND24", 88.9, 154.94, value="40MHz", fp="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
           fields=((80.01, 151.13, "right"), (80.01, 153.67, "right")), extra={"Note": "40 MHz, 10 pF load, 10 ppm"})
    sh.wire("U4.54", "Y1.3")
    sh.power("GND", "Y1.2")
    sh.wire("U4.53", (101.6, 157.48), (101.6, 165.1), (82.55, 165.1), (82.55, 154.94), "Y1.1")
    Cc(sh, "C14", "12pF", 99.06, 158.75)
    at(sh, "C14.1", (99.06, 154.94))
    sh.power("GND", "C14.2")
    Cc(sh, "C15", "12pF", 95.25, 168.91)
    at(sh, "C15.1", (95.25, 165.1))
    sh.power("GND", "C15.2")

    # EN / CHIP_PU
    sh.wire("U4.4", (162.56, 154.94), (170.18, 154.94))
    Rr(sh, "R6", "10k", 162.56, 151.13)
    at(sh, "R6.2", (162.56, 154.94))
    sh.power("+3V3", "R6.1")
    Cc(sh, "C13", "1uF", 162.56, 158.75)
    at(sh, "C13.1", (162.56, 154.94))
    sh.power("GND", "C13.2")
    sh.add("SW1", "Switch:SW_Push", 175.26, 154.94, value="RESET", fp="Button_Switch_SMD:SW_SPST_PTS810",
           fields=((175.26, 149.86, None), (175.26, 152.4, None)))
    at(sh, "SW1.1", (170.18, 154.94))
    sh.power("GND", "SW1.2")

    # power pins: rail A (VDDA, VDD3P3, VDD3P3_RTC), VDD_SPI cap, rail B (VDD3P3_CPU)
    sh.wire("U4.55", (121.92, 78.74))
    sh.wire("U4.2", (124.46, 78.74))
    sh.wire("U4.20", (127.0, 78.74))
    sh.wire((127.0, 78.74), (88.9, 78.74))
    sh.power("+3V3", (88.9, 78.74))
    for ref, val, x in (("C6", "10uF", 91.44), ("C7", "100nF", 99.06), ("C8", "100nF", 106.68), ("C9", "10nF", 114.3)):
        Cc(sh, ref, val, x, 82.55, fields=((x + 2.54, 81.28, "left"), (x + 2.54, 83.82, "left")), extra={"hide_value": True})
        at(sh, ref + ".1", (x, 78.74))
        sh.power("GND", ref + ".2")
    sh.wire("U4.29", (129.54, 83.82))
    sh.power("PWR_FLAG", "U4.29")
    Cc(sh, "C10", "1uF", 129.54, 80.01, fields=((134.62, 70.0, "left"), (134.62, 72.0, "left")))
    at(sh, "C10.2", (129.54, 83.82))
    sh.power("GND", "C10.1", rot=180)
    sh.wire("U4.46", (132.08, 78.74), (149.86, 78.74))
    sh.power("+3V3", (149.86, 78.74))
    for ref, val, x in (("C11", "100nF", 137.16), ("C12", "10uF", 144.78)):
        Cc(sh, ref, val, x, 82.55, fields=((x + 2.54, 81.28, "left"), (x + 2.54, 83.82, "left")), extra={"hide_value": True})
        at(sh, ref + ".1", (x, 78.74))
        sh.power("GND", ref + ".2")
    T("C6 10uF | C7, C8 100nF | C9 10nF (VDDA / VDD3P3 / RTC)    C10 1uF (VDD_SPI)    C11 100nF, C12 10uF (VDD3P3_CPU)", 88.9, 73.66)
    sh.power("GND", "U4.57")

    nc = ["U4.1", "U4.8", "U4.19", "U4.18", "U4.23", "U4.24", "U4.21", "U4.22"]
    nc += ["U4.%d" % n for n in (28, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 47, 48, 49, 50, 51, 52)]
    for n in nc:
        sh.nc(n)
    T("GPIO45 must stay low (3.3 V flash). GPIO3 floats (JTAG source).", 160.02, 177.8)
    T("Programming and debug: USB-C D+/D- (native USB-Serial/JTAG). BOOT + RESET for download mode.", 76.2, 177.8 + 5.08)
    return sh


# ============================================================ AS3935
def build_lightning():
    sh = Sheet("AS3935", "lightning.kicad_sch", 4, title="LightningRound - AS3935 lightning sensor (SPI, 3V3 direct)")
    T = sh.text
    T("AS3935 Franklin lightning sensor, supplied directly from 3V3 (internal regulator off)", 76.2, 63.5, 2, True)
    sh.add("U5", "LightningRound:AS3935", 152.4, 127.0, value="AS3935", fields=((152.4, 106.68, None), (152.4, 149.86, None)),
           extra={"Note": "ScioSense/ams AS3935-BQFT, MLPQ-16 4x4"})
    at(sh, "U5.3", (139.7, 121.92))
    at(sh, "U5.2", (139.7, 124.46))
    # supply: 3V3 -> ferrite -> 3V3A
    sh.add("FB1", "Device:FerriteBead", 149.86, 95.25, value="600R@100MHz", fp=C0402.replace("Capacitor_SMD:C", "Inductor_SMD:L"),
           fields="L")
    sh.power("+3V3", "FB1.1")
    sh.wire("FB1.2", (149.86, 101.6), (149.86, 109.22))
    sh.wire((149.86, 101.6), (154.94, 101.6))
    sh.power("+3.3VA", (154.94, 101.6))
    sh.wire((149.86, 101.6), (144.78, 101.6))
    sh.power("PWR_FLAG", (144.78, 101.6))
    sh.wire("U5.5", (149.86, 109.22))
    sh.wire("U5.6", (152.4, 109.22), (149.86, 109.22))
    sh.nc("U5.14")
    Cc(sh, "C16", "1uF", 144.78, 110.49, fields="L")
    at(sh, "C16.1", (144.78, 106.68))
    sh.wire("C16.1", (149.86, 106.68))
    sh.power("GND", "C16.2")
    # ground-tied pins
    for n in (7, 15, 16, 9):
        sh.wire("U5.%d" % n, (sh.pin("U5", n)[0], 142.24))
    sh.wire((147.32, 142.24), (157.48, 142.24))
    sh.wire("U5.4", (152.4, 142.24))
    sh.power("GND", (152.4, 142.24))
    # ACG
    Cc(sh, "C17", "10uF", 144.78, 143.51)
    at(sh, "C17.1", (144.78, 139.7))
    sh.wire("U5.1", "C17.1")
    sh.power("GND", "C17.2")
    # antenna tank
    T("500 kHz antenna tank: L1 100 uH, C1 953 pF (1013 pF - 60 pF internal), R1 10k for Q ~ 15", 99.06, 108.0)
    sh.wire("U5.3", (134.62, 121.92), (134.62, 118.11), (109.22, 118.11))
    sh.wire("U5.2", (137.16, 124.46), (137.16, 125.73), (109.22, 125.73))
    Rr(sh, "R10", "10k", 109.22, 121.92, fields="L")
    Cc(sh, "C18", "953pF", 114.3, 121.92, fields="R", extra={"Note": "C0G 1 %; 1 nF is the nearest standard value (+/- internal trim)"})
    sh.add("L1", "Device:L", 119.38, 121.92, value="100uH", fp="LightningRound:Antenna_MA5532-AE", fields="R",
           extra={"Note": "Coilcraft MA5532-AE or Premo SDTR1103-HF1-0100J, 100 uH"})
    for ref in ("R10", "C18", "L1"):
        at(sh, ref + ".1", (sh.parts[ref]["x"], 118.11))
        at(sh, ref + ".2", (sh.parts[ref]["x"], 125.73))
    # SPI
    spi = [("U5.8", "AS_CS", "input"), ("U5.11", "AS_SCK", "input"), ("U5.13", "AS_MOSI", "input"),
           ("U5.12", "AS_MISO", "output"), ("U5.10", "AS_IRQ", "output")]
    for spec, name, shape in spi:
        p = sh.P(spec)
        sh.wire(spec, (175.26, p[1]))
        sh.hlabel(name, (175.26, p[1]), 0, shape)
    T("No ground plane under the antenna. Keep SPI away from INP/INN. SPI clock <= 2 MHz, not near 500 kHz.", 76.2, 165.1)
    return sh


# ============================================================ display
def build_display():
    sh = Sheet("OLED", "display.kicad_sch", 5, title="LightningRound - 1.27in SSD1351 OLED (SPI)")
    T = sh.text
    T("1.27in 128x128 RGB OLED (SSD1351), SPI, 3V3", 76.2, 88.9, 2, True)
    sh.add("J3", "Connector_Generic:Conn_01x07", 152.4, 114.3, value="OLED SPI",
           fp="Connector_JST:JST_SH_SM07B-SRSS-TB_1x07-1MP_P1.00mm_Horizontal", fields=((152.4, 101.6, None), (152.4, 129.54, None)),
           extra={"Note": "UNVERIFIED pinout: 1 VCC 2 GND 3 DIN 4 CLK 5 CS 6 DC 7 RST - match to the chosen module"})
    sh.wire("J3.1", (142.24, 106.68), (142.24, 99.06), (147.32, 99.06))
    sh.wire((134.62, 99.06), (142.24, 99.06))
    sh.power("+3V3", (147.32, 99.06))
    for ref, val, x in (("C20", "10uF", 134.62), ("C21", "100nF", 137.16)):
        Cc(sh, ref, val, x, 102.87)
        at(sh, ref + ".1", (x, 99.06))
        sh.power("GND", ref + ".2")
    sh.wire("J3.2", (144.78, 109.22))
    sh.power("GND", (144.78, 109.22))
    sig = {"J3.3": ("DISP_MOSI", "input"), "J3.4": ("DISP_SCK", "input"), "J3.5": ("DISP_CS", "input"),
           "J3.6": ("DISP_DC", "input"), "J3.7": ("DISP_RST", "input")}
    for spec, (name, shape) in sig.items():
        p = sh.P(spec)
        sh.wire(spec, (129.54, p[1]))
        sh.hlabel(name, (129.54, p[1]), 180, shape)
    T("DISP_CS has no pull-up: the firmware drives it high before the OLED reset is released.", 76.2, 142.24)
    return sh


# ============================================================ root
def main():
    shs = [build_power(), build_mcu(), build_lightning(), build_display()]
    for sh in shs:
        write_sheet(sh)
        print(sh.file, len(sh.parts), "parts", len(sh.wires), "wires")
    power, mcu, light, disp = shs
    y0 = 38.1
    b_power = Block(power, 30.48, y0, 50.8, [("USB_DN", "R", "bidirectional"), ("USB_DP", "R", "bidirectional"),
                                             ("VBAT_SENSE", "R", "output")])
    mcu_pins = [("USB_DN", "L", "bidirectional"), ("USB_DP", "L", "bidirectional"), ("VBAT_SENSE", "L", "input"),
                ("AS_CS", "R", "output"), ("AS_SCK", "R", "output"), ("AS_MOSI", "R", "output"),
                ("AS_MISO", "R", "input"), ("AS_IRQ", "R", "input"),
                ("DISP_RST", "R", "output"), ("DISP_DC", "R", "output"), ("DISP_CS", "R", "output"),
                ("DISP_MOSI", "R", "output"), ("DISP_SCK", "R", "output")]
    b_mcu = Block(mcu, 129.54, y0, 60.96, mcu_pins)
    b_light = Block(light, 259.08, y0, 50.8, [("AS_CS", "L", "input"), ("AS_SCK", "L", "input"), ("AS_MOSI", "L", "input"),
                                              ("AS_MISO", "L", "output"), ("AS_IRQ", "L", "output")])
    b_disp = Block(disp, 259.08, 91.44, 50.8, [("DISP_RST", "L", "input"), ("DISP_DC", "L", "input"), ("DISP_CS", "L", "input"),
                                               ("DISP_MOSI", "L", "input"), ("DISP_SCK", "L", "input")])
    wires = []
    for n in ("USB_DN", "USB_DP", "VBAT_SENSE"):
        a, b = b_power.pt(n), b_mcu.pt(n)
        assert a[1] == b[1]
        wires.append((a[0], a[1], b[0], b[1]))
    # MCU right pins are listed in order: lightning ones are straight, display ones are routed
    right = [p[0] for p in mcu_pins if p[1] == "R"]
    for n in ("AS_CS", "AS_SCK", "AS_MOSI", "AS_MISO", "AS_IRQ"):
        a, b = b_mcu.pt(n), b_light.pt(n)
        assert a[1] == b[1], (n, a, b)
        wires.append((a[0], a[1], b[0], b[1]))
    disp_names = ["DISP_RST", "DISP_DC", "DISP_CS", "DISP_MOSI", "DISP_SCK"]
    for j, n in enumerate(disp_names):
        a, b = b_mcu.pt(n), b_disp.pt(n)
        xv = r2(205.74 + 5.08 * (len(disp_names) - 1 - j))
        wires += [(a[0], a[1], xv, a[1]), (xv, a[1], xv, b[1]), (xv, b[1], b[0], b[1])]
    texts = [("LightningRound - AS3935 lightning detector, 38 mm round, ESP32-S3FN8, 1.27in SSD1351 OLED", 30.48, 25.4, 3, True),
             ("Hierarchy: power (USB-C, LiPo, 3V3) | mcu | lightning (AS3935) | display. Power rails are global power symbols.", 30.48, 30.48, 1.5, False)]
    write_root([b_power, b_mcu, b_light, b_disp], wires, texts, "LightningRound")
    print("root written")


if __name__ == "__main__":
    main()
