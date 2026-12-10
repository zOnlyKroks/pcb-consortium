"""Edit the user-drawn root sheet in place: bug fixes, protection, decoupling, digital bus, sheet blocks."""
import re, shutil, sys, os
from common import *

ROOT = os.path.join(TOP, "LightningSensor.kicad_sch")
BAK = os.path.join(TOP, "tools", "root_backup_before_edit.kicad_sch")
if not os.path.exists(BAK):
    shutil.copy(ROOT, BAK)
tree = parse(open(BAK, encoding="utf-8").read())[0]        # always edit from the pristine backup


# ------------------------------------------------------------------ helpers on the parsed tree
def prop_val(sym, key):
    for p in find_all(sym, "property"):
        if unq(p[1]) == key:
            return unq(p[2])


def sym_by_ref(ref):
    for c in tree:
        if isinstance(c, list) and c[0] == "symbol" and prop_val(c, "Reference") == ref:
            return c
    raise KeyError(ref)


def shift_sym(sym, dx, dy):
    at = find(sym, "at")
    at[1], at[2] = fmt(float(at[1]) + dx), fmt(float(at[2]) + dy)
    for p in find_all(sym, "property"):
        a = find(p, "at")
        a[1], a[2] = fmt(float(a[1]) + dx), fmt(float(a[2]) + dy)


def set_prop(sym, key, val):
    for p in find_all(sym, "property"):
        if unq(p[1]) == key:
            p[2] = q(val)
            return
    # clone the LCSC-style hidden property
    base = next(p for p in find_all(sym, "property") if unq(p[1]) == "Footprint")
    n = copy.deepcopy(base)
    n[1], n[2] = q(key), q(val)
    idx = max(i for i, c in enumerate(sym) if isinstance(c, list) and c[0] == "property")
    sym.insert(idx + 1, n)


def remove_where(pred):
    keep = [c for c in tree if not (isinstance(c, list) and pred(c))]
    n = len(tree) - len(keep)
    tree[:] = keep
    return n


def wire_uuid(c):
    return unq(find(c, "uuid")[1])


def drop_wires(prefixes):
    n = remove_where(lambda c: c[0] == "wire" and any(wire_uuid(c).startswith(p) for p in prefixes))
    assert n == len(prefixes), (n, prefixes)


def drop_junction(x, y):
    n = remove_where(lambda c: c[0] == "junction" and abs(float(find(c, "at")[1]) - x) < .01 and abs(float(find(c, "at")[2]) - y) < .01)
    assert n == 1, (x, y)


def drop_sym(ref):
    n = remove_where(lambda c: c[0] == "symbol" and prop_val(c, "Reference") == ref)
    assert n == 1, ref


def move_label(name, x, y, dy):
    for c in tree:
        if isinstance(c, list) and c[0] == "label" and unq(c[1]) == name:
            at = find(c, "at")
            if abs(float(at[1]) - x) < .01 and abs(float(at[2]) - y) < .01:
                at[2] = fmt(y + dy)
                return
    raise KeyError(name)


def swap_lib(sym, lib_id, value=None):
    find(sym, "lib_id")[1] = q(lib_id)
    if value is not None:
        set_prop(sym, "Value", value)


# ------------------------------------------------------------------ new content goes into sh2
def pwrmap(ref):
    m = re.match(r"^(#PWR|#FLG)(\d+)$", ref)
    return "%s%03d" % (m.group(1), int(m.group(2)) + 36) if m else ref


sh2 = Sheet(ROOT, PROJECT, ROOT_UUID, [("/" + ROOT_UUID, pwrmap)], paper="A3", title="")

# ---- 1. delete the off-page leftovers (J1, R1, D1, R2 + their wires/power symbols)
for r in ("J1", "R1", "D1", "R2", "#PWR01", "#PWR02", "#PWR03"):
    drop_sym(r)
