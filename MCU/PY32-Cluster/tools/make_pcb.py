"""Create Card/PY32Card.kicad_pcb and Backplane/PY32Backplane.kicad_pcb from the schematic netlists and place
everything (no tracks).  Run with KiCad's python:

    "C:/Program Files/KiCad/10.0/bin/python.exe" tools/make_pcb.py card|backplane [--force]

Refuses to overwrite an existing board unless --force (the user edits boards in KiCad).

Mechanics (see README): the card's right-angle 2x6 header sits at 270 deg on the bottom edge, its pins leave the
board downwards.  On the backplane the socket is at 0 deg; with the card's component side facing the socket's
+x side (pin-1 row) card pin n lands in socket pin n.  Turned round it lands in 13-n: power still on power.
"""
import os, subprocess, sys, xml.etree.ElementTree as ET
import pcbnew
from shapely.geometry import box, Polygon
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.normpath(os.path.join(HERE, ".."))
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
STOCK_FP = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
SCRATCH = os.path.join(os.environ.get("TEMP", "."), "py32cluster")
FM, TM = pcbnew.FromMM, pcbnew.ToMM


def export_netlist(sch):
    os.makedirs(SCRATCH, exist_ok=True)
    out = os.path.join(SCRATCH, "net.xml")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, sch], check=True,
                   capture_output=True)
    return ET.parse(out).getroot()


def load_fp(libid):
    lib, name = libid.split(":")
    d = os.path.join(TOP, "lib", lib + ".pretty") if lib == "PY32Cluster" else os.path.join(STOCK_FP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(d, name)
    if fp is None:
        raise KeyError(libid)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def build_board(root, path, layers):
    b = pcbnew.NewBoard(path)
    b.SetCopperLayerCount(layers)
    comps = {}
    for c in root.find("components"):
        fields = {f.get("name"): f.text for f in (c.find("fields") if c.find("fields") is not None else [])}
        comps[c.get("ref")] = dict(value=c.findtext("value"), fp=c.findtext("footprint"), tstamp=c.findtext("tstamps"),
                                   ds=c.findtext("datasheet") or "",
                                   path=c.find("sheetpath").get("tstamps"), fields=fields)
    nets = {}
    for n in root.find("nets"):
        name = n.get("name")
        if name.startswith("Net-("):                   # KiCad escapes '/' in auto-generated net names
            name = name.replace("/", "{slash}")
        nets[name] = [(nd.get("ref"), nd.get("pin")) for nd in n.findall("node")]
    netitems = {}
    for name in nets:
        ni = pcbnew.NETINFO_ITEM(b, name)
        b.Add(ni)
        netitems[name] = ni
    padnet = {(ref, pin): netitems[name] for name, nodes in nets.items() for ref, pin in nodes}
    for ref, c in sorted(comps.items()):
        fp = load_fp(c["fp"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"].rstrip("/") + "/" + c["tstamp"].lstrip("/")))
        if c["ds"] and c["ds"] != "~":
            for fld in fp.GetFields():
                if fld.GetName() == "Datasheet":
                    fld.SetText(c["ds"])
        lc = c["fields"].get("LCSC Part #")
        if lc:
            fld = pcbnew.PCB_FIELD(fp, fp.GetNextFieldOrdinal(), "LCSC Part #")
            fld.SetText(lc)
            fld.SetVisible(False)
            fld.SetLayer(pcbnew.F_Fab)
            fp.Add(fld)
        for pad in fp.Pads():
            ni = padnet.get((ref, pad.GetNumber()))
            if ni is not None:
                pad.SetNet(ni)
        b.Add(fp)
    return b, netitems


def put(b, ref, x, y, rot=0):
    f = b.FindFootprintByReference(ref)
    if f is None:
        raise KeyError(ref)
    f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y)))
    return f


def hull(f, pads_only=False):
    cy = None if pads_only else f.GetCourtyard(pcbnew.F_CrtYd)
    geoms = []
    if cy is not None and not cy.IsEmpty():
        for i in range(cy.OutlineCount()):
            ol = cy.Outline(i)
            geoms.append(Polygon([(TM(ol.CPoint(k).x), TM(ol.CPoint(k).y)) for k in range(ol.PointCount())]).buffer(0))
    for p in f.Pads():
        bb = p.GetBoundingBox()
        geoms.append(box(TM(bb.GetX()), TM(bb.GetY()), TM(bb.GetRight()), TM(bb.GetBottom())))
    return unary_union(geoms)


