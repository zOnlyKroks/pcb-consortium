"""Add a RESET button (SW4, on NRST) and VDD / GND / VBAT test pads (TP4-TP6) to the *current*
schematic and board as pure additions: nothing the user moved or edited is touched.

Schematic: new items are spliced into the .kicad_sch text (new lib symbols, symbols, wires, labels).  The two
existing nets are joined with a net label dropped on the existing TP1 / TP2 pins (NRST, IO18).
Board: new footprints are added in free spots (back side); the two existing nets are renamed NRST / IO18 so they
match the new labels.  Run with KiCad's python.  Backs up both files to $HB_SCRATCH/bak_features first.
"""
import math, os, shutil, sys
import pcbnew
from shapely.geometry import box, Point
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import schgen as g
from schgen import Sheet, finish, sym_instance, flat_symbol, fmt, uid, q, unq, dump, find, find_all, r2
import make_pcb as m

PRJ = m.PRJ
SCH, PCB = m.SCH, m.PCB
BAK = os.path.join(os.environ.get("HB_SCRATCH", os.environ.get("TEMP", ".")), "bak_features")

SWFP = "HeartBlinkyV2:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5"

TPFP = "TestPoint:TestPoint_Pad_D1.5mm"
NEW_NETS = {   # ref: {pad: net}
    "SW4": {"1": "/NRST", "2": "/NRST", "3": "GND", "4": "GND"},
    "TP4": {"1": "VDD"}, "TP5": {"1": "GND"}, "TP6": {"1": "VBAT"},
}
FP = {"SW4": SWFP, "TP4": TPFP, "TP5": TPFP, "TP6": TPFP}
LCSC = {"SW4": "C318884"}


def balanced_end(text, start):
    """Index just after the s-expression that opens at text[start] == '('."""
    depth, i, n = 0, start, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            i += 1
            while text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError("unbalanced")


def build_sheet():
    sh = Sheet()
    T = sh.text
    T("RESET button + power test pads", 119.38, 217.17, 2, True)
    sh.add("SW4", "HeartBlinkyV2:SW_Tact_4P", 130.81, 233.68, value="RESET", fp=SWFP, lcsc=LCSC["SW4"],
           fields=((130.81, 227.33, None), (130.81, 240.03, None)))
    sh.wire("SW4.1", (120.65, 233.68))
    sh.label("NRST", (120.65, 233.68), 180)
    sh.power("GND", sh.stub("SW4.3", 2.54, 0))
    for ref, net, x in (("TP4", "VDD", 152.4), ("TP5", "GND", 160.02), ("TP6", "VBAT", 167.64)):
        sh.add(ref, "Connector:TestPoint", x, 233.68, fp=TPFP, value=net, fields="R")
        sh.power(net, sh.stub(f"{ref}.1", 0, 5.08))
    # label sitting on the existing TP1 pin joins the existing NRST stub
    sh.label("NRST", (85.09, 186.69), 180)
    return sh


def splice_schematic(sh):
    text = open(SCH, encoding="utf-8").read()
    if '"SW4"' in text:
        sys.exit("SW4 already in the schematic; nothing to do")
    finish(sh)
    # new library symbols
    ls = text.index("(lib_symbols")
    ls_end = balanced_end(text, ls)
    have = set()
    pos = ls
    block = text[ls:ls_end]
    import re
    for mm in re.finditer(r'\n\t\t\(symbol "([^"]+)"', block):
        have.add(mm.group(1))
    newlibs = ""
    for lid in sh.lib_ids:
        if lid not in have:
            s = flat_symbol(lid)
            s[1] = q(lid)
            newlibs += "\t\t" + dump(s, 2) + "\n"
    items = []
    for (x, y) in sh.junctions:
        items.append(["junction", ["at", fmt(x), fmt(y)], ["diameter", "0"], ["color", "0", "0", "0", "0"], ["uuid", q(uid())]])
    for (x, y) in sh.ncs:
        items.append(["no_connect", ["at", fmt(x), fmt(y)], ["uuid", q(uid())]])
    for w in sh.wires:
        items.append(["wire", ["pts", ["xy", fmt(w[0]), fmt(w[1])], ["xy", fmt(w[2]), fmt(w[3])]],
                      ["stroke", ["width", "0"], ["type", "default"]], ["uuid", q(uid())]])
    for (name, x, y, ang) in sh.labels:
        just = {0: "left bottom", 90: "left bottom", 180: "right bottom", 270: "right bottom"}[ang]
        items.append(["label", q(name), ["at", fmt(x), fmt(y), str(ang)], ["fields_autoplaced", "yes"],
                      ["effects", ["font", ["size", "1.27", "1.27"]], ["justify"] + just.split()], ["uuid", q(uid())]])
    for (s, x, y, size, bold) in sh.texts:
        font = ["font", ["size", fmt(size), fmt(size)]]
        if bold:
            font += [["thickness", fmt(size * 0.2)], ["bold", "yes"]]
        items.append(["text", q(s), ["exclude_from_sim", "no"], ["at", fmt(x), fmt(y), "0"],
                      ["effects", font, ["justify", "left", "bottom"]], ["uuid", q(uid())]])
    uuids = {}
    for ref in sh.order:
        node = sym_instance(sh, sh.parts[ref])
        uuids[ref] = unq(find(node, "uuid")[1])
        items.append(node)
    body = "".join("\t" + dump(it, 1) + "\n" for it in items)
    si = text.index("\t(sheet_instances")
    out = text[:ls_end - 1].rstrip("\n\t ") + "\n" + newlibs + "\t" + text[ls_end - 1:si].lstrip() if False else None
    # insert new lib symbols just before the closing paren of lib_symbols, items before sheet_instances
    out = text[:ls_end - 1] + ("\n" + newlibs + "\t" if newlibs else "") + text[ls_end - 1:si] + body + text[si:]
    open(SCH, "w", encoding="utf-8").write(out)
    return uuids