drop_wires(["4ba3ab5d", "a540d742", "fd0bf223"])
drop_junction(-92.71, -12.7)

# ---- 2. E-field front end: Q1 (J309) with D/S the right way round, gate clamp, gate stopper
q1 = sym_by_ref("Q1")
q1.insert(q1.index(find(q1, "at")) + 1, ["mirror", "x"])      # pin 1 (D) up to +5VA, pin 2 (S) down to R5/C1
set_prop(q1, "Value", "MMBFJ309LT1G")
set_prop(q1, "LCSC", "C58012")
set_prop(q1, "Description", "MMBFJ309LT1G N-JFET (Idss 12-30 mA, Vgs(off) -1..-4 V)")
r4 = sym_by_ref("R4")
set_prop(r4, "Value", "10k")
set_prop(r4, "LCSC", "C25804")
set_prop(r4, "Footprint", R0603)
# D2: SMAJ6.0A (nF) -> BAV199 pair clamping the gate to +-5VA
drop_sym("D2")
drop_sym("#PWR06")
drop_junction(31.75, 86.36)
sh2.add("D2", "Diode:BAV99", 31.75, 86.36, 90, value="BAV199", fp="Package_TO_SOT_SMD:SOT-23", lcsc="C25836737", fields="L")
rail(sh2, "+5VA", (31.75, 78.74), "U")
rail(sh2, "-5VA", (31.75, 93.98), "D")
sh2.wire((36.83, 86.36), (36.83, 86.36))

# 10 pF across R7: U1 rolls off at ~320 kHz (keeps LW/MW carriers out of SK1)
sh2.add("C27", "Device:C_Small", 154.94, 96.52, 0, value="10pF", fp=C0603, lcsc="C32949", fields="R")
sh2.wire((154.94, 99.06), (149.86, 99.06))

# ---- 3. 12 V input: J3 -> PTC -> SS34 -> +12V with TVS and bulk; A1205S supply fixes
j3 = sym_by_ref("J3")
shift_sym(j3, 0, 20.32)                                        # pins now at y 55.88 / 60.96
drop_wires(["c73ee604", "c85e2a5f", "c88d3010", "5bc60163"])
drop_junction(25.4, 40.64)
sh2.power("GND", (21.59, 60.96), rot=90)
sh2.add("F1", "Device:Polyfuse_Small", 30.48, 55.88, 90, value="1A PTC", fp="Fuse:Fuse_1206_3216Metric", lcsc="C7542956", fields="T")
sh2.add("D3", "Diode:SS34", 41.91, 55.88, 180, value="SS34", fp="Diode_SMD:D_SMA", lcsc="C8678", fields="T")
sh2.wire((21.59, 55.88), "F1.1")
sh2.wire("F1.2", "D3.2")
sh2.wire("D3.1", (63.5, 55.88))
sh2.add("D4", "Diode:SMAJ15A", 55.88, 59.69, 90, value="SMAJ15A", fp="Diode_SMD:D_SMA", lcsc="C19077535", fields="R")
sh2.power("GND", "D4.1", rot=0)
vcap(sh2, "C10", "10uF 25V", 60.96, 55.88, top=None)
sh2.power("FLAG", (63.5, 55.88))
rail(sh2, "+12V", (66.04, 55.88), "R")
sh2.wire((63.5, 55.88), (66.04, 55.88))
sh2.text("12 V in: use a regulated adapter (A1205S input max 13.2 V)", 8, 70, 1.0)
# U6 input
sh2.wire((29.21, 35.56), (26.67, 35.56))
rail(sh2, "+12V", (26.67, 35.56), "L")
C(sh2, "C11", "10uF 25V", 26.67, 38.1)
sh2.wire((25.4, 40.64), (29.21, 40.64))
sh2.power("GND", (46.99, 38.1), rot=90)                       # 0V pin
sh2.power("FLAG", (25.4, 40.64))
# U6 outputs: C, ferrite bead, C
sh2.wire((46.99, 35.56), (54.61, 35.56))
sh2.add("FB1", "Device:FerriteBead_Small", 57.15, 35.56, 90, value="600R@100M", fp=R0603, lcsc="C41384097", fields="T")
sh2.wire((59.69, 35.56), (67.31, 35.56))
sh2.add("C12", "Device:C_Small", 50.8, 33.02, 180, value="10uF", fp=C0805, lcsc="C45783", fields="R")
sh2.power("GND", (50.8, 30.48), rot=180)
sh2.add("C14", "Device:C_Small", 62.23, 33.02, 180, value="10uF", fp=C0805, lcsc="C45783", fields="R")
sh2.power("GND", (62.23, 30.48), rot=180)
sh2.wire((46.99, 40.64), (54.61, 40.64))
sh2.add("FB2", "Device:FerriteBead_Small", 57.15, 40.64, 90, value="600R@100M", fp=R0603, lcsc="C41384097", fields="T")
sh2.wire((59.69, 40.64), (67.31, 40.64))
sh2.add("C13", "Device:C_Small", 50.8, 43.18, 0, value="10uF", fp=C0805, lcsc="C45783", fields="R")
sh2.power("GND", (50.8, 45.72), rot=0)
sh2.add("C15", "Device:C_Small", 62.23, 43.18, 0, value="10uF", fp=C0805, lcsc="C45783", fields="R")
sh2.power("GND", (62.23, 45.72), rot=0)
sh2.power("FLAG", (67.31, 35.56))
sh2.power("FLAG", (67.31, 40.64))