def line(b, layer, x1, y1, x2, y2, w=0.1):
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(FM(x1), FM(y1)))
    s.SetEnd(pcbnew.VECTOR2I(FM(x2), FM(y2)))
    s.SetLayer(layer)
    s.SetWidth(FM(w))
    b.Add(s)


def outline(b, x0, y0, w, h):
    for (a, c, d, e) in ((x0, y0, x0 + w, y0), (x0 + w, y0, x0 + w, y0 + h), (x0 + w, y0 + h, x0, y0 + h),
                         (x0, y0 + h, x0, y0)):
        line(b, pcbnew.Edge_Cuts, a, c, d, e, 0.1)


def zone(b, net, layer, x0, y0, w, h, prio=0):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(FM(0.2))
    z.SetMinThickness(FM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    ol = z.Outline()
    ol.NewOutline()
    for (x, y) in ((x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)):
        ol.Append(FM(x), FM(y))
    b.Add(z)


def text(b, s, x, y, layer=pcbnew.F_SilkS, size=1.0, rot=0):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s)
    t.SetLayer(layer)
    t.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y)))
    t.SetTextSize(pcbnew.VECTOR2I(FM(size), FM(size)))
    t.SetTextThickness(FM(0.15))
    t.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    b.Add(t)


def report(b, place, x0, y0, w, h, overhang=()):
    refs = sorted(place)
    hulls = {r: hull(b.FindFootprintByReference(r)) for r in refs}
    bad = 0
    for i, a in enumerate(refs):
        for c in refs[i + 1:]:
            if hulls[a].intersects(hulls[c]) and hulls[a].intersection(hulls[c]).area > 0.01:
                print("  overlap:", a, c, round(hulls[a].intersection(hulls[c]).area, 2))
                bad += 1
    inside = box(x0 + 0.2, y0 + 0.2, x0 + w - 0.2, y0 + h - 0.2)
    for r in refs:
        if r not in overhang and not inside.contains(hull(b.FindFootprintByReference(r), pads_only=True)):
            print("  pads closer than 0.2 mm to the edge / outside:", r)
            bad += 1
    allrefs = {f.GetReference() for f in b.GetFootprints() if not f.GetReference().startswith("H")}
    missing = allrefs - set(place)
    if missing:
        print("  not placed:", sorted(missing))
        bad += len(missing)
    return bad


# ================================================================== card
def card_place():
    P = {}
    xs = [108.5, 119.5, 130.5, 141.5]
    ys = [106.0, 116.5, 127.0, 137.5]
    for k in range(16):
        r, c = divmod(k, 4)
        x, y = xs[c], ys[r]
        n = k + 1
        P["U%d" % n] = (x, y, 0)
        P["C%d" % n] = (x - 1.6, y + 2.9, 0)
        P["R%d" % n] = (x + 1.0, y - 3.0, 0)
        P["D%d" % n] = (x + 3.5, y - 2.2, 90)
    P.update({
        "U17": (111.0, 150.0, 0), "C17": (115.5, 146.0, 90),
        "R17": (105.0, 146.0, 90), "D17": (103.2, 146.0, 90), "R18": (106.5, 154.5, 0),
        "R19": (109.0, 144.0, 0), "R20": (112.0, 144.0, 0),
        "J1": (131.35, 151.4, 270),                       # pads: odd row y=151.4, even y=153.94; pins leave at y>158
        "U19": (138.5, 150.0, 0), "C21": (138.5, 147.0, 0),
        "U18": (145.5, 150.0, 0), "C18": (145.5, 154.5, 0), "C19": (145.5, 146.5, 0), "C20": (148.5, 146.5, 90),
    })
    return P


def make_card(force):
    path = os.path.join(TOP, "Card", "PY32Card.kicad_pcb")
    if os.path.exists(path) and not force:
        sys.exit("board exists; pass --force to rebuild (this discards manual edits!)")
    x0, y0, w, h = 100.0, 100.0, 50.0, 58.0
    b, nets = build_board(export_netlist(os.path.join(TOP, "Card", "PY32Card.kicad_sch")), path, 4)
    P = card_place()
    for ref, (x, y, r) in P.items():
        put(b, ref, x, y, r)
    outline(b, x0, y0, w, h)
    zone(b, nets["GND"], pcbnew.In1_Cu, x0, y0, w, h)
    zone(b, nets["+3V3"], pcbnew.In2_Cu, x0, y0, w, h)
    zone(b, nets["GND"], pcbnew.B_Cu, x0, y0, w, h)
    text(b, "PY32 cluster card", 125.0, 101.6, size=1.0)
    text(b, "component side faces the socket's pin-1 row", 125.0, 150.0, layer=pcbnew.B_SilkS, size=1.0)
    bad = report(b, P, x0, y0, w, h, overhang=("J1",))
    pcbnew.SaveBoard(path, b)
    print("wrote", path, "problems:", bad)


