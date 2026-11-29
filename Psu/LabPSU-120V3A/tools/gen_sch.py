"""Generate the hierarchical schematic from design.py, wiring nets with a small orthogonal router (no signal labels).

Writes LabPSU.kicad_sch (root) + one sheet per design.SHEETS entry, lib/LabPSU.kicad_sym and the project file.
Run check_netlist.py afterwards.  Re-running makes new UUIDs: do not run it after editing the sheets in KiCad.
"""
import heapq, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import schgen
from schgen import Sheet, write, r2
from sexp import dump, q
import design
import layout
import footprints
import glob, re
import lcsc as lcsc_map
from sexp import find, find_all, unq

TOP = os.path.normpath(os.path.join(HERE, ".."))
LIBFILE = os.path.join(TOP, "lib", "LabPSU.kicad_sym")
schgen.LIBS["LabPSU"] = LIBFILE
PROJECT = "LabPSU"
ROOT_UUID = "5a1c0de0-1111-4a5e-9c00-000000000001"
SUID = {n: "5a1c0de0-1111-4a5e-9c00-0000000003%02d" % i for i, n in enumerate(design.SHEETS)}
FUID = {n: "5a1c0de0-1111-4a5e-9c00-0000000002%02d" % i for i, n in enumerate(design.SHEETS)}
G = 1.27


# ------------------------------------------------------------------ custom symbols (all pins passive)
def box(name, left, right, top=(), bottom=(), w=15.24):
    eff = ["effects", ["font", ["size", "1.27", "1.27"]]]
    n = max(len(left), len(right))
    hh = 2.54 * n + 2.54
    body = ["symbol", q(name + "_1_1"), ["rectangle", ["start", str(-w / 2), str(hh)], ["end", str(w / 2), str(-hh)],
                                         ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]]

    def pin(num, nm, x, y, ang):
        body.append(["pin", "passive", "line", ["at", "%.2f" % x, "%.2f" % y, str(ang)], ["length", "2.54"],
                     ["name", q(nm), eff], ["number", q(str(num)), eff]])
    for side, pins, ang in ((-1, left, 0), (1, right, 180)):
        for i, p in enumerate(pins):
            if p is not None:
                pin(p[0], p[1], side * (w / 2 + 2.54), hh - 2.54 - 5.08 * i, ang)
    for num, nm in top:
        pin(num, nm, 0, hh + 2.54, 270)
    for num, nm in bottom:
        pin(num, nm, 0, -hh - 2.54, 90)
    prop = lambda k, v, y, hide=False: ["property", q(k), q(v), ["at", "0", str(y), "0"],
                                        eff + ([["hide", "yes"]] if hide else [])]
    return ["symbol", q(name), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            prop("Reference", "U", hh + 2.54), prop("Value", name, -hh - 2.54), prop("Footprint", "", 0, True),
            prop("Datasheet", "", 0, True), body]


def make_lib():
    os.makedirs(os.path.dirname(LIBFILE), exist_ok=True)
    dual = lambda nm: box(nm, [(3, "+A"), (2, "-A"), None, (5, "+B"), (6, "-B")], [(1, "OUTA"), None, None, (7, "OUTB")],
                          top=[(8, "V+")], bottom=[(4, "V-")])
    out = ["kicad_symbol_lib", ["version", "20251024"], ["generator", q("gen_sch")], ["generator_version", q("10.0")],
           dual("Dual_OpAmp"), dual("Dual_Comparator"),
           box("Output_Terminals", [(1, "+"), None, (2, "-")], [], w=7.62),
           box("OLED_Header", [], [(1, "GND"), (2, "VCC"), (3, "SCL"), (4, "SDA")], w=7.62),
           box("CH552G", [(6, "RST"), (2, "P1.4"), (3, "P1.5"), (4, "P1.6"), (5, "P1.7"), (9, "P1.1"), (8, "P3.0"), (7, "P3.1")],
               [(16, "V33"), (12, "P3.6/UDP"), (13, "P3.7/UDM"), None, (10, "P3.3"), (11, "P3.4"), (1, "P3.2")],
               top=[(15, "VCC")], bottom=[(14, "GND")], w=20.32),
           box("HLK-PM12", [(1, "AC"), None, (2, "AC")], [(4, "+Vo"), None, (3, "-Vo")]),
           box("B1212S", [(2, "+Vin"), None, (1, "-Vin")], [(4, "+Vo"), None, (3, "-Vo")]),
           box("A1212S", [(1, "+Vin"), None, None, None, (2, "GND")], [(6, "+Vo"), None, (5, "0V"), None, (4, "-Vo")])]
    open(LIBFILE, "w", encoding="utf-8").write(dump(out) + "\n")
    open(os.path.join(TOP, "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "LabPSU")(type "KiCad")(uri "${KIPRJMOD}/lib/LabPSU.kicad_sym")(options "")(descr ""))\n)\n')
    pro = os.path.join(TOP, PROJECT + ".kicad_pro")
    if not os.path.exists(pro):
        json.dump({"meta": {"filename": PROJECT + ".kicad_pro", "version": 3}, "sheets": []}, open(pro, "w"), indent=2)


# ------------------------------------------------------------------ router on a 1.27 mm grid
def g(p):
    return (int(round(p[0] / G)), int(round(p[1] / G)))


def mm(c):
    return (r2(c[0] * G), r2(c[1] * G))


DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1)]


