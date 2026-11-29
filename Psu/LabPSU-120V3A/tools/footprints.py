"""Footprints per reference.  `python footprints.py` fills the Footprint field of the existing sheets IN PLACE
(nothing else is touched, so edits made in KiCad survive) and checks every symbol: footprint exists and has a pad for
each symbol pin."""
import glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.normpath(os.path.join(HERE, ".."))
STOCK = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"


def refs(spec):
    out = []
    for item in spec.split():
        if "-" in item:
            a, b = item.split("-")
            p = a.rstrip("0123456789")
            out += ["%s%d" % (p, i) for i in range(int(a[len(p):]), int(b[len(p):]) + 1)]
        else:
            out.append(item)
    return out


C = "Capacitor_SMD:C_"
R = "Resistor_THT:R_Axial_"
BY_FOOTPRINT = {
    # ceramics
    C + "0603_1608Metric": "C11 C12 C14 C17 C18 C25-C36 C42 C43",
    C + "0805_2012Metric": "C4-C10 C13 C19 C20 C38-C41",
    C + "1206_3216Metric": "C15 C16 C21 C37",
    "Capacitor_THT:C_Rect_L18.0mm_W7.0mm_P15.00mm_FKS3_FKP3": "C23",
    # electrolytics
    "Capacitor_THT:CP_Radial_D35.0mm_P10.00mm_SnapIn": "C1 C2",
    "Capacitor_THT:CP_Radial_D25.0mm_P10.00mm_SnapIn": "C22",
    "Capacitor_THT:CP_Radial_D16.0mm_P7.50mm": "C24",
    "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm": "C3",
    # front panel
    "Diode_SMD:D_SMA": "D14 D15",
    "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12": "J5",
    "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm": "U13",
    "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A": "SW1",
    # diodes
    "Diode_SMD:D_SOD-123": "D4-D13",
    "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal": "D2",
    "Diode_THT:D_DO-201AD_P15.24mm_Horizontal": "D3",
    "LabPSU:Bridge_GBJ_P10_P7.5_P7.5": "BR1",
    # protection, connectors
    "LabPSU:FUSE-TH_BLX-A-B": "F1 F2",
    "Varistor:RV_Disc_D12mm_W4.2mm_P7.5mm": "RV1",
    "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-3-2-5.08_1x02_P5.08mm_Horizontal": "J1-J3",
    # magnetics, modules, semiconductors
    "LabPSU:IND-TH_L22.5-W10.5-P10.00-D1.0": "L1",     # LCSC C22447629, from easyeda2kicad
    "Converter_ACDC:Converter_ACDC_Hi-Link_HLK-PMxx": "PS1",
    "Converter_DCDC:Converter_DCDC_TRACO_TBA1-xxxx_THT": "PS2 PS4",
    "Converter_DCDC:Converter_DCDC_Murata_NMAxxxxSC_THT": "PS3",
    "Package_TO_SOT_THT:TO-264-3_Vertical": "Q3-Q6",
    "Package_TO_SOT_SMD:SOT-89-3": "U1 U12",
    # power resistors
    R + "Power_L25.0mm_W6.4mm_P30.48mm": "R19",
    R + "Power_L48.0mm_W12.5mm_P55.88mm": "R32 R33",
    R + "Power_L25.0mm_W9.0mm_P30.48mm": "R29",
    R + "DIN0516_L15.5mm_D5.0mm_P20.32mm_Horizontal": "R21 R23 R25 R27",
    R + "DIN0617_L17.0mm_D6.0mm_P25.40mm_Horizontal": "R1 R2",
        "Resistor_SMD:R_2512_6332Metric": "R14",
}
FOOTPRINT = {r: fp for fp, spec in BY_FOOTPRINT.items() for r in refs(spec)}


