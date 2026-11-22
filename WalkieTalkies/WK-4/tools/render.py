"""Render the board to PNG: render.py OUTDIR [x0 y0 x1 y1]  (crop in mm)"""
import subprocess, sys, os
import pymupdf
S = sys.argv[1]; PCB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "WK4.kicad_pcb")
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
os.makedirs(S, exist_ok=True)
svg = os.path.join(S, "front.svg")
subprocess.run([CLI, "pcb", "export", "svg", "--layers", "F.Cu,F.Fab,F.SilkS,Edge.Cuts,In1.Cu", "--exclude-drawing-sheet", "--page-size-mode", "2", "-o", svg, PCB], check=True, capture_output=True)
d = pymupdf.open(svg); pg = d[0]
dpi = 500
if len(sys.argv) > 5:
    x0, y0, x1, y1 = map(float, sys.argv[2:6])
    r = pg.rect; sc = r.width / 1.0
    clip = None
pm = pg.get_pixmap(dpi=dpi); pm.save(os.path.join(S, "front.png")); print(pm.width, pm.height)
