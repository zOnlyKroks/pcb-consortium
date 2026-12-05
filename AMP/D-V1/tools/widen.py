"""KiCad-python: widen high-current nets as far as DRC allows.  usage: python widen.py <board> ; needs .kicad_pro next to it"""
import json, os, re, subprocess, sys
import pcbnew
KC = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
p = sys.argv[1]
TARGET = {r"/Channel_[LR]/OUT_[AB]": 1.0, r"/Power_USB/VBUS_F": 1.2, r"Net-\(FH1-Pad2\)": 1.2, r"/Power_USB/VIN": 1.2,
          r"/Channel_[LR]/SW_[AB]": 1.0}
STEPS = [1.2, 1.0, 0.8, 0.6, 0.5, 0.4, 0.3, 0.25, 0.22, 0.2032]
if len(sys.argv) > 2:
    TARGET = json.loads(sys.argv[2])
b = pcbnew.LoadBoard(p)
want = {}
for t in b.GetTracks():
    if t.GetClass() != "PCB_TRACK":
        continue
    n = t.GetNetname()
    for pat, w in TARGET.items():
        if re.fullmatch(pat, n):
            # only the main power copper: skip thin taps shorter than 1.5 mm that end on a via/pad of a small part? keep simple: all
            want[t.m_Uuid.AsString()] = w
cur = {u: w for u, w in want.items()}
tr = {t.m_Uuid.AsString(): t for t in b.GetTracks() if t.m_Uuid.AsString() in want}
def apply():
    for u, t in tr.items():
        t.SetWidth(int(cur[u] * 1e6))
    b.Save(p)
def drc():
    out = os.path.join(os.environ["TEMP"], "rd", "w.json")
    if os.path.exists(out): os.remove(out)
    subprocess.run([KC, "pcb", "drc", p, "--format", "json", "--severity-all", "-o", out], capture_output=True)
    return json.load(open(out, encoding="utf8"))
for rnd in range(9):
    apply()
    d = drc()
    hit = set()
    for v in d["violations"]:
        if v["type"] in ("clearance", "shorting_items", "tracks_crossing", "hole_clearance", "copper_edge_clearance", "solder_mask_bridge"):
            for i in v["items"]:
                if i["uuid"] in tr:
                    hit.add(i["uuid"])
    print("round", rnd, "violating widened tracks:", len(hit))
    if not hit:
        break
    for u in hit:
        w = cur[u]
        lower = [s for s in STEPS if s < w - 1e-6]
        cur[u] = lower[0] if lower else 0.2032
print("remaining non-silk violations:", [v["type"] for v in d["violations"] if not v["type"].startswith("silk")])
import collections
for pat in TARGET:
    c = collections.Counter(round(cur[u], 3) for u in cur if re.fullmatch(pat, tr[u].GetNetname()))
    print(pat, dict(sorted(c.items())))
