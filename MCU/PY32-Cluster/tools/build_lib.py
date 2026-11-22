"""Build lib/PY32Cluster.kicad_sym (the three Puya MCUs + SW_Tact_4P) and the lib tables of both projects."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, dump, find, find_all, q, unq
from design import NODE_CHIP, CTRL_CHIP, HOST_CHIP

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.normpath(os.path.join(HERE, ".."))
LIB = os.path.join(TOP, "lib", "PY32Cluster.kicad_sym")
STOCK = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"
EFF = ["effects", ["font", ["size", "1.27", "1.27"]]]


def prop(k, v, x, y, hide=False):
    e = ["effects", ["font", ["size", "1.27", "1.27"]]] + ([["hide", "yes"]] if hide else [])
    return ["property", q(k), q(v), ["at", str(x), str(y), "0"], e]


def ic_symbol(name, chip, left, right, top, bottom, w, fp, desc, ds=""):
    """left/right/top/bottom: lists of pin numbers (None = gap)."""
    n = max(len(left), len(right))
    hh = 2.54 * ((n + 2) // 2)          # keeps every pin on the 2.54 grid
    body = ["symbol", q(name + "_1_1"),
            ["rectangle", ["start", "%.2f" % (-w / 2), "%.2f" % hh], ["end", "%.2f" % (w / 2), "%.2f" % -hh],
             ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]]

    def pin(num, x, y, ang):
        nm, typ = chip[num]
        return ["pin", typ, "line", ["at", "%.2f" % x, "%.2f" % y, str(ang)], ["length", "2.54"],
                ["name", q(nm), EFF], ["number", q(str(num)), EFF]]

    def ys(k):
        return hh - 2.54 - 2.54 * k
    for i, num in enumerate(left):
        if num is not None:
            body.append(pin(num, -w / 2 - 2.54, ys(i), 0))
    for i, num in enumerate(right):
        if num is not None:
            body.append(pin(num, w / 2 + 2.54, ys(i), 180))
    for lst, y, ang in ((top, hh + 2.54, 270), (bottom, -hh - 2.54, 90)):
        for i, num in enumerate(lst):
            body.append(pin(num, -2.54 * (len(lst) - 1) + 5.08 * i, y, ang))
    used = {p for p in left + right + top + bottom if p is not None}
    assert used == set(chip), (name, set(chip) - used)
    return ["symbol", q(name), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            prop("Reference", "U", 0, hh + 6.35), prop("Value", name, 0, -hh - 6.35),
            prop("Footprint", fp, 0, 0, True), prop("Datasheet", ds, 0, 0, True),
            prop("Description", desc, 0, 0, True), body]


def tact_switch():
    tree = parse(open(os.path.join(STOCK, "Switch.kicad_sym"), encoding="utf-8").read())[0]
    sw = copy.deepcopy(next(s for s in find_all(tree, "symbol") if unq(s[1]) == "SW_Push"))
    sw[1] = q("SW_Tact_4P")
    for sub in find_all(sw, "symbol"):
        sub[1] = sub[1].replace("SW_Push_", "SW_Tact_4P_", 1)
    for p in find_all(sw, "property"):
        if unq(p[1]) == "Description":
            p[2] = q("Tactile switch TS-1187A, 4 pads: 1-2 and 3-4 internally connected")
        if unq(p[1]) == "Footprint":
            p[2] = q("PY32Cluster:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5")
    for sub in find_all(sw, "symbol"):
        for pin in find_all(sub, "pin"):
            num = find(pin, "number")
            if unq(num[1]) == "2":
                num[1] = q("3")
        for pin in list(find_all(sub, "pin")):
            twin = copy.deepcopy(pin)
            n = unq(find(twin, "number")[1])
            find(twin, "number")[1] = q({"1": "2", "3": "4"}[n])
            twin.insert(5, ["hide", "yes"])
            sub.append(twin)
    return sw


def main():
    out = ["kicad_symbol_lib", ["version", "20251024"], ["generator", q("build_lib")], ["generator_version", q("10.0")]]
    out.append(ic_symbol(
        "PY32F002BF15U6", NODE_CHIP,
        left=[1, 15, 5, None, 9, 8, 7], right=[13, 14, 16, 17, 18, None, 2, 3, 10, 11, 12, 19, 20],
        top=[6], bottom=[4, 21], w=22.86,
        fp="Package_DFN_QFN:QFN-20-1EP_3x3mm_P0.4mm_EP1.65x1.65mm",
        desc="Puya PY32F002B Cortex-M0+ 24 MHz, 24 KB flash, 3 KB SRAM, 1.7-5.5 V, QFN-20 3x3 (LCSC C7469099)"))
    out.append(ic_symbol(
        "PY32F030K28U6", CTRL_CHIP,
        left=[4, 24, 23, None, 10, 11, 12, 13, None, 29, 30, None, 14, 15, None, 31],
        right=[2, 3, 5, 6, 7, 8, 9, 17, 19, 20, 21, 22, 25, 26, 27, 28, None, 18, 32],
        top=[1], bottom=[16, 33], w=27.94,
        fp="Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm",
        desc="Puya PY32F030 Cortex-M0+ 48 MHz, 64 KB flash, 8 KB SRAM, 1.7-5.5 V, QFN-32 5x5 (LCSC C3018718)"))
    out.append(ic_symbol(
        "PY32F072C1BT6", HOST_CHIP,
        left=[7, 44, None, 5, 6, None, 32, 33, 38, None, 34, 37, 30, 31, None, 2, 3, None, 1, 4, 35, 36],
        right=[10, 11, 12, 13, 14, None, 15, 16, 17, None, 29, None, 18, 19, 20, 21, 22, 25, 26, 27, 28, 39, 40, 41,
               42, 43, 45, 46],
        top=[24, 48, 9], bottom=[23, 47, 8], w=33.02,
        fp="Package_QFP:LQFP-48_7x7mm_P0.5mm",
        desc="Puya PY32F072 Cortex-M0+ 72 MHz, 128 KB flash, 16 KB SRAM, USB FS device, LQFP-48 (LCSC C22439087)"))
    out.append(tact_switch())
    open(LIB, "w", encoding="utf-8").write(dump(out) + "\n")
    for sub in ("Card", "Backplane"):
        d = os.path.join(TOP, sub)
        open(os.path.join(d, "sym-lib-table"), "w").write(
            '(sym_lib_table\n  (version 7)\n  (lib (name "PY32Cluster")(type "KiCad")(uri "${KIPRJMOD}/../lib/PY32Cluster.kicad_sym")(options "")(descr ""))\n)\n')
        open(os.path.join(d, "fp-lib-table"), "w").write(
            '(fp_lib_table\n  (version 7)\n  (lib (name "PY32Cluster")(type "KiCad")(uri "${KIPRJMOD}/../lib/PY32Cluster.pretty")(options "")(descr ""))\n)\n')
    print("symbols:", [unq(s[1]) for s in find_all(out, "symbol")])


if __name__ == "__main__":
    main()
