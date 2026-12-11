"""Schematic engine for LightningRound (adapted from WaterSensorV1/tools/gen_sch.py).

Parts are placed by hand, wires are real, power uses power symbols directly on the pin, sheets are
hierarchical (sheet pins wired on the root page).  Wires are split wherever a pin/label/other wire end
lands on them and junctions are added where 3+ connections meet.
"""
import copy, math, os, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, dump, find, find_all, q, unq

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
STOCK = "C:/Program Files/KiCad/10.0/share/kicad/symbols"
LIBS = {"LightningWeather": os.path.join(PRJ, "lib", "LightningWeather.kicad_sym")}
PROJECT = "LightningWeather"
ROOT_UUID = "8f3a1d77-52c4-4e0b-9b6e-4c1a7d2e9f10"
VERSION = "20260306"


def uid():
    return str(uuid.uuid4())


def r2(v):
    return round(v + 0.0, 3)


def fmt(v):
    s = ("%.4f" % r2(v)).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


_lib_cache = {}


def lib_tree(lib):
    if lib not in _lib_cache:
        path = LIBS.get(lib) or os.path.join(STOCK, lib + ".kicad_sym")
        _lib_cache[lib] = {unq(s[1]): s for s in find_all(parse(open(path, encoding="utf-8").read())[0], "symbol")}
    return _lib_cache[lib]


def flat_symbol(lib_id):
    lib, name = lib_id.split(":")
    syms = lib_tree(lib)
    sym = copy.deepcopy(syms[name])
    ext = find(sym, "extends")
    if ext:
        pname = unq(ext[1])
        base = copy.deepcopy(flat_symbol(lib + ":" + pname))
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


def pin_names(sym):
    out = {}
    for sub in find_all(sym, "symbol"):
        for pin in find_all(sub, "pin"):
            out[unq(find(pin, "number")[1])] = unq(find(pin, "name")[1])
    return out


def find_prop(sym, key):
    for p in find_all(sym, "property"):
        if unq(p[1]) == key:
            return p[2]
    return '""'


def xform(p, sx, sy):
    a = math.radians(p["rot"])
    c, s = round(math.cos(a)), round(math.sin(a))
    x = sx * c + sy * s
    y = -sx * s + sy * c
    if p["mirror"] == "x":
        y = -y
    elif p["mirror"] == "y":
        x = -x
    return (r2(p["x"] + x), r2(p["y"] + y))


_CNT = {"pwr": 0, "flg": 0}


class Sheet:
    def __init__(self, name, file, page, paper="A3", title=""):
        self.name, self.file, self.page, self.paper, self.title = name, file, page, paper, title
        self.uuid = uid()
        self.parts, self.order = {}, []
        self.wires, self.labels, self.hlabels, self.ncs, self.texts = [], [], [], [], []
        self.lib_ids = []
        self.npwr = self.nflg = 0

    def add(self, ref, lib_id, x, y, rot=0, mirror=None, value=None, fp="", lcsc="", fields="R", extra=None,
            dnp=False):
        sym = flat_symbol(lib_id)
        if lib_id not in self.lib_ids:
            self.lib_ids.append(lib_id)
        if not fp and not ref.startswith("#"):
            fp = unq(find_prop(sym, "Footprint"))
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
        return spec

    def power(self, kind, at, rot=0):
        at = self.P(at)
        lib_id = ("LightningWeather:" + kind) if kind == "VBAT" else "power:" + kind
        if kind == "PWR_FLAG":
            _CNT["flg"] += 1
            ref = "#FLG%02d" % _CNT["flg"]
        else:
            _CNT["pwr"] += 1
            ref = "#PWR%03d" % _CNT["pwr"]
        self.add(ref, lib_id, at[0], at[1], rot=rot, fields="pwr")

    def wire(self, *pts):
        pts = [self.P(p) for p in pts]
        for a, b in zip(pts, pts[1:]):
            if abs(a[0] - b[0]) > 1e-6 and abs(a[1] - b[1]) > 1e-6:
                raise ValueError("%s: diagonal wire %s -> %s" % (self.name, a, b))
            if a != b:
                self.wires.append((r2(a[0]), r2(a[1]), r2(b[0]), r2(b[1])))
        return pts[-1]

    def stub(self, spec, dx, dy):
        a = self.P(spec)
        b = (r2(a[0] + dx), r2(a[1] + dy))
        self.wire(a, b)
        return b

    def label(self, name, at, angle=0):
        at = self.P(at)
        self.labels.append((name, r2(at[0]), r2(at[1]), angle))

    def hlabel(self, name, at, angle, shape):
        at = self.P(at)
        self.hlabels.append((name, r2(at[0]), r2(at[1]), angle, shape))

    def nc(self, spec):
        self.ncs.append(self.P(spec))

    def text(self, s, x, y, size=1.27, bold=False):
        self.texts.append((s, x, y, size, bold))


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
        for n in sh.parts[ref]["pins"]:
            pts.add(sh.pin(ref, n))
    for l in sh.labels:
        pts.add((l[1], l[2]))
    for l in sh.hlabels:
        pts.add((l[1], l[2]))
    for w in sh.wires:
        pts.add((w[0], w[1]))
        pts.add((w[2], w[3]))
    wires = list(dict.fromkeys(sh.wires))
    changed = True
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
    count = {}
    for w in wires:
        for e in ((w[0], w[1]), (w[2], w[3])):
            count[e] = count.get(e, 0) + 1
    for ref in sh.order:
        seen = set()
        for n in sh.parts[ref]["pins"]:
            e = sh.pin(ref, n)
            if e in seen:
                continue
            seen.add(e)
            count[e] = count.get(e, 0) + 1
    for l in sh.labels:
        count[(l[1], l[2])] = count.get((l[1], l[2]), 0) + 1
    for l in sh.hlabels:
        count[(l[1], l[2])] = count.get((l[1], l[2]), 0) + 1
    sh.junctions = sorted(e for e, c in count.items() if c >= 3)
    ends = {(l[1], l[2]) for l in sh.labels} | {(l[1], l[2]) for l in sh.hlabels}
    pinpts = {sh.pin(r, n) for r in sh.order for n in sh.parts[r]["pins"]}
    for e, c in count.items():
        if c == 1 and e not in ends and e not in pinpts:
            print("  WARNING %s: dangling wire end at %s" % (sh.name, e))


