"""Schematic writer for the PY32 cluster (grown from the Display43-V1 / WaterSensorV1 generator).

Parts with explicit coordinates, real wires, power symbols, labels; splits wires at pins and adds junctions.
Added here: hierarchical labels, sheet blocks with pins, and multi-instance sub-sheets (one file, N instance paths
with their own references).
"""
import copy, math, os, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, dump, find, find_all, q, unq

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.normpath(os.path.join(HERE, ".."))
STOCK = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"
LIBS = {"easyeda": os.path.join(TOP, "libs", "easyeda", "easyeda.kicad_sym"), "lcsc_imported": os.path.join(TOP, "libs", "lcsc", "symbols", "lcsc_imported.kicad_sym"), "LightningSensor": os.path.join(TOP, "libs", "LightningSensor.kicad_sym")}


def uid():
    return str(uuid.uuid4())


def r2(v):
    return round(v + 0.0, 3)


def fmt(v):
    s = ("%.4f" % r2(v)).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


# ---------------------------------------------------------------- library symbols
_lib_cache = {}


def lib_tree(lib):
    if lib not in _lib_cache:
        path = LIBS.get(lib) or os.path.join(STOCK, lib + ".kicad_sym")
        _lib_cache[lib] = {unq(s[1]): s for s in find_all(parse(open(path, encoding="utf-8").read())[0], "symbol")}
    return _lib_cache[lib]


def flat_symbol(lib_id):
    """Library symbol with `extends` resolved, renamed to lib_id's name."""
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


def pins_of(sym, unit=1):
    """{number: (x, y)} in symbol coordinates (Y up), unit 0/`unit`, body style 1."""
    out = {}
    for sub in find_all(sym, "symbol"):
        parts = unq(sub[1]).rsplit("_", 2)
        if len(parts) == 3 and parts[2] not in ("0", "1"):
            continue
        if len(parts) == 3 and parts[1] not in ("0", str(unit)):
            continue
        for pin in find_all(sub, "pin"):
            at = find(pin, "at")
            out[unq(find(pin, "number")[1])] = (float(at[1]), float(at[2]))
    return out


def pin_angles(sym, unit=1):
    """{number: angle} of each pin (direction from the connection point into the body, symbol coords)."""
    out = {}
    for sub in find_all(sym, "symbol"):
        parts = unq(sub[1]).rsplit("_", 2)
        if len(parts) == 3 and parts[2] not in ("0", "1"):
            continue
        if len(parts) == 3 and parts[1] not in ("0", str(unit)):
            continue
        for pin in find_all(sub, "pin"):
            out[unq(find(pin, "number")[1])] = int(float(find(pin, "at")[3]))
    return out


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


