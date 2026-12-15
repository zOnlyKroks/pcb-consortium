"""Gap from every inductor (and buck input cap) to the regulator pin it hangs on, pad edge to pad edge."""
import json
import math
import os
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
B = pcbnew.LoadBoard(os.path.join(os.path.dirname(HERE), 'NAS-RK3568.kicad_pcb'))
OWN = json.load(open(os.path.join(HERE, 'owners.json')))
T = pcbnew.ToMM


def gap(ref):
    o, pins = OWN[ref]
    a = [p for p in B.FindFootprintByReference(o).Pads() if p.GetNumber() in pins]
    best = 1e9
    for p in B.FindFootprintByReference(ref).Pads():
        for q in a:
            bp, bq = p.GetBoundingBox(), q.GetBoundingBox()
            dx = max(0, T(max(bp.GetX(), bq.GetX()) - min(bp.GetRight(), bq.GetRight())))
            dy = max(0, T(max(bp.GetY(), bq.GetY()) - min(bp.GetBottom(), bq.GetBottom())))
            best = min(best, math.hypot(dx, dy))
    return best


rows = sorted((gap(r), r, OWN[r][0]) for r in OWN if r.startswith('L'))
for g, r, o in rows:
    print('%-4s -> %-4s %5.1f mm' % (r, o, g))
