"""Create HeartBlinkyV2.kicad_pcb from the schematic netlist and place everything (no tracks).

Run with KiCad's python:  "C:/Program Files/KiCad/10.0/bin/python.exe" tools/make_pcb.py
Refuses to overwrite an existing board unless --force (the user edits the board in KiCad).

Board: V1's heart outline with the tip cut flat at y = EDGE_Y for the USB-C receptacle.
Front (F.Cu): 30 LEDs on two heart-shaped rings, bare copper heart touch pad in the middle.
Back (B.Cu): everything else, the LiPo sits in the marked zone.
"""
import json, math, os, re, subprocess, sys, xml.etree.ElementTree as ET
import pcbnew
from shapely.geometry import Polygon, Point, LineString, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
PCB = os.path.join(PRJ, "HeartBlinkyV2.kicad_pcb")
SCH = os.path.join(PRJ, "HeartBlinkyV2.kicad_sch")
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
STOCK_FP = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
SCRATCH = os.environ.get("HB_SCRATCH", os.path.join(os.environ.get("TEMP", "."), "hb2"))
FM, TM = pcbnew.FromMM, pcbnew.ToMM
EDGE_Y = 122.5
CX = 100.0

# ------------------------------------------------------------------ outline
pts = [tuple(p) for p in json.load(open(os.path.join(HERE, "heart_pts.json")))]
HEART = Polygon(pts)
if not HEART.is_valid:
    HEART = HEART.buffer(0)
HEART = HEART.intersection(box(60, 60, 140, EDGE_Y))
BOARD_POLY = HEART


def poly_points(poly):
    return list(poly.exterior.coords)[:-1]


# ------------------------------------------------------------------ netlist -> board
def export_netlist():
    os.makedirs(SCRATCH, exist_ok=True)
    out = os.path.join(SCRATCH, "hb2.xml")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, SCH], check=True,
                   capture_output=True)
    return ET.parse(out).getroot()


def load_fp(libid):
    if libid == "HeartBlinkyV2:TouchPad_Heart":
        import make_fp
        return make_fp.make()
    lib, name = libid.split(":")
    d = os.path.join(PRJ, "lib", lib + ".pretty") if lib == "HeartBlinkyV2" else os.path.join(STOCK_FP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(d, name)
    if fp is None:
        raise KeyError(libid)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def build_board(root):
    b = pcbnew.NewBoard(PCB)
    comps = {}
    for c in root.find("components"):
        ref = c.get("ref")
        fpid = c.findtext("footprint")
        tst = c.findtext("tstamps")
        sheetpath = c.find("sheetpath").get("tstamps")
        props = {p.get("name"): p.get("value") for p in c.findall("property")}
        fields = {f.get("name"): f.text for f in (c.find("fields") if c.find("fields") is not None else [])}
        comps[ref] = dict(value=c.findtext("value"), fp=fpid, tstamp=tst, path=sheetpath, fields=fields)
    nets = {}
    for n in root.find("nets"):
        name = n.get("name")
        if name.startswith("Net-("):
            name = name.replace("/", "{slash}")
        nets[name] = [(nd.get("ref"), nd.get("pin")) for nd in n.findall("node")]
    netitems = {}
    for name in nets:
        ni = pcbnew.NETINFO_ITEM(b, name)
        b.Add(ni)
        netitems[name] = ni
    padnet = {}
    for name, nodes in nets.items():
        for ref, pin in nodes:
            padnet[(ref, pin)] = netitems[name]
    for ref, c in sorted(comps.items()):
        fp = load_fp(c["fp"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"].rstrip("/") + "/" + c["tstamp"].lstrip("/")))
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
    return b


# ------------------------------------------------------------------ placement helpers
def fp(b, ref):
    f = b.FindFootprintByReference(ref)
    if f is None:
        raise KeyError(ref)
    return f


def put(b, ref, x, y, rot=0, back=False):
    f = fp(b, ref)
    if f.IsFlipped():
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y)))
    if back:
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    return f


