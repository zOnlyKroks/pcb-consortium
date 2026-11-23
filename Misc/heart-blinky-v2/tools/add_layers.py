"""Turn the current board into 4 layers (JLC04161H-7628 stackup): In1.Cu = GND plane, In2.Cu = VDD plane.
Only adds layers, stackup and two zones; no footprint or track is touched.  Run with KiCad's python."""
import os, re, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ.setdefault("HB_SCRATCH", ".")
import make_pcb as m
FM = pcbnew.FromMM
b = pcbnew.LoadBoard(m.PCB)
if b.GetCopperLayerCount() == 4:
    sys.exit("already 4 layers")
b.SetCopperLayerCount(4)
for layer, net in ((pcbnew.In1_Cu, "GND"), (pcbnew.In2_Cu, "VDD")):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNet(b.FindNet(net))
    z.SetLocalClearance(FM(0.3))
    z.SetMinThickness(FM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetZoneName(net + " plane")
    ol = z.Outline()
    ol.NewOutline()
    for x, y in list(m.BOARD_POLY.buffer(-0.4).exterior.coords)[:-1]:
        ol.Append(FM(x), FM(y))
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(m.PCB, b)
STACKUP = '''\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "HAL lead-free")
\t\t\t(dielectric_constraints no)
\t\t)
'''
txt = open(m.PCB, encoding="utf-8").read()
mm = re.search(r"\n\t\t\(stackup\n.*?\n\t\t\)\n", txt, re.S)
if mm:
    txt = txt[:mm.start() + 1] + STACKUP + txt[mm.end():]
else:
    i = txt.index("\n\t(setup\n") + len("\n\t(setup\n")
    txt = txt[:i] + STACKUP + txt[i:]
open(m.PCB, "w", encoding="utf-8").write(txt)
print("4 layers: F.Cu / In1 GND / In2 VDD / B.Cu")