class Router:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.block = set()          # part bodies
        self.soft = set()           # around power symbols / labels: stubs may enter, routes may not
        self.pin = {}               # cell -> net (pins and reserved cells: only that net may use them)
        self.wire = {}              # cell -> {net: set of axes}
        self.solid = {}             # cell -> net : corners / ends of wires, no crossing allowed

    def add_path(self, net, cells):
        for i, c in enumerate(cells):
            axes = set()
            for j in (i - 1, i + 1):
                if 0 <= j < len(cells):
                    axes.add(0 if cells[j][1] == c[1] else 1)
            self.wire.setdefault(c, {}).setdefault(net, set()).update(axes)
            if i in (0, len(cells) - 1) or len(axes) > 1:
                self.solid[c] = net

    def route(self, net, start, startdir, targets):
        """A* from `start` to any cell in `targets`."""
        tx = [t[0] for t in targets]
        ty = [t[1] for t in targets]
        box_ = (min(tx), max(tx), min(ty), max(ty))

        def h(c):
            return max(box_[0] - c[0], 0, c[0] - box_[1]) + max(box_[2] - c[1], 0, c[1] - box_[3])
        first = startdir
        heap = [(h(start), 0, start, first, None)]
        came, best = {}, {(start, first): 0}
        while heap:
            _, cost, c, d, parent = heapq.heappop(heap)
            if (c, d) in came:
                continue
            came[(c, d)] = parent
            if c in targets and c != start:
                path, key = [], (c, d)
                while key:
                    path.append(key[0])
                    key = came[key]
                return path[::-1]
            for nd in DIRS:
                if nd == (-d[0], -d[1]):
                    continue
                if c == start and startdir != (0, 0) and nd != startdir:
                    continue
                other = any(n != net for n in self.wire.get(c, {}))
                if other and nd != d:
                    continue            # no turning on top of another net's wire
                nc = (c[0] + nd[0], c[1] + nd[1])
                if not (2 <= nc[0] < self.w and 2 <= nc[1] < self.h):
                    continue
                if self.pin.get(nc, net) != net or ((nc in self.block or nc in self.soft) and nc not in self.pin):
                    continue
                if self.solid.get(nc, net) != net:
                    continue
                step = 10
                axis = 0 if nd[1] == 0 else 1
                ow = [a for n, a in self.wire.get(nc, {}).items() if n != net]
                if ow:
                    if any(axis in a for a in ow):
                        continue        # never run along another net
                    step += 25
                if nd != d:
                    step += 20
                # discourage hugging other wires
                for side in ((nd[1], nd[0]), (-nd[1], -nd[0])):
                    s = (nc[0] + side[0], nc[1] + side[1])
                    if any(n != net for n in self.wire.get(s, {})):
                        step += 3
                ncost = cost + step
                if ncost < best.get((nc, nd), 1 << 60):
                    best[(nc, nd)] = ncost
                    heapq.heappush(heap, (ncost + 10 * h(nc), ncost, nc, nd, (c, d)))
        return None


