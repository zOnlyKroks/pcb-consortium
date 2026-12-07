"""usage: KiCad-python gen_pcb.py   (run with C:/Program Files/KiCad/10.0/bin/python.exe, cwd = project)
Builds D-V1.kicad_pcb from the schematic netlist: stripped 4L header from old_mono, footprints placed per layout.py (no routing)."""
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
PROJ = os.path.abspath(os.path.join(HERE, ".."))
os.chdir(PROJ)
from sx import load, top_items
import pcbnew

KC = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
STD = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
LIBS = {"lcsc_footprints": os.path.join(PROJ, "libs", "lcsc", "footprints.pretty")}
SKIP = {"Footprint", "Value", "Reference"}

# ---- 1. stripped base board
t = load(os.path.join("old_mono", "D-V1.kicad_pcb"))
cut = [(a, b) for h, a, b in top_items(t) if h in ("segment", "via", "footprint", "arc", "gr_line", "zone", "generated", "gr_rect", "gr_text", "gr_arc")]
for a, b in reversed(cut):
    t = t[:a] + t[b:]
t = re.sub(r"\n[ \t]*\n", "\n", t)
open("base.tmp.kicad_pcb", "w", encoding="utf8", newline="").write(t)

# ---- 2. netlist
subprocess.run([KC, "sch", "export", "netlist", "D-V1.kicad_sch", "--format", "kicadxml", "-o", "net.xml"], capture_output=True)
root = ET.parse("net.xml").getroot()
nets = {}
for n in root.find("nets"):
    for x in n.findall("node"):
        nm = n.get("name")
        if nm.startswith(("Net-(", "unconnected-(")):
            nm = nm.replace("/", "{slash}")
        nets[(x.get("ref"), x.get("pin"))] = nm

import layout
b = pcbnew.LoadBoard("base.tmp.kicad_pcb")
netinfo = {}
fix = lambda s: s.replace("{slash}", "/")
for nm in sorted(set(nets.values())):
    ni = pcbnew.NETINFO_ITEM(b, nm)
    b.Add(ni)
    netinfo[nm] = ni
sizes = {}
fps = {}
missing = []
for c in root.find("components"):
    ref = c.get("ref")
    fpn = c.findtext("footprint") or ""
    props = {p.get("name") for p in c.findall("property")}
    if not fpn or "exclude_from_board" in props:
        continue
    lib, name = fpn.split(":") if ":" in fpn else ("lcsc_footprints", fpn)
    d = LIBS.get(lib) or os.path.join(STD, lib + ".pretty")
    fp = pcbnew.FootprintLoad(d, name)
    if fp is None:
        missing.append(fpn)
        continue
    fp.SetFPID(pcbnew.LIB_ID(fpn.split(":")[0] if ":" in fpn else "", name))
    fp.SetReference(ref)
    fp.SetValue(c.findtext("value") or "")
    sp = c.find("sheetpath").get("tstamps").rstrip("/")
    uid = c.find("tstamps").text.split()[0]
    fp.SetPath(pcbnew.KIID_PATH(sp + "/" + uid))
    for f in c.find("fields"):
        k = f.get("name")
        if k in SKIP or not (f.text or "").strip():
            continue
        ex = fp.GetField(k)
        if ex:
            ex.SetText(f.text)
            continue
        pf = pcbnew.PCB_FIELD(fp, fp.GetNextFieldOrdinal(), k)
        pf.SetText(f.text)
        pf.SetVisible(False)
        fp.Add(pf)
    for p in fp.Pads():
        nn = nets.get((ref, p.GetNumber()))
        if nn:
            p.SetNet(netinfo[nn])
    b.Add(fp)
    bb = fp.GetBoundingBox(False)
    sizes[ref] = (round(bb.GetWidth() / 1e6, 2), round(bb.GetHeight() / 1e6, 2))
    fps[ref] = fp
POS = layout.build(sizes)
for ref, pos in POS.items():
    fp = fps[ref]
    x, y, rot = pos[:3]
    side = pos[3] if len(pos) > 3 else "F"
    if side == "B":
        fp.Flip(fp.GetPosition(), True)
    fp.SetOrientationDegrees(rot)
    # center the courtyard/bounding box (without text) on x,y
    bb = fp.GetBoundingBox(False)
    c = bb.GetCenter()
    fp.Move(pcbnew.VECTOR2I(pcbnew.FromMM(x) - c.x, pcbnew.FromMM(y) - c.y))
if missing:
    print("MISSING footprints", missing)
for pr in layout.OUTLINE(pcbnew):
    pr(b)
b.Save("D-V1.kicad_pcb")
os.remove("base.tmp.kicad_pcb")
if len(sys.argv) > 1:
    for r, s in sizes.items():
        print(r, s)
print("placed", sum(1 for r in sizes if r in POS), "of", len(sizes), "unplaced:", [r for r in sizes if r not in POS])
