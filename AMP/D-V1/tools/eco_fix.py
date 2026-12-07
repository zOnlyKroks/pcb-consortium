"""KiCad-python: rip the tracks/vias that DRC flagged (shorts / clearance / crossings), lock everything else,
let Freerouting reconnect only the ripped links, unlock and refill.
usage: python eco_fix.py <drc.json> <work dir>"""
import json
import os
import subprocess
import sys

import pcbnew

drc = json.load(open(sys.argv[1], encoding="utf8"))
work = sys.argv[2]
os.makedirs(work, exist_ok=True)
PROJ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(PROJ)
JAVA = r"C:\Program Files\Eclipse Adoptium\jdk-25.0.4.101-hotspot\bin\java.exe"
JAR = r"C:\Users\finnr\Documents\KiCad\10.0\3rdparty\plugins\app_freerouting_kicad-plugin\jar\freerouting-2.6.0.jar"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sx import load, top_items
bad = set()
for v in drc["violations"]:
    if v["type"] in ("shorting_items", "clearance", "tracks_crossing", "via_dangling", "hole_to_hole"):
        for i in v["items"]:
            bad.add(i["uuid"])
txt = load("D-V1.kicad_pcb")
cut = [(a, b) for h, a, b in top_items(txt) if h in ("segment", "via", "arc") and any(u in txt[a:b] for u in bad)]
for a, b in reversed(cut):
    txt = txt[:a] + txt[b:]
print("ripped", len(cut), "items of", len(bad), "flagged")
stripped = os.path.join(work, "stripped.kicad_pcb")
open(stripped, "w", encoding="utf8", newline="").write(txt)
b = pcbnew.LoadBoard(stripped)
for t in b.GetTracks():
    t.SetLocked(True)
tmp = os.path.join(work, "eco.kicad_pcb")
b.Save(tmp)
dsn = os.path.join(work, "eco.dsn")
ses = os.path.join(work, "eco.ses")
b = pcbnew.LoadBoard(tmp)
pcbnew.ExportSpecctraDSN(b, dsn)
if os.path.exists(ses):
    os.remove(ses)
r = subprocess.run([JAVA, "-Djava.awt.headless=true", "-jar", JAR, "-de", dsn, "-do", ses, "-mp", "8", "-mt", "1", "--gui.enabled=false",
                    "--profile.allow_telemetry=false", "--usage_and_diagnostic_data.disable_analytics=true", "--router.job_timeout=00:20:00"],
                   capture_output=True, text=True)
print(r.stdout[-800:], r.stderr[-400:])
assert os.path.exists(ses), "no ses written"
b = pcbnew.LoadBoard(tmp)
pcbnew.ImportSpecctraSES(b, ses)
for t in b.GetTracks():
    t.SetLocked(False)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(os.path.join(work, "eco_out.kicad_pcb"))
print("done")
