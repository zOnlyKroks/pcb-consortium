"""Build lib/Display43V1.kicad_sym (FPC_40P_RGB with signal names, SW_Tact_4P), the FPC footprint, and the lib tables.
The FPC pin names come from design.FPC (module C7380512 RGB_FPC connector, read from LCKFB's schematic)."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, dump, find, find_all, q, unq
from design import FPC
HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
LIB = os.path.join(PRJ, "lib", "Display43V1.kicad_sym")
FPD = os.path.join(PRJ, "lib", "Display43V1.pretty")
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


def fpc_symbol():
    n = 40
    top = 2.54 * (n - 1) / 2 + 2.54
    body = ["symbol", q("FPC_40P_RGB_1_1"),
            ["rectangle", ["start", "0", "%.2f" % top], ["end", "15.24", "%.2f" % (-top - 5.08)],
             ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]]
    for i in range(n):
        y = 2.54 * (n - 1) / 2 - 2.54 * i
        name = FPC[i + 1]
        typ = "power_in" if name == "5V" else ("passive" if name == "GND" else "bidirectional")
        body.append(["pin", typ, "line", ["at", "-2.54", "%.2f" % y, "0"], ["length", "2.54"],
                     ["name", q(name), EFF], ["number", q(str(i + 1)), EFF]])
    for k, num in enumerate((41, 42)):
        body.append(["pin", "passive", "line", ["at", "%.2f" % (5.08 + 5.08 * k), "%.2f" % (-top - 5.08 - 2.54), "90"],
                     ["length", "2.54"], ["name", q("SH"), EFF], ["number", q(str(num)), EFF]])
    return ["symbol", q("FPC_40P_RGB"), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            prop("Reference", "J", 7.62, top + 2.54), prop("Value", "FPC_40P_RGB", 7.62, -top - 12.7),
            prop("Footprint", "Display43V1:FPC-40P-0.5mm-MLD-FPC-0.5RG-H20", 0, 0, True),
            prop("Datasheet", "", 0, 0, True),
            prop("Description", "40-pin 0.5 mm FPC to the LCKFB 4.3in RGB screen module C7380512 (LCSC C54525347)", 0, 0, True),
            body]


def fpc_footprint():
    pads = []
    for n in range(1, 41):
        x = -9.75 + 0.5 * (n - 1)
        pads.append(f'\t(pad "{n}" smd rect (at {x:.2f} -1.63) (size 0.3 1.2) (layers "F.Cu" "F.Mask" "F.Paste"))')
    for n, x in ((41, -11.3), (42, 11.3)):
        pads.append(f'\t(pad "{n}" smd rect (at {x:.2f} 1.63 90) (size 1.8 2) (layers "F.Cu" "F.Mask" "F.Paste"))')
    txt = ['(footprint "FPC-40P-0.5mm-MLD-FPC-0.5RG-H20" (version 20241229) (generator "build_lib") (layer "F.Cu")',
           '\t(descr "MLD-FPC-0.5RG-H20-40P, LCSC C54525347, 0.5 mm, double-sided contacts, flip-top; cable enters from +y")',
           '\t(attr smd)',
           '\t(property "Reference" "REF**" (at 0 -5.5 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
           '\t(property "Value" "FPC-40P" (at 0 5.5 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))']
    txt += ['\t(fp_line (start -11.75 -1.42) (end -10.13 -1.42) (stroke (width 0.2) (type solid)) (layer "F.SilkS"))',
            '\t(fp_line (start 10.13 -1.42) (end 11.75 -1.42) (stroke (width 0.2) (type solid)) (layer "F.SilkS"))',
            '\t(fp_line (start -11.75 3.48) (end 11.75 3.48) (stroke (width 0.2) (type solid)) (layer "F.SilkS"))',
            '\t(fp_rect (start -11.75 -1.42) (end 11.75 3.48) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))',
            '\t(fp_rect (start -12.0 -2.4) (end 12.0 3.7) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
            '\t(fp_text user "cable in" (at 0 2.2 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.1))))',
            '\t(fp_circle (center -10.5 -2.7) (end -10.3 -2.7) (stroke (width 0.2) (type solid)) (fill solid) (layer "F.SilkS"))']
    txt += pads + [")"]
    open(os.path.join(FPD, "FPC-40P-0.5mm-MLD-FPC-0.5RG-H20.kicad_mod"), "w", encoding="utf-8").write("\n".join(txt) + "\n")


# ---------------------------------------------------------------- sensor / RTC ICs (pin tables checked against the datasheets)
# side -> list of (number, name, type); top/bottom pins are placed on the 2.54 grid, centred
ICS = {
    "SHT40-N-NF": dict(fp="Display43V1:DFN-4_1.5x1.5mm_P0.8mm_SHT40", ref="U", w=10.16,
                       left=[("1", "SDA", "bidirectional"), ("2", "SCL", "input")],
                       top=[("3", "VDD", "power_in")], bottom=[("4", "VSS", "power_in"), ("5", "EP", "no_connect")],
                       desc="Temperature/humidity sensor, I2C 0x44 (Nyfea SHT40-N-NF, LCSC C54946589)"),
    "BH1750FVI": dict(fp="Display43V1:WSOF-6_2.6x1.6mm_P0.5mm_BH1750", ref="U", w=10.16,
                      left=[("4", "SDA", "bidirectional"), ("6", "SCL", "input")],
                      right=[("5", "DVI", "input")],
                      top=[("1", "VCC", "power_in")],
                      bottom=[("3", "GND", "power_in"), ("2", "ADDR", "input"), ("7", "EP", "no_connect")],
                      desc="Ambient light sensor, I2C 0x23 (ADDR low), DVI = reset/I2C reference (LCSC C78960)"),
    "BMP581": dict(fp="Display43V1:LGA-10_2x2mm_P0.5mm_BMP581", ref="U", w=12.7,
                   left=[("4", "SDI/SDA", "bidirectional"), ("2", "SCK/SCL", "input")],
                   right=[("5", "SDO", "input"), ("7", "INT", "passive")],
                   top=[("10", "VDD", "power_in"), ("1", "VDDIO", "power_in"), ("6", "CSB", "input")],
                   bottom=[("3", "VSS", "power_in"), ("8", "VSS", "power_in"), ("9", "VSS", "power_in")],
                   desc="Pressure sensor, I2C 0x46 (SDO low), CSB high = I2C (LCSC C5362283)"),
    "LIS2DW12": dict(fp="Display43V1:LGA-12_2x2mm_P0.5mm_LIS2DW12", ref="U", w=12.7,
                     left=[("4", "SDA", "bidirectional"), ("1", "SCL", "input")],
                     right=[("12", "INT1", "output"), ("11", "INT2", "output"), ("5", "NC", "no_connect")],
                     top=[("9", "VDD", "power_in"), ("10", "VDDIO", "power_in"), ("2", "CS", "input")],
                     bottom=[("6", "GND", "power_in"), ("8", "GND", "power_in"), ("7", "RES", "input"),
                             ("3", "SDO/SA0", "input")],
                     desc="3-axis accelerometer, I2C 0x18 (SA0 low), CS high = I2C (LCSC C189624)"),
    "DS3231M": dict(fp="Display43V1:SOIC-8_3.9x4.9mm_P1.27mm_DS3231M", ref="U", w=12.7,
                    left=[("7", "SDA", "bidirectional"), ("8", "SCL", "input"), ("4", "~{RST}", "bidirectional"),
                          ("3", "~{INT}/SQW", "open_collector"), ("1", "32KHZ", "open_collector")],
                    right=[("6", "VBAT", "passive")],
                    top=[("2", "VCC", "power_in")], bottom=[("5", "GND", "power_in")],
                    desc="I2C real-time clock, 0x68 (LCSC C722467)"),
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


def buzzer_symbol():
    """2-pin passive electromagnetic buzzer, pins in the same places as Connector_Generic:Conn_01x02."""
    body = ["symbol", q("Buzzer_SEA-1295Y_1_1"),
            ["circle", ["center", "2.54", "-1.27"], ["radius", "2.03"], ["stroke", ["width", "0.254"], ["type", "default"]],
             ["fill", ["type", "background"]]],
            ["pin", "passive", "line", ["at", "-5.08", "0", "0"], ["length", "7.62"], ["name", q("1"), EFF], ["number", q("1"), EFF]],
            ["pin", "passive", "line", ["at", "-5.08", "-2.54", "0"], ["length", "7.62"], ["name", q("2"), EFF], ["number", q("2"), EFF]]]
    return ["symbol", q("Buzzer_SEA-1295Y"), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            prop("Reference", "BZ", 0, 3.81), prop("Value", "Buzzer_SEA-1295Y", 0, -6.35),
            prop("Footprint", "Display43V1:Buzzer_SEA-1295Y-0520_D12_P6.5", 0, 0, True), prop("Datasheet", "", 0, 0, True),
            prop("Description", "12 mm passive electromagnetic buzzer, 5 V (4-7 V), 42 ohm, 2 kHz (LCSC C2687681); polarity does not matter", 0, 0, True),
            body]


def buzzer_footprint():
    txt = ['(footprint "Buzzer_SEA-1295Y-0520_D12_P6.5" (version 20241229) (generator "build_lib") (layer "F.Cu")',
           '	(descr "SEA-1295Y-0520-42R-38P6.5, LCSC C2687681: 12 mm electromagnetic buzzer, pins D0.6 at 6.5 mm pitch, height 9.6 mm")',
           '	(attr through_hole)',
           '	(property "Reference" "REF**" (at 0 -7.5 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
           '	(property "Value" "Buzzer" (at 0 7.5 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
           '	(pad "1" thru_hole circle (at -3.25 0) (size 1.8 1.8) (drill 1.0) (layers "*.Cu" "*.Mask"))',
           '	(pad "2" thru_hole circle (at 3.25 0) (size 1.8 1.8) (drill 1.0) (layers "*.Cu" "*.Mask"))',
           '	(fp_circle (center 0 0) (end 6.25 0) (stroke (width 0.2) (type solid)) (fill none) (layer "F.SilkS"))',
           '	(fp_circle (center 0 0) (end 6 0) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))',
           '	(fp_rect (start -6.6 -6.6) (end 6.6 6.6) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
           '	(fp_text user "5 V" (at 0 2.5 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
           ')']
    open(os.path.join(FPD, "Buzzer_SEA-1295Y-0520_D12_P6.5.kicad_mod"), "w", encoding="utf-8").write(chr(10).join(txt) + chr(10))


def main():
    os.makedirs(FPD, exist_ok=True)
    out = ["kicad_symbol_lib", ["version", "20251024"], ["generator", q("build_lib")], ["generator_version", q("10.0")]]
    out.append(fpc_symbol())
    out.append(buzzer_symbol())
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
    open(LIB, "w", encoding="utf-8").write(dump(out) + "\n")
    fpc_footprint()
    buzzer_footprint()
    open(os.path.join(PRJ, "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "Display43V1")(type "KiCad")(uri "${KIPRJMOD}/lib/Display43V1.kicad_sym")(options "")(descr ""))\n)\n')
    open(os.path.join(PRJ, "fp-lib-table"), "w").write(
        '(fp_lib_table\n  (version 7)\n  (lib (name "Display43V1")(type "KiCad")(uri "${KIPRJMOD}/lib/Display43V1.pretty")(options "")(descr ""))\n)\n')
    print("symbols:", [unq(s[1]) for s in find_all(out, "symbol")])


if __name__ == "__main__":
    main()