# ---------------------------------------------------------------- sheet model
class Sheet:
    """One schematic file.  `instances` = [(path, refmap)]: the sheet path(s) this file is used at and a function
    that turns the template reference into the reference for that instance."""

    def __init__(self, path, project, file_uuid, instances, paper="A3", title=""):
        self.path, self.project, self.file_uuid = path, project, file_uuid
        self.instances, self.paper, self.title = instances, paper, title
        self.parts, self.order, self.wires, self.labels, self.hlabels = {}, [], [], [], []
        self.ncs, self.texts, self.lib_ids, self.blocks = [], [], [], []
        self.npwr = self.nflg = 0

    # placement ---------------------------------------------------------
    def add(self, ref, lib_id, x, y, rot=0, mirror=None, value=None, fp="", lcsc="", fields="R", extra=None,
            dnp=False):
        real, unit = (ref.split("@") + ["1"])[:2] if "@" in ref else (ref, "1")
        unit = int(unit)
        sym = flat_symbol(lib_id)
        if lib_id not in self.lib_ids:
            self.lib_ids.append(lib_id)
        part = dict(ref=ref, lib_id=lib_id, x=x, y=y, rot=rot, mirror=mirror, sym=sym,
                    value=value if value is not None else unq(find_prop(sym, "Value")), fp=fp, lcsc=lcsc,
                    fields=fields, extra=extra or {}, dnp=dnp, pins=pins_of(sym, unit), real=real, unit=unit)
        if ref in self.parts:
            raise ValueError("duplicate ref " + ref)
        self.parts[ref] = part
        self.order.append(ref)
        return part

    def pin(self, ref, num):
        p = self.parts[ref]
        lx, ly = p["pins"][str(num)]
        return xform(p, lx, -ly)

    def pin_out(self, ref, num):
        """Unit vector pointing away from the body at this pin, sheet coordinates."""
        p = self.parts[ref]
        a = math.radians(pin_angles(p["sym"], p["unit"])[str(num)])
        ix, iy = round(math.cos(a)), -round(math.sin(a))          # into the body, screen sense
        x0, y0 = xform(p, 0, 0)
        x1, y1 = xform(p, ix, iy)
        return (round(x0 - x1), round(y0 - y1))

    def P(self, spec):
        if isinstance(spec, str):
            ref, num = spec.rsplit(".", 1)
            if ref in self.parts:
                return self.pin(ref, num)
            blk = next(b for b in self.blocks if b["name"] == ref)
            return blk["pins"][num]
        return spec

    def power(self, kind, at, rot=0, value=None):
        at = self.P(at)
        if kind == "FLAG":
            self.nflg += 1
            ref, lib_id = "#FLG%02d" % self.nflg, "power:PWR_FLAG"
        else:
            self.npwr += 1
            ref, lib_id = "#PWR%03d" % self.npwr, "power:" + kind
        self.add(ref, lib_id, at[0], at[1], rot=rot, fields="pwr", value=value)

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
        b = (r2(a[0] + dx), r2(a[1] + dy))
        self.wire(a, b)
        return b

    def label(self, name, at, angle=0):
        at = self.P(at)
        self.labels.append((name, r2(at[0]), r2(at[1]), angle))

    def lstub(self, spec, name, dx=0, dy=0):
        """Short wire from a pin, then a net label (text points away from the pin)."""
        end = self.stub(spec, dx, dy)
        ang = 0 if dx > 0 else 180 if dx < 0 else (90 if dy < 0 else 270)
        self.label(name, end, ang)
        return end

    def hlabel(self, name, at, angle=0, shape="bidirectional"):
        at = self.P(at)
        self.hlabels.append((name, r2(at[0]), r2(at[1]), angle, shape))

    def nc(self, spec):
        self.ncs.append(self.P(spec))

    def text(self, s, x, y, size=1.27, bold=False):
        self.texts.append((s, x, y, size, bold))

    def block(self, name, file, x, y, w, h, pins, page, sheet_uuid=None):
        """Sheet symbol.  pins = [(name, side 'L'|'R'|'T'|'B', offset from top/left)]."""
        pos = {}
        for (pn, side, off) in pins:
            pos[pn] = {"L": (x, y + off), "R": (x + w, y + off), "T": (x + off, y), "B": (x + off, y + h)}[side]
            pos[pn] = (r2(pos[pn][0]), r2(pos[pn][1]))
        b = dict(name=name, file=file, x=x, y=y, w=w, h=h, pins=pos, sides={p[0]: p[1] for p in pins},
                 page=page, uuid=sheet_uuid or uid())
        self.blocks.append(b)
        return b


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
    pinpts = set()
    for ref in sh.order:
        for n in sh.parts[ref]["pins"]:
            pinpts.add(sh.pin(ref, n))
    for b in sh.blocks:
        pinpts |= set(b["pins"].values())
    pts |= pinpts
    lblpts = {(l[1], l[2]) for l in sh.labels} | {(l[1], l[2]) for l in sh.hlabels}
    pts |= lblpts
    for w in sh.wires:
        pts.add((w[0], w[1]))
        pts.add((w[2], w[3]))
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
    for b in sh.blocks:
        for e in b["pins"].values():
            count[e] = count.get(e, 0) + 1
    sh.junctions = sorted(e for e, c in count.items() if c >= 3)
    for i, a in enumerate(wires):
        for b in wires[i + 1:]:
            if (a[0] == a[2]) != (b[0] == b[2]):
                v, h = (a, b) if a[0] == a[2] else (b, a)
                if min(h[0], h[2]) < v[0] < max(h[0], h[2]) and min(v[1], v[3]) < h[1] < max(v[1], v[3]):
                    print("  note: wires cross at", (v[0], h[1]))
    for e, c in count.items():
        if c == 1 and e not in lblpts and e not in pinpts:
            print("  WARNING: dangling wire end at", e)


