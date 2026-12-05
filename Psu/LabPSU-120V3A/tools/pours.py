"""Copper pours for LabPSU.kicad_pcb, following the current placement.  Run with KiCad's python, KiCad closed.
Re-running replaces the zones named "auto ..."; zones you draw yourself are kept.  Moves no footprint.

F.Cu    ground fill, split by domain (GND / CGND / GNDD)
In1.Cu  ground planes, same split
In2.Cu  high-current power areas  } identical, so the two layers carry the current in parallel
B.Cu    high-current power areas  }
The board is divided on a 1 mm grid.  No copper near mains, mounting holes or the edge; 3 mm between the panel and the
rest.  Power nets are first connected by wide corridors, then grown to fill their surroundings."""
import heapq, math, os, shutil, tempfile
import pcbnew

TOP = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PCB = os.path.join(TOP, "LabPSU.kicad_pcb")
PRO = os.path.join(TOP, "LabPSU.kicad_pro")
mm, MM = pcbnew.ToMM, pcbnew.FromMM

GROUND_SEEDS = {"GND": ("GND", "+12V", "VBUS", "/mains/BUSN"), "CGND": ("CGND", "+12F", "-12F", "+5F"),
                "GNDD": ("GNDD", "+5D", "ISO12")}
# high-current pads that must be joined (reference.pad); order = routing priority
POWER = [
    ("/mains/BUSN", "BR1.4 C1.2 C2.2 R14.1"),
    ("VBUS", "BR1.1 C1.1 C2.1 Q1.2 C23.1"),
    ("/prereg_power/SW", "Q1.3 D1.1 L1.1"),
    ("VPRE", "L1.2 C22.1 Q2.2 Q3.2 Q4.2 Q5.2 Q6.2 R33.1"),
    ("/cv_cc/E", "R21.2 R23.2 R25.2 R27.2 R29.1 D2.2"),
    ("CGND", "R29.2 C24.1 J3.1 D3.1"),
    ("GND", "R14.2 C23.2 D1.2 C22.2 R32.2 D3.2 C24.2 J3.2"),
    ("Net-(J1-Pin_1)", "J1.1 F1.1"),
    ("Net-(BR1-Pad2)", "F1.2 BR1.2"),
    ("Net-(J1-Pin_2)", "J1.2 BR1.3"),
]
NO_GROW = ("/prereg_power/SW",)          # the switching node stays as small as its corridor
CELL = 1.0


def block_pro(fn):
    """pcbnew rewrites the project file on save: put it back"""
    keep = open(PRO, "rb").read()
    try:
        return fn()
    finally:
        open(PRO, "wb").write(keep)


