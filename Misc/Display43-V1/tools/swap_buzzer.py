"""Swap the 2-pin BUZZER header for the SEA-1295Y-0520 buzzer (LCSC C2687681, 5 V passive electromagnetic) in the
*current* schematic and board, touching nothing else the user changed.

The buzzer is rated 5 V (4-7 V), so its supply moves from +3V3 to VBUS: the +3V3 power symbols on the buzzer's pin 1
and on the flyback diode's cathode become VBUS symbols.  Parts are found by value / position, never by reference
(the user re-annotated the sheet).  Schematic part of this script aborts before writing if anything is not as expected.
Run with KiCad's python.  Backs up both files to $D43_SCRATCH/bak_buzzer first.
"""
import math, os, re, shutil, sys
import pcbnew
from shapely.geometry import box, Point

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from schgen import flat_symbol, pins_of, xform, dump, q, unq, find, find_all, fmt, uid
from sexp import parse
import make_pcb as m
from add_sensors import balanced_end

SCH, PCB = m.SCH, m.PCB
BAK = os.path.join(os.environ.get("D43_SCRATCH", os.environ.get("TEMP", ".")), "bak_buzzer")
NEWLIB = "Display43V1:Buzzer_SEA-1295Y"
NEWFP = "Display43V1:Buzzer_SEA-1295Y-0520_D12_P6.5"
VALUE = "SEA-1295Y-0520-42R"


def prop(node, name):
    for p in find_all(node, "property"):
        if unq(p[1]) == name:
            return p
    return None


def sym_blocks(text):
    """(start, end, node) of every placed symbol (top level, one tab of indent)."""
    for mm in re.finditer(r"\n\t\(symbol\n", text):
        s = mm.start() + 1
        e = balanced_end(text, s)
        yield s, e, parse(text[s:e])[0]


def place_of(node):
    at = find(node, "at")
    mir = find(node, "mirror")
    return dict(x=float(at[1]), y=float(at[2]), rot=int(float(at[3])), mirror=mir[1] if mir else None)


def pin_xy(node, num):
    lib = unq(find(node, "lib_id")[1])
    pins = pins_of(flat_symbol(lib))
    lx, ly = pins[num]
    return xform(place_of(node), lx, -ly)


