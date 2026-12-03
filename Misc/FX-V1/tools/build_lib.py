"""Build lib/FXV1.kicad_sym (ADAU1452, PCM1808, PCM5102A, AP63200, TLV9062, 6.35 mm jack, tact switch) + lib tables.
Pin tables checked against the datasheets in ../datasheets.  A pin entry is (numbers, name, type); `numbers` may be a
list = several package pins of the same net stacked on one symbol pin (power / ground)."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, dump, find, find_all, q, unq

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
LIB = os.path.join(PRJ, "lib", "FXV1.kicad_sym")
STOCK = r"C:\Program Files\KiCad\10.0\share\kicad\symbols"
EFF = ["effects", ["font", ["size", "1.27", "1.27"]]]
GAP = None


def prop(k, v, x, y, hide=False):
    e = ["effects", ["font", ["size", "1.27", "1.27"]]] + ([["hide", "yes"]] if hide else [])
    return ["property", q(k), q(v), ["at", str(x), str(y), "0"], e]


def ic_symbol(name, d):
    """Body rectangle, pins on 2.54 pitch.  left/right: list of pin entries or None (blank row).
    top/bottom: list of pin entries (centred, 5.08 pitch)."""
    left, right = d.get("left", []), d.get("right", [])
    top, bottom = d.get("top", []), d.get("bottom", [])
    w = d["w"]
    n = max(len(left), len(right), 2)
    n += (n + 1) % 2 if False else (1 if n % 2 == 0 else 0)
    h = 2.54 * (n + 1)
    hh = h / 2
    body = ["symbol", q(name + "_1_1"),
            ["rectangle", ["start", "%.2f" % (-w / 2), "%.2f" % hh], ["end", "%.2f" % (w / 2), "%.2f" % -hh],
             ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]]

    def pins(entry, x, y, ang):
        nums, nm, typ = entry
        for i, num in enumerate(nums if isinstance(nums, list) else [nums]):
            eff = EFF if i == 0 else ["effects", ["font", ["size", "1.27", "1.27"]], ["hide", "yes"]]
            body.append(["pin", typ, "line", ["at", "%.2f" % x, "%.2f" % y, str(ang)], ["length", "2.54"],
                         ["name", q(nm), eff], ["number", q(num), eff]])
    for i, e in enumerate(left):
        if e:
            pins(e, -w / 2 - 2.54, hh - 2.54 - 2.54 * i, 0)
    for i, e in enumerate(right):
        if e:
            pins(e, w / 2 + 2.54, hh - 2.54 - 2.54 * i, 180)
    for lst, y, ang in ((top, hh + 2.54, 270), (bottom, -hh - 2.54, 90)):
        for i, e in enumerate(lst):
            pins(e, -7.62 * (len(lst) - 1) / 2 + 7.62 * i, y, ang)
    return ["symbol", q(name), ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            prop("Reference", d["ref"], 0, hh + 5.08), prop("Value", name, 0, -hh - 5.08),
            prop("Footprint", d["fp"], 0, 0, True), prop("Datasheet", d.get("ds", ""), 0, 0, True),
            prop("Description", d["desc"], 0, 0, True), body]


I, O, B, P, NC, PI, PO = ("input", "output", "bidirectional", "passive", "no_connect", "power_in", "power_out")

ICS = {
    "ADAU1452": dict(
        fp="FXV1:LFCSP-72_10x10_P0.5_EP5.3", ref="U", w=30.48, ds="datasheets/ADAU1452.pdf",
        desc="SigmaDSP 294 MHz, 72-LFCSP (LCSC C462188 = ADAU1452WBCPZ-RL)",
        left=[("21", "XTALIN/MCLK", I), ("22", "XTALOUT", O), ("23", "CLKOUT", O), GAP, GAP, GAP, GAP, GAP, GAP, GAP,
              ("24", "~{RESET}", I), ("34", "SELFBOOT", I), GAP,
              ("30", "MISO/SDA", B), ("31", "SCLK/SCL", I), ("33", "SS/ADDR0", I), ("32", "MOSI/ADDR1", I), GAP,
              ("8", "AUXADC0", I), ("9", "AUXADC1", I), ("10", "AUXADC2", I), ("11", "AUXADC3", I),
              ("12", "AUXADC4", I), ("13", "AUXADC5", I), GAP, GAP, GAP, GAP,
              ("16", "PLLFILT", P), ("3", "VDRIVE", P), ("4", "SPDIFIN", I), GAP,
              ("26", "SS_M/MP0", NC), ("27", "MOSI_M/MP1", NC), ("28", "SCL_M/MP2", NC), ("29", "SDA_M/MP3", NC),
              ("5", "SPDIFOUT", NC), ("63", "THD_M", NC), ("64", "THD_P", NC)],
        right=[("57", "BCLK_IN0", B), ("58", "LRCLK_IN0/MP10", B), ("59", "SDATA_IN0", I), GAP,
               ("40", "BCLK_OUT0", B), ("39", "LRCLK_OUT0/MP4", B), ("41", "SDATA_OUT0", O), GAP,
               ("42", "LRCLK_OUT1/MP5", B), ("45", "MP6", B), ("46", "MP7", B), ("47", "LRCLK_OUT2/MP8", B),
               ("50", "LRCLK_OUT3/MP9", B), ("61", "LRCLK_IN1/MP11", B), ("66", "LRCLK_IN2/MP12", B),
               ("69", "LRCLK_IN3/MP13", B), GAP,
               ("60", "BCLK_IN1", NC), ("62", "SDATA_IN1", NC), ("65", "BCLK_IN2", NC), ("67", "SDATA_IN2", NC),
               ("68", "BCLK_IN3", NC), ("70", "SDATA_IN3", NC), ("43", "BCLK_OUT1", NC), ("44", "SDATA_OUT1", NC),
               ("48", "BCLK_OUT2", NC), ("49", "SDATA_OUT2", NC), ("51", "BCLK_OUT3", NC), ("52", "SDATA_OUT3", NC)],
        top=[(["20", "35", "53", "71"], "DVDD", PI), (["2", "18", "38", "56"], "IOVDD", PI), ("7", "AVDD", PI),
             ("15", "PVDD", PI)],
        bottom=[(["1", "17", "19", "25", "36", "37", "54", "55", "72", "73"], "DGND", PI), ("6", "AGND", PI),
                ("14", "PGND", PI)]),
    "PCM1808": dict(
        fp="Package_SO:TSSOP-14_4.4x5mm_P0.65mm", ref="U", w=15.24, ds="datasheets/PCM1808.pdf",
        desc="24-bit 96 kHz stereo ADC, 5 V analog / 3.3 V digital (LCSC C55513 = PCM1808PWR)",
        left=[("13", "VINL", I), ("14", "VINR", I), GAP, ("1", "VREF", P), GAP, ("12", "FMT", I), ("10", "MD0", I),
              ("11", "MD1", I)],
        right=[("6", "SCKI", I), ("7", "LRCK", B), ("8", "BCK", B), ("9", "DOUT", O)],
        top=[("3", "VCC", PI), ("4", "VDD", PI)], bottom=[("2", "AGND", PI), ("5", "DGND", PI)]),
    "PCM5102A": dict(
        fp="Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", ref="U", w=15.24, ds="datasheets/PCM5102A.pdf",
        desc="32-bit 384 kHz stereo DAC, 2.1 Vrms ground-centred output (LCSC C107671 = PCM5102APWR)",
        left=[("14", "DIN", I), ("13", "BCK", I), ("15", "LRCK", I), ("12", "SCK", I), GAP, ("16", "FMT", I),
              ("11", "FLT", I), ("10", "DEMP", I), ("17", "XSMT", I)],
        right=[("6", "OUTL", O), ("7", "OUTR", O), GAP, ("2", "CAPP", P), GAP, GAP, ("4", "CAPM", P), GAP,
               ("5", "VNEG", P), GAP, ("18", "LDOO", P)],
        top=[("8", "AVDD", PI), ("1", "CPVDD", PI), ("20", "DVDD", PI)],
        bottom=[("9", "AGND", PI), ("3", "CPGND", PI), ("19", "DGND", PI)]),
    "AP63200": dict(
        fp="Package_TO_SOT_SMD:TSOT-23-6", ref="U", w=12.7, ds="datasheets/AP63200.pdf",
        desc="2 A 500 kHz sync buck, adjustable (Vfb 0.8 V) (LCSC C2071868 = AP63200WU-7)",
        left=[("3", "VIN", PI), ("2", "EN", I), GAP], right=[("5", "SW", O), GAP, ("1", "FB", I)],
        top=[("6", "BST", P)], bottom=[("4", "GND", PI)]),
    "TLV9062": dict(
        fp="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", ref="U", w=12.7, ds="",
        desc="Dual RRIO CMOS op amp 10 MHz, 1.8-5.5 V (LCSC C398355 = TLV9062IDR)",
        left=[("3", "+IN A", I), GAP, GAP, GAP, GAP, GAP, ("5", "+IN B", I)],
        right=[("1", "OUT A", O), ("2", "-IN A", I), GAP, GAP, GAP, ("7", "OUT B", O), ("6", "-IN B", I)],
        top=[("8", "V+", PI)], bottom=[("4", "V-", PI)]),
    "Jack_6.35_TS": dict(
        fp="Connector_Audio:Jack_6.35mm_Neutrik_NJ3FD-V_Vertical", ref="J", w=7.62, ds="",
        desc="6.35 mm (1/4 in) jack, vertical PCB, T/R/S; used as mono TS (ring unused)",
        left=[], right=[("T", "TIP", P), ("R", "RING", NC), ("S", "SLEEVE", P)]),
}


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


def main():
    os.makedirs(os.path.join(PRJ, "lib", "FXV1.pretty"), exist_ok=True)
    out = ["kicad_symbol_lib", ["version", "20251024"], ["generator", q("build_lib")], ["generator_version", q("10.0")]]
    for nm, d in ICS.items():
        out.append(ic_symbol(nm, d))
    # 4-pad tact switch (pads 1-2 and 3-4 joined), same trick as Display43-V1
    sw = stock("Switch", "SW_Push")
    rename(sw, "SW_Push", "SW_Tact_4P")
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
    vb = stock("power", "+3V3")
    rename(vb, "+3V3", "VBIAS")
    for p in find_all(vb, "property"):
        if unq(p[1]) == "Value":
            p[2] = q("VBIAS")
        if unq(p[1]) == "Description":
            p[2] = q("Power symbol: op-amp mid-rail bias (+5VA / 2)")
    out.append(vb)
    open(LIB, "w", encoding="utf-8").write(dump(out) + "\n")
    open(os.path.join(PRJ, "sym-lib-table"), "w").write(
        '(sym_lib_table\n  (version 7)\n  (lib (name "FXV1")(type "KiCad")(uri "${KIPRJMOD}/lib/FXV1.kicad_sym")(options "")(descr ""))\n)\n')
    open(os.path.join(PRJ, "fp-lib-table"), "w").write(
        '(fp_lib_table\n  (version 7)\n  (lib (name "FXV1")(type "KiCad")(uri "${KIPRJMOD}/lib/FXV1.pretty")(options "")(descr ""))\n)\n')
    print("symbols:", [unq(s[1]) for s in find_all(out, "symbol") if "_" not in unq(s[1])[-4:]])


if __name__ == "__main__":
    main()
