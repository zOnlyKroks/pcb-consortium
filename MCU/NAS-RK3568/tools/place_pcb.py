"""Place every footprint of NAS-RK3568 (two-sided, JLC assembly) and set up the 6-layer board.

The board must already hold the footprints (KiCad "Update PCB from Schematic"); this script only moves them, so the
schematic links stay.  It also sets 6 copper layers, the outline, GND / 3.3 V planes, the JLC stackup and rules.
No tracks.  Every passive goes next to the IC pins it serves (tools/owners.json, from tools/owners.py).
Bottom side: every passive of the SoC, RAM, eMMC, SATA controller, 2.5G PHY and PCIe clock, under / around their
pins (BOTTOM_OWNERS), and the PMIC's LDO / reference / I2C / divider parts. Regulators keep inductor, SW-node and
input caps on top, same side as their switching loop.

Floorplan (origin top-left, x right, y down), from the RK3568 ball map:
  top edge     12 V terminal (left), USB-C above the SoC's USB balls, RJ45 (right of it)
  left column  input protection, 5 V and 3.3 V bucks, buttons, LEDs, console, fan
  centre       RK3568; LPDDR4X on its left (DDR balls are on the SoC's left / bottom-left), eMMC above the RAM
               (eMMC balls top-left), CPU buck above the SoC, PMIC on the right
  right        RTL8125BG under the RJ45, PCIe clock, 88SE9215 near the SATA sockets
  edges        SATA receptacles: ports 0/1 on the right edge, 2/3 on the bottom edge, openings outward

usage: python place_pcb.py
"""
import json
import math
import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import silk  # noqa: E402
import design as D  # noqa: E402

PRJ = os.path.dirname(HERE)
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PRJ, 'NAS-RK3568.kicad_pcb')
PRO = os.path.splitext(PCB)[0] + '.kicad_pro'
X0, Y0 = 100.0, 50.0
W, H = 104.0, 97.0
MARGIN = 0.15
PLANE = set(D.POWER)
OWN = json.load(open(os.path.join(HERE, 'owners.json')))
# parts added by add_nor_usb.py (not in the gen_sch replay)
OWN.update({'R94': ['U1', ['A22']],                     # FSPI clock series R: source end, at the SoC
            'R95': ['U17', ['1']], 'R96': ['U17', ['3']], 'R97': ['U17', ['7']], 'C351': ['U17', ['8']],
            'C352': ['U18', ['5']], 'C353': ['U18', ['5']], 'C354': ['U18', ['1']],
            'C355': ['J10', ['1']], 'C356': ['J10', ['1']], 'C357': ['J10', ['1']]})

B = pcbnew.LoadBoard(PCB)
FM, TM = pcbnew.FromMM, pcbnew.ToMM
placed, padmap, obstacles = {}, {}, []
GRID = {'F': {}, 'B': {}}             # one occupancy map per side; through-hole parts block both
CELL = 2.0
SIDE = 'F'
BOTTOM_OWNERS = ('U1', 'U2', 'U5', 'U7', 'U9', 'U10', 'U8', 'U17', 'U18')   # no inductors: nothing ties them to the top
PMIC_TOP = re.compile(r'^(SW\d|VCC[1-4]_|VCC9_)')         # RK809 buck SW nodes + buck inputs stay with their loops


def bottom(ref):
    owner, pins = OWN[ref]
    if owner in BOTTOM_OWNERS:
        return True
    if owner == 'U3' and not ref.startswith('L'):       # PMIC LDO / reference / I2C / divider parts
        fn = {p.GetNumber(): p.GetPinFunction() for p in fp('U3').Pads()}
        return not any(PMIC_TOP.match(fn[n]) for n in pins)
    return False


def fp(ref):
    f = B.FindFootprintByReference(ref)
    if f is None:
        raise KeyError(ref)
    return f


def extent(f):
    pos = f.GetPosition()
    boxes = [p.GetBoundingBox() for p in f.Pads()]
    cy = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    if not cy.IsEmpty():
        boxes.append(cy.BBox())
    return (TM(min(b.GetX() for b in boxes) - pos.x), TM(min(b.GetY() for b in boxes) - pos.y),
            TM(max(b.GetRight() for b in boxes) - pos.x), TM(max(b.GetBottom() for b in boxes) - pos.y))


