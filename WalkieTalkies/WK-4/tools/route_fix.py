"""Hand fixes after route_import.py (coordinates are valid for the placement in make_pcb.py; the pipeline is deterministic).
 1. PA gate bias choke L6 pad 1 -> the 0.38 mm gate trace (Freerouting left a dangling B.Cu stub)
 2. /RXN: the Si4463 RXn pin sits between RXp and TX, so the balun net has to hop to B.Cu: RXP is re-routed first so
    that RXN has room for a via, RXN runs on B.Cu and comes back up beside C32."""
import os
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.normpath(os.path.join(HERE, "..", "WK4.kicad_pcb"))
FM, TM = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(PCB)
TR = list(b.GetTracks())                    # one snapshot: Remove() invalidates later iteration (SWIG)
RM = []


def near(p, x, y, d=0.02):
    return abs(TM(p.x) - x) < d and abs(TM(p.y) - y) < d


def trk(net, pts, w, layer=pcbnew.F_Cu):
    ni = b.FindNet(net)
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(FM(x1), FM(y1))); t.SetEnd(pcbnew.VECTOR2I(FM(x2), FM(y2)))
        t.SetWidth(FM(w)); t.SetLayer(layer); t.SetNet(ni)
        b.Add(t)


def via(net, x, y):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y)))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetWidth(FM(0.7)); v.SetDrill(FM(0.3))
    v.SetNet(b.FindNet(net))
    b.Add(v)


# 1) gate bias
for t in TR:
    if t.GetNetname() == "Net-(Q1-G)":
        if t.Type() == pcbnew.PCB_VIA_T and near(t.GetPosition(), 160.787, 128.787):
            RM.append(t)
        elif t.Type() != pcbnew.PCB_VIA_T and t.GetLayer() == pcbnew.B_Cu:
            RM.append(t)
trk("Net-(Q1-G)", [(160.787, 128.787), (162.71, 128.787), (162.71, 124.0)], 0.2)

# 2) RXP / RXN
for t in TR:
    if t.GetNetname() == "/RXP" and t.Type() != pcbnew.PCB_VIA_T:
        if (near(t.GetStart(), 189.185, 123.0) and near(t.GetEnd(), 185.345, 123.0)) or \
           (near(t.GetStart(), 185.345, 123.0) and near(t.GetEnd(), 183.173, 120.828)):
            RM.append(t)
trk("/RXP", [(189.185, 123.0), (188.4, 123.0), (185.0, 119.6), (183.173, 119.6)], 0.2)
trk("/RXN", [(189.185, 123.5), (188.0, 123.5), (187.2, 122.7), (186.6, 122.2)], 0.2)
via("/RXN", 186.6, 122.2)
trk("/RXN", [(186.6, 122.2), (179.11, 122.2), (179.11, 113.3)], 0.2, pcbnew.B_Cu)
via("/RXN", 179.11, 113.3)
trk("/RXN", [(179.11, 113.3), (179.11, 111.275)], 0.2)
for t in RM:
    b.Remove(t)
pcbnew.SaveBoard(PCB, b)
print("fixed")
