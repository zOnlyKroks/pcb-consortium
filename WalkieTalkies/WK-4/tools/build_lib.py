"""Build lib/WK4.kicad_sym (FPC_40P_RGB with signal names, SW_Tact_4P), the FPC footprint, and the lib tables.
The FPC pin names come from design.FPC (module C7380512 RGB_FPC connector, read from LCKFB's schematic)."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, dump, find, find_all, q, unq
HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
LIB = os.path.join(PRJ, "lib", "WK4.kicad_sym")
FPD = os.path.join(PRJ, "lib", "WK4.pretty")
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



ICS = {
 "PE4259": dict(w=12.7, ref="U", fp="Package_TO_SOT_SMD:SOT-363_SC-70-6", desc="pSemi PE4259 UltraCMOS SPDT RF switch 10 MHz-3 GHz, +34 dBm max, single-pin control (CTRL high: RFC-RF1)",
     left=[("1","RF1","passive"),("3","RF2","passive"),("2","GND","power_in")],
     right=[("5","RFC","passive"),("4","CTRL","input"),("6","VDD","power_in")]),
 "T3902": dict(w=10.16, ref="MK", fp="WK4:MIC-SMD_5P-L3.5-W2.7-TL_MMICT390200012", desc="TDK InvenSense T3902 bottom-port PDM MEMS microphone (LCSC C3171752)",
     left=[("4","CLK","input"),("2","SELECT","input"),("3","GND","power_in")],
     right=[("1","DATA","output"),("5","VDD","power_in")]),
}
def ic_symbol(name, d):
    left, right = d.get("left", []), d.get("right", [])
    top, bottom = d.get("top", []), d.get("bottom", [])
    w = d["w"]
    n = max(len(left), len(right), 2)
    h = 2.54 * n + 2.54                      # body height (grid-aligned)
    hh = h / 2
    body = ["symbol", q(name + "_1_1"),
            ["rectangle", ["start", "%.2f" % (-w / 2), "%.2f" % hh], ["end", "%.2f" % (w / 2), "%.2f" % -hh],
             ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]]

    def pin(typ, x, y, ang, num, nm):
        return ["pin", typ, "line", ["at", "%.2f" % x, "%.2f" % y, str(ang)], ["length", "2.54"],
                ["name", q(nm), EFF], ["number", q(num), EFF]]
    for i, (num, nm, typ) in enumerate(left):
        body.append(pin(typ, -w / 2 - 2.54, hh - 2.54 - 2.54 * i, 0, num, nm))
    for i, (num, nm, typ) in enumerate(right):
        body.append(pin(typ, w / 2 + 2.54, hh - 2.54 - 2.54 * i, 180, num, nm))
    for lst, y, ang in ((top, hh + 2.54, 270), (bottom, -hh - 2.54, 90)):
        for i, (num, nm, typ) in enumerate(lst):
            x = 2.54 * (len(lst) - 1) / 2 - 2.54 * i if False else -2.54 * (len(lst) - 1) / 2 + 2.54 * i
            body.append(pin(typ, x, y, ang, num, nm))
    return ["symbol", q(name), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            prop("Reference", d["ref"], 0, hh + 6.35), prop("Value", name, 0, -hh - 6.35),
            prop("Footprint", d["fp"], 0, 0, True), prop("Datasheet", "", 0, 0, True),
            prop("Description", d["desc"], 0, 0, True), body]



def main():
    os.makedirs(FPD, exist_ok=True)
    out = ["kicad_symbol_lib", ["version", "20251024"], ["generator", q("build_lib")], ["generator_version", q("10.0")]]
    for nm, d in ICS.items():
        out.append(ic_symbol(nm, d))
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
    for nm in ("+3V3_RF", "PA_VDD"):
        pw = stock("power", "+3V3")
        rename(pw, "+3V3", nm)
        set_prop(pw, "Value", nm)
        out.append(pw)
    open(LIB, "w", encoding="utf-8").write(dump(out) + chr(10))
    SYM = ['(sym_lib_table', '  (version 7)', '  (lib (name "WK4")(type "KiCad")(uri "${KIPRJMOD}/lib/WK4.kicad_sym")(options "")(descr ""))', ')']
    FP = ['(fp_lib_table', '  (version 7)', '  (lib (name "WK4")(type "KiCad")(uri "${KIPRJMOD}/lib/WK4.pretty")(options "")(descr ""))', ')']
    open(os.path.join(PRJ, "sym-lib-table"), "w").write(chr(10).join(SYM) + chr(10))
    open(os.path.join(PRJ, "fp-lib-table"), "w").write(chr(10).join(FP) + chr(10))
    print("symbols:", [unq(s[1]) for s in find_all(out, "symbol")])


if __name__ == "__main__":
    main()
