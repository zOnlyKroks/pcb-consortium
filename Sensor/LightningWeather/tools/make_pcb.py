"""Create LightningWeather.kicad_pcb from the schematic netlist and place everything (no tracks).

Run with KiCad's python:  "C:/Program Files/KiCad/10.0/bin/python.exe" tools/make_pcb.py
Refuses to overwrite an existing board unless --force (the user edits the board in KiCad).

Board 100 x 85 mm, all parts on F.Cu, NOT routed.  ESP32-S3 antenna at the top edge, AS3935 + antenna in the far
top-left corner, USB-C / IP5306 on the right edge, FPC connector on the bottom edge.
"""
import os, subprocess, sys, xml.etree.ElementTree as ET
import pcbnew
from shapely.geometry import box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
PCB = os.path.join(PRJ, "LightningWeather.kicad_pcb")
SCH = os.path.join(PRJ, "LightningWeather.kicad_sch")
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
STOCK_FP = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
SCRATCH = os.environ.get("LW_SCRATCH", os.path.join(os.environ.get("TEMP", "."), "lw"))
FM, TM = pcbnew.FromMM, pcbnew.ToMM
X0, Y0, W, H = 100.0, 100.0, 100.0, 85.0         # board rectangle (user limit: 100 x 100 mm)


def export_netlist():
    os.makedirs(SCRATCH, exist_ok=True)
    out = os.path.join(SCRATCH, "lw.xml")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, SCH], check=True,
                   capture_output=True)
    return ET.parse(out).getroot()


def load_fp(libid):
    lib, name = libid.split(":")
    d = os.path.join(PRJ, "lib", lib + ".pretty") if lib == "LightningWeather" else os.path.join(STOCK_FP, lib + ".pretty")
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
        fields = {f.get("name"): f.text for f in (c.find("fields") if c.find("fields") is not None else [])}
        comps[ref] = dict(value=c.findtext("value"), fp=c.findtext("footprint"), tstamp=c.findtext("tstamps"),
                          path=c.find("sheetpath").get("tstamps"), fields=fields)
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


def fp(b, ref):
    f = b.FindFootprintByReference(ref)
    if f is None:
        raise KeyError(ref)
    return f


def put(b, ref, x, y, rot=0):
    f = fp(b, ref)
    f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y)))
    return f


def hull(f, pads_only=False):
    from shapely.geometry import Polygon
    cy = None if pads_only else f.GetCourtyard(pcbnew.F_CrtYd)
    geoms = []
    if cy is not None and not cy.IsEmpty():
        for i in range(cy.OutlineCount()):
            ol = cy.Outline(i)
            pts = [(TM(ol.CPoint(k).x), TM(ol.CPoint(k).y)) for k in range(ol.PointCount())]
            geoms.append(Polygon(pts).buffer(0))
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


def outline(b):
    for (a, c, d, e) in ((X0, Y0, X0 + W, Y0), (X0 + W, Y0, X0 + W, Y0 + H), (X0 + W, Y0 + H, X0, Y0 + H),
                         (X0, Y0 + H, X0, Y0)):
        line(b, pcbnew.Edge_Cuts, a, c, d, e, 0.1)


def keepout(b, name, x1, y1, x2, y2):
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    z.SetZoneName(name)
    ol = z.Outline()
    ol.NewOutline()
    for (x, y) in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        ol.Append(FM(x), FM(y))
    b.Add(z)