def emit(sh, cells):
    pts = [cells[0]]
    for i in range(1, len(cells) - 1):
        a, b, c = cells[i - 1], cells[i], cells[i + 1]
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            pts.append(b)
    pts.append(cells[-1])
    sh.wire(*[mm(p) for p in pts])


def line(a, d, n):
    return [(a[0] + d[0] * i, a[1] + d[1] * i) for i in range(n + 1)]


# ------------------------------------------------------------------ geometry for placement and overlap checks
def body_box(sh, ref):
    """Bounding box (mm, sheet coordinates) of the drawn symbol graphics plus its pins."""
    part = sh.parts[ref]
    pts = []
    for sub in find_all(part["sym"], "symbol"):
        for item in sub:
            if not isinstance(item, list):
                continue
            if item[0] == "rectangle":
                a, b = find(item, "start"), find(item, "end")
                pts += [(float(a[1]), float(a[2])), (float(b[1]), float(b[2])), (float(a[1]), float(b[2])),
                        (float(b[1]), float(a[2]))]
            elif item[0] == "polyline":
                pts += [(float(v[1]), float(v[2])) for v in find_all(find(item, "pts"), "xy")]
            elif item[0] == "circle":
                c, r = find(item, "center"), float(find(item, "radius")[1])
                pts += [(float(c[1]) + dx, float(c[2]) + dy) for dx in (-r, r) for dy in (-r, r)]
            elif item[0] == "arc":
                pts += [(float(find(item, k)[1]), float(find(item, k)[2])) for k in ("start", "mid", "end") if find(item, k)]
    q_ = [schgen.xform(part, x, -y) for x, y in pts] + [sh.pin(ref, n) for n in part["pins"]]
    xs, ys = [p[0] for p in q_], [p[1] for p in q_]
    return (min(xs), min(ys), max(xs), max(ys))


def text_box(cx, cy, s):
    w = max(1, len(s)) * 1.15
    return (cx - w / 2, cy - 0.8, cx + w / 2, cy + 0.8)


def inter(a, b, m=0.1):
    return a[0] < b[2] - m and b[0] < a[2] - m and a[1] < b[3] - m and b[1] < a[3] - m


def cells_of(box_):
    x0, y0, x1, y1 = box_
    return {(i, j) for i in range(int(x0 / G) - 1, int(x1 / G) + 2) for j in range(int(y0 / G) - 1, int(y1 / G) + 2)
            if x0 + 0.05 < i * G < x1 - 0.05 and y0 + 0.05 < j * G < y1 - 0.05}


DOWN = ("GND", "CGND", "GNDD")


def paper_of(w, h):
    return "A4" if w <= 290 and h <= 200 else "A3" if w <= 410 and h <= 285 else "A2"


