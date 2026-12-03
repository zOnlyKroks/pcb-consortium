"""Generic schematic writer (from the WaterSensorV1 generator): parts with explicit coordinates, real wires,
power symbols, labels; splits wires at pins and adds junctions."""
import copy, math, os, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, dump, find, find_all, q, unq

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
SCH = os.path.join(PRJ, "FXV1.kicad_sch")
STOCK = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"
LIBS = {"FXV1": os.path.join(PRJ, "lib", "FXV1.kicad_sym")}
ROOT_UUID = "3e9a41d2-6b7c-4f08-8a15-2d4c9b7e5f60"
PROJECT = "FXV1"


def uid():
    return str(uuid.uuid4())


def r2(v):
    return round(v + 0.0, 3)


def snap(v, g=1.27):
    return round(round(v / g) * g, 3)


def fmt(v):
    s = ("%.4f" % r2(v)).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


# ---------------------------------------------------------------- library symbols
_lib_cache = {}
CNT = {"pwr": 0, "flg": 0}
CUR = {"path": "/" + ROOT_UUID}


def lib_tree(lib):
    if lib not in _lib_cache:
        path = LIBS.get(lib) or os.path.join(STOCK, lib + ".kicad_sym")
        _lib_cache[lib] = {unq(s[1]): s for s in find_all(parse(open(path, encoding="utf-8").read())[0], "symbol")}
    return _lib_cache[lib]


def flat_symbol(lib_id):
    """Library symbol with `extends` resolved, renamed to lib_id for the sheet's lib_symbols."""
    lib, name = lib_id.split(":")
    syms = lib_tree(lib)
    sym = copy.deepcopy(syms[name])
    ext = find(sym, "extends")
    if ext:
        parent = flat_symbol(lib + ":" + unq(ext[1]))
        pname = unq(ext[1])
        base = copy.deepcopy(parent)
        base[1] = q(name)
        for sub in find_all(base, "symbol"):
            sub[1] = q(unq(sub[1]).replace(pname + "_", name + "_", 1))
        child_props = {unq(p[1]): p for p in find_all(sym, "property")}
        for i, c in enumerate(base):
            if isinstance(c, list) and c[0] == "property" and unq(c[1]) in child_props:
                base[i] = child_props.pop(unq(c[1]))
        idx = max(i for i, c in enumerate(base) if isinstance(c, list) and c[0] == "property")
        for p in child_props.values():
            idx += 1
            base.insert(idx, p)
        sym = base
    else:
        sym[1] = q(name)
    return sym


def pins_of(sym):
    """{number: (x, y)} in symbol coordinates (Y up), unit 0/1 body style 1."""
    out = {}
    for sub in find_all(sym, "symbol"):
        parts = unq(sub[1]).rsplit("_", 2)
        if len(parts) == 3 and parts[2] not in ("0", "1"):
            continue
        for pin in find_all(sub, "pin"):
            at = find(pin, "at")
            out[unq(find(pin, "number")[1])] = (float(at[1]), float(at[2]))
    return out