# ---------------------------------------------------------------- writer
def eff(justify=None, hide=False, size=1.27):
    e = ["effects", ["font", ["size", fmt(size), fmt(size)]]]
    if justify:
        e.append(["justify"] + justify.split())
    if hide:
        e.append(["hide", "yes"])
    return e


def prop(key, val, x, y, angle=0, hide=False, justify=None):
    return ["property", q(key), q(val), ["at", fmt(x), fmt(y), str(angle)], eff(justify, hide)]


def field_pos(sh, p):
    x, y = p["x"], p["y"]
    pins = [sh.pin(p["ref"], n) for n in p["pins"]]
    xs = [a for a, _ in pins] + [x]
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


def sym_instance(sh, p):
    node = ["symbol", ["lib_id", q(p["lib_id"])], ["at", fmt(p["x"]), fmt(p["y"]), str(p["rot"])]]
    if p["mirror"]:
        node.append(["mirror", p["mirror"]])
    is_pwr = p["fields"] == "pwr"
    node += [["unit", str(p["unit"])], ["exclude_from_sim", "no"], ["in_bom", "no" if is_pwr else "yes"],
             ["on_board", "no" if is_pwr else "yes"], ["dnp", "yes" if p["dnp"] else "no"], ["uuid", q(uid())]]
    fa = (360 - p["rot"]) % 180 if p["rot"] in (90, 270) else 0
    ref0 = sh.instances[0][1](p["real"])
    if is_pwr:
        up = p["lib_id"].startswith("power:GND") or p["rot"] == 180
        vx, vy = p["x"], p["y"] + (3.81 if up else -3.556)
        if p["rot"] == 90:
            vx, vy = p["x"] + 4.5, p["y"]
        elif p["rot"] == 270:
            vx, vy = p["x"] - 4.5, p["y"]
        node.append(prop("Reference", ref0, p["x"], p["y"], 0, hide=True))
        node.append(prop("Value", p["value"], vx, vy, fa))
        node.append(prop("Footprint", "", p["x"], p["y"], 0, hide=True))
        node.append(prop("Datasheet", "", p["x"], p["y"], 0, hide=True))
    else:
        (rx, ry, rj), (vx, vy, vj) = field_pos(sh, p)
        node.append(prop("Reference", ref0, rx, ry, fa, justify=rj))
        node.append(prop("Value", p["value"], vx, vy, fa, justify=vj, hide=p["extra"].get("hide_value", False)))
        node.append(prop("Footprint", p["fp"], p["x"], p["y"], 0, hide=True))
        node.append(prop("Datasheet", unq(find_prop(p["sym"], "Datasheet")), p["x"], p["y"], 0, hide=True))
        if p["lcsc"]:
            node.append(prop("LCSC", p["lcsc"], p["x"], p["y"], 0, hide=True))
        for k, v in p["extra"].items():
            if k != "hide_value":
                node.append(prop(k, v, p["x"], p["y"], 0, hide=True))
    seen = []
    for n in p["pins"]:
        if n not in seen:
            seen.append(n)
            node.append(["pin", q(n), ["uuid", q(uid())]])
    proj = ["project", q(sh.project)]
    for path, refmap in sh.instances:
        proj.append(["path", q(path), ["reference", q(refmap(p["real"]))], ["unit", str(p["unit"])]])
    node.append(["instances", proj])
    return node


PIN_FX = {"L": ("180", "left"), "R": ("0", "right"), "T": ("90", "right"), "B": ("270", "left")}


