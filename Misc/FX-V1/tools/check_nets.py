"""Export the netlist with kicad-cli and print the net of every IC pin (for eyeballing against the datasheets)."""
import os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
SCH = os.path.join(HERE, "..", "FXV1.kicad_sch")
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
out = os.path.join(tempfile.gettempdir(), "fx_net.xml")
subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, SCH], check=True, capture_output=True)
x = open(out, encoding="utf-8").read()
nets = {}
for m in re.finditer(r'<net code="\d+" name="([^"]*)"[^>]*>(.*?)</net>', x, re.S):
    for n in re.finditer(r'<node ref="([^"]+)" pin="([^"]+)"', m.group(2)):
        nets.setdefault(n.group(1), {})[n.group(2)] = m.group(1).lstrip("/")
want = sys.argv[1:] or ["U5", "U7", "U8", "U6", "U2", "U3"]
for ref in want:
    pins = nets.get(ref, {})
    print(ref, "  ".join(f"{p}={pins[p]}" for p in sorted(pins, key=lambda s: (len(s), s))))