# ---------------------------------------------------------------- sheet model
class Sheet:
    def __init__(self):
        self.parts = {}          # ref -> dict
        self.order = []
        self.wires = []          # [(x1,y1,x2,y2)]
        self.labels = []         # (name, x, y, angle)
        self.ncs = []
        self.texts = []
        self.lib_ids = []
        self.hlabels = []

    # placement ---------------------------------------------------------
    def add(self, ref, lib_id, x, y, rot=0, mirror=None, value=None, fp="", lcsc="", fields="R", extra=None,
            dnp=False):
        x, y = snap(x), snap(y)
        sym = flat_symbol(lib_id)
        if lib_id not in self.lib_ids:
            self.lib_ids.append(lib_id)
        part = dict(ref=ref, lib_id=lib_id, x=x, y=y, rot=rot, mirror=mirror, sym=sym,
                    value=value if value is not None else unq(find_prop(sym, "Value")), fp=fp, lcsc=lcsc,
                    fields=fields, extra=extra or {}, dnp=dnp, pins=pins_of(sym))
        self.parts[ref] = part
        self.order.append(ref)
        return part

    def pin(self, ref, num):
        p = self.parts[ref]
        lx, ly = p["pins"][str(num)]
        return xform(p, lx, -ly)

    def P(self, spec):
        if isinstance(spec, str):
            ref, num = spec.split(".")
            return self.pin(ref, num)
        return (snap(spec[0]), snap(spec[1]))

    def power(self, kind, at, rot=0):
        at = self.P(at)
        lib_id = {"VBIAS": "FXV1:VBIAS", "FLAG": "power:PWR_FLAG"}.get(kind, "power:" + kind)
        if kind == "FLAG":
            CNT["flg"] += 1
            ref = "#FLG%03d" % CNT["flg"]
        else:
            CNT["pwr"] += 1
            ref = "#PWR%03d" % CNT["pwr"]
        self.add(ref, lib_id, at[0], at[1], rot=rot, fields="pwr")

    # wiring --------------------------------------------------------------
    def wire(self, *pts):
        pts = [self.P(p) for p in pts]
        for a, b in zip(pts, pts[1:]):
            if abs(a[0] - b[0]) > 1e-6 and abs(a[1] - b[1]) > 1e-6:
                raise ValueError("diagonal wire %s -> %s" % (a, b))
            if a != b:
                self.wires.append((r2(a[0]), r2(a[1]), r2(b[0]), r2(b[1])))
        return pts[-1]

    def stub(self, spec, dx, dy):
        a = self.P(spec)
        b = (a[0] + dx, a[1] + dy)
        self.wire(a, b)
        return b

    def label(self, name, at, angle=0):
        at = self.P(at)
        self.labels.append((name, r2(at[0]), r2(at[1]), angle))

    def hlabel(self, name, at, angle=0):
        at = self.P(at)
        self.hlabels.append((name, r2(at[0]), r2(at[1]), angle))

    def nc(self, spec):
        self.ncs.append(self.P(spec))

    def text(self, s, x, y, size=1.27, bold=False):
        self.texts.append((s, x, y, size, bold))


def find_prop(sym, key):
    for p in find_all(sym, "property"):
        if unq(p[1]) == key:
            return p[2]
    return '""'


def xform(p, sx, sy):
    """Symbol-local point (already Y-flipped to screen sense) -> sheet coordinates."""
    a = math.radians(p["rot"])
    c, s = round(math.cos(a)), round(math.sin(a))
    x = sx * c + sy * s
    y = -sx * s + sy * c
    if p["mirror"] == "x":
        y = -y
    elif p["mirror"] == "y":
        x = -x
    return (r2(p["x"] + x), r2(p["y"] + y))


# ---------------------------------------------------------------- connectivity post-processing
def on_seg(pt, w):
    x, y = pt
    x1, y1, x2, y2 = w
    if x1 == x2 == x:
        return min(y1, y2) < y < max(y1, y2)
    if y1 == y2 == y:
        return min(x1, x2) < x < max(x1, x2)
    return False


