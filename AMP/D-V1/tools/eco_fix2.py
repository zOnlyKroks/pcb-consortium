"""step 2: strip dangling stubs, rip +12V / Channel_L VREF (zones + copper), route them with Freerouting (rest locked).
usage: python eco_fix2.py <in.kicad_pcb> <drc.json> <work dir> <net,net,...>"""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sx import load, top_items
import pcbnew
src, drcp, work, nets = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(",")
os.makedirs(work, exist_ok=True)
JAVA = r"C:\Program Files\Eclipse Adoptium\jdk-25.0.4.101-hotspot\bin\java.exe"
JAR = r"C:\Users\finnr\Documents\KiCad\10.0\3rdparty\plugins\app_freerouting_kicad-plugin\jar\freerouting-2.6.0.jar"
drc = json.load(open(drcp, encoding="utf8"))
bad = {i["uuid"] for v in drc["violations"] if v["type"] == "track_dangling" for i in v["items"]}
txt = load(src)
cut = []
for h, a, b in top_items(txt):
    blk = txt[a:b]
    if h in ("segment", "via", "arc"):
        nm = re.search(r'\(net "([^"]*)"\)', blk)
        if any(u in blk for u in bad) or (nm and nm[1] in nets):
            cut.append((a, b))
    elif h == "zone":
        nm = re.search(r'\(net "([^"]*)"\)', blk)
        if nm and nm[1] in nets:
            cut.append((a, b))
for a, b in reversed(cut):
    txt = txt[:a] + txt[b:]
print("ripped", len(cut))
st = os.path.join(work, "s2_stripped.kicad_pcb")
open(st, "w", encoding="utf8", newline="").write(txt)
b = pcbnew.LoadBoard(st)
for t in b.GetTracks():
    t.SetLocked(True)
tmp = os.path.join(work, "s2.kicad_pcb")
b.Save(tmp)
b = pcbnew.LoadBoard(tmp)
dsn, ses = os.path.join(work, "s2.dsn"), os.path.join(work, "s2.ses")
pcbnew.ExportSpecctraDSN(b, dsn)
if os.path.exists(ses):
    os.remove(ses)
r = subprocess.run([JAVA, "-Djava.awt.headless=true", "-jar", JAR, "-de", dsn, "-do", ses, "-mp", "10", "-mt", "1", "--gui.enabled=false",
                    "--profile.allow_telemetry=false", "--usage_and_diagnostic_data.disable_analytics=true", "--router.job_timeout=00:15:00"],
                   capture_output=True, text=True)
print([l[:200] for l in r.stdout.splitlines() if "score" in l or "unrouted" in l.lower()][-3:])
b = pcbnew.LoadBoard(tmp)
pcbnew.ImportSpecctraSES(b, ses)
for t in b.GetTracks():
    t.SetLocked(False)
    if t.GetClass() == "PCB_VIA":
        if t.GetWidth(pcbnew.F_Cu) < 609600 or t.GetDrill() < 304800:
            t.SetWidth(609600); t.SetDrill(304800)
    elif t.GetWidth() < 203200:
        t.SetWidth(203200)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(os.path.join(work, "s2_out.kicad_pcb"))
print("done")