# ------------------------------------------------------------------ placement (board-relative mm, y down)
PLACE = {
    # ESP32-S3 module: antenna end flush with the top edge
    "U4": (62.0, 12.0, 0),
    "C11": (50.0, 28.0, 0), "C12": (50.0, 31.0, 0),
    # AS3935 + antenna, top-left corner, far from the IP5306 boost
    "L2": (13.0, 5.0, 0), "R10": (6.0, 13.0, 90), "C21": (9.0, 13.0, 90),
    "U5": (16.0, 17.0, 0), "FB1": (25.0, 11.0, 0), "C18": (25.0, 14.0, 0), "C20": (8.0, 20.0, 90),
    # sensors, left edge / left middle
    "U6": (4.0, 40.0, 0), "C14": (4.0, 45.0, 0),
    "U7": (15.0, 40.0, 0), "C15": (15.0, 44.0, 0),
    "U8": (15.0, 50.0, 0), "C16": (15.0, 54.0, 0),
    "U9": (24.0, 40.0, 0), "C17": (24.0, 44.0, 0),
    # screen connector, bottom edge, cable leaves downwards
    "J3": (45.0, 80.5, 0),
    # reset / boot
    "SW2": (28.0, 74.0, 0), "SW3": (20.0, 74.0, 0),
    "R8": (33.0, 66.0, 90), "C13": (36.0, 66.0, 90), "R9": (24.0, 66.0, 90),
    # power: USB-C on the right edge
    "J1": (96.3, 38.0, 90), "U1": (86.0, 31.0, 0),
    "R1": (86.0, 44.0, 0), "R2": (86.0, 46.5, 0),
    "U2": (82.0, 56.0, 0), "L1": (73.0, 62.0, 0),
    "C1": (91.0, 52.0, 90), "R3": (88.0, 52.0, 90), "C6": (88.0, 56.0, 90),
    "C2": (76.0, 50.0, 90), "C3": (73.0, 50.0, 90), "C4": (70.0, 50.0, 90),
    "R4": (88.0, 63.0, 0), "SW1": (94.0, 66.0, 0),
    "C5": (82.0, 66.0, 90), "R5": (79.0, 70.0, 90), "C7": (76.0, 70.0, 90),
    "Q1": (88.0, 78.0, 0), "J2": (95.0, 78.0, 270),
    "R6": (80.0, 78.0, 90), "R7": (77.0, 78.0, 90), "C8": (74.0, 78.0, 90),
    # 3V3 LDO next to the module
    "U3": (84.0, 14.0, 0), "C9": (78.0, 22.0, 90), "C10": (90.0, 22.0, 90),
}
HULL_OVERRIDE = {"U4": (-9.5, -12.4, 9.5, 13.6)}      # module body + pads (the courtyard includes the antenna keep-out)
RECT_KEEPOUT = {"U4": (-12.0, -12.4, 12.0, -5.0)}      # no copper under the antenna end of the module


def hull_of(b, r):
    f = fp(b, r)
    if r in HULL_OVERRIDE:
        c = f.GetPosition()
        x, y = TM(c.x), TM(c.y)
        a, bb_, c_, d = HULL_OVERRIDE[r]
        return box(x + a, y + bb_, x + c_, y + d)
    return hull(f)


def main():
    force = "--force" in sys.argv
    if os.path.exists(PCB) and not force:
        sys.exit("board exists; pass --force to rebuild (this discards manual edits!)")
    b = build_board(export_netlist())
    missing = [f.GetReference() for f in b.GetFootprints() if f.GetReference() not in PLACE]
    assert not missing, missing
    for ref, (x, y, rot) in PLACE.items():
        put(b, ref, X0 + x, Y0 + y, rot)
    outline(b)
    cx, cy = X0 + PLACE["U4"][0], Y0 + PLACE["U4"][1]
    keepout(b, "esp antenna", cx - 12.0, Y0, cx + 12.0, Y0 + 7.0)
    lx, ly = X0 + PLACE["L2"][0], Y0 + PLACE["L2"][1]
    keepout(b, "as3935 antenna", lx - 9.0, Y0 + 0.5, lx + 9.0, ly + 5.0)
    refs = sorted(PLACE)
    hulls = {r: hull_of(b, r) for r in refs}
    bad = 0
    for i, a in enumerate(refs):
        for c in refs[i + 1:]:
            if hulls[a].intersects(hulls[c]) and hulls[a].intersection(hulls[c]).area > 0.01:
                print("overlap:", a, c, round(hulls[a].intersection(hulls[c]).area, 2))
                bad += 1
    inside = box(X0, Y0, X0 + W, Y0 + H)
    for r in refs:
        pads = hull(fp(b, r), pads_only=True)
        if not inside.buffer(0.01).contains(pads) and r not in ("J1", "J3"):
            print("pads outside board:", r)
            bad += 1
    pcbnew.SaveBoard(PCB, b)
    print("wrote", PCB, "overlaps/outside:", bad)


if __name__ == "__main__":
    main()
