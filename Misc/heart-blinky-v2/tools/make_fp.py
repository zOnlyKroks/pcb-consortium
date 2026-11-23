"""Write lib/HeartBlinkyV2.pretty/TouchPad_Heart.kicad_mod: a bare-copper heart touch pad (F.Cu + F.Mask opening)."""
import math, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "lib", "HeartBlinkyV2.pretty", "TouchPad_Heart.kicad_mod")
W = 8.0                      # pad width (mm)


def heart(w, n=72):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((x, -y))
    s = w / 32.0
    cy = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
    return [(x * s, (y - cy) * s) for x, y in pts]


def make():
    """Build the touch pad footprint object (FootprintSave aborts in KiCad 10 python, so the .kicad_mod is
    extracted from a saved board by export_from_board)."""
    import pcbnew
    FM = pcbnew.FromMM
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID("HeartBlinkyV2", "TouchPad_Heart"))
    fp.SetReference("REF**")
    fp.SetValue("TouchPad_Heart")
    fp.SetAttributes(pcbnew.FP_SMD | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    pad = pcbnew.PAD(fp)
    pad.SetNumber("1")
    pad.SetShape(pcbnew.PAD_SHAPE_CUSTOM)
    pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    pad.SetAnchorPadShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CIRCLE)
    pad.SetSize(pcbnew.VECTOR2I(FM(1), FM(1)))
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.F_Mask)
    pad.SetLayerSet(ls)
    poly = pcbnew.SHAPE_POLY_SET()
    poly.NewOutline()
    for x, y in heart(W):
        poly.Append(FM(x), FM(y))
    pad.AddPrimitivePoly(pcbnew.F_Cu, poly, 0, True)
    fp.Add(pad)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    return fp


def export_from_board(pcb_path):
    """Copy the TouchPad_Heart footprint block out of a saved .kicad_pcb into the library as a .kicad_mod."""
    import sys
    sys.path.insert(0, HERE)
    from sexp import parse, dump, find, find_all, q, unq
    tree = parse(open(pcb_path, encoding="utf-8").read())[0]
    for f in find_all(tree, "footprint"):
        if unq(f[1]) == "HeartBlinkyV2:TouchPad_Heart":
            f = [c for c in f if not (isinstance(c, list) and c[0] in ("at", "uuid", "path", "sheetname", "sheetfile"))]
            f[1] = q("TouchPad_Heart")
            for sub in find_all(f, "property"):
                pass
            open(OUT, "w", encoding="utf-8").write(dump(f) + chr(10))
            print("wrote", OUT)
            return
    raise KeyError("TouchPad_Heart not on board")