def setpos(f, x, y, rot):
    if f.IsFlipped():
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(FM(X0 + x), FM(Y0 + y)))
    if SIDE == 'B':
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)


EXT = {}


def box_at(f, x, y, rot, margin=MARGIN):
    key = (f.GetReference(), rot % 360, SIDE)
    if key not in EXT:
        setpos(f, 0, 0, rot)
        EXT[key] = extent(f)
    e = EXT[key]
    return (x + e[0] - margin, y + e[1] - margin, x + e[2] + margin, y + e[3] + margin)


def cells(b):
    for i in range(int(math.floor(b[0] / CELL)), int(math.floor(b[2] / CELL)) + 1):
        for j in range(int(math.floor(b[1] / CELL)), int(math.floor(b[3] / CELL)) + 1):
            yield i, j


def add_box(name, b, sides=None):
    for s in sides or (SIDE,):
        for c in cells(b):
            GRID[s].setdefault(c, []).append((name, b))


def overlaps(b, edge_ok=False):
    for c in cells(b):
        for r, o in GRID[SIDE].get(c, ()):
            if b[0] < o[2] and o[0] < b[2] and b[1] < o[3] and o[1] < b[3]:
                return r
    if not edge_ok and (b[0] < 0.3 or b[1] < 0.3 or b[2] > W - 0.3 or b[3] > H - 0.3):
        return 'edge'
    return None


def keepout(b):
    obstacles.append(b)
    add_box('keepout', b, ('F',))          # BGA escape band: top only


def pads_of(f):
    out = []
    for p in f.Pads():
        n = str(p.GetNetname())
        if n and not n.startswith('unconnected'):
            q = p.GetPosition()
            out.append((n, TM(q.x) - X0, TM(q.y) - Y0))
    return out


def commit(ref, b):
    placed[ref] = b
    tht = any(p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for p in fp(ref).Pads())
    add_box(ref, b, ('F', 'B') if tht else None)
    for n, x, y in pads_of(fp(ref)):
        padmap.setdefault(n, []).append((ref, x, y))


def put(ref, x, y, rot=0, edge_ok=False):
    f = fp(ref)
    b = box_at(f, x, y, rot)
    hit = overlaps(b, edge_ok)
    if hit:
        print('  warning: %s at (%.2f, %.2f) overlaps %s' % (ref, x, y, hit))
    setpos(f, x, y, rot)
    commit(ref, b)
    return f


def is_tht(f):
    return any(p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for p in f.Pads())


def overlaps_other_side(b):
    """a through-hole part also needs the other side free"""
    global SIDE
    keep = SIDE
    SIDE = 'B' if keep == 'F' else 'F'
    try:
        return overlaps(b, edge_ok=True)
    finally:
        SIDE = keep


def free_spot(f, x, y, rot, r, region, step=0.3):
    for ring in range(0, int(r / step) + 1):
        cands = [(0, 0)] if ring == 0 else \
            [(i, -ring) for i in range(-ring, ring + 1)] + [(i, ring) for i in range(-ring, ring + 1)] + \
            [(-ring, j) for j in range(-ring + 1, ring)] + [(ring, j) for j in range(-ring + 1, ring)]
        cands.sort(key=lambda c: c[0] * c[0] + c[1] * c[1])
        for dx, dy in cands:
            cx, cy = x + dx * step, y + dy * step
            b = box_at(f, cx, cy, rot)
            if region and (b[0] < region[0] or b[1] < region[1] or b[2] > region[2] or b[3] > region[3]):
                continue
            if not overlaps(b) and not (is_tht(f) and overlaps_other_side(b)):
                return cx, cy, b
    return None


def wire_cost(f, ref):
    c = 0.0
    for n, px, py in pads_of(f):
        if n in PLANE:
            continue
        t = [(x, y) for r, x, y in padmap.get(n, ()) if r != ref]
        if t:
            c += min(math.hypot(px - x, py - y) for x, y in t)
    return c


def target_of(ref):
    pts = []
    for n, _, _ in pads_of(fp(ref)):
        if n not in PLANE:
            pts += [(x, y) for r, x, y in padmap.get(n, ()) if r != ref]
    if not pts:
        raise ValueError('no placed neighbours for ' + ref)
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def pad_local(ref, num):
    p = [q for q in fp(ref).Pads() if q.GetNumber() == str(num)][0].GetPosition()
    return TM(p.x) - X0, TM(p.y) - Y0


