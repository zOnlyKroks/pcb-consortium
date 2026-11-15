"""Build lib/HeartBlinkyV2.kicad_sym: CH32X035F7P6 (TSSOP-20), VBAT power symbol, SW_Tact_4P, SW_SPDT_4P.
Pin map from the CH32X035 datasheet V2.0 table 2-1 (TSSOP20 column)."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, dump, find, find_all, q, unq
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "lib", "HeartBlinkyV2.kicad_sym")
STOCK = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"
EFF = ["effects", ["font", ["size", "1.27", "1.27"]]]


def stock(lib, name):
    tree = parse(open(os.path.join(STOCK, lib + ".kicad_sym"), encoding="utf-8").read())[0]
    for s in find_all(tree, "symbol"):
        if unq(s[1]) == name:
            return copy.deepcopy(s)
    raise KeyError(name)


def rename(sym, old, new):
    sym[1] = q(new)
    for sub in find_all(sym, "symbol"):
        sub[1] = sub[1].replace(old + "_", new + "_", 1)


def set_prop(sym, key, val):
    for p in find_all(sym, "property"):
        if unq(p[1]) == key:
            p[2] = q(val)
            return
    raise KeyError(key)


def prop(k, v, x, y, hide=False):
    e = ["effects", ["font", ["size", "1.27", "1.27"]]] + ([["hide", "yes"]] if hide else [])
    return ["property", q(k), q(v), ["at", str(x), str(y), "0"], e]


def mcu():
    left = ["PB12", "PC14/CC1", "PC15/CC2", "PC3/RST", "PC1/A11", "PA0/A0", "PA1/A1", "PA2/A2", "PA3/A3", "PA4/A4"]
    right = {20: "PC19/SWCLK", 19: "PC18/SWDIO", 18: "PC17/UDP", 17: "PC16/UDM", 16: "VDD", 15: "GND",
             14: "PB1/A9", 13: "PA7/A7", 12: "PA6/A6", 11: "PA5/A5"}
    body = ["symbol", q("CH32X035F7P6_1_1"),
            ["rectangle", ["start", "-15.24", "13.97"], ["end", "15.24", "-13.97"],
             ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]]
    for i, n in enumerate(left):
        y = 11.43 - 2.54 * i
        body.append(["pin", "bidirectional", "line", ["at", "-17.78", "%.2f" % y, "0"], ["length", "2.54"],
                     ["name", q(n), EFF], ["number", q(str(i + 1)), EFF]])
    for i, num in enumerate(range(20, 10, -1)):
        y = 11.43 - 2.54 * i
        typ = "power_in" if num in (15, 16) else "bidirectional"
        body.append(["pin", typ, "line", ["at", "17.78", "%.2f" % y, "180"], ["length", "2.54"],
                     ["name", q(right[num]), EFF], ["number", q(str(num)), EFF]])
    s = ["symbol", q("CH32X035F7P6"), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
         prop("Reference", "U", 0, 16.51), prop("Value", "CH32X035F7P6", 0, -16.51),
         prop("Footprint", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", 0, 0, True),
         prop("Datasheet", "https://www.wch-ic.com/products/CH32X035.html", 0, 0, True),
         prop("Description", "WCH CH32X035 RISC-V MCU, 62K flash, USB FS device, TSSOP-20 (LCSC C56121189)", 0, 0, True),
         body]
    return s


def main():
    out = ["kicad_symbol_lib", ["version", "20251024"], ["generator", q("build_lib")], ["generator_version", q("10.0")]]
    out.append(mcu())
    sw = stock("Switch", "SW_Push")
    rename(sw, "SW_Push", "SW_Tact_4P")
    set_prop(sw, "Description", "Tactile switch, 4 pads: 1-2 and 3-4 internally connected (TS-1187A)")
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
    out.append(sw)
    vb = stock("power", "VBUS")
    rename(vb, "VBUS", "VBAT")
    set_prop(vb, "Value", "VBAT")
    set_prop(vb, "Description", 'Power symbol creates a global label with name "VBAT" (battery rail)')
    out.append(vb)
    open(LIB, "w", encoding="utf-8").write(dump(out) + "\n")
    open(os.path.join(HERE, "..", "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "HeartBlinkyV2")(type "KiCad")(uri "${KIPRJMOD}/lib/HeartBlinkyV2.kicad_sym")(options "")(descr ""))\n)\n')
    open(os.path.join(HERE, "..", "fp-lib-table"), "w").write(
        '(fp_lib_table\n  (version 7)\n  (lib (name "HeartBlinkyV2")(type "KiCad")(uri "${KIPRJMOD}/lib/HeartBlinkyV2.pretty")(options "")(descr ""))\n)\n')
    print("symbols:", [unq(s[1]) for s in find_all(out, "symbol")])


if __name__ == "__main__":
    main()
