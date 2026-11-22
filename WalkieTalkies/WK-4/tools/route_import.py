"""Merge route/WK4.ses (Freerouting) into WK4.kicad_pcb (backup in route/WK4.pre-route.kicad_pcb)."""
import os, shutil
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
PCB = os.path.join(PRJ, "WK4.kicad_pcb")
shutil.copy(PCB, os.path.join(PRJ, "route", "WK4.pre-route.kicad_pcb"))
b = pcbnew.LoadBoard(PCB)
print("import:", pcbnew.ImportSpecctraSES(b, os.path.join(PRJ, "route", "WK4.ses")))
n = 0
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T and t.GetViaType() != pcbnew.VIATYPE_THROUGH:
        t.SetViaType(pcbnew.VIATYPE_THROUGH)               # SES vias come in as F.Cu-B.Cu "buried" on the 4-layer board
        t.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        n += 1
print("vias converted to through:", n)
pcbnew.SaveBoard(PCB, b)
