"""Print pin number / name / type / position of stock symbols: python dump_pins.py Lib:Name ..."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schgen
from sexp import find, find_all, unq
for lid in sys.argv[1:]:
    sym = schgen.flat_symbol(lid)
    print("==", lid, unq(schgen.find_prop(sym, "Footprint")))
    rows = []
    for sub in find_all(sym, "symbol"):
        for pin in find_all(sub, "pin"):
            at = find(pin, "at")
            rows.append((unq(find(pin, "number")[1]), unq(find(pin, "name")[1]), pin[1], at[1], at[2], at[3],
                         "hide" if find(pin, "hide") else ""))
    rows.sort(key=lambda r: (int(r[0]) if r[0].isdigit() else 999, r[0]))
    print("  " + "; ".join("%s=%s(%s)" % (r[0], r[1], r[2][:3]) for r in rows))