def build(name, index, first=()):
    parts = design.SHEETS[name]
    pos, ports = layout.POS[name], layout.PORTS.get(name, {})
    allx = [v[0] for v in pos.values()] + [v[0] for v in ports.values()]
    ally = [v[1] for v in pos.values()] + [v[1] for v in ports.values()]
    sh = Sheet(os.path.join(TOP, name + ".kicad_sch"), PROJECT, FUID[name], [("/%s/%s" % (ROOT_UUID, SUID[name]), lambda r: r)],
               paper=paper_of(max(allx) * 2.54 + 40, max(ally) * 2.54 + 65), title=design.TITLES[name])
    sh.npwr = sh.nflg = 100 * (index + 1)
    sh.text(design.TITLES[name], 20.32, 15.24, 2.5, True)
    X = lambda u: r2(u * 2.54 + 10.16)
    Y = lambda u: r2(u * 2.54 + 20.32)
    nets = {}
    for p in parts:
        ref, lib, val = p[0], p[1], p[2]
        pins = p[6]
        fp = p[7] if len(p) > 7 else ""
        lcsc = p[8] if len(p) > 8 else ""
        if not fp and lib == design.R and "W" not in val:
            fp = "Resistor_SMD:R_0603_1608Metric"
        fp = footprints.FOOTPRINT.get(ref, fp)
        lcsc = lcsc_map.LCSC.get(ref, lcsc)
        at = pos[ref]
        rot = at[2] if len(at) > 2 else 0
        mirror = at[3] if len(at) > 3 else None
        sh.add(ref, lib, X(at[0]), Y(at[1]), rot, mirror=mirror, value=val, fp=fp, lcsc=lcsc, fields="R")
        seen = set()                       # pins drawn on top of each other (USB VBUS/GND) count once
        for num, net in pins.items():
            key = (net, repr(sh.parts[ref]['pins'][str(num)]))
            if key not in seen:
                nets.setdefault(net, []).append((ref, str(num)))
            seen.add(key)
        missing = set(sh.parts[ref]["pins"]) - {str(n) for n in pins}
        if missing:
            raise ValueError("%s: pins without a net: %s" % (ref, sorted(missing)))
    refs = [p[0] for p in parts]
    rt = Router(470, 330)
    bodies = {r: body_box(sh, r) for r in refs}
    boxes = [(r, bodies[r]) for r in refs]            # everything that must not overlap
    for r in refs:
        x0, y0, x1, y1 = bodies[r]
        rt.block |= cells_of((x0 - 1.3, y0 - 0.2, x1 + 1.3, y1 + 0.2) if y1 - y0 >= x1 - x0
                             else (x0 - 0.2, y0 - 1.3, x1 + 0.2, y1 + 1.3))
    pininfo = {}
    for net, plist in nets.items():
        for ref, num in plist:
            c = g(sh.pin(ref, num))
            d = sh.pin_out(ref, num)
            pininfo[(ref, num)] = (c, d)
            rt.pin[c] = net
            if net != "NC":
                rt.pin[(c[0] + d[0], c[1] + d[1])] = net

    escape = {}                  # in front of signal pins: no power symbols or rail stubs there
    for net, plist in nets.items():
        if net == "NC" or net in design.RAILS:
            continue
        for p_ in plist:
            c, d = pininfo[p_]
            for k in range(1, 8):
                escape.setdefault((c[0] + d[0] * k, c[1] + d[1] * k), net)

    def free(cells, net):
        return all(escape.get(x, net) == net and rt.pin.get(x, net) == net and x not in rt.wire and (x in rt.pin or (x not in rt.block and x not in rt.soft))
                   for x in cells)

    def sym_cells(end, vy):
        return [(end[0] + dx, end[1] + vy * dy) for dx in (-2, -1, 0, 1, 2) for dy in (1, 2, 3, 4)]

    def rail_path(c, d, net):
        """Stub from a pin ending where the power symbol can point the right way."""
        vy = 1 if net in DOWN else -1
        for n in (2, 3, 4, 6, 8, 10, 12, 14, 18):
            for m in (2, 3, 4, 6, 8, 10):
                if d == (0, vy):
                    paths = [line(c, d, n)]
                elif d[1] == 0:
                    paths = [line(c, d, n) + line((c[0] + d[0] * n, c[1]), (0, vy), m)[1:]]
                else:           # pin points the "wrong" way: step out and sideways, then turn
                    paths = []
                    for sx in (1, -1):
                        t = line(c, d, 2) + line((c[0], c[1] + d[1] * 2), (sx, 0), n + 1)[1:]
                        paths.append(t + line(t[-1], (0, vy), m + 2)[1:])
                for path in paths:
                    if free(path[1:], net) and free(sym_cells(path[-1], vy), net):
                        return path
        # tight spot (hand-placed parts): accept anything that does not touch another net
        loose = lambda cells: all(rt.pin.get(x, net) == net and all(n_ == net for n_ in rt.wire.get(x, {})) and
                                  (x in rt.pin or x not in rt.block) for x in cells)
        ignore_bodies = lambda cells: all(rt.pin.get(x, net) == net and all(n_ == net for n_ in rt.wire.get(x, {})) for x in cells)
        for loose in (loose, ignore_bodies):
          for n in (1, 2, 3, 4, 6, 8, 12):
            for m in (1, 2, 3, 4, 6):
                tries = [line(c, d, n)] if d == (0, vy) else [line(c, d, n) + line((c[0] + d[0] * n, c[1] + d[1] * n), (sx, 0), m)[1:]
                                                             for sx in (1, -1)] if d[0] == 0 else                         [line(c, d, n) + line((c[0] + d[0] * n, c[1]), (0, vy), m)[1:]]
                for path in tries:
                    if loose(path[1:]):
                        return path
        raise ValueError("%s: no room for the %s symbol at %s" % (name, net, mm(c)))

    # ---- sheet pins
    for net, (px, py, side) in ports.items():
        c = g((X(px), Y(py)))
        out = -1 if side == "L" else 1
        rt.pin[c] = net
        sh.hlabel(net, mm(c), 180 if side == "L" else 0)
        w = len(net) * 1.1 + 3
        x0, y0 = mm(c)
        tb = (x0 - w, y0 - 0.9, x0 - 0.3, y0 + 0.9) if side == "L" else (x0 + 0.3, y0 - 0.9, x0 + w, y0 + 0.9)
        boxes.append(("port " + net, tb))
        rt.soft |= cells_of(tb)
        pininfo[("PORT", net)] = (c, (-out, 0))
        nets.setdefault(net, []).append(("PORT", net))
    if set(design.HIER.get(name, [])) != set(ports):
        raise ValueError("%s: ports %s differ from the hierarchy %s" % (name, sorted(ports), sorted(design.HIER[name])))
    # ---- power symbols
    for net, plist in nets.items():
        if net == "NC":
            for ref, num in plist:
                sh.nc("%s.%s" % (ref, num))
            continue
        if net not in design.RAILS:
            continue
        for ref, num in plist:
            c, d = pininfo[(ref, num)]
            path = rail_path(c, d, net)
            rt.add_path(net, path)
            emit(sh, path)
            end = mm(path[-1])
            sh.power(design.RAILS[net], end, value=net)
            vy = 1 if net in DOWN else -1
            sb = (end[0] - 1.3, min(end[1], end[1] + vy * 2.5), end[0] + 1.3, max(end[1], end[1] + vy * 2.5))
            tb = text_box(end[0], end[1] + vy * 3.7, net)
            boxes.append(("pwr %s@%s" % (net, end), sb))
            boxes.append(("pwrtext %s@%s" % (net, end), tb))
            rt.soft |= cells_of(sb) | cells_of(tb) | set(sym_cells(path[-1], vy))
    # ---- reference / value text: first free spot around each part
    for r in refs:
        part = sh.parts[r]
        x0, y0, x1, y1 = bodies[r]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        val_s = part["value"]
        w = max(len(r), len(val_s)) * 1.05
        cands = []
        for gap in (0.7, 2.0, 3.8, 6.0):
            cands += [((x1 + gap + w / 2, cy - 1.0), (x1 + gap + w / 2, cy + 1.0)),
                      ((x0 - gap - w / 2, cy - 1.0), (x0 - gap - w / 2, cy + 1.0)),
                      ((cx, y0 - gap - 2.9), (cx, y0 - gap - 0.9)),
                      ((cx, y1 + gap + 0.9), (cx, y1 + gap + 2.9)),
                      ((x1 + gap + w / 2, y0 - 0.2), (x1 + gap + w / 2, y0 + 1.8)),
                      ((x0 - gap - w / 2, y0 - 0.2), (x0 - gap - w / 2, y0 + 1.8))]
        if len(part["pins"]) == 2 and (x1 - x0) > (y1 - y0):        # horizontal two-pin part: above and below
            cands = [((cx, y0 - 1.2), (cx, y1 + 1.2))] + cands

        def score(c):
            tot = 0
            for (tx, ty), s_ in zip(c, (r, val_s)):
                b = text_box(tx, ty, s_)
                tot += sum(100 for _, o in boxes if inter(b, o))
                tot += sum(1 for cell in cells_of(b) if cell in rt.wire or cell in rt.pin)
                tot += sum(40 for cell in cells_of((b[0], b[1] - 0.6, b[2], b[3] + 0.6)) if cell in escape)
            return tot
        best = min(cands, key=score)
        (rx, ry), (vx, vy_) = best
        part["fields"] = ((r2(rx), r2(ry), None), (r2(vx), r2(vy_), None))
        for tag, (tx, ty), s_ in (("ref " + r, best[0], r), ("val " + r, best[1], val_s)):
            b = text_box(tx, ty, s_)
            boxes.append((tag, b))
            rt.soft |= cells_of(b)
    # ---- signal wiring
    signal = [(net, pl) for net, pl in nets.items() if net != "NC" and net not in design.RAILS]

    def span(item):
        cs = [pininfo[p][0] for p in item[1]]
        return max(c[0] for c in cs) - min(c[0] for c in cs) + max(c[1] for c in cs) - min(c[1] for c in cs)
    failed = []
    for net, plist in sorted(signal, key=lambda it: (it[0] not in first, first.index(it[0]) if it[0] in first else 0, span(it))):
        todo = list(plist)
        if len(todo) < 2:
            raise ValueError("%s: net %s has only one connection" % (name, net))
        tree = {pininfo[todo[0]][0]}
        todo = todo[1:]
        while todo:
            todo.sort(key=lambda p: min(abs(pininfo[p][0][0] - t[0]) + abs(pininfo[p][0][1] - t[1]) for t in tree))
            p = todo.pop(0)
            c, d = pininfo[p]
            if c in tree:
                continue
            path = rt.route(net, c, d, tree)
            if path is None:
                failed.append((net, p))
                continue
            rt.add_path(net, path)
            emit(sh, path)
            tree.update(path)
    if failed:
        return failed
    for i, net in enumerate(design.FLAGS.get(name, [])):
        x = r2(round((25.4 + 35.56 * i) / G) * G)
        y = r2(round((max(ally) * 2.54 + 50) / G) * G)
        sh.power(design.RAILS[net], (x, y), value=net)
        sh.wire((x, y), (r2(x + 15.24), y))
        sh.power("FLAG", (r2(x + 15.24), y))
    # ---- overlap report
    clashes = []
    for i, (a, ba) in enumerate(boxes):
        for b, bb in boxes[i + 1:]:
            pa, pb = a.split(), b.split()
            if {pa[0], pb[0]} == {"pwr", "pwrtext"} and pa[1:] == pb[1:]:
                continue
            if inter(ba, bb, 0.25):
                clashes.append("%s <> %s" % (a, b))
    for x1_, y1_, x2_, y2_ in sh.wires:
        wb = (min(x1_, x2_) - 0.05, min(y1_, y2_) - 0.05, max(x1_, x2_) + 0.05, max(y1_, y2_) + 0.05)
        for a, ba in boxes:
            if a.split()[0] in ("ref", "val", "pwrtext", "port") and inter(wb, ba, 0.05):
                clashes.append("wire (%.1f,%.1f)-(%.1f,%.1f) crosses %s" % (x1_, y1_, x2_, y2_, a))
    pinpts = {r: {sh.pin(r, n) for n in sh.parts[r]["pins"]} for r in refs}
    for x1_, y1_, x2_, y2_ in sh.wires:
        wb = (min(x1_, x2_) - 0.05, min(y1_, y2_) - 0.05, max(x1_, x2_) + 0.05, max(y1_, y2_) + 0.05)
        for r in refs:
            if inter(wb, bodies[r], 0.02) and not ({(x1_, y1_), (x2_, y2_)} & pinpts[r]):
                clashes.append("wire (%.1f,%.1f)-(%.1f,%.1f) touches body of %s" % (x1_, y1_, x2_, y2_, r))
    write(sh)
    print("%-15s %3d parts, %2d nets, overlaps: %d" % (name, len(parts), len(signal), len(clashes)))
    for c in clashes[:8]:
        print("      ", c)
    return []