def auto(ref, x=None, y=None, r=8.0, region=None, rots=(0, 90, 180, 270)):
    """nearest free spot to (x, y) (default: centroid of the placed pads it connects to), trying each rotation and
    keeping the one with the shortest connections"""
    f = fp(ref)
    if x is None:
        x, y = target_of(ref)
    if region:
        x = min(max(x, region[0] + 1.0), region[2] - 1.0)
        y = min(max(y, region[1] + 1.0), region[3] - 1.0)
    best = None
    for rr in (r, r * 2, 40.0):
        for rot in rots:
            s = free_spot(f, x, y, rot, rr, region)
            if not s:
                continue
            setpos(f, s[0], s[1], rot)
            c = wire_cost(f, ref) + 0.3 * math.hypot(s[0] - x, s[1] - y)
            if best is None or c < best[0]:
                best = (c, s, rot)
        if best:
            break
    if not best and region is not None and region != MAIN:
        print('  note: %s does not fit its region, placing it nearby on the main area' % ref)
        return auto(ref, x, y, r, MAIN, rots)
    if not best:
        print('  WARNING: no free spot for %s near (%.1f, %.1f)' % (ref, x, y))
        return put(ref, x, y, rots[0])
    s = best[1]
    setpos(f, s[0], s[1], best[2])
    commit(ref, s[2])
    return f


def ring(ref, gap):
    """keep a free band around a BGA for the top-layer escape of its outer balls"""
    b = placed[ref]
    keepout((b[0] - gap, b[1] - gap, b[2] + gap, b[1]))
    keepout((b[0] - gap, b[3], b[2] + gap, b[3] + gap))
    keepout((b[0] - gap, b[1], b[0], b[3]))
    keepout((b[2], b[1], b[2] + gap, b[3]))


# ================================================================ edge connectors
put('J1', 6.3, 6.3, 0)                                        # 12 V screw terminal, top-left corner
put('C3', 15.6, 5.6, 0)                                       # 470 uF bulk, next to the input terminal
put('J10', 35.4, 9.9, 180, edge_ok=True)                      # USB-A 3.0 (stick), opening on the top edge
put('J7', 50.9, 4.7, 180, edge_ok=True)                       # USB-C (flashing), opening on the top edge
put('J2', 76.0, 13.3, 180, edge_ok=True)                      # RJ45, opening on the top edge
put('J3', W - 11.3, 20.8, 90, edge_ok=True)                   # SATA port 0, right edge
put('J4', W - 11.3, 62.5, 90, edge_ok=True)                   # SATA port 1
put('J6', 67.3, H - 11.3, 0, edge_ok=True)                    # SATA port 2, bottom edge
put('J5', 25.8, H - 11.3, 0, edge_ok=True)                    # SATA port 3

# ================================================================ SoC, RAM, eMMC
put('U1', 48.0, 38.0, 0)
put('U2', 27.0, 43.5, 90)          # channel B (RAM top half) faces the SoC's left balls, channel A its bottom-left
ring('U1', 1.2)
ring('U2', 0.8)
# USB-A ESD + SuperSpeed coupling caps: straight below the connector's pins, between it and the SoC
auto('U19', 36.0, 15.5, r=3)
auto('U20', 31.5, 15.5, r=3)
auto('C349', r=3, rots=(0, 180))
auto('C350', r=3, rots=(0, 180))
auto('U4', 38.5, 20.0, r=3)        # CPU buck above the SoC (VDD_CPU balls are left of centre)
# bottom side ICs: clear of the SoC / RAM footprints, whose bottom is kept for their decoupling
SIDE = 'B'
auto('U5', 27.0, 24.5, r=6)        # eMMC under the USB-A's back, next to the SoC's eMMC balls (top-left)
auto('U17', 35.0, 30.0, r=8)       # SPI NOR, next to the FSPI balls (top-left, same corner as eMMC)
auto('U18', 41.0, 15.0, r=6)       # USB-A VBUS switch, under the connector's VBUS pin
SIDE = 'F'
auto('JP1', r=10)                  # NOR jumper, top (through hole), close to the NOR

