"""Dump root sheet items (symbols with pins in sheet coords, wires, labels) for planning in-place edits."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, find, find_all, unq
import schgen
t = parse(open(sys.argv[1], encoding="utf-8").read())[0]
libs = {unq(s[1]): s for s in find_all(find(t, "lib_symbols"), "symbol")}
x0, y0, x1, y1 = map(float, sys.argv[2:6]) if len(sys.argv) > 5 else (-1e9, -1e9, 1e9, 1e9)
inside = lambda x, y: x0 <= x <= x1 and y0 <= y <= y1
for s in find_all(t, "symbol"):
    lid = unq(find(s, "lib_id")[1]); at = find(s, "at"); m = find(s, "mirror")
    ref = next(unq(p[2]) for p in find_all(s, "property") if unq(p[1]) == "Reference")
    val = next(unq(p[2]) for p in find_all(s, "property") if unq(p[1]) == "Value")
    p = dict(x=float(at[1]), y=float(at[2]), rot=int(float(at[3])), mirror=m[1] if m else None)
    pins = schgen.pins_of(libs[lid])
    pp = {n: schgen.xform(p, lx, -ly) for n, (lx, ly) in pins.items()}
    if inside(p["x"], p["y"]) or any(inside(*v) for v in pp.values()):
        print("SYM", ref, val, lid, (p["x"], p["y"], p["rot"], p["mirror"]), " ".join(f"{n}@{v[0]},{v[1]}" for n, v in pp.items()))
for w in find_all(t, "wire"):
    a, b = [(float(xy[1]), float(xy[2])) for xy in find_all(find(w, "pts"), "xy")]
    if inside(*a) or inside(*b):
        print("WIRE", a, b, unq(find(w, "uuid")[1]))
for k in ("label", "global_label", "hierarchical_label"):
    for l in find_all(t, k):
        at = find(l, "at")
        if inside(float(at[1]), float(at[2])):
            print(k.upper(), unq(l[1]), at[1:], unq(find(l, "uuid")[1]))
for k in ("junction", "no_connect"):
    for l in find_all(t, k):
        at = find(l, "at")
        if inside(float(at[1]), float(at[2])):
            print(k.upper(), at[1:3])
