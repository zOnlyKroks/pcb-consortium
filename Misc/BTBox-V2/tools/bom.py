"""BOM grouped by LCSC part from all sheets (value, footprint, qty) + unit price from EasyEDA search.  python bom.py [--price]"""
import collections, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from sexp import parse, find, find_all, unq
rows = collections.OrderedDict()
for f in ("power", "esp32", "dsp", "amp", "ui"):
    t = parse(open(os.path.join(TOP, f + ".kicad_sch"), encoding="utf-8").read())[0]
    for s in find_all(t, "symbol"):
        if find(s, "lib_id") is None:
            continue
        props = {unq(p[1]): unq(p[2]) for p in find_all(s, "property")}
        ref = props.get("Reference", "")
        if ref.startswith("#") or not props.get("LCSC Part #"):
            continue
        k = props["LCSC Part #"]
        r = rows.setdefault(k, {"qty": 0, "refs": [], "value": props.get("Value"), "fp": props.get("Footprint")})
        r["qty"] += 1
        r["refs"].append(ref)
seen = collections.Counter(x for r in rows.values() for x in r["refs"])
d = [k for k, v in seen.items() if v > 1]
if d:
    print("DUPLICATE REFS:", d)
total = 0.0
price = {}
if "--price" in sys.argv:
    sys.path.insert(0, HERE)
    import lcsc_find
    for k in rows:
        for p in lcsc_find.find(k, 3):
            if p["number"] == k:
                price[k] = (float(p["price"][0][1]) if p.get("price") else 0.0, p["stock"], p.get("JLCPCB Part Class"))
for k, r in rows.items():
    pr = price.get(k)
    line = "%-11s %3d x %-18s %-52s %s" % (k, r["qty"], r["value"], (r["fp"] or "")[:52], ",".join(r["refs"][:6]))
    if pr:
        total += pr[0] * r["qty"]
        line += "  $%.3f stock %s %s" % (pr[0], pr[1], pr[2] or "")
    print(line)
print("%d unique parts, %d placed" % (len(rows), sum(r["qty"] for r in rows.values())), ("~$%.2f at qty 1" % total) if price else "")
