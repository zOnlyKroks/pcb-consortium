from common import *

sh = new_sheet("GPS", "gps.kicad_sch", paper="A4", title="GPS: u-blox MAX-M10S, 1 PPS for the time-of-arrival timestamps; passive antenna")
sh.text("MAX-M10S: 1 PPS (30 ns RMS) + UBX-TIM-TP qErr; run as a stationary timing receiver (UBX-CFG-TMODE)", 30, 50, 1.2, True)
G = "U501"
sh.add(G, "RF_GPS:MAX-M10S", 100.33, 101.6, value="MAX-M10S", fp="RF_GPS:ublox_MAX", lcsc="C4153167", fields="IC")
# supplies: VCC, V_IO, V_BCKP together on 3V3
for p in ("VCC", "V_IO", "V_BCKP"):
    pass
names = {"VCC": 8, "V_IO": 7, "V_BCKP": 6}
tops = [sh.stub("%s.%d" % (G, n), 0, -5.08) for n in (8, 7, 6)]
sh.wire(tops[0], tops[2])
rail(sh, "+3V3", tops[1], "U")
sh.power("GND", G + ".1", rot=0)
strip(sh, "C", "C501", "100nF", 66.04, 76.2, "+3V3", "GND")
strip(sh, "C", "C502", "10uF", 73.66, 76.2, "+3V3", "GND")
# digital
sh.hlabel("GPS_TXD", sh.stub(G + ".2", -2.54, 0), 180, "output")
sh.hlabel("GPS_RXD", sh.stub(G + ".3", -2.54, 0), 180, "input")
sh.hlabel("GPS_PPS", sh.stub(G + ".4", 2.54, 0), 0, "output")
for p in (16, 17, 5, 18, 9, 15, 13):
    sh.nc("%s.%d" % (G, p))
# RF: DC block to RF_IN, bias-T from VCC_RF
sh.add("J501", "easyeda:KH-SMA-KE-Z", 156.21, 101.6, 0, "y", value="GPS ANT", fp="easyeda:SMA-TH_KH-SMA-KE-Z", lcsc="C504007", fields="T")
sh.wire("J501.1", "J501.2")
sh.power("GND", "J501.2", rot=180)
sh.wire("J501.4", "J501.3")
sh.power("GND", "J501.3", rot=0)
sh.wire(G + ".11", (144.78, 101.6))                      # RF_IN straight to the SMA centre pin (passive antenna)
sh.nc(G + ".14")                                         # VCC_RF unused: no antenna bias
sh.text("Passive antenna on the SMA (MAX-M10S has its own LNA + SAW). No bias-T / DC block.", 105, 68, 1.0)
write(sh)
print("gps done", len(sh.parts))
