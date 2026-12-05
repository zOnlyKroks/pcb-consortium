import os, shutil, sys
sys.path.insert(0, os.path.dirname(__file__))
from sheet_input_carrier import *
T = os.path.join(os.environ["TEMP"], "rd", "t")
os.makedirs(T, exist_ok=True)
for f in ("sym-lib-table", "fp-lib-table", "D-V1.kicad_pro"):
    shutil.copy(os.path.join(os.path.dirname(__file__), "..", f), T)
shutil.copytree(os.path.join(os.path.dirname(__file__), "..", "libs"), os.path.join(T, "libs"), dirs_exist_ok=True)
for f in os.listdir(os.path.join(os.path.dirname(__file__), "..")):
    if f.lower().endswith((".lib",)):
        shutil.copy(os.path.join(os.path.dirname(__file__), "..", f), T)
root = Sheet("D-V1.kicad_sch", "A3", ["/" + ROOT])
uid_i, pi = root.sheet("Input", "input.kicad_sch", (30, 30), (30, 20), [("IN_L", "output", "R", 5.08), ("IN_R", "output", "R", 7.62)], 2)
uid_c, pc = root.sheet("Carrier", "carrier.kicad_sch", (100, 30), (30, 30), [("TRI", "output", "R", 5.08), ("VBIAS", "output", "R", 7.62), ("EN", "output", "R", 10.16)], 3)
root.save(os.path.join(T, "D-V1.kicad_sch"), ROOT)
build_input().save(os.path.join(T, "input.kicad_sch"), U("input"))
build_carrier().save(os.path.join(T, "carrier.kicad_sch"), U("carrier"))
print("ok", T)
