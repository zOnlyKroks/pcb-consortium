"""Render the schematic to PNG(s): python render_sch.py <file.kicad_sch> <out_prefix> [dpi]  (KiCad's python for pymupdf)."""
import glob, os, subprocess, sys, tempfile
import pymupdf
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
sch, prefix = sys.argv[1], sys.argv[2]
dpi = int(sys.argv[3]) if len(sys.argv) > 3 else 100
d = tempfile.mkdtemp()
subprocess.run([CLI, "sch", "export", "svg", "-o", d, "--exclude-drawing-sheet", sch], check=True, capture_output=True)
for f in sorted(glob.glob(os.path.join(d, "*.svg"))):
    doc = pymupdf.open(f)
    out = prefix + "_" + os.path.splitext(os.path.basename(f))[0] + ".png"
    doc[0].get_pixmap(dpi=dpi).save(out)
    print(out, doc[0].rect)
