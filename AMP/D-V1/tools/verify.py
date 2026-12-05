"""usage: python verify.py <dir with generated sheets>   (exports the netlist with kicad-cli and checks gen_spec.json)"""
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

d = sys.argv[1]
KC = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
xml = os.path.join(d, "net.xml")
if os.path.exists(xml):
    os.remove(xml)
subprocess.run([KC, "sch", "export", "netlist", os.path.join(d, "D-V1.kicad_sch"), "--format", "kicadxml", "-o", xml], capture_output=True)
G = json.load(open(os.path.join(d, "gen_spec.json")))
keys, spec = G["keys"], G["spec"]
root = ET.parse(xml).getroot()
net_of = {}
netpins = {}
for n in root.find("nets"):
    nm = n.get("name")
    for x in n.findall("node"):
        net_of[(x.get("ref"), x.get("pin"))] = nm
        netpins.setdefault(nm, []).append((x.get("ref"), x.get("pin")))
GLOBALS = {"+5V", "+12V", "+24V", "GND"}
errors = 0
for fname, groups in spec.items():
    ninst = 2 if fname == "channel.kicad_sch" else 1
    for inst in range(ninst):
        merged = {}
        for name, pins in groups:
            merged.setdefault(name, []).extend(pins)
        names = {}
        for name, pins in merged.items():
            nets = set()
            for key, pin in pins:
                refs = keys.get(fname + "|" + key)
                if refs is None:
                    print("NO KEY", fname, key)
                    errors += 1
                    continue
                ref = refs[inst]
                nn = net_of.get((ref, pin))
                if nn is None:
                    print("MISSING pin", fname, inst, name, key, ref, pin)
                    errors += 1
                nets.add(nn)
            if len(nets) != 1:
                print("SPLIT  %s[%d] group %s -> %s" % (fname, inst, name, sorted(map(str, nets))))
                errors += 1
            else:
                nn = next(iter(nets))
                if name in GLOBALS and not (nn == name or nn.endswith("/" + name) and False):
                    if nn != name:
                        print("GLOBAL %s[%d] group %s is net %s" % (fname, inst, name, nn))
                        errors += 1
                names.setdefault(nn, []).append(name)
        for nn, gs in names.items():
            if len(gs) > 1:
                print("MERGED %s[%d] groups %s are all net %s" % (fname, inst, gs, nn))
                errors += 1
# every pin of every part must be in a net with >1 node or be declared NC: report unconnected pins
unc = [(nm, p) for nm, p in netpins.items() if nm.startswith("unconnected-")]
for nm, p in unc:
    print("UNCONNECTED", nm, p)
# cross sheet
def ref(f, k, i):
    return keys[f + "|" + k][i]
cross = [
    ("IN_L", [(ref("input.kicad_sch", "R_INL", 0), "2"), (ref("channel.kicad_sch", "R_VOL", 0), "1")]),
    ("IN_R", [(ref("input.kicad_sch", "R_INR", 0), "2"), (ref("channel.kicad_sch", "R_VOL", 1), "1")]),
    ("TRI", [(ref("carrier.kicad_sch", "U_INT", 0), "1"), (ref("channel.kicad_sch", "U_CMP", 0), "1"), (ref("channel.kicad_sch", "U_CMP", 1), "1"),
             (ref("channel.kicad_sch", "U_CMP", 0), "4")]),
    ("VBIAS", [(ref("carrier.kicad_sch", "R_BH", 0), "2"), (ref("channel.kicad_sch", "U_AMP", 0), "3"), (ref("channel.kicad_sch", "U_AMP", 1), "3")]),
    ("EN", [(ref("carrier.kicad_sch", "C_EN", 0), "1")] + [(ref("channel.kicad_sch", "U_DRV_" + s, i), "7") for s in "AB" for i in (0, 1)]),
]
for name, pins in cross:
    nets = {net_of.get(p) for p in pins}
    print("cross", name, "OK" if len(nets) == 1 else "SPLIT %s" % nets, next(iter(nets)) if len(nets) == 1 else "")
    errors += len(nets) != 1
# the two channels must not be shorted
a = {net_of.get((ref("channel.kicad_sch", "U_DRV_A", 0), "4"))}
b = {net_of.get((ref("channel.kicad_sch", "U_DRV_A", 1), "4"))}
print("channel SW_A nets separate:", a != b, a, b)
print("components:", len(root.find("components")), "nets:", len(root.find("nets")), "ERRORS:", errors)