# ------------------------------------------------------------------ board
def add_to_board(uuids):
    b = pcbnew.LoadBoard(PCB)
    for old, new in (("Net-(U1-PC3{slash}RST)", "/NRST"),):
        n = b.FindNet(old)
        if n is None:
            print("net not found, skipped rename:", old)
        else:
            n.SetNetname(new)
    nets = {}

    def net(name):
        n = b.FindNet(name)
        if n is None:
            n = pcbnew.NETINFO_ITEM(b, name)
            b.Add(n)
        return n

    taken = {f.GetReference(): m.hull(f) for f in b.GetFootprints() if f.IsFlipped() and f.GetReference() != "H1"}
    front = {f.GetReference(): m.hull(f) for f in b.GetFootprints() if not f.IsFlipped()}
    keepout = [box(86.5, 92.0, 111.5, 102.0), Point(m.HOLE).buffer(2.2)]    # reserved: 25 x 10 mm LiPo
    inside = m.BOARD_POLY.buffer(-m.EDGE_MARGIN)
    plan = [("SW4", 111.4, 100.2, (0, 90)), ("TP4", 108.0, 98.0, (0,)), ("TP5", 112.0, 98.0, (0,)), ("TP6", 104.0, 98.0, (0,))]
    for ref, ax, ay, rots in plan:
        fpo = m.load_fp(FP[ref])
        fpo.SetReference(ref)
        fpo.SetValue({"SW4": "RESET", "TP4": "VDD", "TP5": "GND", "TP6": "VBAT"}[ref])
        fpo.SetPath(pcbnew.KIID_PATH("/" + uuids[ref]))
        if ref in LCSC:
            fld = pcbnew.PCB_FIELD(fpo, fpo.GetNextFieldOrdinal(), "LCSC Part #")
            fld.SetText(LCSC[ref])
            fld.SetVisible(False)
            fld.SetLayer(pcbnew.F_Fab)
            fpo.Add(fld)
        for pad in fpo.Pads():
            nm = NEW_NETS[ref].get(pad.GetNumber())
            if nm:
                pad.SetNet(net(nm))
        b.Add(fpo)
        best = None
        for rad in [i * 0.4 for i in range(0, 110)]:
            n = max(1, int(rad * 8))
            for i in range(n):
                th = 2 * math.pi * i / n
                x, y = ax + rad * math.cos(th), ay + rad * math.sin(th)
                for rot in rots:
                    f = m.put(b, ref, x, y, rot, back=True)
                    gh = m.hull(f)
                    if not inside.contains(gh):
                        continue
                    if any(gh.buffer(m.GAP).intersects(o) for o in taken.values()) or any(gh.intersects(k) for k in keepout):
                        continue
                    best = (x, y, rot, gh)
                    break
                if best:
                    break
            if best:
                break
        if best is None:
            print("NO SPOT for", ref)
            continue
        x, y, rot, gh = best
        m.put(b, ref, x, y, rot, back=True)
        taken[ref] = gh
        print(f"{ref}: ({x:.1f}, {y:.1f}) rot {rot}")
    b.Save(PCB)


def main():
    os.makedirs(BAK, exist_ok=True)
    for p in (SCH, PCB):
        shutil.copy2(p, os.path.join(BAK, os.path.basename(p)))
    sh = build_sheet()
    uuids = splice_schematic(sh)
    add_to_board(uuids)
    print("done; backups in", BAK)


if __name__ == "__main__":
    main()
