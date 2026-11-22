"""Make route/WK4.dsn for Freerouting: copy of the board without the plane zones; GND / +3V3 items become netless
obstacles.  route_import.py merges the result back into WK4.kicad_pcb."""
import os, re, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
PCB = os.path.join(PRJ, "WK4.kicad_pcb")
OUT = os.path.join(PRJ, "route")
os.makedirs(OUT, exist_ok=True)
TMP = os.path.join(OUT, "WK4.tmp.kicad_pcb")
PLANE = ("GND", "+3V3")


def strip_zones(text):
    out, i = [], 0
    while True:
        j = text.find("\n\t(zone", i)
        if j < 0:
            out.append(text[i:]); break
        out.append(text[i:j])
        depth, k = 0, j + 1
        while True:
            c = text[k]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            k += 1
        i = k + 1
    return "".join(out)


open(TMP, "w", encoding="utf-8").write(strip_zones(open(PCB, encoding="utf-8").read()))
b = pcbnew.LoadBoard(TMP)
TM = pcbnew.ToMM
keep = []                                                # locked plane-net copper -> DSN keepouts (Freerouting would ignore it)
for t in b.GetTracks():
    if t.GetNetname() in PLANE:
        if t.Type() == pcbnew.PCB_VIA_T:
            for ly in ("F.Cu", "B.Cu"):
                keep.append('(keepout "" (circle %s %d %d %d))' % (ly, round(TM(t.GetWidth(pcbnew.F_Cu)) * 1000), round(TM(t.GetPosition().x) * 1000), -round(TM(t.GetPosition().y) * 1000)))
        else:
            keep.append('(keepout "" (path F.Cu %d %d %d %d %d))' % (round(TM(t.GetWidth()) * 1000), round(TM(t.GetStart().x) * 1000), -round(TM(t.GetStart().y) * 1000), round(TM(t.GetEnd().x) * 1000), -round(TM(t.GetEnd().y) * 1000)))
none = b.FindNet("")
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname() in PLANE:
            p.SetNet(none)
for t in b.GetTracks():
    if t.GetNetname() in PLANE:
        t.SetNet(none)
b.SetCopperLayerCount(2)                                 # the router only needs F.Cu / B.Cu; the planes are not routable
dsn = os.path.join(OUT, "WK4.dsn")
ok = pcbnew.ExportSpecctraDSN(b, dsn)
txt = open(dsn, encoding="utf-8").read()
NL = chr(10)
i = txt.index("(boundary")
j = txt.index(NL + "    )", i) + len(NL + "    )")        # end of the boundary block
txt = txt[:j] + "".join(NL + "    " + k for k in keep) + txt[j:]
open(dsn, "w", encoding="utf-8").write(txt)
print("DSN exported:", ok, " keepouts added:", len(keep))
