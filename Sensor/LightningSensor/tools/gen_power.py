from common import *

sh = new_sheet("POWER", "power.kicad_sch", paper="A4", title="Power: 3V3 buck (12 V or USB)")

# ================================================================== 3V3 buck (TPS54202)
sh.text("3V3: TPS54202 buck, input from +12V or USB VBUS (SS34 OR-ing)", 30, 36, 1.5, True)
sh.add("D101", "Diode:SS34", 40.64, 45.72, 180, value="SS34", fp="Diode_SMD:D_SMA", lcsc="C8678", fields="T")
sh.add("D102", "Diode:SS34", 40.64, 55.88, 180, value="SS34", fp="Diode_SMD:D_SMA", lcsc="C8678", fields="T")
pstub(sh, "D101.2", "+12V", "L")
pstub(sh, "D102.2", "VBUS", "L")
sh.wire("D101.1", (50.8, 45.72), (50.8, 55.88), "D102.1")
sh.power("FLAG", (50.8, 50.8))                      # VIN_3V3 is only fed through diodes
sh.add("U101", "Regulator_Switching:TPS54202DDC", 83.82, 55.88, value="TPS54202", fp="Package_TO_SOT_SMD:SOT-23-6",
       lcsc="C2070672", fields="IC")
sh.wire((50.8, 53.34), "U101.3")
vcap(sh, "C101", "10uF 25V", 58.42, 53.34, top=None)
vcap(sh, "C102", "100nF", 63.5, 53.34, top=None)
sh.nc("U101.5")                                     # EN floats = enabled
sh.power("GND", "U101.1", rot=0)
# bootstrap cap BOOT -> SW
sh.wire("U101.6", (96.52, 53.34), (96.52, 50.8), (99.06, 50.8))
C(sh, "C103", "100nF", 101.6, 50.8, 90)
sh.wire((104.14, 50.8), (104.14, 55.88))
sh.wire("U101.2", (106.68, 55.88))
sh.add("L101", "Device:L_Small", 109.22, 55.88, 90, value="10uH", fp="Inductor_SMD:L_Taiyo-Yuden_NR-40xx",
       lcsc="C5289356", fields="T")
sh.wire((111.76, 55.88), (137.16, 55.88))
sh.power("FLAG", (111.76, 55.88))
vcap(sh, "C104", "22uF", 116.84, 55.88, top=None)
vcap(sh, "C105", "22uF", 121.92, 55.88, top=None)
rail(sh, "+3V3", (137.16, 55.88), "R")
# feedback: 3.3 V = 0.596 * (1 + 100k/22k)
C(sh, "C106", "47pF", 127.0, 58.42)
R(sh, "R101", "100k", 132.08, 58.42)
R(sh, "R102", "22k", 132.08, 63.5)
sh.power("GND", (132.08, 66.04), rot=0)
sh.wire((127.0, 55.88), (127.0, 55.88))
sh.wire((127.0, 60.96), (132.08, 60.96))
lab(sh, "U101.4", "FB_3V3", "R")
sh.label("FB_3V3", (132.08, 60.96), 0)
sh.text("FB divider: Vout = 0.596 V x (1 + 100k/22k) = 3.30 V", 112, 72, 1.0)

write(sh)
print("power done", len(sh.parts), "parts")