def finish(sh):
    pts = set()
    for ref in sh.order:
        p = sh.parts[ref]
        for n in p["pins"]:
            pts.add(sh.pin(ref, n))
    for l in sh.labels + sh.hlabels:
        pts.add((l[1], l[2]))
    for w in sh.wires:
        pts.add((w[0], w[1]))
        pts.add((w[2], w[3]))
    # split wires at every point on their interior
    changed = True
    wires = list(dict.fromkeys(sh.wires))
    while changed:
        changed = False
        out = []
        for w in wires:
            hit = next((pt for pt in pts if on_seg(pt, w)), None)
            if hit:
                out += [(w[0], w[1], hit[0], hit[1]), (hit[0], hit[1], w[2], w[3])]
                changed = True
            else:
                out.append(w)
        wires = out
    sh.wires = wires
    # junctions: 3+ items meeting at a point
    count = {}
    for w in wires:
        for e in ((w[0], w[1]), (w[2], w[3])):
            count[e] = count.get(e, 0) + 1
    for ref in sh.order:
        p = sh.parts[ref]
        seen = set()
        for n in p["pins"]:
            e = sh.pin(ref, n)
            if e in seen:              # stacked pins count once
                continue
            seen.add(e)
            count[e] = count.get(e, 0) + 1
    sh.junctions = sorted(e for e, c in count.items() if c >= 3)
    # crossings without junction (informational)
    for i, a in enumerate(wires):
        for b in wires[i + 1:]:
            if (a[0] == a[2]) != (b[0] == b[2]):
                v, h = (a, b) if a[0] == a[2] else (b, a)
                if min(h[0], h[2]) < v[0] < max(h[0], h[2]) and min(v[1], v[3]) < h[1] < max(v[1], v[3]):
                    print("  note: wires cross at", (v[0], h[1]))
    # dangling wire ends
    for e, c in count.items():
        if c == 1 and e not in {(l[1], l[2]) for l in sh.labels + sh.hlabels}:
            if not any(e == sh.pin(r, n) for r in sh.order for n in sh.parts[r]["pins"]):
                print("  WARNING: dangling wire end at", e)


# ---------------------------------------------------------------- writer
FONT = ["effects", ["font", ["size", "1.27", "1.27"]]]


def prop(key, val, x, y, angle=0, hide=False, justify=None):
    eff = ["effects", ["font", ["size", "1.27", "1.27"]]]
    if justify:
        eff.append(["justify"] + justify.split())
    if hide:
        eff.append(["hide", "yes"])
    return ["property", q(key), q(val), ["at", fmt(x), fmt(y), str(angle)], eff]


def field_pos(sh, p):
    """Reference / Value positions and text angle for a placed part."""
    x, y = p["x"], p["y"]
    pins = [sh.pin(p["ref"], n) for n in p["pins"]]
    xs = [a for a, _ in pins] + [x]
    ys = [b for _, b in pins] + [y]
    mode = p["fields"]
    if isinstance(mode, tuple):                       # explicit ((rx, ry, just), (vx, vy, just))
        return mode
    if mode == "R":
        return ((x + 2.54, y - 1.27, "left"), (x + 2.54, y + 1.27, "left"))
    if mode == "L":
        return ((x - 2.54, y - 1.27, "right"), (x - 2.54, y + 1.27, "right"))
    if mode == "T":                                   # horizontal two-pin part, text above
        return ((x, y - 3.81, None), (x, y - 1.905, None))
    if mode == "B":
        return ((x, y + 2.54, None), (x, y + 4.445, None))
    if mode == "IC":                                  # above / below the pin envelope
        return ((x, min(ys) - 2.54, None), (x, max(ys) + 2.54, None))
    raise ValueError(mode)