# ------------------------------------------------------------------ root: block diagram
PLACE = {  # sheet: (column, row)
    "mains": (0, 0), "supplies": (0, 1), "prereg_control": (1, 0), "prereg_power": (2, 0), "pass_stage": (3, 0),
    "output": (4, 0), "foldback": (3, 2), "cv_cc": (2, 1), "digital": (1, 2), "panel": (0, 2),
}
BW, PITCH = 40.64, 5.08


def root():
    sh = Sheet(os.path.join(TOP, PROJECT + ".kicad_sch"), PROJECT, ROOT_UUID, [("/" + ROOT_UUID, lambda r: r)], paper="A2",
               title="Lab power supply 0-120 V / 3 A")
    sh.npwr = sh.nflg = 2000
    sh.text("Lab power supply 0-120 V / 3 A  -  power path left to right, control below.  See DESIGN.md", 25.4, 20.32, 3, True)
    rt = Router(470, 330)
    pins, sides = {}, {}
    for i, (name, (col, row)) in enumerate(PLACE.items()):
        x, y = 40.64 + col * 111.76, 45.72 + row * 106.68
        spec = []
        count = {"L": 0, "R": 0}
        for net in design.HIER[name]:
            others = [PLACE[n][0] for n in PLACE if n != name and net in design.HIER[n]]
            side = "L" if sum(others) / len(others) < col else "R"
            spec.append((net, side, 7.62 + PITCH * count[side]))
            count[side] += 1
        height = max(30.48, 12.7 + PITCH * max(count.values()))
        b = sh.block(name, name + ".kicad_sch", x, y, BW, height, spec, str(i + 2), SUID[name])
        x0, y0 = g((x, y))
        x1, y1 = g((x + BW, y + height))
        rt.block.update((a, c) for a in range(x0, x1 + 1) for c in range(y0 - 3, y1 + 3))
        for net, side, _ in spec:
            c, d = g(b["pins"][net]), (-1, 0) if side == "L" else (1, 0)
            pins.setdefault(net, []).append((c, d))
            rt.pin[c] = net
            for k in range(1, 3):
                rt.pin[(c[0] + d[0] * k, c[1] + d[1] * k)] = net
    failed = []
    for net, plist in sorted(pins.items(), key=lambda kv: len(kv[1])):
        tree = {plist[0][0]}
        for c, d in plist[1:]:
            path = rt.route(net, c, d, tree)
            if path is None:
                failed.append((net, c))
                continue
            rt.add_path(net, path)
            emit(sh, path)
            tree.update(path)
    write(sh)
    print("root     %d sheets, %d signals, failed: %s" % (len(PLACE), len(pins), failed or "none"))
    return failed


