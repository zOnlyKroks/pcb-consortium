"""Placement sanity check: courtyard overlaps per side, parts outside the outline, hole / battery-zone clashes."""
import itertools, os, sys
import pcbnew
from shapely.geometry import Polygon, box, Point
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_pcb as m

b = pcbnew.LoadBoard(m.PCB)
TM = pcbnew.ToMM
items = []
for f in b.GetFootprints():
    ref = f.GetReference()
    if ref == "H1":
        continue
    items.append((ref, f.IsFlipped(), m.hull(f)))
edge = m.BOARD_POLY.buffer(-0.3)
bad = 0
for ref, back, g in items:
    if ref != "J1" and not edge.contains(g):
        print("outside outline (0.3 mm margin):", ref, round(g.difference(edge).area, 2), "mm2 out"); bad += 1
for (ra, ba, ga), (rb, bb, gb) in itertools.combinations(items, 2):
    if ba == bb and ga.intersects(gb) and ga.intersection(gb).area > 0.02:
        print("overlap:", ra, rb, round(ga.intersection(gb).area, 2)); bad += 1
hole = Point(m.HOLE).buffer(1.2 + 0.5)
for ref, back, g in items:
    if g.intersects(hole):
        print("hole clash:", ref); bad += 1
bz = box(*m.BATT)
for ref, back, g in items:
    if back and g.intersects(bz):
        print("in battery zone:", ref); bad += 1
print("footprints:", len(items), " problems:", bad)
