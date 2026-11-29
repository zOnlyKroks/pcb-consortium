"""Export the netlist of the whole hierarchy and compare every net, pin for pin, with design.py."""
import os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design

CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
out = os.path.join(tempfile.gettempdir(), "labpsu_net.xml")
subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out,
                os.path.join(HERE, "..", "LabPSU.kicad_sch")], check=True, capture_output=True)
x = open(out, encoding="utf-8").read()
got = []
for m in re.finditer(r'<net code="\d+" name="([^"]*)"[^>]*>(.*?)</net>', x, re.S):
    pins = frozenset("%s.%s" % n for n in re.findall(r'<node ref="([^"]+)" pin="([^"]+)"', m.group(2)))
    got.append((m.group(1), pins))

want = {}
for sheet, parts in design.SHEETS.items():
    for p in parts:
        ref, pins = p[0], p[6]
        for num, net in pins.items():
            if net == "NC":
                continue
            # nets that are neither rails nor hierarchical are local to their sheet
            key = net if net in design.RAILS or net in design.HIER.get(sheet, []) else sheet + "/" + net
            want.setdefault(key, set()).add("%s.%s" % (ref, num))

bad = 0
where = {pin: i for i, (_, pins) in enumerate(got) for pin in pins}
for net, pins in sorted(want.items()):
    ids = {where.get(p) for p in pins}
    if len(ids) != 1 or None in ids:
        bad += 1
        print("  split   %-20s %s" % (net, sorted(pins)))
        continue
    extra = got[ids.pop()][1] - pins
    if extra:
        bad += 1
        print("  shorted %-20s also has %s" % (net, sorted(extra)))
print("%d nets checked against design.py, %d mismatches" % (len(want), bad))
sys.exit(1 if bad else 0)