# ---- 4. ADC section is replaced: delete the user's ADS127L11 / ADR4540 / VCM cluster (region below the E chain)
def inside(x, y):
    return 20 <= x <= 160 and 116 <= y <= 176


def pts_of(c):
    k = c[0]
    if k == "wire":
        return [(float(p[1]), float(p[2])) for p in find(c, "pts")[1:]]
    at = find(c, "at")
    return [(float(at[1]), float(at[2]))]


n = remove_where(lambda c: c[0] in ("symbol", "wire", "label", "junction", "no_connect") and any(inside(*p) for p in pts_of(c)))
print("deleted old ADC cluster elements:", n)

# E chain: cheap TL071 for the Sallen-Key stages (GBW 3 MHz -> corner lowered to 72 kHz with 2.2 nF)
for ref in ("U2", "U3"):
    u = sym_by_ref(ref)
    set_prop(u, "Value", "TL071CDR")
    set_prop(u, "LCSC", "C14449")
for ref in ("C2", "C3", "C4", "C5"):
    c_ = sym_by_ref(ref)
    set_prop(c_, "Value", "2.2nF")
    set_prop(c_, "LCSC", "C1604")

# ---- PCM1808: L = E field, R = GPS 1 PPS (edge position in the sample stream = timestamp)
U4 = "U4"
sh2.add(U4, "easyeda:PCM1808PWR", 101.6, 160.02, value="PCM1808", fp="easyeda:TSSOP-14_L5.0-W4.4-P0.65-LS6.4-BL", lcsc="C55513", fields="IC")
lab(sh2, U4 + ".1", "VREFA", "L")
sh2.power("GND", U4 + ".2", rot=270)
lab(sh2, U4 + ".3", "VCCA", "L")
pstub(sh2, U4 + ".4", "+3V3", "L")
sh2.power("GND", U4 + ".5", rot=270)
lab(sh2, U4 + ".6", "I2S_MCLK", "L")
lab(sh2, U4 + ".7", "I2S_WS", "L")
# MD0, MD1, FMT low: slave mode, I2S format
y0 = 160.02
sh2.wire(U4 + ".10", (116.84, y0 + 2.54), (116.84, y0 - 2.54), U4 + ".12")
sh2.wire(U4 + ".11", (116.84, y0))
sh2.power("GND", (116.84, y0 + 2.54), rot=0)
# E-field input: AAF_OUT -> 1u -> 1k -> VINL, 2.2n at the pin
sh2.add("R19", "Device:R_Small", 127.0, 154.94, 90, value="1k", fp=R0603, lcsc="C21190", fields="T")
sh2.wire(U4 + ".13", (121.92, 154.94), "R19.1")
C(sh2, "C16", "1uF", 134.62, 154.94, 90)
sh2.wire("R19.2", "C16.1")
sh2.wire("C16.2", (139.7, 154.94))
sh2.label("AAF_OUT", (139.7, 154.94), 0)
sh2.add("C7", "Device:C_Small", 121.92, 157.48, 0, value="2.2nF", fp=C0603, lcsc="C1604", fields="R")
sh2.power("GND", (121.92, 160.02), rot=0)
# PPS: divider 3.3 V -> ~1 V, AC-coupled into VINR
C(sh2, "C17", "1uF", 121.92, 142.24, 90)
sh2.wire(U4 + ".14", (116.84, 152.4), (116.84, 142.24), (119.38, 142.24))
sh2.wire("C17.2", (127.0, 142.24))
strip(sh2, "R", "R21", "1k", 127.0, 142.24, None, "GND")
R(sh2, "R20", "2.2k", 132.08, 142.24, 90)
sh2.wire((127.0, 142.24), "R20.1")
sh2.wire("R20.2", (137.16, 142.24))
sh2.label("GPS_PPS", (137.16, 142.24), 0)
sh2.text("L: E field (AC), R: GPS PPS (rising edge = timestamp)", 98, 134, 1.0)
# supplies / reference decoupling
sh2.text("PCM1808: VCC 5 V from +5VA (RC), VDD 3V3, VREF 0.5 VCC", 40, 178, 1.0)
strip(sh2, "C", "C18", "10uF", 40.64, 182.88, "VREFA", "GND")
strip(sh2, "C", "C19", "100nF", 45.72, 182.88, "VREFA", "GND")
strip(sh2, "R", "R22", "10", 53.34, 182.88, "+5VA", "VCCA")
strip(sh2, "C", "C20", "10uF", 60.96, 182.88, "VCCA", "GND")
strip(sh2, "C", "C21", "100nF", 66.04, 182.88, "VCCA", "GND")
strip(sh2, "C", "C22", "10uF", 76.2, 182.88, "+3V3", "GND")
strip(sh2, "C", "C23", "100nF", 81.28, 182.88, "+3V3", "GND")
opamp_nc(sh2, "U1", 312.42, 50.8, "OPA1641AIDR", "C2057597")
opamp_nc(sh2, "U2", 312.42, 63.5, "TL071CDR", "C14449")
opamp_nc(sh2, "U3", 312.42, 76.2, "TL071CDR", "C14449")