def symbol_ids(with_board=True):
    """ref -> symbol uuid, from the current sheets, overridden by the PCB where it has the part."""
    ids = {}
    for f in glob.glob(os.path.join(TOP, "*.kicad_sch")):
        t = open(f, encoding="utf-8").read()
        for chunk in re.split(r'(?=\(symbol\s+\(lib_id)', t)[1:]:
            u = re.search(r'\(uuid\s+"([^"]+)"', chunk)
            r = re.search(r'\(property\s+"Reference"\s+"([^"#]+)"', chunk)
            if u and r:
                ids[r.group(1)] = u.group(1)
    board = os.path.join(TOP, PROJECT + ".kicad_pcb")
    if with_board and os.path.exists(board):
        for chunk in re.split(r'(?=\(footprint\s+")', open(board, encoding="utf-8").read())[1:]:
            r = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', chunk)
            u = re.search(r'\(path\s+"[^"]*/([0-9a-f-]{36})"', chunk)
            if r and u:
                ids[r.group(1)] = u.group(1)
    return ids


def restore_ids(old):
    new = symbol_ids(with_board=False)
    for f in glob.glob(os.path.join(TOP, "*.kicad_sch")):
        t = open(f, "rb").read()
        for ref, u in new.items():
            if ref in old and old[ref] != u:
                t = t.replace(u.encode(), old[ref].encode())
        open(f, "wb").write(t)


if __name__ == "__main__":
    old_ids = symbol_ids()
    make_lib()
    bad = []
    for i, n in enumerate(design.SHEETS):
        first = []
        for attempt in range(12):
            failed = build(n, i, first)
            if not failed:
                break
            new = list(dict.fromkeys(net for net, _ in failed))
            first = new + [x for x in first if x not in new]
        if failed:
            print(n, "still unrouted:", failed)
        bad += failed
    bad += root()
    restore_ids(old_ids)
    sys.exit(1 if bad else 0)