def hull(f):
    """Courtyard (or pad) outline of a footprint as a shapely geometry, in board mm."""
    layer = pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd
    cy = f.GetCourtyard(layer)
    geoms = []
    if cy is not None and not cy.IsEmpty():
        bb = cy.BBox()
        geoms.append(box(TM(bb.GetX()), TM(bb.GetY()), TM(bb.GetRight()), TM(bb.GetBottom())))
    for p in f.Pads():
        bb = p.GetBoundingBox()
        geoms.append(box(TM(bb.GetX()), TM(bb.GetY()), TM(bb.GetRight()), TM(bb.GetBottom())))
    return unary_union(geoms)


ringA_s = []


def ring_point(offset, s, start_pt):
    ring = BOARD_POLY.buffer(-offset, join_style=1).exterior
    if not ring.is_ccw:
        ring = LineString(list(ring.coords)[::-1])
    L = ring.length
    s0 = ring.project(Point(start_pt))
    s = (s0 + s) % L
    p = ring.interpolate(s)
    q = ring.interpolate((s + 0.5) % L)
    r = ring.interpolate((s - 0.5) % L)
    return p.x, p.y, math.degrees(math.atan2(q.y - r.y, q.x - r.x))


def ring_points(offset, n, start_pt, phase=0.5):
    """n points evenly spaced (arc length) along the heart offset inwards by `offset`, clockwise on screen,
    starting `phase` spacings after the point closest to start_pt."""
    ring = BOARD_POLY.buffer(-offset, join_style=1).exterior
    if not ring.is_ccw:
        ring = LineString(list(ring.coords)[::-1])
    L = ring.length
    s0 = ring.project(Point(start_pt))
    out = []
    for i in range(n):
        s = (s0 + (i + phase) * L / n) % L
        p = ring.interpolate(s)
        q = ring.interpolate((s + 0.5) % L)
        r = ring.interpolate((s - 0.5) % L)
        ang = math.degrees(math.atan2(q.y - r.y, q.x - r.x))
        out.append((p.x, p.y, ang))
    return out


# ------------------------------------------------------------------ the layout
LED_RING_A = dict(offset=4.2, n=18)
LED_RING_B = dict(offset=9.6, n=12)
HOLE = (CX, 89.5)
BATT = (86.0, 91.5, 114.0, 102.5)      # LiPo zone on the back (x0, y0, x1, y1)
EDGE_MARGIN = 0.8                      # parts keep this far from the outline
GAP = 0.25                             # courtyard gap between parts

FIXED_BACK = {"J1": (100.0, EDGE_Y - 2.65, 0)}
# (ref, anchor x, anchor y, rotations to try): placed in this order, nearest free spot to the anchor
AUTO_BACK = [
    ("SW1", 82.5, 109.0, (270, 90)), ("SW2", 79.0, 99.0, (0, 90)), ("SW3", 121.0, 99.0, (0, 90)),
    ("J2", 119.0, 94.0, (270, 90, 0, 180)),
    ("U2", 100.0, 112.4, (0, 180)), ("U1", 100.0, 106.4, (0, 90)), ("U3", 111.0, 108.5, (0, 180)),
    ("R1", 93.0, 112.0, (0, 90)), ("R2", 107.0, 112.0, (0, 90)),
    ("C1", 114.0, 111.5, (0, 90)), ("R3", 116.0, 106.0, (0, 90)), ("R4", 112.0, 104.0, (0, 90)),
    ("D32", 118.0, 109.0, (0, 90)), ("D31", 108.0, 112.5, (0, 90)),
    ("C4", 106.0, 103.8, (0, 90)), ("C3", 92.0, 109.0, (0, 90)), ("C2", 118.0, 100.0, (0, 90)),
    ("R5", 86.0, 103.0, (0, 90)), ("R6", 92.0, 104.0, (0, 90)),
    ("R7", 114.0, 114.0, (0, 90)), ("R8", 116.0, 112.0, (0, 90)),
    ("TP1", 90.0, 106.5, (0,)), ("TP2", 110.0, 102.5, (0,)),
    ("Q3", 86.0, 84.0, (0, 90)), ("Q4", 82.0, 88.0, (0, 90)), ("Q5", 90.0, 80.0, (0, 90)),
    ("Q1", 114.0, 84.0, (0, 90)), ("Q2", 118.0, 88.0, (0, 90)),
    ("R9", 80.0, 92.0, (0, 90)), ("R10", 80.0, 95.0, (0, 90)), ("R11", 84.0, 93.0, (0, 90)),
    ("R12", 120.0, 92.0, (0, 90)), ("R13", 120.0, 95.0, (0, 90)), ("R14", 116.0, 93.0, (0, 90)),
]