# ================================================================ power column (left)
LEFT = (0.3, 0.3, 19.5, 61.0)             # input + 5 V / 3.3 V bucks and all their passives
UI = (0.3, 61.0, 34.0, 82.2)              # buttons, LEDs, console, fan: one panel above the bottom SATA sockets
MAIN = (19.5, 0.3, W - 0.3, H - 0.3)
auto('F1', 7.0, 15.5, region=LEFT, r=6, rots=(0, 180))
auto('Q1', 8.0, 23.0, region=LEFT, r=6)
auto('U11', 9.0, 32.0, r=3, region=LEFT)
auto('U12', 9.0, 49.0, r=3, region=LEFT)

# ================================================================ PMIC, network, clock, SATA controller
auto('U3', 70.0, 39.0, r=4)
auto('U9', 76.0, 28.0, r=4)
auto('U7', 74.0, 71.0, r=4)
SIDE = 'B'
auto('U10', 66.0, 57.0, r=6)       # PCIe clock buffer, bottom
auto('U8', 66.0, 74.0, r=8)        # 88SE9215 SPI flash, bottom
SIDE = 'F'
auto('U13', 36.0, 56.0, r=6, region=MAIN)       # RAM VDDQ 0.6 V
auto('U16', 24.0, 56.0, r=6, region=MAIN)       # RAM VDD1 1.8 V
auto('U14', 60.0, 67.0, r=6)       # 9215 1.0 V
auto('U15', 84.0, 30.0, r=6)       # PHY 0.95 V

# ================================================================ crystals, beads, user parts
for ref in ('Y1', 'Y2', 'Y3', 'Y4', 'Y5'):
    auto(ref, r=6)


def near(ref, anchor, r=10):
    a = fp(anchor).GetPosition()
    auto(ref, TM(a.x) - X0, TM(a.y) - Y0, r=r, rots=(0, 90))


near('FB1', 'U10')                                  # beads join two supply rails: no signal to aim at
for ref in ('FB2', 'FB3', 'FB4', 'FB5', 'FB6', 'FB7', 'FB8'):
    near(ref, 'U7', r=12)
for i, ref in enumerate(('SW1', 'SW2', 'SW3', 'SW4')):
    put(ref, 4.3 + 7.7 * i, 76.2, 90)
put('J8', 2.3, 62.6, 0)
put('J9', 6.3, 62.6, 0)
for i, ref in enumerate(('D2', 'D3', 'D4', 'D5', 'D6', 'D7')):
    auto(ref, 11.0 + 3.6 * i, 63.0, region=UI, r=4, rots=(90,))

# ================================================================ passives next to the pins they serve
ORDER = ['F1', 'Q1', 'U11', 'U12', 'SW1', 'SW2', 'SW3', 'SW4', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7',
         'U4', 'U3', 'U13', 'U14', 'U15', 'U16',            # switching loops first
         'U1', 'U2', 'U9', 'U10', 'J3', 'J4', 'J5', 'J6', 'U5', 'U7', 'U8', 'J7', 'J2', 'U17', 'U18', 'J10']
