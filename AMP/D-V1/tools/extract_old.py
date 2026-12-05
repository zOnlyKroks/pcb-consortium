"""Collect lib symbols + instance data of the current (mono) sheets into %TEMP%/rd/old.pkl"""
import os
import pickle
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from sx import load, top_items, children, props, LP

LIB, INST = {}, {}
for f in ("D-V1", "small_sig", "power_io"):
    t = load(os.path.join(os.path.dirname(__file__), "..", "old_mono", f + ".kicad_sch"))
    for h, a, b in top_items(t):
        if h == "lib_symbols":
            blk = t[a:b]
            for x, y in children(blk, blk.index(LP) + 1, len(blk) - 1):
                if blk.startswith(LP + "symbol", x):
                    name = re.match(r'.symbol "([^"]+)"', blk[x:y])[1]
                    LIB.setdefault(name, blk[x:y])
        elif h == "symbol":
            blk = t[a:b]
            lid = re.search(r'lib_id "([^"]+)"', blk)[1]
            p = props(blk)
            INST[p["Reference"]] = dict(
                lib=lid, props=p, file=f,
                unit=int(re.search(r'unit (\d+)', blk)[1]),
                sim=re.search(r'exclude_from_sim (\w+)', blk)[1],
                bom=re.search(r'in_bom (\w+)', blk)[1],
                brd=re.search(r'on_board (\w+)', blk)[1])
# ---- parts added after the stereo redesign (symbols live in libs/lcsc/symbols/lcsc_imported.kicad_sym)
from sx import block_end
_lib = load(os.path.join(os.path.dirname(__file__), "..", "libs", "lcsc", "symbols", "lcsc_imported.kicad_sym"))
for nm, ref, val, fp, lcsc in (("TPS62933FDRLR", "UBUCK", "TPS62933FDRLR", "lcsc_footprints:C5219272_SOT-583-8_L2.1-W1.2-P0.50-LS1.6-BR", "C5219272"),
                               ("SWPA4020S6R8MT", "LBUCK", "6.8 uH", "lcsc_footprints:C83425_IND-SMD_L4.0-W4.0", "C83425")):
    a = _lib.index('(symbol "%s"' % nm)
    blk = _lib[a:block_end(_lib, a)].replace('(symbol "%s"' % nm, '(symbol "lcsc_imported:%s"' % nm, 1)
    LIB["lcsc_imported:" + nm] = blk
    INST[ref] = dict(lib="lcsc_imported:" + nm, file="regulators", unit=1, sim="yes", bom="yes", brd="yes",
                     props=dict(Reference=ref[0], Value=val, Footprint=fp, Datasheet="", Description="", LCSC=lcsc))
pickle.dump((LIB, INST), open(os.path.join(os.environ["TEMP"], "rd", "old.pkl"), "wb"))
print(len(LIB), "lib symbols;", len(INST), "instances")
print(sorted(LIB))
for r, i in sorted(INST.items()):
    if i["lib"].startswith("power:") or r.startswith("#"):
        continue
    p = i["props"]
    extra = [k for k in p if k not in ("Reference", "Value", "Footprint", "Datasheet", "Description", "LCSC")]
    print(r, i["lib"], "|", p.get("Value"), "|", p.get("Footprint"), "|", p.get("LCSC"), "|", i["sim"], i["bom"], i["brd"], "|", extra)
