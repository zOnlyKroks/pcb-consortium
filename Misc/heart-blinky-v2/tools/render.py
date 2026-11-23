"""Render front/back placement to PNG (scratch dir given as argv[1])."""
import subprocess, sys, os
import pymupdf
S = sys.argv[1]; PCB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "HeartBlinkyV2.kicad_pcb")
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
for side, layers in (("front", "F.Fab,F.Courtyard,F.SilkS,Edge.Cuts,F.Cu"), ("back", "B.Fab,B.Courtyard,B.SilkS,Edge.Cuts,B.Cu")):
    svg = os.path.join(S, side + ".svg")
    cmd = [CLI, "pcb", "export", "svg", "--layers", layers, "--exclude-drawing-sheet", "--page-size-mode", "2", "-o", svg, PCB]
    if side == "back": cmd.insert(4, "--mirror")
    subprocess.run(cmd, check=True, capture_output=True)
    d = pymupdf.open(svg); pm = d[0].get_pixmap(dpi=300 if False else 220); pm.save(os.path.join(S, side + ".png"))
print("ok")
