"""usage: python gen_all.py <output dir>   -> writes the stereo schematic sheets (+ sym/fp tables for a scratch dir)"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(__file__))
from sheet_input_carrier import build_input, build_carrier
from sheet_channel import build_channel
from gen_common import SPEC
from sheet_power import build_power, build_regs
from sheet_root import build_root
from kgen import U, ROOT

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "..")
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
if os.path.abspath(out) != os.path.abspath(PROJ):
    for f in ("sym-lib-table", "fp-lib-table", "D-V1.kicad_pro"):
        shutil.copy(os.path.join(PROJ, f), out)
    shutil.copytree(os.path.join(PROJ, "libs"), os.path.join(out, "libs"), dirs_exist_ok=True)
    for f in os.listdir(PROJ):
        if f.lower().endswith(".lib"):
            shutil.copy(os.path.join(PROJ, f), out)

root, _ = build_root()
sheets = [("input", build_input()), ("carrier", build_carrier()), ("channel", build_channel()),
          ("power_in", build_power()), ("regulators", build_regs())]
root.save(os.path.join(out, "D-V1.kicad_sch"), ROOT)
keys = {}
for name, S in sheets:
    S.save(os.path.join(out, name + ".kicad_sch"), U("file/" + name))
    for k, v in S.keyed.items():
        for s in (v if isinstance(v, list) else [v]):
            keys.setdefault(S.fname + "|" + k, s.refs)
json.dump(dict(keys=keys, spec=SPEC), open(os.path.join(out, "gen_spec.json"), "w"), indent=1)
print("written to", out, "| symbols per sheet:", {n: len(S.syms) for n, S in sheets})