def touch_center():
    c = BOARD_POLY.buffer(-14.5).centroid
    return c.x, c.y


def place(b):
    ringA = ring_points(start_pt=(CX, 80), **LED_RING_A)
    _ring = BOARD_POLY.buffer(-LED_RING_A["offset"], join_style=1).exterior
    ringA_s.clear()
    ringA_s.extend([(i + 0.5) * _ring.length / LED_RING_A["n"] for i in range(LED_RING_A["n"])])
    ringB = ring_points(start_pt=(CX, 80), **LED_RING_B)
    avoid = box(93.5, 113.0, 106.5, 125.0)          # USB-C pegs / shield legs sit behind this part of the tip
    L = _ring.length
    from shapely import affinity

    def led_box(s_):
        x, y, a = ring_point(LED_RING_A["offset"], s_, (CX, 80))
        return affinity.rotate(box(x - 1.3, y - 0.9, x + 1.3, y + 0.9), a, origin=(x, y))

    def bad(s_):
        return led_box(s_).intersects(avoid)

    ss = list(ringA_s)
    STEP, MINGAP = 0.25, 7.0
    for i in range(len(ss)):                      # move LEDs out of the tip zone (nearest free arc position)
        if bad(ss[i]):
            d = 0.0
            while bad(ss[i] + d) and bad(ss[i] - d):
                d += STEP
            ss[i] = ss[i] + d if not bad(ss[i] + d) else ss[i] - d
    for _ in range(200):                          # relax neighbour gaps
        moved = False
        for i in range(len(ss)):
            j = (i + 1) % len(ss)
            gap = (ss[j] - ss[i]) % L
            if gap < MINGAP:
                push = (MINGAP - gap) / 2
                for idx, sgn in ((i, -1), (j, 1)):
                    cand = ss[idx] + sgn * push
                    if not bad(cand):
                        ss[idx] = cand
                moved = True
        if not moved:
            break
    for i, s_ in enumerate(ss):
        x, y, a = ring_point(LED_RING_A["offset"], s_, (CX, 80))
        put(b, f"D{i + 1}", x, y, a)
    for k, (x, y, a) in enumerate(ringB):
        put(b, f"D{19 + k}", x, y, a)
    tx, ty = touch_center()
    put(b, "TP3", tx, ty, 0)
    taken = {}      # ref -> shapely hull (back side)
    for ref, (x, y, rot) in FIXED_BACK.items():
        f = put(b, ref, x, y, rot, back=True)
        taken[ref] = hull(f)
    keepout = [box(*BATT), Point(HOLE).buffer(2.2)]
    inside = BOARD_POLY.buffer(-EDGE_MARGIN)
    for ref, ax, ay, rots in AUTO_BACK:
        best = None
        for rad in [i * 0.4 for i in range(0, 90)]:
            cands = []
            n = max(1, int(rad * 8))
            for i in range(n):
                th = 2 * math.pi * i / n
                cands.append((ax + rad * math.cos(th), ay + rad * math.sin(th)))
            for (x, y) in cands:
                for rot in rots:
                    f = put(b, ref, x, y, rot, back=True)
                    g = hull(f)
                    if not inside.contains(g):
                        continue
                    gi = g.buffer(GAP)
                    if any(gi.intersects(o) for o in taken.values()) or any(g.intersects(k) for k in keepout):
                        continue
                    best = (x, y, rot, g)
                    break
                if best:
                    break
            if best:
                break
        if best is None:
            print("NO SPOT for", ref)
            continue
        x, y, rot, g = best
        put(b, ref, x, y, rot, back=True)
        taken[ref] = g


