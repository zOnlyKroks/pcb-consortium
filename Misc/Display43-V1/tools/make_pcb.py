"""Create Display43V1.kicad_pcb from the schematic netlist and place everything (no tracks).

Run with KiCad's python:  "C:/Program Files/KiCad/10.0/bin/python.exe" tools/make_pcb.py
Refuses to overwrite an existing board unless --force (the user edits the board in KiCad).

Board 105 x 55 mm (same width as the 4.3in screen module).  USB-C on the left edge, ESP32-S3 module with its
antenna at the top edge, FPC connector on the bottom edge (cable leaves downwards), all parts on F.Cu.
"""
import os, subprocess, sys, xml.etree.ElementTree as ET
import pcbnew
from shapely.geometry import box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
PCB = os.path.join(PRJ, "Display43V1.kicad_pcb")
SCH = os.path.join(PRJ, "Display43V1.kicad_sch")
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
STOCK_FP = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
SCRATCH = os.environ.get("D43_SCRATCH", os.path.join(os.environ.get("TEMP", "."), "d43"))
FM, TM = pcbnew.FromMM, pcbnew.ToMM
X0, Y0, W, H = 100.0, 100.0, 105.0, 55.0          # board rectangle


def export_netlist():
    os.makedirs(SCRATCH, exist_ok=True)
    out = os.path.join(SCRATCH, "d43.xml")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, SCH], check=True,
                   capture_output=True)
    return ET.parse(out).getroot()


def load_fp(libid):
    lib, name = libid.split(":")
    d = os.path.join(PRJ, "lib", lib + ".pretty") if lib == "Display43V1" else os.path.join(STOCK_FP, lib + ".pretty")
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


# ------------------------------------------------------------------ placement (board coordinates, mm)
UX, UY = 170.0, 112.0            # ESP32-S3 module centre: antenna end flush with the top edge (y = 100)
PLACE = {
    "U1": (UX, UY, 0),
    "J1": (103.7, 127.5, 270),                       # USB-C, opening to the left, shell flush with the edge
    "R1": (115.0, 120.5, 90), "R2": (115.0, 124.0, 90),
    "C1": (115.0, 131.0, 90), "C2": (115.0, 134.5, 90),
    "U2": (127.0, 118.0, 0),
    "C3": (135.5, 111.0, 90), "C4": (135.5, 114.5, 90), "C5": (135.5, 118.0, 90),
    "R4": (127.0, 108.0, 90), "D1": (131.0, 108.0, 90),
    "C6": (156.0, 108.0, 90), "C8": (156.0, 111.5, 90),
    "R3": (150.0, 117.0, 90), "C7": (150.0, 120.5, 90),
    "SW1": (143.0, 128.0, 0), "SW2": (143.0, 136.0, 0),
    "J2": (150.0, 150.5, 0),                          # FPC, cable leaves through the bottom edge
    "C9": (166.0, 145.5, 90),
}


def main():
    force = "--force" in sys.argv
    if os.path.exists(PCB) and not force:
        sys.exit("board exists; pass --force to rebuild (this discards manual edits!)")
    b = build_board(export_netlist())
    for ref, (x, y, rot) in PLACE.items():
        put(b, ref, x, y, rot)
    outline(b)
    keepout(b, "antenna", 150.0, 84.0, 190.0, 100.0)
    # courtyard overlap / board-edge report
    refs = sorted(PLACE)
    hulls = {r: hull(fp(b, r)) for r in refs}
    bad = 0
    for i, a in enumerate(refs):
        for c in refs[i + 1:]:
            if hulls[a].intersects(hulls[c]) and hulls[a].intersection(hulls[c]).area > 0.01:
                print("overlap:", a, c, round(hulls[a].intersection(hulls[c]).area, 2))
                bad += 1
    inside = box(X0, Y0, X0 + W, Y0 + H)
    for r in refs:
        pads = hull(fp(b, r), pads_only=True)
        if not inside.buffer(0.01).contains(pads) and r not in ("J1", "U1", "J2"):
            print("pads outside board:", r)
            bad += 1
    pcbnew.SaveBoard(PCB, b)
    print("wrote", PCB, "overlaps/outside:", bad)


if __name__ == "__main__":
    main()
