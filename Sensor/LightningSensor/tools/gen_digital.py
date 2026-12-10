from common import *

sh = new_sheet("DIGITAL", "digital.kicad_sch", paper="A3", title="Digital: ESP32-S3 (I2S capture of ADC + PPS channel, WiFi uplink) + USB-C")


def sig(spec, net, d, shape=None):
    dx, dy = VEC[d]
    pt = sh.stub(spec, dx * 2.54, dy * 2.54)
    if shape:
        sh.hlabel(net, pt, 180 if d == "L" else 0, shape)
    else:
        sh.label(net, pt, {"L": 180, "R": 0, "U": 90, "D": 270}[d])


# ================================================================== ESP32-S3
sh.text("ESP32-S3-WROOM-1-N4: I2S master (MCLK 20 MHz = 256 fs, fs = 78.125 kHz), DMA capture of the stereo ADC, WiFi uplink", 190, 30, 1.5, True)
E = "U403"
sh.add(E, "RF_Module:ESP32-S3-WROOM-1", 228.6, 63.5, value="ESP32-S3-WROOM-1-N4", fp="RF_Module:ESP32-S3-WROOM-1",
       lcsc="C2913197", fields="IC")
for p, n, shape in ((4, "I2S_MCLK", "output"), (5, "I2S_BCK", "output"), (6, "I2S_WS", "output"), (7, "I2S_DOUT", "input")):
    sig("%s.%d" % (E, p), n, "L", shape)
sig(E + ".3", "EN", "L")
sig(E + ".27", "BOOT", "L")
for p, n in ((13, "USB_DN"), (14, "USB_DP"), (26, "LED_A"), (16, "LED_B")):
    sig("%s.%d" % (E, p), n, "R")
sig(E + ".32", "GPS_PPS", "R", "input")
sig(E + ".25", "GPS_TXD", "R", "input")
sig(E + ".31", "GPS_RXD", "R", "output")
for p in (39, 38, 15, 8, 9, 12, 17, 18, 19, 20, 21, 22, 10, 11, 23, 24, 28, 29, 30, 33, 34, 35, 36, 37):
    sh.nc("%s.%d" % (E, p))
pstub(sh, E + ".2", "+3V3", "U")
sh.power("GND", E + ".1", rot=0)
sh.text("GPIO45/46 are straps (low) - LEDs to GND are safe", 245, 100, 1.0)
for i, (ref, val) in enumerate((("C410", "10uF"), ("C411", "100nF"))):
    strip(sh, "C", ref, val, 205.0 + 7.62 * i, 20.0, "+3V3", "GND")
# reset / boot
sh.text("EN: RC + RESET, GPIO0: BOOT", 160, 100, 1.0)
strip(sh, "R", "R410", "10k", 165.1, 110.0, "+3V3", "EN")
strip(sh, "C", "C412", "1uF", 172.72, 110.0, "EN", "GND")
sh.add("SW401", "Switch:SW_Push", 180.34, 114.3, 90, value="RESET", fp="Button_Switch_SMD:SW_SPST_TL3342", lcsc="C318884", fields="R")
sh.add("SW402", "Switch:SW_Push", 190.5, 114.3, 90, value="BOOT", fp="Button_Switch_SMD:SW_SPST_TL3342", lcsc="C318884", fields="R")
for sw, net in (("SW401", "EN"), ("SW402", "BOOT")):
    sh.lstub(sw + ".2", net, 0, -2.54)
    sh.power("GND", sw + ".1", rot=0)

sh.text("Status LEDs on the strap pins (low = safe)", 100, 195, 1.0)
for i, (ref, rref, net) in enumerate((("LED402", "R408", "LED_A"), ("LED403", "R409", "LED_B"))):
    x = 104.14 + 7.62 * i
    R(sh, rref, "1k", x, 205.74)
    sh.add(ref, "Device:LED_Small", x, 210.82, 90, value="LED", fp="LED_SMD:LED_0603_1608Metric", lcsc="C2286", fields="R")
    sh.lstub((x, 203.2), net, 0, -2.54)
    sh.power("GND", "%s.1" % ref, rot=0)

# ================================================================== USB-C
sh.text("USB-C: ESP32 native USB (flash/log); VBUS can power the 3V3 rail", 260, 105, 1.5, True)
J = "J401"
sh.add(J, "Connector:USB_C_Receptacle_USB2.0_16P", 254.0, 134.62, 0, value="USB-C", fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
       lcsc="C165948", fields="IC")
vb = sh.pin(J, "A4")
sh.stub(vb, 0, -2.54)
rail(sh, "VBUS", (vb[0], vb[1] - 2.54), "U")
sh.power("FLAG", vb)
sh.wire(J + ".A7", (J_dn := (sh.pin(J, "A7")[0] + 2.54, sh.pin(J, "A7")[1])), (J_dn[0], sh.pin(J, "B7")[1]), J + ".B7")
sh.label("USB_DN", J_dn, 0)
sh.wire(J + ".A6", (J_dp := (sh.pin(J, "A6")[0] + 2.54, sh.pin(J, "A6")[1])), (J_dp[0], sh.pin(J, "B6")[1]), J + ".B6")
sh.label("USB_DP", J_dp, 0)
lab(sh, J + ".A5", "CC1", "R")
lab(sh, J + ".B5", "CC2", "R")
sh.nc(J + ".A8")
sh.nc(J + ".B8")
sh.power("GND", J + ".A1", rot=0)
sh.power("GND", J + ".SH", rot=0)
strip(sh, "R", "R411", "5.1k", 290.0, 118.0, "CC1", "GND")
strip(sh, "R", "R412", "5.1k", 297.0, 118.0, "CC2", "GND")
strip(sh, "C", "C413", "10uF", 304.0, 118.0, "VBUS", "GND")
sh.add("U404", "Power_Protection:USBLC6-2SC6", 330.2, 134.62, value="USBLC6-2SC6", fp="Package_TO_SOT_SMD:SOT-23-6", lcsc="C7519", fields="R")
sig("U404.1", "USB_DP", "L")
sig("U404.6", "USB_DP", "R")
sig("U404.3", "USB_DN", "L")
sig("U404.4", "USB_DN", "R")
sh.power("GND", "U404.2", rot=0)
pstub(sh, "U404.5", "VBUS", "U")

write(sh)
print("digital done", len(sh.parts))