def prop(key, val, x, y, angle=0, hide=False, justify=None):
    eff = ["effects", ["font", ["size", "1.27", "1.27"]]]
    if justify:
        eff.append(["justify"] + justify.split())
    if hide:
        eff.append(["hide", "yes"])
    return ["property", q(key), q(val), ["at", fmt(x), fmt(y), str(angle)], eff]


def field_pos(sh, p):
    x, y = p["x"], p["y"]
    pins = [sh.pin(p["ref"], n) for n in p["pins"]]
    ys = [b for _, b in pins] + [y]
    mode = p["fields"]
    if isinstance(mode, tuple):
        return mode
    if mode == "R":
        return ((x + 2.54, y - 1.27, "left"), (x + 2.54, y + 1.27, "left"))
    if mode == "L":
        return ((x - 2.54, y - 1.27, "right"), (x - 2.54, y + 1.27, "right"))
    if mode == "T":
        return ((x, y - 3.81, None), (x, y - 1.905, None))
    if mode == "B":
        return ((x, y + 2.54, None), (x, y + 4.445, None))
    if mode == "IC":
        return ((x, min(ys) - 2.54, None), (x, max(ys) + 2.54, None))
    raise ValueError(mode)


def sym_instance(sh, p, inst_path):
    at = ["at", fmt(p["x"]), fmt(p["y"]), str(p["rot"])]
    node = ["symbol", ["lib_id", q(p["lib_id"])], at]
    if p["mirror"]:
        node.append(["mirror", p["mirror"]])
    is_pwr = p["fields"] == "pwr"
    node += [["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", "no" if is_pwr else "yes"],
             ["on_board", "no" if is_pwr else "yes"], ["dnp", "yes" if p["dnp"] else "no"], ["uuid", q(uid())]]
    fa = (360 - p["rot"]) % 180 if p["rot"] in (90, 270) else 0
    if is_pwr:
        up = p["lib_id"] == "power:GND"
        node.append(prop("Reference", p["ref"], p["x"], p["y"], 0, hide=True))
        vy = p["y"] + (3.81 if up else -3.556)
        if p["rot"] == 180:
            vy = p["y"] + (-3.81 if up else 3.556)
        vx = p["x"]
        if p["rot"] == 90:
            vx, vy = p["x"] + 4.5, p["y"]
        elif p["rot"] == 270:
            vx, vy = p["x"] - 4.5, p["y"]
        node.append(prop("Value", p["value"], vx, vy, fa))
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
                               ["path", q(inst_path), ["reference", q(p["ref"])], ["unit", "1"]]]])
    return node


