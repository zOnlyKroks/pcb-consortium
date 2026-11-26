"""lib/BTBox.kicad_sym: the 4-pad tact switch symbol (pads 1-2 and 3-4 are internally joined, TS-1187A) + sym-lib-table."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, dump, find, find_all, q, unq
TOP = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
STOCK = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"
tree = parse(open(os.path.join(STOCK, "Switch.kicad_sym"), encoding="utf-8").read())[0]
sw = copy.deepcopy(next(s for s in find_all(tree, "symbol") if unq(s[1]) == "SW_Push"))
sw[1] = q("SW_Tact_4P")
for sub in find_all(sw, "symbol"):
    sub[1] = sub[1].replace("SW_Push_", "SW_Tact_4P_", 1)
for p in find_all(sw, "property"):
    if unq(p[1]) == "Description":
        p[2] = q("Tactile switch TS-1187A, 4 pads: 1-2 and 3-4 internally connected")
    if unq(p[1]) == "Footprint":
        p[2] = q("BTBoxV2:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5")
for sub in find_all(sw, "symbol"):
    for pin in find_all(sub, "pin"):
        num = find(pin, "number")
        if unq(num[1]) == "2":
            num[1] = q("3")
    for pin in list(find_all(sub, "pin")):
        twin = copy.deepcopy(pin)
        n = unq(find(twin, "number")[1])
        find(twin, "number")[1] = q({"1": "2", "3": "4"}[n])
        twin.insert(5, ["hide", "yes"])
        sub.append(twin)
out = ["kicad_symbol_lib", ["version", "20251024"], ["generator", q("build_lib")], ["generator_version", q("10.0")], sw]
open(os.path.join(TOP, "lib", "BTBox.kicad_sym"), "w", encoding="utf-8").write(dump(out) + "\n")
open(os.path.join(TOP, "sym-lib-table"), "w").write(
    '(sym_lib_table\n  (version 7)\n  (lib (name "BTBox")(type "KiCad")(uri "${KIPRJMOD}/lib/BTBox.kicad_sym")(options "")(descr ""))\n)\n')
print("ok")
