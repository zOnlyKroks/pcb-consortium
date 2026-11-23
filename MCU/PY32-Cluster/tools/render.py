"""Render a board's front placement to PNG: python render.py <board.kicad_pcb> <out.png> (KiCad's python)."""
import os, subprocess, sys
import pymupdf
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
pcb, png = sys.argv[1], sys.argv[2]
svg = os.path.splitext(png)[0] + ".svg"
subprocess.run([CLI, "pcb", "export", "svg", "--layers", "F.Fab,F.Courtyard,F.SilkS,Edge.Cuts,F.Cu",
                "--exclude-drawing-sheet", "--page-size-mode", "2", "-o", svg, pcb], check=True, capture_output=True)
pymupdf.open(svg)[0].get_pixmap(dpi=int(sys.argv[3]) if len(sys.argv) > 3 else 150).save(png)
