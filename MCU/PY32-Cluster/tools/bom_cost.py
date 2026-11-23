"""Parts cost of a full build (16 cards + 1 backplane) at LCSC, live prices via lcsc_find.py.
Quantities come from the two schematic netlists (in_bom parts with an LCSC Part # field).
Usage: python tools/bom_cost.py [cards=16]"""
import collections, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lcsc_find import find
TOP = os.path.normpath(os.path.join(HERE, ".."))
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"


def bom(sch):
    out = os.path.join(tempfile.gettempdir(), "py32c_bom.xml")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, sch], check=True,
                   capture_output=True)
    x = open(out, encoding="utf-8").read()
    cnt, val = collections.Counter(), {}
    for m in re.finditer(r'<comp ref="([^"]+)">(.*?)</comp>', x, re.S):
        lc = re.search(r'<field name="LCSC Part #">([^<]+)</field>', m.group(2))
        if lc:
            cnt[lc.group(1)] += 1
            val[lc.group(1)] = re.search(r"<value>([^<]*)</value>", m.group(2)).group(1)
    return cnt, val


def unit_price(code, qty):
    hit = next((p for p in find(code, 10) if p["number"] == code), None)
    if not hit or not hit.get("price"):
        return None, None, 0
    tiers = sorted((int(t[0]), float(t[1])) for t in hit["price"])
    moq = tiers[0][0]
    buy = max(qty, moq)
    price = [p for q, p in tiers if q <= buy][-1]
    return buy, price, hit["stock"]


def main():
    cards = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    c_cnt, c_val = bom(os.path.join(TOP, "Card", "PY32Card.kicad_sch"))
    b_cnt, b_val = bom(os.path.join(TOP, "Backplane", "PY32Backplane.kicad_sch"))
    total = collections.Counter({k: v * cards for k, v in c_cnt.items()}) + b_cnt
    vals = {**c_val, **b_val}
    s = 0.0
    print(f"{'LCSC':<10} {'value':<20} {'need':>5} {'buy':>5} {'unit $':>8} {'line $':>8}  stock")
    for code, n in sorted(total.items(), key=lambda kv: -kv[1]):
        buy, p, stock = unit_price(code, n)
        if p is None:
            print(f"{code:<10} {vals[code]:<20} {n:>5}   price not found")
            continue
        s += buy * p
        flag = "  LOW STOCK" if stock < n else ""
        print(f"{code:<10} {vals[code][:20]:<20} {n:>5} {buy:>5} {p:>8.4f} {buy * p:>8.2f}  {stock}{flag}")
    print(f"parts total for {cards} cards + backplane: ${s:.2f} (excl. shipping, PCBs, assembly)")


if __name__ == "__main__":
    main()