def main():
    text = open(SCH, encoding="utf-8").read()
    if "C2687681" in text:
        sys.exit("buzzer already swapped")
    blocks = list(sym_blocks(text))
    # ---- locate the old buzzer header and the flyback diode by value
    hdr = [b for b in blocks if find(b[2], "lib_id") and unq(find(b[2], "lib_id")[1]) == "Connector_Generic:Conn_01x02"
           and unq(prop(b[2], "Value")[2]) == "BUZZER"]
    dio = [b for b in blocks if find(b[2], "lib_id") and unq(prop(b[2], "Value")[2]) == "SS34"]
    if len(hdr) != 1 or len(dio) != 1:
        sys.exit(f"expected 1 buzzer header and 1 SS34 diode, found {len(hdr)} / {len(dio)}; aborting")
    hs, he, hn = hdr[0]
    ds_, de_, dn = dio[0]
    old_ref = unq(prop(hn, "Reference")[2])
    p1 = pin_xy(hn, "1")
    k = pin_xy(dn, "1")                                   # cathode of the flyback diode
    stub = (round(p1[0] - 2.54, 2), round(p1[1], 2))      # power symbol was put 2.54 mm to the left of pin 1
    print("old header", old_ref, "pin1", p1, "stub end", stub, "| SS34 cathode", k)

    def power_at(pt):
        hit = []
        for s, e, n in blocks:
            if not find(n, "lib_id") or unq(find(n, "lib_id")[1]) != "power:+3V3":
                continue
            at = find(n, "at")
            if abs(float(at[1]) - pt[0]) < 0.02 and abs(float(at[2]) - pt[1]) < 0.02:
                hit.append((s, e, n))
        return hit
    h1, h2 = power_at(stub), power_at((round(k[0], 2), round(k[1], 2)))
    if len(h1) != 1 or len(h2) != 1:
        sys.exit(f"could not find the +3V3 symbols at the buzzer pin / diode cathode ({len(h1)}, {len(h2)}); aborting")

    # ---- edits (applied from the end of the file backwards so offsets stay valid)
    edits = []
    for s, e, n in (h1[0], h2[0]):
        blk = text[s:e]
        blk = blk.replace('(lib_id "power:+3V3")', '(lib_id "power:VBUS")', 1)
        blk = re.sub(r'(\(property "Value" )"\+3V3"', r'\1"VBUS"', blk, count=1)
        edits.append((s, e, blk))
    # buzzer symbol: same position / pins, new part
    n = hn
    find(n, "lib_id")[1] = q(NEWLIB)
    prop(n, "Reference")[2] = q("BZ1")
    prop(n, "Value")[2] = q(VALUE)
    prop(n, "Footprint")[2] = q(NEWFP)
    pk = prop(n, "Pinout")
    if pk:
        n.remove(pk)
    if not prop(n, "LCSC Part #"):
        at = find(n, "at")
        idx = n.index(prop(n, "Datasheet")) + 1
        n.insert(idx, ["property", q("LCSC Part #"), q("C2687681"), ["at", at[1], at[2], "0"],
                       ["effects", ["font", ["size", "1.27", "1.27"]], ["hide", "yes"]]])
    inst = find(n, "instances")
    for path in find_all(find(inst, "project"), "path"):
        find(path, "reference")[1] = q("BZ1")
    edits.append((hs, he, dump(n, 1)))
    # the explanatory text
    mt = re.search(r'\(text "Alarm buzzer:[^"]*"', text)
    if mt:
        edits.append((mt.start(), mt.end(), '(text "Alarm buzzer: SEA-1295Y 12 mm passive buzzer (5 V, 42 ohm, 2 kHz) on VBUS, switched low-side by Q1 from GPIO46"'))
    # library symbol
    ls = text.index("(lib_symbols")
    ls_end = balanced_end(text, ls)
    s = flat_symbol(NEWLIB)
    s[1] = q(NEWLIB)
    edits.append((ls_end - 1, ls_end - 1, "\n\t\t" + dump(s, 2) + "\n\t"))

    os.makedirs(BAK, exist_ok=True)
    for p in (SCH, PCB):
        shutil.copy2(p, os.path.join(BAK, os.path.basename(p)))
    for s_, e_, new in sorted(edits, key=lambda t: -t[0]):
        text = text[:s_] + new + text[e_:]
    open(SCH, "w", encoding="utf-8").write(text)
    print("schematic updated: header", old_ref, "-> BZ1 (C2687681), two +3V3 symbols -> VBUS")

    # ---------------------------------------------------------------- board
    b = pcbnew.LoadBoard(PCB)
    old = [f for f in b.GetFootprints() if f.GetValue() == "BUZZER"]
    sd = [f for f in b.GetFootprints() if f.GetValue() == "SS34"]
    if len(old) != 1 or len(sd) != 1:
        sys.exit(f"board: expected 1 BUZZER header and 1 SS34, found {len(old)} / {len(sd)}; schematic was updated, "
                 "run Update PCB from Schematic in KiCad")
    old, sd = old[0], sd[0]
    nets = {p.GetNumber(): p.GetNet() for p in old.Pads()}
    vbus = b.FindNet("VBUS")
    if vbus is None:
        sys.exit("board has no VBUS net")
    ox, oy = m.TM(old.GetPosition().x), m.TM(old.GetPosition().y)
    for pad in sd.Pads():
        if pad.GetNumber() == "1":
            pad.SetNet(vbus)
    b.Remove(old)
    f = m.load_fp(NEWFP)
    f.SetReference("BZ1")
    f.SetValue(VALUE)
    fld = pcbnew.PCB_FIELD(f, f.GetNextFieldOrdinal(), "LCSC Part #")
    fld.SetText("C2687681")
    fld.SetVisible(False)
    fld.SetLayer(pcbnew.F_Fab)
    f.Add(fld)
    for pad in f.Pads():
        pad.SetNet(vbus if pad.GetNumber() == "1" else nets["2"])
    b.Add(f)
    # nearest free spot to the old header (orientation 0 or 90), inside the board, clear of every other part
    others = [m.hull(x) for x in b.GetFootprints() if x is not f]
    inside = box(m.X0, m.Y0, m.X0 + m.W, m.Y0 + m.H)
    best = None
    for rot in (0, 90):
        f.SetOrientationDegrees(rot)
        for ix in range(0, int(m.W * 2) + 1):
            for iy in range(0, int(m.H * 2) + 1):
                x, y = m.X0 + ix * 0.5, m.Y0 + iy * 0.5
                f.SetPosition(pcbnew.VECTOR2I(m.FM(x), m.FM(y)))
                h = m.hull(f)
                if not inside.buffer(0.01).contains(h):
                    continue
                if any(h.intersects(o) and h.intersection(o).area > 0.01 for o in others):
                    continue
                d = math.hypot(x - ox, y - oy)
                if best is None or d < best[0]:
                    best = (d, x, y, rot)
    if best is None:
        pcbnew.SaveBoard(PCB, b)
        sys.exit("no free 13 x 13 mm spot on the board; BZ1 added at the old position, move it by hand")
    d, x, y, rot = best
    f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(m.FM(x), m.FM(y)))
    pcbnew.SaveBoard(PCB, b)
    print(f"board: BZ1 placed at ({x}, {y}) rot {rot}, {d:.1f} mm from the old header; SS34 pad 1 -> VBUS; backups in {BAK}")


if __name__ == "__main__":
    main()
