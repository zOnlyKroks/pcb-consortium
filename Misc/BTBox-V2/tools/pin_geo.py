import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schgen
from sexp import find, find_all, unq
for lid in sys.argv[1:]:
    sym = schgen.flat_symbol(lid)
    side = {}
    for sub in find_all(sym, "symbol"):
        for pin in find_all(sub, "pin"):
            at = find(pin, "at"); a = int(float(at[3]))
            s = {0: "L", 180: "R", 90: "B", 270: "T"}[a]
            side.setdefault(s, []).append((float(at[2]) if s in "LR" else float(at[1]), unq(find(pin, "number")[1]), unq(find(pin, "name")[1]), float(at[1]), float(at[2])))
    print("==", lid)
    for s, lst in side.items():
        lst.sort(key=lambda r: -r[0] if s in "LR" else r[0])
        print(" ", s, " ".join("%s:%s@(%g,%g)" % (n, nm, x, y) for _, n, nm, x, y in lst))