def sheet_block(sh, b):
    node = ["sheet", ["at", fmt(b["x"]), fmt(b["y"])], ["size", fmt(b["w"]), fmt(b["h"])],
            ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"],
            ["fields_autoplaced", "yes"],
            ["stroke", ["width", "0.1524"], ["type", "solid"]], ["fill", ["color", "0", "0", "0", "0.0000"]],
            ["uuid", q(b["uuid"])],
            ["property", q("Sheetname"), q(b["name"]), ["at", fmt(b["x"]), fmt(b["y"] - 0.7116), "0"],
             eff("left bottom")],
            ["property", q("Sheetfile"), q(b["file"]), ["at", fmt(b["x"]), fmt(b["y"] + b["h"] + 0.5884), "0"],
             eff("left top", hide=True)]]
    for pn, (x, y) in b["pins"].items():
        ang, just = PIN_FX[b["sides"][pn]]
        node.append(["pin", q(pn), "bidirectional", ["at", fmt(x), fmt(y), ang], ["uuid", q(uid())], eff(just)])
    node.append(["instances", ["project", q(sh.project), ["path", q(sh.instances[0][0]), ["page", q(b["page"])]]]])
    return node


def body_nodes(sh):
    """Nodes (junctions, no-connects, wires, labels, texts, symbols, sheets) for a finished Sheet."""
    out = []
    for (x, y) in sh.junctions:
        out.append(["junction", ["at", fmt(x), fmt(y)], ["diameter", "0"], ["color", "0", "0", "0", "0"],
                    ["uuid", q(uid())]])
    for (x, y) in sh.ncs:
        out.append(["no_connect", ["at", fmt(x), fmt(y)], ["uuid", q(uid())]])
    for w in sh.wires:
        out.append(["wire", ["pts", ["xy", fmt(w[0]), fmt(w[1])], ["xy", fmt(w[2]), fmt(w[3])]],
                    ["stroke", ["width", "0"], ["type", "default"]], ["uuid", q(uid())]])
    for (name, x, y, ang) in sh.labels:
        just = "left bottom" if ang in (0, 90) else "right bottom"
        out.append(["label", q(name), ["at", fmt(x), fmt(y), str(ang)], ["fields_autoplaced", "yes"],
                    eff(just), ["uuid", q(uid())]])
    for (name, x, y, ang, shape) in sh.hlabels:
        just = "left" if ang in (0, 90) else "right"
        out.append(["hierarchical_label", q(name), ["shape", shape], ["at", fmt(x), fmt(y), str(ang)],
                    ["fields_autoplaced", "yes"], eff(just), ["uuid", q(uid())]])
    for (s, x, y, size, bold) in sh.texts:
        font = ["font", ["size", fmt(size), fmt(size)]]
        if bold:
            font += [["thickness", fmt(size * 0.2)], ["bold", "yes"]]
        out.append(["text", q(s), ["exclude_from_sim", "no"], ["at", fmt(x), fmt(y), "0"],
                    ["effects", font, ["justify", "left", "bottom"]], ["uuid", q(uid())]])
    for ref in sh.order:
        out.append(sym_instance(sh, sh.parts[ref]))
    for b in sh.blocks:
        out.append(sheet_block(sh, b))
    return out


def lib_nodes(sh):
    out = []
    for lid in sh.lib_ids:
        s = copy.deepcopy(flat_symbol(lid))
        s[1] = q(lid)
        out.append(s)
    return out


def write(sh):
    finish(sh)
    out = ["kicad_sch", ["version", "20260306"], ["generator", q("eeschema")], ["generator_version", q("10.0")],
           ["uuid", q(sh.file_uuid)], ["paper", q(sh.paper)], ["title_block", ["title", q(sh.title)]]]
    out.append(["lib_symbols"] + lib_nodes(sh))
    out += body_nodes(sh)
    out.append(["sheet_instances", ["path", q("/"), ["page", q("1")]]])
    out.append(["embedded_fonts", "no"])
    open(sh.path, "w", encoding="utf-8").write(dump(out) + "\n")
