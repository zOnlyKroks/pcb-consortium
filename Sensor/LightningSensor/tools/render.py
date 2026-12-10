"""render.py <sheet.kicad_sch> <out.png> [zoom] -- kicad-cli pdf -> png via PyMuPDF."""
import subprocess, sys, os, pymupdf
sch, out = sys.argv[1], sys.argv[2]
zoom = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
pdf = out + ".pdf"
subprocess.run([r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe", "sch", "export", "pdf", sch, "-o", pdf],
               check=True, capture_output=True)
doc = pymupdf.open(pdf)
doc[0].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).save(out)
print("pages", len(doc))