def sym_instance(sh, p):
    at = ["at", fmt(p["x"]), fmt(p["y"]), str(p["rot"])]
    node = ["symbol", ["lib_id", q(p["lib_id"])], at]
    if p["mirror"]:
        node.append(["mirror", p["mirror"]])
    is_pwr = p["fields"] == "pwr"
    node += [["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", "no" if is_pwr else "yes"],
             ["on_board", "no" if is_pwr else "yes"], ["dnp", "yes" if p["dnp"] else "no"], ["uuid", q(uid())]]
    # field text angle is stored relative to the symbol: undo the symbol rotation so text reads horizontally
    fa = (360 - p["rot"]) % 180 if p["rot"] in (90, 270) else 0
    if is_pwr:
        up = p["lib_id"] in ("power:GND",)
        node.append(prop("Reference", p["ref"], p["x"], p["y"], 0, hide=True))
        vy = p["y"] + (3.81 if up else -3.556)
        vx = p["x"]
        if p["rot"] == 90:
            vx, vy = p["x"] + 4.5, p["y"]
        elif p["rot"] == 270:
            vx, vy = p["x"] - 4.5, p["y"]
        hide_val = p["lib_id"] == "power:PWR_FLAG" and False
        node.append(prop("Value", p["value"], vx, vy, fa, hide=hide_val))
        node.append(prop("Footprint", "", p["x"], p["y"], 0, hide=True))
        node.append(prop("Datasheet", "", p["x"], p["y"], 0, hide=True))
    else:
        (rx, ry, rj), (vx, vy, vj) = field_pos(sh, p)
        node.append(prop("Reference", p["ref"], rx, ry, fa, justify=rj))
        node.append(prop("Value", p["value"], vx, vy, fa, justify=vj, hide=p["extra"].get("hide_value", False)))
        node.append(prop("Footprint", p["fp"], p["x"], p["y"], 0, hide=True))
        node.append(prop("Datasheet", unq(find_prop(p["sym"], "Datasheet")), p["x"], p["y"], 0, hide=True))
        if p["lcsc"]:
            node.append(prop("LCSC Part #", p["lcsc"], p["x"], p["y"], 0, hide=True))
        for k, v in p["extra"].items():
            if k != "hide_value":
                node.append(prop(k, v, p["x"], p["y"], 0, hide=True))
    seen = []
    for n in p["pins"]:
        if n not in seen:
            seen.append(n)
            node.append(["pin", q(n), ["uuid", q(uid())]])
    node.append(["instances", ["project", q(PROJECT),
                               ["path", q(CUR["path"]), ["reference", q(p["ref"])], ["unit", "1"]]]])
    return node


def normalize(sh, margin=25.4):
    """Translate the whole sheet so its content starts at (margin, margin) (multiple of 1.27)."""
    xs, ys = [], []
    for ref in sh.order:
        p = sh.parts[ref]
        xs.append(p["x"]); ys.append(p["y"])
    for w in sh.wires:
        xs += [w[0], w[2]]; ys += [w[1], w[3]]
    for l in sh.labels + sh.hlabels:
        xs.append(l[1]); ys.append(l[2])
    for t_ in sh.texts:
        xs.append(t_[1]); ys.append(t_[2])
    dx = snap(margin - (min(xs) - 15))
    dy = snap(margin - (min(ys) - 15))
    for ref in sh.order:
        sh.parts[ref]["x"] += dx; sh.parts[ref]["y"] += dy
    sh.wires = [(r2(a + dx), r2(b + dy), r2(c + dx), r2(d + dy)) for a, b, c, d in sh.wires]
    sh.labels = [(n, r2(x + dx), r2(y + dy), a) for n, x, y, a in sh.labels]
    sh.hlabels = [(n, r2(x + dx), r2(y + dy), a) for n, x, y, a in sh.hlabels]
    sh.ncs = [(r2(x + dx), r2(y + dy)) for x, y in sh.ncs]
    sh.texts = [(s, x + dx, y + dy, sz, b) for s, x, y, sz, b in sh.texts]
    for ref in sh.order:                       # explicit field positions
        f = sh.parts[ref]["fields"]
        if isinstance(f, tuple):
            sh.parts[ref]["fields"] = tuple((a + dx, b + dy, j) for a, b, j in f)
    W = max(xs) + dx + 40
    H = max(ys) + dy + 40
    return "A2" if (W > 420 or H > 297) else "A3"


