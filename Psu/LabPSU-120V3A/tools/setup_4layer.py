"""4-layer board setup (JLC04161H-7628), net classes and clearance rules.  Run with KiCad's python, KiCad closed.
Moves nothing."""
import json, os, re
import pcbnew

TOP = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PCB = os.path.join(TOP, "LabPSU.kicad_pcb")
PRO = os.path.join(TOP, "LabPSU.kicad_pro")

# name: (track width, clearance, net patterns)
CLASSES = {
    "MAINS": (1.0, 2.4, ["Net-(F2-Pad2)", "Net-(J2-Pin_?)"]),
    "POWER": (3.0, 0.6, ["VBUS", "VPRE", "/mains/BUSN", "/prereg_power/SW", "/cv_cc/E", "Net-(BR1-Pad2)",
                         "Net-(J1-Pin_?)", "Net-(C21-Pad1)"]),
    "HV": (0.5, 0.6, ["/prereg_power/VB", "Net-(U3-HO)", "Net-(Q1-G)", "/cv_cc/DRV", "Net-(D2-K)", "Net-(Q?-B)",
                      "Net-(Q?-E)", "Net-(Q7-C)", "Net-(Q8-D)", "Net-(R6-Pad2)", "Net-(R10-Pad1)", "Net-(R58-Pad2)",
                      "Net-(R3[789]-Pad2)", "Net-(R49-Pad2)", "Net-(R5[01]-Pad2)"]),
    "RETURN": (1.0, 0.2, ["GND", "CGND"]),
    "PANEL": (0.25, 0.2, ["GNDD", "+5D", "ISO12", "/digital/SDA_M", "/digital/SCL_M", "Net-(D14-A)", "Net-(D15-A)",
                          "Net-(J5-CC?)", "Net-(U13-*", "Net-(R78-Pad2)", "unconnected-(U13-*", "unconnected-(J5-*"]),
}

RULES = """(version 1)

# mains to everything else
(rule "mains isolation"
  (condition "A.NetClass == 'MAINS' && B.NetClass != 'MAINS'")
  (constraint clearance (min 8mm)))

# isolated panel to the power side (footprint pads among themselves and the PS4 module excepted)
(rule "panel isolation"
  (condition "A.NetClass == 'PANEL' && B.NetClass != 'PANEL' && !(A.Type == 'Pad' && B.Type == 'Pad') && !A.intersectsCourtyard('PS4') && !B.intersectsCourtyard('PS4')")
  (constraint clearance (min 2.5mm)))
"""


def stackup(nl):
    copper = lambda n, t: '(layer "%s" (type "copper") (thickness %s))' % (n, t)
    diel = lambda i, kind, t, er: ('(layer "dielectric %d" (type "%s") (thickness %s) (material "FR4") '
                                   '(epsilon_r %s) (loss_tangent 0.02))' % (i, kind, t, er))
    mask = lambda n: ['(layer "%s" (type "%s Solder Mask") (thickness 0.01))' % (n, "Top" if n[0] == "F" else "Bottom")]
    rows = (['(layer "F.SilkS" (type "Top Silk Screen"))', '(layer "F.Paste" (type "Top Solder Paste"))'] + mask("F.Mask")
            + [copper("F.Cu", 0.035), diel(1, "prepreg", 0.2104, 4.4), copper("In1.Cu", 0.0152),
               diel(2, "core", 1.065, 4.6), copper("In2.Cu", 0.0152), diel(3, "prepreg", 0.2104, 4.4),
               copper("B.Cu", 0.035)]
            + mask("B.Mask") + ['(layer "B.Paste" (type "Bottom Solder Paste"))',
                                '(layer "B.SilkS" (type "Bottom Silk Screen"))', '(copper_finish "None")',
                                '(dielectric_constraints no)'])
    return "(stackup" + nl + "".join("\t\t\t" + r + nl for r in rows) + "\t\t)"


def block_end(text, start):
    depth, i, q = 0, start, False
    while True:
        c = text[i]
        if c == '"' and text[i - 1] != "\\":
            q = not q
        elif not q:
            depth += (c == "(") - (c == ")")
            if depth == 0:
                return i + 1
        i += 1


def positions(b):
    return {f.GetReference(): (f.GetPosition().x, f.GetPosition().y, f.GetOrientationDegrees(), f.IsFlipped())
            for f in b.GetFootprints()}


def main():
    pro_text = open(PRO, encoding="utf-8").read()
    b = pcbnew.LoadBoard(PCB)
    before = positions(b)
    b.SetCopperLayerCount(4)
    pcbnew.SaveBoard(PCB, b)

    text = open(PCB, "rb").read().decode("utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    have = text.find("(stackup")
    if have >= 0:
        text = text[:have] + stackup(nl) + text[block_end(text, have):]
    else:
        m = re.search(r"\(setup\b", text)
        text = text[:m.end()] + nl + "\t\t" + stackup(nl) + text[m.end():]
    open(PCB, "wb").write(text.encode("utf-8"))

    # project file: start from the one on disk before pcbnew rewrote it
    pro = json.loads(pro_text)
    base = pro["net_settings"]["classes"][0]
    base.update(clearance=0.2, track_width=0.25, via_diameter=0.7, via_drill=0.3)
    classes, patterns = [base], []
    for prio, (name, (width, clear, pats)) in enumerate(CLASSES.items()):
        c = dict(base, name=name, priority=prio, track_width=width, clearance=clear)
        if width >= 1.0:
            c.update(via_diameter=1.2, via_drill=0.6)
        classes.append(c)
        patterns += [{"netclass": name, "pattern": p} for p in pats]
    pro["net_settings"].update(classes=classes, netclass_patterns=patterns)
    ds = pro["board"]["design_settings"]
    ds["rules"].update(min_clearance=0.15, min_track_width=0.15, min_via_diameter=0.7, min_through_hole_diameter=0.3,
                       min_via_annular_width=0.2, min_copper_edge_clearance=0.3)
    ds["track_widths"] = [0.0, 0.25, 0.5, 1.0, 2.0, 3.0, 4.0]
    ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.7, "drill": 0.3},
                            {"diameter": 1.2, "drill": 0.6}]
    open(PRO, "w", encoding="utf-8", newline="\n").write(json.dumps(pro, indent=2) + "\n")
    open(os.path.join(TOP, "LabPSU.kicad_dru"), "w", newline="\n").write(RULES)

    b = pcbnew.LoadBoard(PCB)
    after = positions(b)
    print("copper layers:", b.GetCopperLayerCount(), "| footprints moved:",
          [r for r in before if before[r] != after.get(r)] or "none")
    count, nets = {}, {}
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname():
                nets[p.GetNetname()] = p.GetNet().GetNetClassName()
    for n, c in nets.items():
        count[c] = count.get(c, 0) + 1
    print("nets per class:", count)


if __name__ == "__main__":
    main()