# ================================================================== backplane
SLOT_X0, SLOT_PITCH = 150.0, 12.7
ROW_Y = (130.0, 187.0)                     # socket centre (card centre line) of each slot row


def backplane_place():
    P = {}
    for k in range(16):
        r, c = divmod(k, 8)
        P["J%d" % (k + 2)] = (SLOT_X0 + SLOT_PITCH * c, ROW_Y[r] - 6.35, 0)
    P.update({
        # USB-C on the left edge, opening to the left
        "J1": (103.7, 158.0, 270), "R1": (110.5, 153.0, 90), "R2": (112.0, 153.0, 90),
        "U2": (112.0, 163.0, 0), "F1": (113.0, 147.0, 90),
        "C1": (118.0, 143.0, 90), "C2": (121.0, 143.0, 90), "C3": (123.5, 143.0, 90),
        "R3": (118.0, 137.0, 90), "D1": (120.0, 137.0, 90),
        "U3": (128.0, 143.0, 0), "C4": (128.0, 147.0, 0), "C5": (132.0, 140.0, 90),
        # host
        "U1": (125.0, 160.0, 0), "C6": (125.0, 154.0, 0), "C7": (131.5, 160.0, 90), "C8": (119.0, 163.0, 90),
        "C9": (119.0, 165.5, 90),
        "Y1": (118.0, 158.0, 90), "C10": (114.3, 156.3, 0), "C11": (114.3, 159.7, 0),
        "SW1": (110.0, 207.0, 0), "C12": (116.5, 207.0, 0), "SW2": (110.0, 198.5, 0), "R4": (116.5, 198.5, 0),
        "R5": (115.0, 172.0, 0), "D2": (118.5, 172.0, 0), "R6": (114.0, 167.0, 0),
        "J18": (103.5, 178.0, 0),
        # decoders + bus conditioning, between host and slots
        "U4": (138.0, 150.0, 0), "C13": (138.0, 143.5, 0),
        "U5": (138.0, 171.0, 0), "C14": (138.0, 164.5, 0),
        "R7": (131.5, 176.0, 0), "R8": (131.5, 178.0, 0), "R9": (131.5, 180.0, 0),
        "R10": (131.5, 182.0, 0), "R11": (131.5, 184.0, 0),
    })
    return P


def make_backplane(force):
    path = os.path.join(TOP, "Backplane", "PY32Backplane.kicad_pcb")
    if os.path.exists(path) and not force:
        sys.exit("board exists; pass --force to rebuild (this discards manual edits!)")
    x0, y0, w, h = 100.0, 100.0, 255.0 - 100.0, 116.0
    b, nets = build_board(export_netlist(os.path.join(TOP, "Backplane", "PY32Backplane.kicad_sch")), path, 2)
    P = backplane_place()
    for ref, (x, y, r) in P.items():
        put(b, ref, x, y, r)
    outline(b, x0, y0, w, h)
    zone(b, nets["GND"], pcbnew.B_Cu, x0, y0, w, h)
    for k in range(16):
        r, c = divmod(k, 8)
        x, y = SLOT_X0 + SLOT_PITCH * c, ROW_Y[r]
        text(b, "%d" % k, x - 1.27, y - 10.0, size=1.2)
        text(b, "->", x + 2.2, y + 9.5, size=1.2)        # card component side faces +x (next slot)
    text(b, "PY32 cluster backplane", 104.0, 102.5, size=1.2)
    for i, (mx, my) in enumerate(((104.0, 106.0), (251.0, 104.0), (251.0, 212.0), (104.0, 212.0))):
        fp = load_fp("MountingHole:MountingHole_3.2mm_M3")
        fp.SetReference("H%d" % (i + 1))
        fp.SetBoardOnly(True)
        fp.SetPosition(pcbnew.VECTOR2I(FM(mx), FM(my)))
        b.Add(fp)
    bad = report(b, P, x0, y0, w, h, overhang=("J1",))
    pcbnew.SaveBoard(path, b)
    print("wrote", path, "problems:", bad)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else ""
    force = "--force" in sys.argv
    if which == "card":
        make_card(force)
    elif which == "backplane":
        make_backplane(force)
    else:
        sys.exit(__doc__)