def write_sheet(sh, tag=None):
    finish(sh)
    inst_path = "/" + ROOT_UUID + "/" + sh.uuid
    out = ["kicad_sch", ["version", VERSION], ["generator", q("eeschema")], ["generator_version", q("10.0")],
           ["uuid", q(uid())], ["paper", q(sh.paper)], ["title_block", ["title", q(sh.title)]]]
    libsyms = ["lib_symbols"]
    for lid in sh.lib_ids:
        s = copy.deepcopy(flat_symbol(lid))
        s[1] = q(lid)
        libsyms.append(s)
    out.append(libsyms)
    for (x, y) in sh.junctions:
        out.append(["junction", ["at", fmt(x), fmt(y)], ["diameter", "0"], ["color", "0", "0", "0", "0"],
                    ["uuid", q(uid())]])
    for (x, y) in sh.ncs:
        out.append(["no_connect", ["at", fmt(x), fmt(y)], ["uuid", q(uid())]])
    for w in sh.wires:
        out.append(["wire", ["pts", ["xy", fmt(w[0]), fmt(w[1])], ["xy", fmt(w[2]), fmt(w[3])]],
                    ["stroke", ["width", "0"], ["type", "default"]], ["uuid", q(uid())]])
    for (name, x, y, ang) in sh.labels:
        just = {0: "left bottom", 90: "left bottom", 180: "right bottom", 270: "right bottom"}[ang]
        out.append(["label", q(name), ["at", fmt(x), fmt(y), str(ang)], ["fields_autoplaced", "yes"],
                    ["effects", ["font", ["size", "1.27", "1.27"]], ["justify"] + just.split()], ["uuid", q(uid())]])
    for (name, x, y, ang, shape) in sh.hlabels:
        just = "right" if ang in (180, 270) else "left"
        out.append(["hierarchical_label", q(name), ["shape", shape], ["at", fmt(x), fmt(y), str(ang)],
                    ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", just]], ["uuid", q(uid())]])
    for (s, x, y, size, bold) in sh.texts:
        font = ["font", ["size", fmt(size), fmt(size)]]
        if bold:
            font += [["thickness", fmt(size * 0.2)], ["bold", "yes"]]
        out.append(["text", q(s), ["exclude_from_sim", "no"], ["at", fmt(x), fmt(y), "0"],
                    ["effects", font, ["justify", "left", "bottom"]], ["uuid", q(uid())]])
    for ref in sh.order:
        out.append(sym_instance(sh, sh.parts[ref], inst_path))
    out.append(["embedded_fonts", "no"])
    open(os.path.join(PRJ, sh.file), "w", encoding="utf-8").write(dump(out) + "\n")


class Block:
    """Sheet symbol on the root page. pins: list of (name, side 'L'/'R', shape)."""

    def __init__(self, sheet, x, y, w, pins, pitch=2.54):
        self.sheet, self.x, self.y, self.w, self.pitch = sheet, x, y, w, pitch
        self.pins = pins
        left = [p for p in pins if p[1] == "L"]
        right = [p for p in pins if p[1] == "R"]
        n = max(len(left), len(right), 1)
        self.h = r2((n + 1) * pitch)
        self.pos = {}
        for i, p in enumerate(left):
            self.pos[p[0]] = (x, r2(y + (i + 1) * pitch), 180)
        for i, p in enumerate(right):
            self.pos[p[0]] = (r2(x + w), r2(y + (i + 1) * pitch), 0)

    def pt(self, name):
        a = self.pos[name]
        return (a[0], a[1])


def write_root(blocks, wires, texts, title, junctions=()):
    out = ["kicad_sch", ["version", VERSION], ["generator", q("eeschema")], ["generator_version", q("10.0")],
           ["uuid", q(ROOT_UUID)], ["paper", q("A3")], ["title_block", ["title", q(title)]], ["lib_symbols"]]
    for w in wires:
        out.append(["wire", ["pts", ["xy", fmt(w[0]), fmt(w[1])], ["xy", fmt(w[2]), fmt(w[3])]],
                    ["stroke", ["width", "0"], ["type", "default"]], ["uuid", q(uid())]])
    for (x, y) in junctions:
        out.append(["junction", ["at", fmt(x), fmt(y)], ["diameter", "0"], ["color", "0", "0", "0", "0"],
                    ["uuid", q(uid())]])
    for (s, x, y, size, bold) in texts:
        font = ["font", ["size", fmt(size), fmt(size)]]
        if bold:
            font += [["thickness", fmt(size * 0.2)], ["bold", "yes"]]
        out.append(["text", q(s), ["exclude_from_sim", "no"], ["at", fmt(x), fmt(y), "0"],
                    ["effects", font, ["justify", "left", "bottom"]], ["uuid", q(uid())]])
    for b in blocks:
        sh = b.sheet
        node = ["sheet", ["at", fmt(b.x), fmt(b.y)], ["size", fmt(b.w), fmt(b.h)], ["exclude_from_sim", "no"],
                ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"],
                ["stroke", ["width", "0.1524"], ["type", "solid"]], ["fill", ["color", "0", "0", "0", "0"]],
                ["uuid", q(sh.uuid)],
                ["property", q("Sheetname"), q(sh.name), ["at", fmt(b.x), fmt(b.y - 1.27), "0"],
                 ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "bottom"]]],
                ["property", q("Sheetfile"), q(sh.file), ["at", fmt(b.x), fmt(b.y + b.h + 1.27), "0"],
                 ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "top"]]]]
        for name, side, shape in b.pins:
            x, y, ang = b.pos[name]
            node.append(["pin", q(name), shape, ["at", fmt(x), fmt(y), str(ang)], ["uuid", q(uid())],
                         ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "right" if side == "L" else "left"]]])
        node.append(["instances", ["project", q(PROJECT), ["path", q("/" + ROOT_UUID), ["page", q(str(sh.page))]]]])
        out.append(node)
    out.append(["sheet_instances", ["path", q("/"), ["page", q("1")]]])
    out.append(["embedded_fonts", "no"])
    open(os.path.join(PRJ, "LightningWeather.kicad_sch"), "w", encoding="utf-8").write(dump(out) + "\n")