def write(sh, title_block, out, path, file_uuid):
    paper = normalize(sh)
    CUR["path"] = path
    finish(sh)
    o = ["kicad_sch", ["version", "20260101"], ["generator", q("eeschema")], ["generator_version", q("10.0")],
         ["uuid", q(file_uuid)], ["paper", q(paper)], title_block]
    libsyms = ["lib_symbols"]
    for lid in sh.lib_ids:
        s = copy.deepcopy(flat_symbol(lid))
        s[1] = q(lid)
        libsyms.append(s)
    o.append(libsyms)
    for (x, y) in sh.junctions:
        o.append(["junction", ["at", fmt(x), fmt(y)], ["diameter", "0"], ["color", "0", "0", "0", "0"], ["uuid", q(uid())]])
    for (x, y) in sh.ncs:
        o.append(["no_connect", ["at", fmt(x), fmt(y)], ["uuid", q(uid())]])
    for w in sh.wires:
        o.append(["wire", ["pts", ["xy", fmt(w[0]), fmt(w[1])], ["xy", fmt(w[2]), fmt(w[3])]],
                  ["stroke", ["width", "0"], ["type", "default"]], ["uuid", q(uid())]])
    for (name, x, y, ang) in sh.labels:
        just = {0: "left bottom", 90: "left bottom", 180: "right bottom", 270: "right bottom"}[ang]
        o.append(["label", q(name), ["at", fmt(x), fmt(y), str(ang)], ["fields_autoplaced", "yes"],
                  ["effects", ["font", ["size", "1.27", "1.27"]], ["justify"] + just.split()], ["uuid", q(uid())]])
    for (name, x, y, ang) in sh.hlabels:
        just = "left" if ang == 0 else "right"
        o.append(["hierarchical_label", q(name), ["shape", "bidirectional"], ["at", fmt(x), fmt(y), str(ang)],
                  ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", just]], ["uuid", q(uid())]])
    for (s, x, y, size, bold) in sh.texts:
        font = ["font", ["size", fmt(size), fmt(size)]]
        if bold:
            font += [["thickness", fmt(size * 0.2)], ["bold", "yes"]]
        o.append(["text", q(s), ["exclude_from_sim", "no"], ["at", fmt(x), fmt(y), "0"],
                  ["effects", font, ["justify", "left", "bottom"]], ["uuid", q(uid())]])
    for ref in sh.order:
        o.append(sym_instance(sh, sh.parts[ref]))
    o.append(["sheet_instances", ["path", q("/"), ["page", q("1")]]])
    o.append(["embedded_fonts", "no"])
    open(out, "w", encoding="utf-8").write(dump(o) + "\n")


def write_root(out, title_block, sheets, wires, junctions=()):
    """sheets: list of dict(name, file, uuid, x, y, w, h, page, pins=[(name, side 'L'|'R', y)])."""
    o = ["kicad_sch", ["version", "20260101"], ["generator", q("eeschema")], ["generator_version", q("10.0")],
         ["uuid", q(ROOT_UUID)], ["paper", q("A3")], title_block, ["lib_symbols"]]
    for (x1, y1, x2, y2) in wires:
        o.append(["wire", ["pts", ["xy", fmt(x1), fmt(y1)], ["xy", fmt(x2), fmt(y2)]],
                  ["stroke", ["width", "0"], ["type", "default"]], ["uuid", q(uid())]])
    for s in sheets:
        n = ["sheet", ["at", fmt(s["x"]), fmt(s["y"])], ["size", fmt(s["w"]), fmt(s["h"])],
             ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"],
             ["fields_autoplaced", "yes"], ["stroke", ["width", "0.1524"], ["type", "solid"]],
             ["fill", ["color", "0", "0", "0", "0"]], ["uuid", q(s["uuid"])],
             ["property", q("Sheetname"), q(s["name"]), ["at", fmt(s["x"]), fmt(s["y"] - 0.7), "0"],
              ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "bottom"]]],
             ["property", q("Sheetfile"), q(s["file"]), ["at", fmt(s["x"]), fmt(s["y"] + s["h"] + 0.7), "0"],
              ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "top"]]]]
        for (name, side, y) in s["pins"]:
            x = s["x"] if side == "L" else s["x"] + s["w"]
            n.append(["pin", q(name), "bidirectional", ["at", fmt(x), fmt(y), "180" if side == "L" else "0"],
                      ["uuid", q(uid())],
                      ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left" if side == "L" else "right"]]])
        n.append(["instances", ["project", q(PROJECT), ["path", q("/" + ROOT_UUID), ["page", q(str(s["page"]))]]]])
        o.append(n)
    o.append(["sheet_instances", ["path", q("/"), ["page", q("1")]]])
    o.append(["embedded_fonts", "no"])
    open(out, "w", encoding="utf-8").write(dump(o) + "\n")