# ---- 5. I2S to the DIGITAL block
BX = 170.18
dig_pins = [("I2S_MCLK", "L", 7.62), ("I2S_WS", "L", 12.7), ("I2S_BCK", "L", 27.94), ("I2S_DOUT", "L", 25.4),
            ("GPS_PPS", "R", 15.24), ("GPS_TXD", "R", 17.78), ("GPS_RXD", "R", 20.32)]
dig = sh2.block("DIGITAL", "digital.kicad_sch", BX, 139.7, 30.48, 33.02, dig_pins, "3", sheet_uuid=SHEET_UUID["DIGITAL"])
sh2.wire(U4 + ".8", (116.84, 167.64), dig["pins"]["I2S_BCK"])
sh2.wire(U4 + ".9", (116.84, 165.1), dig["pins"]["I2S_DOUT"])
sh2.lstub(dig["pins"]["I2S_MCLK"], "I2S_MCLK", -5.08, 0)
sh2.lstub(dig["pins"]["I2S_WS"], "I2S_WS", -5.08, 0)
for n, y in (("GPS_PPS", 154.94), ("GPS_TXD", 157.48), ("GPS_RXD", 160.02)):
    sh2.lstub((BX + 30.48, y), n, 5.08, 0)
sh2.block("GPS", "gps.kicad_sch", 340.36, 139.7, 30, 25, [("GPS_PPS", "L", 7.62), ("GPS_TXD", "L", 12.7), ("GPS_RXD", "L", 17.78)],
          "4", sheet_uuid=SHEET_UUID["GPS"])
