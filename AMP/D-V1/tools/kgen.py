"""Generator for the KiCad 10 schematic sheets of the stereo class-D amp.

Symbols / properties are taken from the old mono sheets (extract_old.py -> %TEMP%/rd/old.pkl), wiring is
drawn with real wires + power symbols; everything is verified afterwards against a netlist spec (verify.py).
"""
import math
import os
import pickle
import re
import sys
import uuid

sys.path.insert(0, os.path.dirname(__file__))
from sx import children, LP

LIB, OLD = pickle.load(open(os.path.join(os.environ["TEMP"], "rd", "old.pkl"), "rb"))
NS = uuid.UUID("6f1d3a52-9c1e-4e57-8d6b-2b7a54a1c001")
ROOT = "bbb107d7-73b4-4ccd-ba4d-46bff60354c3"
PROJECT = "D-V1"


def U(key):
    return str(uuid.uuid5(NS, key))


def N(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def snap(v):
    return round(round(v / 1.27) * 1.27, 4)


# ------------------------------------------------------------------ library pin tables
def lib_pins(lid):
    txt = LIB[lid]
    out = []
    for a, b in children(txt, txt.index(LP) + 1, len(txt) - 1):
        if txt.startswith(LP + "symbol", a):
            nm = re.match(r'.symbol "([^"]+)"', txt[a:b])[1]
            u = int(nm.rsplit("_", 2)[1])
            sub = txt[a:b]
            for x, y in children(sub, sub.index(LP) + 1, len(sub) - 1):
                if sub.startswith(LP + "pin", x):
                    p = sub[x:y]
                    at = re.search(r'at ([-\d.]+) ([-\d.]+) (\d+)', p)
                    num = re.search(r'number "([^"]*)"', p)[1]
                    nme = re.search(r'name "([^"]*)"', p)[1]
                    typ = re.match(r'.pin (\w+)', p)[1]
                    out.append(dict(unit=u, num=num, name=nme, type=typ, x=float(at[1]), y=float(at[2]), a=int(at[3])))
    return out


PINS = {k: lib_pins(k) for k in LIB}


def xform(x, y, rot, mirror=None):
    if mirror == "x":
        y = -y
    elif mirror == "y":
        x = -x
    r = math.radians(rot)
    xr = x * math.cos(r) - y * math.sin(r)
    yr = x * math.sin(r) + y * math.cos(r)
    return xr, yr


# ------------------------------------------------------------------ reference numbering
class Refs:
    def __init__(self):
        self.shared = {}
        self.chan = {}
        self.pwr = 0

    def sh(self, prefix):
        self.shared[prefix] = self.shared.get(prefix, 0) + 1
        return prefix + str(self.shared[prefix])

    def ch(self, prefix, n=2):
        self.chan[prefix] = self.chan.get(prefix, 0) + 1
        return [prefix + str(100 * (i + 1) + self.chan[prefix]) for i in range(n)]

    def pw(self, n=1):
        out = []
        for _ in range(n):
            self.pwr += 1
            out.append("#PWR%03d" % self.pwr)
        return out


REFS = Refs()


# ------------------------------------------------------------------ sheet
class Sym:
    def __init__(self, sheet, lid, refs, at, rot, unit, key, mirror=None):
        self.sheet, self.lid, self.refs, self.at, self.rot, self.unit, self.key = sheet, lid, refs, at, rot, unit, key
        self.mirror = mirror
        self.pinpos = {}
        for p in PINS[lid]:
            if p["unit"] in (0, unit):
                dx, dy = xform(p["x"], p["y"], rot, mirror)
                self.pinpos.setdefault(p["num"], (snap(at[0] + dx), snap(at[1] - dy)))

    def p(self, num):
        return self.pinpos[str(num)]


class Sheet:
    def __init__(self, fname, paper, paths, title=None):
        """paths: list of instance path strings ('/root/sheetuuid' ...)"""
        self.fname, self.paper, self.paths = fname, paper, paths
        self.items = []          # raw text blocks (after lib_symbols)
        self.syms = []
        self.wires = []          # list of ((x1,y1),(x2,y2))
        self._wset = set()
        self.libs = set()
        self.junctions = set()
        self.ncs = []
        self.keyed = {}
        self.cnt = 0
        self.sheets = []         # (sheet symbol info) for root

    def _u(self, what):
        self.cnt += 1
        return U("%s/%s/%d" % (self.fname, what, self.cnt))

    # ---- symbols
    def sym(self, lid, key, at, rot=0, unit=1, old=None, value=None, refs=None, fields=None, hide_ref=False,
            excl_sim=None, bom=None, board=None, ref_prefix=None, lab=None, nopins=False, hide_val=False,
            mirror=None):
        """place a symbol; `old` = ref of the old mono design to copy fields (Value/Footprint/LCSC/Sim.*) from."""
        n = len(self.paths)
        if refs is None and key and key in self.keyed:
            first = self.keyed[key][0] if isinstance(self.keyed[key], list) else self.keyed[key]
            refs = first.refs
        if refs is None:
            pre = ref_prefix or (OLD[old]["props"]["Reference"].rstrip("0123456789") if old else "X")
            refs = REFS.sh(pre) if n == 1 else REFS.ch(pre, n)
        if isinstance(refs, str):
            refs = [refs]
        s = Sym(self, lid, refs, (snap(at[0]), snap(at[1])), rot, unit, key, mirror)
        self.libs.add(lid)
        pr = {}
        o = OLD.get(old) if old else None
        if o:
            for k, v in o["props"].items():
                if k not in ("Reference",):
                    pr[k] = v
            if excl_sim is None:
                excl_sim = o["sim"]
            if bom is None:
                bom = o["bom"]
            if board is None:
                board = o["brd"]
        if fields:
            pr.update(fields)
        if value is not None:
            pr["Value"] = value
        pr.setdefault("Value", lid.split(":")[1])
        s.props = pr
        s.excl_sim = excl_sim or "no"
        s.bom = bom or "yes"
        s.board = board or "yes"
        s.hide_ref, s.hide_val, s.lab = hide_ref, hide_val, lab
        s.nopins = nopins
        if key:
            if key in self.keyed and not isinstance(self.keyed[key], list):
                self.keyed[key] = [self.keyed[key]]
            if key in self.keyed:
                self.keyed[key].append(s)
            else:
                self.keyed[key] = s
        self.syms.append(s)
        return s

    def power(self, name, at, rot=0):
        """power symbol with its pin exactly at `at`; GND points down, others up"""
        lid = "power:" + name
        refs = REFS.pw(len(self.paths))
        s = Sym(self, lid, refs, (snap(at[0]), snap(at[1])), rot, 1, None)
        self.libs.add(lid)
        s.props = {"Value": name, "Footprint": "", "Datasheet": "", "Description": ""}
        s.excl_sim, s.bom, s.board = "no", "no", "no"
        s.hide_ref, s.hide_val, s.lab = True, False, None
        s.nopins = False
        self.syms.append(s)
        return s

    def gnd(self, at):
        return self.power("GND", at)

    def flag(self, at):
        refs = REFS.pw(len(self.paths))
        s = Sym(self, "power:PWR_FLAG", refs, (snap(at[0]), snap(at[1])), 0, 0, None)
        self.libs.add("power:PWR_FLAG")
        s.props = {"Value": "PWR_FLAG", "Footprint": "", "Datasheet": "", "Description": ""}
        s.excl_sim, s.bom, s.board = "no", "no", "no"
        s.hide_ref, s.hide_val, s.lab = True, False, None
        s.nopins = False
        self.syms.append(s)
        return s

    # ---- wiring
    def wire(self, *pts):
        pts = [(snap(x), snap(y)) for x, y in pts]
        for a, b in zip(pts, pts[1:]):
            if a != b and (min(a, b), max(a, b)) not in self._wset:
                self._wset.add((min(a, b), max(a, b)))
                self.wires.append((a, b))

    def hv(self, a, b, mid=None):
        """Manhattan route a -> b, horizontal first (or via x=mid)"""
        if mid is not None:
            self.wire(a, (mid, a[1]), (mid, b[1]), b)
        else:
            self.wire(a, (b[0], a[1]), b)

    def vh(self, a, b, mid=None):
        if mid is not None:
            self.wire(a, (a[0], mid), (b[0], mid), b)
        else:
            self.wire(a, (a[0], b[1]), b)

    def label(self, name, at, rot=0, just="left bottom"):
        at = (snap(at[0]), snap(at[1]))
        self.items.append(
            '\t(label "%s"\n\t\t(at %s %s %d)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify %s)\n\t\t)\n\t\t(uuid "%s")\n\t)\n'
            % (name, N(at[0]), N(at[1]), rot, just, self._u("label" + name)))

    def hlabel(self, name, shape, at, rot):
        at = (snap(at[0]), snap(at[1]))
        just = "left" if rot == 0 else "right" if rot == 180 else "left"
        self.items.append(
            '\t(hierarchical_label "%s"\n\t\t(shape %s)\n\t\t(at %s %s %d)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify %s)\n\t\t)\n\t\t(uuid "%s")\n\t)\n'
            % (name, shape, N(at[0]), N(at[1]), rot, just, self._u("hl" + name)))

    def text(self, s, at, size=2.0, bold=False):
        self.items.append(
            '\t(text "%s"\n\t\t(exclude_from_sim no)\n\t\t(at %s %s 0)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size %s %s)%s\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)\n\t\t(uuid "%s")\n\t)\n'
            % (s, N(at[0]), N(at[1]), N(size), N(size), "\n\t\t\t\t(bold yes)" if bold else "", self._u("text")))

    def nc(self, at):
        self.ncs.append((snap(at[0]), snap(at[1])))

    def junction(self, at):
        self.junctions.add((snap(at[0]), snap(at[1])))

    # ---- sheet symbols (root)
    def sheet(self, name, fname, at, size, pins, page, uid=None, excl_sim=False):
        """pins: list of (name, type, side 'L'/'R', y_offset_from_top)"""
        x, y = snap(at[0]), snap(at[1])
        w, h = snap(size[0]), snap(size[1])
        uid = uid or U("sheet/" + name)
        t = '\t(sheet\n\t\t(at %s %s)\n\t\t(size %s %s)\n\t\t(exclude_from_sim %s)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n\t\t(dnp no)\n\t\t(fields_autoplaced yes)\n\t\t(stroke\n\t\t\t(width 0.1524)\n\t\t\t(type solid)\n\t\t)\n\t\t(fill\n\t\t\t(color 0 0 0 0)\n\t\t)\n\t\t(uuid "%s")\n' % (
            N(x), N(y), N(w), N(h), "yes" if excl_sim else "no", uid)
        t += '\t\t(property "Sheetname" "%s"\n\t\t\t(at %s %s 0)\n\t\t\t(show_name no)\n\t\t\t(do_not_autoplace no)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left bottom)\n\t\t\t)\n\t\t)\n' % (
            name, N(x), N(y - 0.7116))
        t += '\t\t(property "Sheetfile" "%s"\n\t\t\t(at %s %s 0)\n\t\t\t(show_name no)\n\t\t\t(do_not_autoplace no)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left top)\n\t\t\t)\n\t\t)\n' % (
            fname, N(x), N(y + h + 0.5846))
        ppos = {}
        for (pn, typ, side, dy) in pins:
            px = x if side == "L" else x + w
            py = snap(y + dy)
            ang = 180 if side == "L" else 0
            ppos[pn] = (snap(px), snap(py))
            t += '\t\t(pin "%s" %s\n\t\t\t(at %s %s %d)\n\t\t\t(uuid "%s")\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify %s)\n\t\t\t)\n\t\t)\n' % (
                pn, typ, N(px), N(py), ang, U("sheetpin/%s/%s" % (name, pn)), "left" if side == "L" else "right")
        t += '\t\t(instances\n\t\t\t(project "%s"\n\t\t\t\t(path "/%s"\n\t\t\t\t\t(page "%s")\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)\n' % (PROJECT, ROOT, page)
        self.items.append(t)
        return uid, ppos

    # ---- output
    def _auto_junctions(self):
        ends = {}
        for a, b in self.wires:
            for p in (a, b):
                ends[p] = ends.get(p, 0) + 1
        for s in self.syms:
            if s.lid.startswith("power:") and False:
                continue
            for p in s.pinpos.values():
                ends[p] = ends.get(p, 0) + 1
        out = set(self.junctions)
        for p, c in ends.items():
            if c >= 3:
                out.add(p)
        # wire endpoint / pin lying in the interior of another wire
        for p in ends:
            for a, b in self.wires:
                if p in (a, b):
                    continue
                if a[0] == b[0] == p[0] and min(a[1], b[1]) < p[1] < max(a[1], b[1]):
                    out.add(p)
                if a[1] == b[1] == p[1] and min(a[0], b[0]) < p[0] < max(a[0], b[0]):
                    out.add(p)
        return out

    def _symtext(self, s, idx_unit=None):
        x, y = s.at
        lid = s.lid
        mir = ('\t\t(mirror %s)\n' % s.mirror) if s.mirror else ''
        t = '\t(symbol\n\t\t(lib_id "%s")\n\t\t(at %s %s %d)\n%s\t\t(unit %d)\n\t\t(body_style 1)\n\t\t(exclude_from_sim %s)\n\t\t(in_bom %s)\n\t\t(on_board %s)\n\t\t(in_pos_files %s)\n\t\t(dnp no)\n\t\t(uuid "%s")\n' % (
            lid, N(x), N(y), s.rot, mir, max(s.unit, 1), s.excl_sim, s.bom, s.board, "yes" if s.board == "yes" else "no",
            U("%s/sym/%s/%s" % (self.fname, s.key or s.refs[0], s.unit)) if s.key else U("%s/pwr/%s" % (self.fname, s.refs[0])))
        horiz = s.rot in (90, 270)
        lab = s.lab
        ref = s.refs[0]
        props = dict(s.props)
        order = ["Reference", "Value", "Footprint", "Datasheet", "Description"] + [k for k in props if k not in (
            "Reference", "Value", "Footprint", "Datasheet", "Description")]
        props["Reference"] = ref
        props.setdefault("Footprint", "")
        props.setdefault("Datasheet", "")
        props.setdefault("Description", "")
        for k in order:
            v = props[k]
            hide = k not in ("Reference", "Value") or (k == "Reference" and s.hide_ref) or (k == "Value" and s.hide_val)
            if lid.startswith("power:") and k == "Value":
                hide = False
            if k == "Reference":
                if lab:
                    ax, ay, just = x + lab[0], y + lab[1], lab[4]
                elif horiz:
                    ax, ay, just = x, y - 2.5, "center"
                else:
                    ax, ay, just = x + 2.0, y - 1.3, "left"
            elif k == "Value":
                if lid.startswith("power:"):
                    ax, ay, just = x, (y + 3.8 if lid == "power:GND" else y - 3.8), "center"
                elif lab:
                    ax, ay, just = x + lab[2], y + lab[3], lab[4]
                elif horiz:
                    ax, ay, just = x, y + 3.2, "center"
                else:
                    ax, ay, just = x + 2.0, y + 1.3, "left"
            else:
                ax, ay, just = x, y, "left"
            jt = ("\n\t\t\t\t(justify %s)" % just) if (k in ("Reference", "Value") and just != "center") else ""
            t += '\t\t(property "%s" "%s"\n\t\t\t(at %s %s 0)\n%s\t\t\t(show_name no)\n\t\t\t(do_not_autoplace no)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)%s\n\t\t\t)\n\t\t)\n' % (
                k, v, N(ax), N(ay), "\t\t\t(hide yes)\n" if hide else "", jt.replace("\n\t\t\t\t", "\n\t\t\t\t", 1))
        if not s.nopins:
            seen = []
            for p in PINS[lid]:
                if p["unit"] in (0, s.unit) and p["num"] not in seen:
                    seen.append(p["num"])
                    t += '\t\t(pin "%s"\n\t\t\t(uuid "%s")\n\t\t)\n' % (p["num"], U("%s/pin/%s/%s/%s" % (self.fname, s.key or s.refs[0], s.unit, p["num"])))
        t += '\t\t(instances\n\t\t\t(project "%s"\n' % PROJECT
        for path, r in zip(self.paths, s.refs):
            t += '\t\t\t\t(path "%s"\n\t\t\t\t\t(reference "%s")\n\t\t\t\t\t(unit %d)\n\t\t\t\t)\n' % (path, r, max(s.unit, 1))
        t += '\t\t\t)\n\t\t)\n\t)\n'
        return t

    def save(self, path, uuid_sheet):
        out = '(kicad_sch\n\t(version 20260306)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n\t(uuid "%s")\n\t(paper "%s")\n\t(lib_symbols\n' % (uuid_sheet, self.paper)
        for lid in sorted(self.libs):
            out += "\t\t" + LIB[lid] + "\n"
        out += "\t)\n"
        for j in sorted(self._auto_junctions()):
            out += '\t(junction\n\t\t(at %s %s)\n\t\t(diameter 0)\n\t\t(color 0 0 0 0)\n\t\t(uuid "%s")\n\t)\n' % (N(j[0]), N(j[1]), U("%s/j/%s/%s" % (self.fname, j[0], j[1])))
        for p in self.ncs:
            out += '\t(no_connect\n\t\t(at %s %s)\n\t\t(uuid "%s")\n\t)\n' % (N(p[0]), N(p[1]), U("%s/nc/%s/%s" % (self.fname, p[0], p[1])))
        for i, (a, b) in enumerate(self.wires):
            out += '\t(wire\n\t\t(pts\n\t\t\t(xy %s %s) (xy %s %s)\n\t\t)\n\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n\t\t(uuid "%s")\n\t)\n' % (
                N(a[0]), N(a[1]), N(b[0]), N(b[1]), U("%s/w/%d" % (self.fname, i)))
        for it in self.items:
            out += it
        for s in self.syms:
            out += self._symtext(s)
        out += '\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n'
        open(path, "w", encoding="utf8", newline="").write(out.replace("\n", "\r\n"))
