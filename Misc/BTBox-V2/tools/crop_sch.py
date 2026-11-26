"""Crop regions (mm) of the rendered schematic SVG: python crop_sch.py <file.kicad_sch> <out_prefix> x0,y0,x1,y1[,dpi] ..."""
import glob, os, subprocess, sys, tempfile
import pymupdf
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
sch, prefix = sys.argv[1], sys.argv[2]
d = tempfile.mkdtemp()
subprocess.run([CLI, "sch", "export", "svg", "-o", d, "--exclude-drawing-sheet", sch], check=True, capture_output=True)
doc = pymupdf.open(sorted(glob.glob(os.path.join(d, "*.svg")))[0])
pg = doc[0]
k = pg.rect.width / 841.0
for i, spec in enumerate(sys.argv[3:]):
    v = [float(t) for t in spec.split(",")]
    dpi = int(v[4]) if len(v) > 4 else 130
    clip = pymupdf.Rect(v[0] * k, v[1] * k, v[2] * k, v[3] * k)
    out = "%s_%d.png" % (prefix, i)
    pg.get_pixmap(dpi=dpi, clip=clip).save(out)
    print(out)