def gbj():
    """GBJ bridge: + ~ ~ - with 10 / 7.5 / 7.5 mm pitch (no stock footprint has the 10 mm gap at the + end)."""
    d = os.path.join(TOP, "lib", "LabPSU.pretty")
    os.makedirs(d, exist_ok=True)
    pads = "".join(
        '  (pad "%d" thru_hole %s (at %g 0) (size 2.4 3.2) (drill 1.6) (layers "*.Cu" "*.Mask"))\n'
        % (i + 1, "rect" if i == 0 else "oval", x) for i, x in enumerate((0, 10, 17.5, 25)))
    lines = "".join('  (fp_line (start %g %g) (end %g %g) (stroke (width %g) (type solid)) (layer "%s"))\n' % (a + (w, l))
                    for l, w, m in (("F.SilkS", 0.12, 0.12), ("F.CrtYd", 0.05, 0.5))
                    for a in ((-2.5 - m, -2.4 - m, 27.5 + m, -2.4 - m), (27.5 + m, -2.4 - m, 27.5 + m, 2.4 + m),
                              (27.5 + m, 2.4 + m, -2.5 - m, 2.4 + m), (-2.5 - m, 2.4 + m, -2.5 - m, -2.4 - m)))
    open(os.path.join(d, "Bridge_GBJ_P10_P7.5_P7.5.kicad_mod"), "w", newline="\n").write(
        '(footprint "Bridge_GBJ_P10_P7.5_P7.5"\n  (version 20240108)\n  (generator "footprints_py")\n  (layer "F.Cu")\n'
        '  (property "Reference" "REF**" (at 12.5 -4 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
        '  (property "Value" "GBJ" (at 12.5 4 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n'
        '  (attr through_hole)\n  (fp_text user "+" (at -3.6 0 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
        + lines + pads + ")\n")
    open(os.path.join(TOP, "fp-lib-table"), "w", newline="\n").write(
        '(fp_lib_table\n  (version 7)\n  (lib (name "LabPSU")(type "KiCad")(uri "${KIPRJMOD}/lib/LabPSU.pretty")(options "")(descr ""))\n)\n')


def pads_of(fp):
    lib, name = fp.split(":")
    base = os.path.join(TOP, "lib", "LabPSU.pretty") if lib == "LabPSU" else os.path.join(STOCK, lib + ".pretty")
    path = os.path.join(base, name + ".kicad_mod")
    if not os.path.exists(path):
        return None
    return set(re.findall(r'\(pad\s+"?([^"\s]+)"?\s', open(path, encoding="utf-8").read()))


def apply():
    sys.path.insert(0, HERE)
    from sexp import parse, find, find_all, unq
    changed, bad, total = 0, [], 0
    for path in sorted(glob.glob(os.path.join(TOP, "*.kicad_sch"))):
        text = open(path, "rb").read().decode("utf-8")
        parts = re.split(r'(?=\(property "Reference" ")', text)
        for i, chunk in enumerate(parts[1:], 1):
            ref = re.match(r'\(property "Reference" "([^"]*)"', chunk).group(1)
            if ref in FOOTPRINT:
                parts[i], n = re.subn(r'(\(property "Footprint" )""', lambda m: m.group(1) + '"%s"' % FOOTPRINT[ref], chunk, count=1)
                changed += n
        new = "".join(parts)
        if new != text:
            open(path, "wb").write(new.encode("utf-8"))
        tree = parse(new)[0]
        libs = {unq(s[1]): s for s in find_all(find(tree, "lib_symbols"), "symbol")}
        for s in find_all(tree, "symbol"):
            props = {unq(p[1]): unq(p[2]) for p in find_all(s, "property")}
            ref = props.get("Reference", "#")
            if ref.startswith("#"):
                continue
            total += 1
            lib = libs[unq(find(s, "lib_id")[1])]
            pins = {unq(find(p, "number")[1]) for u in find_all(lib, "symbol") for p in find_all(u, "pin")}
            fp = props.get("Footprint", "")
            pads = pads_of(fp) if fp else None
            if pads is None:
                bad.append("%s: no footprint or not found: %r" % (ref, fp))
            elif not pins <= pads:
                bad.append("%s: pins %s have no pad in %s" % (ref, sorted(pins - pads), fp))
    print("footprint fields filled: %d, symbols checked: %d, problems: %d" % (changed, total, len(bad)))
    for b in bad:
        print("  ", b)
    return len(bad)


if __name__ == "__main__":
    gbj()
    sys.exit(1 if apply() else 0)