def add_outline(b):
    pts_ = poly_points(BOARD_POLY)
    sh = pcbnew.PCB_SHAPE(b)
    sh.SetShape(pcbnew.SHAPE_T_POLY)
    sh.SetLayer(pcbnew.Edge_Cuts)
    sh.SetWidth(FM(0.1))
    ps = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts_:
        ps.Append(FM(x), FM(y))
    ps.SetClosed(True)
    sh.SetPolyShape(pcbnew.SHAPE_POLY_SET(ps))
    sh.SetFilled(False)
    b.Add(sh)


def add_hole(b):
    f = pcbnew.FOOTPRINT(b)
    f.SetReference("H1")
    f.SetValue("Keyring")
    f.GetField(pcbnew.FIELD_T_REFERENCE if hasattr(pcbnew, "FIELD_T_REFERENCE") else 0) if False else None
    pad = pcbnew.PAD(f)
    pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    pad.SetSize(pcbnew.VECTOR2I(FM(2.4), FM(2.4)))
    pad.SetDrillSize(pcbnew.VECTOR2I(FM(2.4), FM(2.4)))
    pad.SetLayerSet(pcbnew.LSET.AllCuMask())
    pad.SetPosition(pcbnew.VECTOR2I(0, 0))
    f.Add(pad)
    f.SetPosition(pcbnew.VECTOR2I(FM(HOLE[0]), FM(HOLE[1])))
    f.Reference().SetVisible(False)
    f.Value().SetVisible(False)
    b.Add(f)


def text(b, s, x, y, layer, size=1.0, mirror=False, angle=0):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s)
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(FM(size), FM(size)))
    t.SetTextThickness(FM(0.15))
    t.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y)))
    t.SetMirrored(mirror)
    t.SetTextAngleDegrees(angle)
    b.Add(t)


def rect(b, x0, y0, x1, y1, layer, w=0.15):
    for (a, c, d, e) in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(layer)
        s.SetWidth(FM(w))
        s.SetStart(pcbnew.VECTOR2I(FM(a), FM(c)))
        s.SetEnd(pcbnew.VECTOR2I(FM(d), FM(e)))
        b.Add(s)


def decorate(b):
    rect(b, *BATT, pcbnew.B_SilkS)
    text(b, "LiPo here (max 32 x 12 mm)", (BATT[0] + BATT[2]) / 2, (BATT[1] + BATT[3]) / 2, pcbnew.B_SilkS, 1.0,
         mirror=True)
    for ref, label in (("SW1", "ON/OFF"), ("SW2", "BOOT"), ("SW3", "USER")):
        p = fp(b, ref).GetPosition()
        text(b, label, TM(p.x), TM(p.y) - 4.2, pcbnew.B_SilkS, 1.0, mirror=True)


def main():
    if os.path.exists(PCB) and "--force" not in sys.argv:
        sys.exit("HeartBlinkyV2.kicad_pcb exists; pass --force to rebuild it (loses any KiCad edits)")
    root = export_netlist()
    b = build_board(root)
    place(b)
    add_outline(b)
    add_hole(b)
    decorate(b)
    b.Save(PCB)
    print("saved", PCB)
    import make_fp
    make_fp.export_from_board(PCB)


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    main()
