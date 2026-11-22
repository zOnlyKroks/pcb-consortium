"""Hand-route the RF signal nets on F.Cu (0.38 mm = ~50 ohm over In1 on JLC04161H-7628; narrower where a pad is narrower).
Run after make_pcb.py, before fanout.py.  Locks the tracks."""
import os, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import gen_sch as G
G.build()
PCB = os.path.normpath(os.path.join(HERE, "..", "WK4.kicad_pcb"))
FM, TM = pcbnew.FromMM, pcbnew.ToMM
SKIP = {"GND", "+3V3", "+3V3_RF", "PA_VDD", "VBUS", "", "/RXN", "/RXP", "/RX_ANT", "Net-(C33-Pad2)", "Net-(U2-RF2)", "Net-(Q1-G)"}
b = pcbnew.LoadBoard(PCB)
refs = set()
for tag in ("tx", "out", "ant", "rxsw", "cc1", "cr2", "lr2"):
    refs |= {r for _, r in G.ROWS[tag].refs}
refs |= {"L5", "L8"}
special = {("U2", "1"), ("U2", "5"), ("J2", "1"), ("Q1", "3"), ("U3", "4")}
nets = {}
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname() in SKIP or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        if f.GetReference() in refs or (f.GetReference(), p.GetNumber()) in special:
            nets.setdefault(p.GetNetname(), []).append(p)


def trk(x1, y1, x2, y2, w, ni):
    if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
        return
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(FM(x1), FM(y1))); t.SetEnd(pcbnew.VECTOR2I(FM(x2), FM(y2)))
    t.SetWidth(FM(w)); t.SetLayer(pcbnew.F_Cu); t.SetNet(ni); t.SetLocked(True)
    b.Add(t)


n = 0
for name, pads in sorted(nets.items()):
    if len(pads) < 2:
        continue
    w = min(0.38, min(min(TM(p.GetBoundingBox().GetWidth()), TM(p.GetBoundingBox().GetHeight())) for p in pads))
    pts = sorted(((TM(p.GetPosition().x), TM(p.GetPosition().y)) for p in pads))
    ni = pads[0].GetNet()
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if abs(y1 - y2) < 0.01:
            trk(x1, y1, x2, y2, w, ni)
        else:                                          # L: horizontal first, then vertical
            trk(x1, y1, x2, y1, w, ni); trk(x2, y1, x2, y2, w, ni)
        n += 1
    print(name, [f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()}" for p in pads], "w=%.2f" % w)
# PA gate: straight down from the gate pad to the row-2 line, then along the line to L5
q1 = [p for p in b.FindFootprintByReference("Q1").Pads() if p.GetNumber() == "1"][0]
l5 = [p for p in b.FindFootprintByReference("L5").Pads() if p.GetNetname() == "Net-(Q1-G)"][0]
gx, gy, lx, ly = TM(q1.GetPosition().x), TM(q1.GetPosition().y), TM(l5.GetPosition().x), TM(l5.GetPosition().y)
trk(gx, gy, gx, ly, 0.38, q1.GetNet()); trk(gx, ly, lx, ly, 0.38, q1.GetNet())
pcbnew.SaveBoard(PCB, b)
print("RF segments:", n)