REGION = {o: LEFT for o in ('F1', 'Q1', 'U11', 'U12')}
REGION.update({o: UI for o in ('SW1', 'SW2', 'SW3', 'SW4', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7')})


def size_rank(ref):
    v = fp(ref).GetValue()
    m = re.match(r'([\d.]+)([pnu]?)', v)
    if not ref.startswith('C') or not m:
        return 1e9
    return float(m.group(1)) * {'p': 1e-12, 'n': 1e-9, 'u': 1e-6, '': 1}[m.group(2)]


FIRST = ('F1', 'Q1', 'U11', 'U12', 'SW1', 'SW2', 'SW3', 'SW4', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7',
         'U4', 'U3', 'U13', 'U14', 'U15', 'U16')            # UI panel and switching loops: all of them first
rank = {}
for o in {v[0] for v in OWN.values()}:
    for i, r in enumerate(sorted([r for r in OWN if OWN[r][0] == o], key=size_rank)):
        rank[r] = i


def prio(r):
    o = OWN[r][0]
    oi = ORDER.index(o) if o in ORDER else 99
    if r.startswith('L'):
        return (0, -1, oi)                              # inductors before anything else, right at the SW pin
    if o in FIRST:
        return (0, oi, rank[r])
    return (1, rank[r], oi)                             # then round-robin: every chip's 1st cap, then 2nd, ...


passives = sorted(OWN, key=prio)
for ref in passives:
    owner, pins = OWN[ref]
    if ref in placed:
        continue
    if owner not in placed:
        continue                                       # after its owner
    pts = [pad_local(owner, p) for p in pins]
    # a cap on a regulator output aims at its inductor's output pad, so the switching loop stays small
    nets = {str(p.GetNetname()) for p in fp(ref).Pads()} - {'GND'}
    lp = [(TM(q.GetPosition().x) - X0, TM(q.GetPosition().y) - Y0)
          for li, (lo, _) in OWN.items() if li.startswith('L') and lo == owner and li in placed
          for q in fp(li).Pads() if str(q.GetNetname()) in nets]
    if lp and not ref.startswith('L'):
        pts = lp
    x = sum(p[0] for p in pts) / len(pts)
    y = sum(p[1] for p in pts) / len(pts)
    SIDE = 'B' if bottom(ref) else 'F'
    auto(ref, x, y, r=3 if ref.startswith('L') else 6, rots=(0, 90), region=REGION.get(owner, MAIN))
    SIDE = 'F'

refs = {f.GetReference() for f in B.GetFootprints()}
missing = sorted(refs - set(placed))
if missing:
    print('NOT PLACED:', missing)
print('placed %d / %d footprints' % (len(placed), len(refs)))
far = []
for ref in passives:
    owner, pins = OWN[ref]
    pts = [pad_local(owner, p) for p in pins]
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    p = fp(ref).GetPosition()
    d = math.hypot(TM(p.x) - X0 - cx, TM(p.y) - Y0 - cy)
    far.append((round(d, 1), ref, owner))
far.sort(reverse=True)
print('passive distance to its pins: median %.1f mm, worst %s' % (far[len(far) // 2][0], far[:8]))
for o in ('U1', 'U2', 'U5', 'U3', 'U4', 'U7', 'U9', 'U10', 'U11', 'U12'):
    ds = sorted(d for d, r, ow in far if ow == o)
    nb = sum(1 for r in OWN if OWN[r][0] == o and bottom(r))
    print('  %-4s %3d passives (%3d bottom): median %.1f mm, max %.1f' % (o, len(ds), nb, ds[len(ds) // 2], ds[-1]))
print('bottom side: %d parts' % sum(1 for f in B.GetFootprints() if f.IsFlipped()))

# ================================================================ board setup
B.SetCopperLayerCount(6)
B.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
B.SetLayerType(pcbnew.In3_Cu, pcbnew.LT_POWER)
B.SetLayerType(pcbnew.In4_Cu, pcbnew.LT_POWER)
for d in list(B.GetDrawings()):
    if d.GetLayer() == pcbnew.Edge_Cuts:
        B.Remove(d)
for z in list(B.Zones()):
    B.Remove(z)
rect = pcbnew.PCB_SHAPE(B, pcbnew.SHAPE_T_RECTANGLE)
rect.SetStart(pcbnew.VECTOR2I(FM(X0), FM(Y0)))
rect.SetEnd(pcbnew.VECTOR2I(FM(X0 + W), FM(Y0 + H)))
rect.SetLayer(pcbnew.Edge_Cuts)
rect.SetWidth(FM(0.1))
B.Add(rect)


def plane(net, layer, prio=0):
    z = pcbnew.ZONE(B)
    z.SetLayer(layer)
    z.SetNet(B.FindNet(net))
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(FM(0.2))
    z.SetMinThickness(FM(0.15))
    z.SetThermalReliefSpokeWidth(FM(0.25))
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5)):
        ol.Append(FM(X0 + x), FM(Y0 + y))
    B.Add(z)


plane('GND', pcbnew.In1_Cu)
plane('VCC3V3_SYS', pcbnew.In3_Cu)      # base of the power layer; SoC rail islands come with the fan-out
plane('GND', pcbnew.In4_Cu)             # reference for the bottom layer

tb = B.GetTitleBlock()
tb.SetTitle('NAS-RK3568 - RK3568 + LPDDR4X + 88SE9215 + RTL8125BG')
tb.SetRevision('1')
tb.SetComment(0, '6 layers 1.6 mm ENIG: F.Cu sig / In1 GND / In2 sig / In3 power / In4 GND / B.Cu sig')
tb.SetComment(1, 'Placement only (tools/place_pcb.py), not routed. Two-sided: eMMC, NOR, small ICs and SoC/RAM passives on the bottom.')
# imported footprints: thermal vias without a number become part of their exposed pad (GND); plastic locating
# pegs imported as plated holes without copper become NPTH
for f in B.GetFootprints():
    pads = list(f.Pads())
    for p in pads:
        if p.GetNumber() or p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
            continue
        if p.GetDrillSize().x >= p.GetSize(pcbnew.F_Cu).x:
            p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
            continue
        q = p.GetPosition()
        ep = [e for e in pads if e.GetNumber() and e.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and e.HitTest(q)]
        if ep:
            p.SetNumber(ep[0].GetNumber())
            p.SetNet(ep[0].GetNet())
silk.silk_pass(B)
pcbnew.SaveBoard(PCB, B)

# ================================================================ stackup (JLC 6-layer 1.6 mm) - text patch
STACKUP = """\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.1) (material "2313") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 2" (type "core") (thickness 0.565) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.127) (material "2116") (epsilon_r 4.16) (loss_tangent 0.02))
\t\t\t(layer "In3.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 4" (type "core") (thickness 0.565) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In4.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 5" (type "prepreg") (thickness 0.1) (material "2313") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG")
\t\t\t(dielectric_constraints no)
\t\t)
"""
txt = open(PCB, encoding='utf-8').read()
m = re.search(r'\n\t\t\(stackup\n.*?\n\t\t\)\n', txt, re.S)
if m:
    txt = txt[:m.start() + 1] + STACKUP + txt[m.end():]
else:
    i = txt.index('\n\t(setup\n') + len('\n\t(setup\n')
    txt = txt[:i] + STACKUP + txt[i:]
open(PCB, 'w', encoding='utf-8', newline='\n').write(txt)

# ================================================================ rules + net classes
# 0.65 mm BGA: a via between four balls needs 0.2 / 0.35 mm (JLC charges extra below a 0.45 mm pad).
pro = json.load(open(PRO, encoding='utf-8'))
bd = pro.setdefault('board', {}).setdefault('design_settings', {})
r = bd.setdefault('rules', {})
r.update({'min_clearance': 0.09, 'min_track_width': 0.09, 'min_via_diameter': 0.35, 'min_via_annular_width': 0.075,
          'min_through_hole_diameter': 0.2, 'min_copper_edge_clearance': 0.3, 'min_hole_clearance': 0.2,
          'min_hole_to_hole': 0.25, 'min_text_height': 1.0, 'min_text_thickness': 0.15})
bd['track_widths'] = [0.0, 0.09, 0.1, 0.2, 0.3, 0.5, 1.0]
bd['via_dimensions'] = [{'diameter': 0.0, 'drill': 0.0}, {'diameter': 0.35, 'drill': 0.2},
                        {'diameter': 0.45, 'drill': 0.25}, {'diameter': 0.6, 'drill': 0.3}]
ns = pro.setdefault('net_settings', {})
classes = ns.get('classes') or [{'name': 'Default'}]
base = dict([c for c in classes if c['name'] == 'Default'][0])
base.update({'clearance': 0.09, 'track_width': 0.1, 'via_diameter': 0.35, 'via_drill': 0.2,
             'diff_pair_width': 0.1, 'diff_pair_gap': 0.1, 'diff_pair_via_gap': 0.25})


def cls(name, prio, **kw):
    c = dict(base)
    c.update(kw)
    c['name'] = name
    c['priority'] = prio
    return c


ns['classes'] = [base,
                 cls('Power', 1, clearance=0.1, track_width=0.4, via_diameter=0.6, via_drill=0.3),
                 cls('DDR', 2, clearance=0.09, track_width=0.09)]
ns['netclass_patterns'] = [{'netclass': 'Power', 'pattern': n} for n in sorted(PLANE)] + \
                          [{'netclass': 'DDR', 'pattern': '/DDR_*'}, {'netclass': 'DDR', 'pattern': 'DDR_*'}]
json.dump(pro, open(PRO, 'w', encoding='utf-8'), indent=2)
print('saved', PCB)