def main():
    b = pcbnew.LoadBoard(PCB)
    for z in list(b.Zones()):
        if z.GetZoneName().startswith("auto"):
            b.RemoveNative(z)
    edge = b.GetBoardEdgesBoundingBox()
    ox, oy, W, H = mm(edge.GetLeft()), mm(edge.GetTop()), mm(edge.GetWidth()), mm(edge.GetHeight())
    NX, NY = int(W / CELL), int(H / CELL)
    xy = lambda i, j: (ox + (i + 0.5) * CELL, oy + (j + 0.5) * CELL)

    pads = {}
    for f in b.GetFootprints():
        for p in f.Pads():
            c = p.GetPosition()
            bb = p.GetBoundingBox()
            pads.setdefault("%s.%s" % (f.GetReference(), p.GetNumber()), []).append(
                dict(net=p.GetNetname(), x=mm(c.x), y=mm(c.y), r=max(mm(bb.GetWidth()), mm(bb.GetHeight())) / 2,
                     ref=f.GetReference(), tht=p.HasHole()))
    allpads = [q for v in pads.values() for q in v]
    mains = [q for q in allpads if q["net"] in ("Net-(F2-Pad2)", "Net-(J2-Pin_1)", "Net-(J2-Pin_2)")]
    holes = [q for q in allpads if q["ref"].startswith("H")]

    def cells_near(x, y, r):
        for i in range(max(0, int((x - r - ox) / CELL)), min(NX, int((x + r - ox) / CELL) + 1)):
            for j in range(max(0, int((y - r - oy) / CELL)), min(NY, int((y + r - oy) / CELL) + 1)):
                px, py = xy(i, j)
                if math.hypot(px - x, py - y) <= r:
                    yield (i, j)

    banned = {(i, j) for i in range(NX) for j in range(NY) if i < 1 or j < 1 or i >= NX - 1 or j >= NY - 1}
    for q in mains:
        banned.update(cells_near(q["x"], q["y"], q["r"] + 8.5))
    for q in holes:
        banned.update(cells_near(q["x"], q["y"], 5.0))
    free = [(i, j) for i in range(NX) for j in range(NY) if (i, j) not in banned]

    # ---- domains: every cell belongs to the nearest ground / rail pad
    seeds = [(q["x"], q["y"], dom) for q in allpads for dom, nets in GROUND_SEEDS.items() if q["net"] in nets]
    domain = {}
    for c in free:
        x, y = xy(*c)
        domain[c] = min(seeds, key=lambda s: (s[0] - x) ** 2 + (s[1] - y) ** 2)[2]

    def gapped(owner, gap_of):
        """drop cells closer than half the gap to a cell of another owner"""
        out = dict(owner)
        for (i, j), a in owner.items():
            r = 2
            for di in range(-r, r + 1):
                for dj in range(-r, r + 1):
                    o = owner.get((i + di, j + dj))
                    if o is not None and o != a and math.hypot(di, dj) * CELL <= gap_of(a, o) / 2 + 0.5:
                        out.pop((i, j), None)
        return out

    ground = gapped(domain, lambda a, c: 3.0 if "GNDD" in (a, c) else 1.0)

    # ---- power: corridors between the high-current pads, then grow
    members = {net: [pads[n][0] for n in spec.split() if n in pads and pads[n][0]["net"] == net] for net, spec in POWER}
    for net, spec in POWER:
        if len(members[net]) != len(spec.split()):
            print("note: %s: some listed pads do not exist or are on another net" % net)
    foreign = [q for q in allpads if q["tht"] and q["net"]]

    def assign(order):
        panel = {c for c, d in domain.items() if d == "GNDD"}
        owner = {c: "GNDD" for c in panel}
        foreign = [q for q in allpads if q["tht"] and q["net"]]
        # reserve the surroundings of every power pad for its own net
        reserve = {}
        for net, ps in members.items():
            for q in ps:
                for c in cells_near(q["x"], q["y"], q["r"] + 1.2):
                    reserve.setdefault(c, net)
        failed = []
        for net in order:
            ps = members[net]
            keepaway = {}
            for q in foreign:
                if q["net"] != net:
                    for c in cells_near(q["x"], q["y"], q["r"] + 1.0):
                        keepaway[c] = True
            done = False
            for half in (4, 3, 2, 1.5):
                clash = lambda c: any(owner.get((c[0] + di, c[1] + dj), net) != net
                                      for di in (-2, -1, 0, 1, 2) for dj in (-2, -1, 0, 1, 2)
                                      if abs(di) + abs(dj) <= 2)
                ok = {c for c in free if c not in panel and reserve.get(c, net) == net and not clash(c)}
                tree = set(c for c in cells_near(ps[0]["x"], ps[0]["y"], max(ps[0]["r"], 1)) if c not in banned)
                paths, todo = [], ps[1:]
                while todo:
                    goal = {}
                    for k, q in enumerate(todo):
                        for c in cells_near(q["x"], q["y"], max(q["r"], 1)):
                            goal[c] = k
                    dist = {c: 0.0 for c in tree}
                    heap = [(0.0, c) for c in tree]
                    heapq.heapify(heap)
                    prev, hit = {}, None
                    while heap:
                        d, c = heapq.heappop(heap)
                        if d > dist[c]:
                            continue
                        if c in goal:
                            hit = c
                            break
                        for di, dj, w in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.4), (1, -1, 1.4),
                                          (-1, 1, 1.4), (-1, -1, 1.4)):
                            n = (c[0] + di, c[1] + dj)
                            if n not in ok and n not in goal:
                                continue
                            # narrow places and other nets' pads cost extra
                            pen = 4.0 if n in keepaway else 0.0
                            wide = all((n[0] + a, n[1] + e) in ok for a in (-int(half), 0, int(half))
                                       for e in (-int(half), 0, int(half)))
                            nd = d + w * (1 + pen + (0 if wide else 2.5))
                            if nd < dist.get(n, 1e18):
                                dist[n], prev[n] = nd, c
                                heapq.heappush(heap, (nd, n))
                    if hit is None:
                        break
                    path = [hit]
                    while path[-1] in prev:
                        path.append(prev[path[-1]])
                    paths.append(path)
                    tree.update(path)
                    todo.pop(goal[hit])
                if not todo:
                    claim = set()
                    for path in paths + [[(int((q["x"] - ox) / CELL), int((q["y"] - oy) / CELL))] for q in ps]:
                        for i, j in path:
                            x, y = xy(i, j)
                            claim.update(c for c in cells_near(x, y, half) if c in ok)
                    for c in claim:
                        owner[c] = net
                    done = True
                    break
            if not done:
                failed.append((net, ["%s" % q["ref"] for q in todo]))
        # grow: breadth first from all corridors
        frontier = [(c, n) for c, n in owner.items() if n != "GNDD" and n not in NO_GROW]
        fs = set(free)
        while frontier:
            nxt = []
            for (i, j), n in frontier:
                for c in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                    if c in fs and c not in owner:
                        owner[c] = n
                        nxt.append((c, n))
            frontier = nxt
        for c in free:
            owner.setdefault(c, "GNDD" if c in panel else "GND")
        power = gapped(owner, lambda a, c: 3.0 if "GNDD" in (a, c) else 1.4)
        return power, failed

    names = [n for n, _ in POWER]
    bottom, lost_b = assign(names)
    first = [n for n, _ in lost_b]
    first.sort(key=lambda n: n != "GND")
    inner, lost_i = assign(first + [n for n in names if n not in first])
    failed = [n for n, _ in lost_b if n in [m for m, _ in lost_i]]
    plan = {pcbnew.B_Cu: bottom, pcbnew.In2_Cu: inner}

    # ---- zones
    def outlines(region):
        cells = pcbnew.SHAPE_POLY_SET()
        rows = {}
        for i, j in region:
            rows.setdefault(j, []).append(i)
        for j, xs in rows.items():
            xs.sort()
            start = prev = xs[0]
            for i in xs[1:] + [None]:
                if i is not None and i == prev + 1:
                    prev = i
                    continue
                r = pcbnew.SHAPE_POLY_SET()
                r.NewOutline()
                for px, py in ((start, j), (prev + 1, j), (prev + 1, j + 1), (start, j + 1)):
                    r.Append(MM(ox + px * CELL), MM(oy + py * CELL))
                cells.BooleanAdd(r)
                if i is not None:
                    start = prev = i
        cells.Simplify()
        keep.append(cells)
        return [cells.Outline(k) for k in range(cells.OutlineCount())]

    keep = []

    def add(layer, net, chain, kind):
        info = b.FindNet(net)
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(info)
        z.AddPolygon(chain)
        box = chain.BBox()
        area = mm(box.GetWidth()) * mm(box.GetHeight())
        z.SetAssignedPriority(max(1, int(100000 - area)))      # islands inside larger outlines win
        z.SetZoneName("auto %s %s %s" % (kind, net.split("/")[-1], b.GetLayerName(layer)))
        z.SetMinThickness(MM(0.25))
        z.SetLocalClearance(MM(1.0 if kind == "power" else 0.3))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.4))
        z.SetThermalReliefSpokeWidth(MM(2.0 if kind == "power" else 0.8))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        b.Add(z)

    todo = [("ground", ground, pcbnew.F_Cu), ("ground", ground, pcbnew.In1_Cu),
            ("power", plan[pcbnew.In2_Cu], pcbnew.In2_Cu), ("power", plan[pcbnew.B_Cu], pcbnew.B_Cu)]
    for kind, owners, layer in todo:
        for net in sorted(set(owners.values())):
            for chain in outlines([c for c, n in owners.items() if n == net]):
                box = chain.BBox()
                if mm(box.GetWidth()) * mm(box.GetHeight()) >= 9:
                    add(layer, net, chain, kind)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity()

    # ---- check: are the high-current pads of each net in one piece on B.Cu?
    print("no path on either layer:", failed or "none")
    for net, spec in POWER:
        result = []
        for layer in (pcbnew.B_Cu, pcbnew.In2_Cu):
            polys = [(z.GetFilledPolysList(layer)) for z in b.Zones()
                     if z.GetNetname() == net and z.GetLayer() == layer]
            groups = {}
            for q in members[net]:
                if not q["tht"]:
                    continue
                found = None
                for k, ps in enumerate(polys):
                    for o in range(ps.OutlineCount()):
                        chain = ps.Outline(o)
                        # a thermal pad is joined by spokes: look just outside the pad
                        for a in range(0, 360, 15):
                            for rr in (q["r"] + 0.55, q["r"] * 0.6):
                                pt = pcbnew.VECTOR2I(MM(q["x"] + rr * math.cos(math.radians(a))),
                                                     MM(q["y"] + rr * math.sin(math.radians(a))))
                                if found is None and chain.PointInside(pt):
                                    found = (k, o)
                groups.setdefault(found, []).append(q["ref"])
            result.append("joined" if len(groups) == 1 and None not in groups else "split %s" % list(groups.values()))
        print("  %-18s B.Cu: %s | In2: %s" % (net, result[0], result[1]))
    print("zones:", len(list(b.Zones())))
    block_pro(lambda: pcbnew.SaveBoard(PCB, b))


if __name__ == "__main__":
    main()
