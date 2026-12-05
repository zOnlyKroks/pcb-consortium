"""usage: python strip_dangling.py <board.kicad_pcb>  -- repeatedly removes dangling tracks/vias flagged by kicad-cli DRC (needs the .kicad_pro next to the board)"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sx import load, top_items
KC = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
p = sys.argv[1]
for rnd in range(8):
    out = os.path.join(os.environ["TEMP"], "rd", "sd.json")
    if os.path.exists(out):
        os.remove(out)
    subprocess.run([KC, "pcb", "drc", p, "--format", "json", "--severity-all", "-o", out], capture_output=True)
    d = json.load(open(out, encoding="utf8"))
    bad = {i["uuid"] for v in d["violations"] if v["type"] in ("track_dangling", "via_dangling") for i in v["items"]}
    print("round", rnd, "dangling", len(bad))
    if not bad:
        break
    t = load(p)
    cut = [(a, b) for h, a, b in top_items(t) if h in ("segment", "via", "arc") and any(u in t[a:b] for u in bad)]
    for a, b in reversed(cut):
        t = t[:a] + t[b:]
    open(p, "w", encoding="utf8", newline="").write(t)
