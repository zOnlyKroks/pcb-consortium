"""Build lib/LightningWeather.kicad_sym from the symbols of the other projects + EasyEDA imports + an IP5306 symbol,
and the lib tables.  Run with KiCad's python.  Footprints live in lib/LightningWeather.pretty (copied, see README)."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, dump, find, find_all, q, unq

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
ROOT = os.path.normpath(os.path.join(PRJ, "..", ".."))
OUT = os.path.join(PRJ, "lib", "LightningWeather.kicad_sym")
EFF = ["effects", ["font", ["size", "1.27", "1.27"]]]


def load(path, name):
    tree = parse(open(path, encoding="utf-8").read())[0]
    for s in find_all(tree, "symbol"):
        if unq(s[1]) == name:
            return copy.deepcopy(s)
    raise KeyError((path, name))


def set_prop(sym, key, val):
    for p in find_all(sym, "property"):
        if unq(p[1]) == key:
            p[2] = q(val)
            return
    raise KeyError(key)


def rename(sym, new):
    old = unq(sym[1])
    sym[1] = q(new)
    for sub in find_all(sym, "symbol"):
        sub[1] = q(unq(sub[1]).replace(old + "_", new + "_", 1))


def prop(k, v, x, y, hide=False):
    e = ["effects", ["font", ["size", "1.27", "1.27"]]] + ([["hide", "yes"]] if hide else [])
    return ["property", q(k), q(v), ["at", str(x), str(y), "0"], e]


def ip5306():
    # eSOP-8 + exposed pad. Pin numbers from the IP5306 datasheet V1.10 (Figure 2).
    left = [("1", "VIN", "power_in"), ("5", "KEY", "input"), ("8", "VOUT", "power_out"), ("7", "SW", "passive")]
    right = [("6", "BAT", "bidirectional"), ("2", "LED1", "output"), ("3", "LED2", "output"), ("4", "LED3", "output")]
    body = ["symbol", q("IP5306_1_1"),
            ["rectangle", ["start", "-7.62", "7.62"], ["end", "7.62", "-10.16"],
             ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]]
    for i, (n, name, t) in enumerate(left):
        body.append(["pin", t, "line", ["at", "-10.16", "%.2f" % (5.08 - 2.54 * i), "0"], ["length", "2.54"],
                     ["name", q(name), EFF], ["number", q(n), EFF]])
    for i, (n, name, t) in enumerate(right):
        body.append(["pin", t, "line", ["at", "10.16", "%.2f" % (5.08 - 2.54 * i), "180"], ["length", "2.54"],
                     ["name", q(name), EFF], ["number", q(n), EFF]])
    body.append(["pin", "power_in", "line", ["at", "0", "-12.7", "90"], ["length", "2.54"],
                 ["name", q("GND"), EFF], ["number", q("9"), EFF]])
    return ["symbol", q("IP5306"), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            prop("Reference", "U", 0, 10.16), prop("Value", "IP5306", 0, -15.24),
            prop("Footprint", "LightningWeather:ESOP-8_L4.9-W3.9-P1.27-LS6.0-BL-EP", 0, 0, True),
            prop("Datasheet", "http://www.injoinic.com/", 0, 0, True),
            prop("Description", "Power bank SoC: 2.1 A charger + 5 V 2.1 A boost, LCSC C181692", 0, 0, True), body]


def main():
    syms = []
    s = load(os.path.join(ROOT, "Sensor", "LightningRound", "lib", "LightningRound.kicad_sym"), "AS3935")
    set_prop(s, "Footprint", "Package_DFN_QFN:QFN-16-1EP_4x4mm_P0.65mm_EP2.7x2.7mm")
    syms.append(s)
    syms.append(load(os.path.join(ROOT, "Sensor", "LightningRound", "lib", "LightningRound.kicad_sym"), "VBAT"))
    d43 = os.path.join(ROOT, "Misc", "Display43-V1", "lib", "Display43V1.kicad_sym")
    for n, fp in (("FPC_40P_RGB", "FPC-40P-0.5mm-MLD-FPC-0.5RG-H20"), ("BMP581", "LGA-10_2x2mm_P0.5mm_BMP581"),
                  ("LIS2DW12", "LGA-12_2x2mm_P0.5mm_LIS2DW12"),
                  ("SW_Tact_4P", "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5")):
        s = load(d43, n)
        set_prop(s, "Footprint", "LightningWeather:" + fp)
        syms.append(s)
    s = load(os.path.join(PRJ, "lib", "lcsc_tmp", "veml.kicad_sym"), "VEML6030")
    set_prop(s, "Footprint", "LightningWeather:SENSORS-SMD_VEML6030")
    syms.append(s)
    syms.append(ip5306())
    out = ["kicad_symbol_lib", ["version", "20241209"], ["generator", q("build_lib")], ["generator_version", q("9.0")]] + syms
    open(OUT, "w", encoding="utf-8").write(dump(out) + "\n")
    open(os.path.join(PRJ, "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "LightningWeather")(type "KiCad")(uri "${KIPRJMOD}/lib/LightningWeather.kicad_sym")(options "")(descr "Project symbols"))\n)\n')
    open(os.path.join(PRJ, "fp-lib-table"), "w").write(
        '(fp_lib_table\n  (version 7)\n  (lib (name "LightningWeather")(type "KiCad")(uri "${KIPRJMOD}/lib/LightningWeather.pretty")(options "")(descr "Project footprints"))\n)\n')
    print("symbols:", [unq(s[1]) for s in syms])


if __name__ == "__main__":
    main()
