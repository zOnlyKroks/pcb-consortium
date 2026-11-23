"""Generate Display43V1.kicad_sch (explicit coordinates, real wires, power symbols; labels only where a signal jumps
from the ESP32-S3 to the display connector).  Run check_netlist.py afterwards."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schgen import *
from design import FPC, SIG, PIN

R0603, C0603, C0805 = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric"
SWFP = "Display43V1:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5"
# JLCPCB basic parts except U1, J1, J2
LC = {"5.1k": "C23186", "10k": "C25804", "1k": "C21190", "22uF": "C45783", "10uF": "C19702", "100nF": "C49678",
      "1uF": "C15849"}
CFP = {"22uF": C0805, "10uF": C0603, "100nF": C0805, "1uF": C0603}


def R(sh, ref, val, x, y, rot=0, fields="R"):
    return sh.add(ref, "Device:R", x, y, rot, value=val, fp=R0603, lcsc=LC[val], fields=fields)


def C(sh, ref, val, x, y, rot=0, fields="R"):
    return sh.add(ref, "Device:C", x, y, rot, value=val, fp=CFP[val], lcsc=LC[val], fields=fields)


def build():
    sh = Sheet()
    T = sh.text

    # ------------------------------------------------ USB-C power + flashing port
    T("USB-C: 5 V power + native USB flashing", 25.4, 43.18, 2, True)
    sh.add("J1", "Connector:USB_C_Receptacle_USB2.0_16P", 50.8, 76.2, value="USB-C",
           fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", lcsc="C165948",
           fields=((50.8, 50.8, None), (50.8, 53.34, None)))
    sh.wire("J1.A4", (121.92, 60.96))                                             # VBUS rail
    sh.power("FLAG", (71.12, 60.96))
    sh.power("VBUS", (76.2, 60.96))
    sh.wire("J1.A5", (91.44, 66.04), (91.44, 68.58))                      # CC1
    R(sh, "R1", "5.1k", 91.44, 72.39)
    sh.power("GND", "R1.2")
    sh.wire("J1.B5", (81.28, 68.58))
    R(sh, "R2", "5.1k", 81.28, 72.39)
    sh.power("GND", "R2.2")
    sh.wire("J1.A7", (71.12, 73.66))                                      # D-
    sh.wire("J1.B7", (71.12, 76.2))
    sh.wire((71.12, 73.66), (71.12, 76.2))
    sh.label("USB_DN", (71.12, 73.66), 0)
    sh.wire("J1.A6", (71.12, 78.74))                                      # D+
    sh.wire("J1.B6", (71.12, 81.28))
    sh.wire((71.12, 78.74), (71.12, 81.28))
    sh.label("USB_DP", (71.12, 81.28), 0)
    sh.nc("J1.A8")
    sh.nc("J1.B8")
    sh.power("GND", "J1.A1")
    sh.wire("J1.SH", (50.8, 99.06))
    sh.power("FLAG", (46.99, 99.06))
    C(sh, "C1", "22uF", 101.6, 64.77)
    sh.power("GND", "C1.2")
    C(sh, "C2", "10uF", 109.22, 64.77)
    sh.power("GND", "C2.2")

    # ------------------------------------------------ 3.3 V LDO + power LED
    T("3.3 V: AMS1117 (basic part)", 114.3, 50.8, 2, True)
    sh.add("U2", "Regulator_Linear:AMS1117-3.3", 129.54, 60.96, value="AMS1117-3.3",
           fp="Package_TO_SOT_SMD:SOT-223-3_TabPin2", lcsc="C6186",
           fields=((129.54, 52.07, None), (129.54, 72.39, None)))
    sh.power("GND", "U2.1")
    sh.wire("U2.2", (172.72, 60.96))                                      # 3V3 rail
    sh.power("+3V3", (142.24, 60.96))
    C(sh, "C3", "22uF", 149.86, 64.77)
    sh.power("GND", "C3.2")
    C(sh, "C4", "10uF", 157.48, 64.77)
    sh.power("GND", "C4.2")
    C(sh, "C5", "100nF", 165.1, 64.77)
    sh.power("GND", "C5.2")
    R(sh, "R4", "1k", 172.72, 64.77)
    sh.add("D1", "Device:LED", 172.72, 76.2, rot=90, value="GREEN", fp="LED_SMD:LED_0603_1608Metric", lcsc="C2286",
           fields="R", extra={"Note": "power LED (LCSC C2286 is red, any basic 0603 LED works)"})
    sh.wire("R4.2", "D1.2")
    sh.power("GND", "D1.1")

    # ------------------------------------------------ ESP32-S3 module
    T("MCU: ESP32-S3-WROOM-1-N16R8 (WiFi+BLE, 16 MB flash, 8 MB octal PSRAM for the 800x480 framebuffer)",
      152.4, 91.44, 2, True)
    UX, UY = 215.9, 132.08
    sh.add("U1", "RF_Module:ESP32-S3-WROOM-1", UX, UY, value="ESP32-S3-WROOM-1-N16R8",
           fp="RF_Module:ESP32-S3-WROOM-1", lcsc="C2913202",
           fields=((UX, UY - 33.02, None), (UX, UY + 33.02, None)),
           extra={"Note": "N16R8 = octal PSRAM: GPIO26-37 are not available"})
    sh.power("+3V3", sh.stub("U1.2", 0, -2.54))
    sh.power("GND", "U1.1")
    # decoupling next to the module's 3V3 pin
    sh.wire((UX, UY - 27.94), (UX, UY - 30.48))
    # (3V3 symbol is on the stub above; caps hang off a short bus to the left)
    sh.wire((UX, UY - 30.48), (233.68, UY - 30.48))
    C(sh, "C6", "10uF", 226.06, UY - 26.67)
    sh.wire("C6.1", (226.06, UY - 30.48))
    sh.power("GND", "C6.2")
    C(sh, "C8", "100nF", 233.68, UY - 26.67)
    sh.wire("C8.1", (233.68, UY - 30.48))
    sh.power("GND", "C8.2")
    # EN / IO0 / USB
    sh.label("EN", sh.stub("U1.3", -7.62, 0), 180)
    sh.label("IO0", sh.stub("U1.27", -7.62, 0), 180)
    sh.label("USB_DN", sh.stub("U1.13", 7.62, 0), 0)
    sh.label("USB_DP", sh.stub("U1.14", 7.62, 0), 0)
    for sig, (net, gpio) in SIG.items():
        pin = PIN[gpio]
        left = float(sh.pin("U1", pin)[0]) < UX
        sh.label(net, sh.stub(f"U1.{pin}", -7.62 if left else 7.62, 0), 180 if left else 0)
    for pin in ("15", "16", "26", "28", "29", "30", "36", "37"):          # unused: strapping / octal PSRAM / UART0
        sh.nc(f"U1.{pin}")
    T("Unused: IO3/IO45/IO46 (strapping), IO35-37 (octal PSRAM), UART0 (flash over USB).", 160.02, 201.93)
    sh.text("GPIO map: RGB565 bus + HSYNC/VSYNC/DE/PCLK, touch I2C on IO4/IO5, backlight PWM on IO1.", 160.02, 204.47)

    # ------------------------------------------------ EN / BOOT
    T("Reset + boot: hold BOOT, tap RESET, release BOOT -> USB bootloader (or plug USB with BOOT held)",
      25.4, 160.02, 2, True)
    R(sh, "R3", "10k", 50.8, 175.26)
    sh.power("+3V3", "R3.1")
    sh.wire("R3.2", (50.8, 182.88))
    sh.label("EN", (40.64, 182.88), 180)
    sh.wire((40.64, 182.88), (76.2, 182.88))
    C(sh, "C7", "1uF", 63.5, 186.69)
    sh.wire("C7.1", (63.5, 182.88))
    sh.power("GND", "C7.2")
    sh.add("SW1", "Display43V1:SW_Tact_4P", 76.2, 187.96, rot=90, value="RESET", fp=SWFP, lcsc="C318884",
           fields=((81.28, 185.42, "left"), (81.28, 190.5, "left")))
    sh.power("GND", "SW1.1")
    sh.label("IO0", (40.64, 210.82), 180)
    sh.wire((40.64, 210.82), (76.2, 210.82))
    sh.add("SW2", "Display43V1:SW_Tact_4P", 76.2, 215.9, rot=90, value="BOOT", fp=SWFP, lcsc="C318884",
           fields=((81.28, 213.36, "left"), (81.28, 218.44, "left")))
    sh.power("GND", "SW2.1")

    # ------------------------------------------------ Display connector
    T("Screen module LCSC C7380512 (LCKFB 4.3in 800x480 IPS, RGB565 + I2C touch): 40-pin 0.5 mm FFC",
      297.18, 43.18, 2, True)
    T("Pinout = RGB_FPC of the module (straight cable, pin N to pin N). Connector has contacts on both sides.",
      297.18, 48.26)
    JX, JY = 304.8, 152.4
    sh.add("J2", "Display43V1:FPC_40P_RGB", JX, JY, value="FPC-40P 0.5mm",
           fp="Display43V1:FPC-40P-0.5mm-MLD-FPC-0.5RG-H20", lcsc="C54525347",
           fields=((JX + 7.62, JY - 56.0, None), (JX + 7.62, JY + 59.0, None)))
    gnd_pins = [p for p, n in FPC.items() if n == "GND"]
    groups, cur = [], []
    for p in gnd_pins:
        if cur and p != cur[-1] + 1:
            groups.append(cur)
            cur = []
        cur.append(p)
    groups.append(cur)
    for g in groups:
        xs = JX - 2.54 - 5.08
        for p in g:
            sh.stub(f"J2.{p}", -5.08, 0)
        if len(g) > 1:
            sh.wire((xs, sh.pin("J2", g[0])[1]), (xs, sh.pin("J2", g[-1])[1]))
        sh.power("GND", (xs, sh.pin("J2", g[-1])[1]))
    for p, name in FPC.items():
        if name in SIG:
            sh.label(SIG[name][0], sh.stub(f"J2.{p}", -7.62, 0), 180)
        elif name == "5V":
            e = sh.stub(f"J2.{p}", -10.16, 0)
            sh.power("VBUS", sh.stub(f"J2.{p}", -10.16, 0))
            C(sh, "C9", "22uF", e[0] + 5.08, e[1] + 3.81)
            sh.wire("C9.1", (e[0] + 5.08, e[1]))
            sh.power("GND", "C9.2")
        elif name != "GND":
            sh.nc(f"J2.{p}")
    sh.power("GND", "J2.41")
    sh.power("GND", "J2.42")
    T("MOSI/MISO/SCK/CS (pins 5-8) go to the panel driver's config SPI: not needed, left open.",
      240.0, 213.36)

    tb = ["title_block", ["title", q("Display43-V1")], ["date", q("2026-11-13")], ["rev", q("1")],
          ["comment", "1", q("ESP32-S3 driving the LCKFB 4.3in 800x480 RGB touch screen (LCSC C7380512)")],
          ["comment", "2", q("USB-C: 5 V power + flashing. JLCPCB basic parts except U1, J1, J2")]]
    return sh, tb


if __name__ == "__main__":
    sh, tb = build()
    write(sh, tb)
    print("wrote", SCH, "-", len([r for r in sh.order if not r.startswith("#")]), "parts,", len(sh.wires), "wires,",
          len(sh.labels), "labels,", len(sh.junctions), "junctions")