for n, y in (("GPS_PPS", 147.62 - .3), ("GPS_TXD", 152.4), ("GPS_RXD", 157.48)):
    sh2.lstub((340.36, 139.7 + {"GPS_PPS": 7.62, "GPS_TXD": 12.7, "GPS_RXD": 17.78}[n] - (0 if False else 0.0)), n, -5.08, 0)
sh2.block("POWER", "power.kicad_sch", 340.36, 185.0, 30, 10, [], "2", sheet_uuid=SHEET_UUID["POWER"])
sh2.text("Time-of-arrival station: E-field -> PCM1808 (L) + GPS PPS (R) -> ESP32-S3 I2S", 20, 14, 2.0, True)

# ------------------------------------------------------------------ assemble
finish(sh2)
# pins / wire ends of new content that land inside an existing wire: split it and add a junction
pts = set()
for ref in sh2.order:
    for n in sh2.parts[ref]["pins"]:
        pts.add(sh2.pin(ref, n))
for w in sh2.wires:
    pts.add((w[0], w[1]))
    pts.add((w[2], w[3]))
extra_j = set()
changed = True
while changed:
  changed = False
  for c in list(tree):
    if not (isinstance(c, list) and c[0] == "wire"):
        continue
    xy = [(float(p[1]), float(p[2])) for p in find(c, "pts")[1:]]
    (x1, y1), (x2, y2) = xy
    for (px, py) in sorted(pts):
        if on_seg((px, py), (x1, y1, x2, y2)):
            i = tree.index(c)
            c2 = copy.deepcopy(c)
            find(c, "pts")[2][1:3] = [fmt(px), fmt(py)]
            find(c2, "pts")[1][1:3] = [fmt(px), fmt(py)]
            find(c2, "uuid")[1] = q(uid())
            tree.insert(i + 1, c2)
            extra_j.add((px, py))
            changed = True
            break
for (x, y) in sorted(extra_j):
    sh2.junctions.append((x, y))
print("split points:", sorted(extra_j))
libs = find(tree, "lib_symbols")
have = {unq(s[1]) for s in libs[1:]}
for n in lib_nodes(sh2):
    if unq(n[1]) not in have:
        libs.append(n)
        have.add(unq(n[1]))
# lib symbol for the new units of OPA1641 already in the root lib (same symbol)
find(tree, "paper")[1] = q("A3")
at_idx = tree.index(find(tree, "sheet_instances"))
for n in body_nodes(sh2):
    tree.insert(at_idx, n)
    at_idx += 1
open(ROOT, "w", encoding="utf-8").write(dump(tree) + "\n")
print("root written: %d new parts" % len(sh2.parts))

# ------------------------------------------------------------------ library tables
def add_lib(table, entry, marker):
    p = os.path.join(TOP, table)
    t = open(p, encoding="utf-8").read()
    if marker not in t:
        t = t.rstrip().rstrip(")") + "  " + entry + "\n)\n"
        open(p, "w", encoding="utf-8").write(t)


add_lib("sym-lib-table", '(lib (name "easyeda") (type "KiCad") (uri "${KIPRJMOD}/libs/easyeda/easyeda.kicad_sym") (options "") (descr "easyeda2kicad imports"))', '"easyeda"')
add_lib("fp-lib-table", '(lib (name "easyeda") (type "KiCad") (uri "${KIPRJMOD}/libs/easyeda/easyeda.pretty") (options "") (descr "easyeda2kicad imports"))', '"easyeda"')
