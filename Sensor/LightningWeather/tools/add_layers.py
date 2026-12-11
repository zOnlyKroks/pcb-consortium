"""Turn the current board into 4 layers (JLC04161H-7628 stackup):
    F.Cu  signal | In1.Cu  GND plane | In2.Cu  +3V3 plane ("PWR") | B.Cu  signal
and set one track width / one via size for the whole design (nothing here is high current).

Only adds layers, the stackup, two plane zones and an antenna keep-out on the inner layers; no footprint or track is touched.
The project rules are edited key by key in LightningWeather.kicad_pro (everything else the user set is kept):
  Default net class: track 0.30 mm, via 0.70 / 0.30 mm (0.2 mm annular ring, JLC standard tier), clearance 0.15 mm.
VBUS (5 V) is not a plane: it is routed on the signal layers (about 0.6 A peak, 0.3 mm is fine for the short runs).
Run with KiCad's python.  Backs up both files to $LW_SCRATCH/bak_layers first.
"""
import json, os, re, shutil, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_pcb as m

FM, TM = pcbnew.FromMM, pcbnew.ToMM
PRO = os.path.join(m.PRJ, "LightningWeather.kicad_pro")
BAK = os.path.join(os.environ.get("LW_SCRATCH", os.environ.get("TEMP", ".")), "bak_layers")
TRACK, VIA_D, VIA_H, CLEARANCE = 0.30, 0.70, 0.30, 0.15

STACKUP = '''\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "HAL lead-free")
\t\t\t(dielectric_constraints no)
\t\t)
'''


def board_rect(b):
    """Board outline as a rectangle (the outline is four Edge.Cuts lines)."""
    bb = b.GetBoardEdgesBoundingBox()
    return TM(bb.GetX()), TM(bb.GetY()), TM(bb.GetRight()), TM(bb.GetBottom())


def main():
    b = pcbnew.LoadBoard(m.PCB)
    if b.GetCopperLayerCount() == 4:
        sys.exit("already 4 layers")
    os.makedirs(BAK, exist_ok=True)
    for p in (m.PCB, PRO):
        shutil.copy2(p, os.path.join(BAK, os.path.basename(p)))
    gnd, pwr = b.FindNet("GND"), b.FindNet("+3V3")
    if gnd is None or pwr is None:
        sys.exit("GND / +3V3 net missing on the board")
    x1, y1, x2, y2 = board_rect(b)
    b.SetCopperLayerCount(4)
    b.SetLayerName(pcbnew.In1_Cu, "GND")
    b.SetLayerName(pcbnew.In2_Cu, "PWR")
    b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    b.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
    for layer, net, name in ((pcbnew.In1_Cu, gnd, "GND plane"), (pcbnew.In2_Cu, pwr, "+3V3 plane")):
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(net)
        z.SetLocalClearance(FM(0.3))
        z.SetMinThickness(FM(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetZoneName(name)
        ol = z.Outline()
        ol.NewOutline()
        inset = 0.4
        for (x, y) in ((x1 + inset, y1 + inset), (x2 - inset, y1 + inset), (x2 - inset, y2 - inset), (x1 + inset, y2 - inset)):
            ol.Append(FM(x), FM(y))
        b.Add(z)
    # no copper on any layer under the AS3935 antenna coil (plane or track would detune it / eat the field)
    l2 = b.FindFootprintByReference("L2")
    if l2 is not None:
        c = l2.GetPosition()
        lx, ly = TM(c.x), TM(c.y)
        k = pcbnew.ZONE(b)
        k.SetIsRuleArea(True)
        for fn in (k.SetDoNotAllowZoneFills, k.SetDoNotAllowTracks, k.SetDoNotAllowVias):
            fn(True)
        k.SetDoNotAllowPads(False)
        k.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
            ls.AddLayer(l)
        k.SetLayerSet(ls)
        k.SetZoneName("as3935 antenna all layers")
        ol = k.Outline()
        ol.NewOutline()
        for (x, y) in ((lx - 9.0, y1), (lx + 9.0, y1), (lx + 9.0, ly + 5.0), (lx - 9.0, ly + 5.0)):
            ol.Append(FM(x), FM(y))
        b.Add(k)
    # no copper on any layer under the module's PCB antenna (top 7 mm of the module body)
    u = [f for f in b.GetFootprints() if "ESP32-S3-WROOM" in f.GetValue()]
    if len(u) == 1:
        c = u[0].GetPosition()
        cx, cy = TM(c.x), TM(c.y)
        k = pcbnew.ZONE(b)
        k.SetIsRuleArea(True)
        k.SetDoNotAllowZoneFills(True)
        k.SetDoNotAllowTracks(True)
        k.SetDoNotAllowVias(True)
        k.SetDoNotAllowPads(False)
        k.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
            ls.AddLayer(l)
        k.SetLayerSet(ls)
        k.SetZoneName("antenna all layers")
        ol = k.Outline()
        ol.NewOutline()
        # module antenna end is at the board top edge here; cover its width plus 1 mm each side, 7 mm deep
        top = cy - 12.0
        for (x, y) in ((cx - 10.0, top - 0.5), (cx + 10.0, top - 0.5), (cx + 10.0, top + 6.9), (cx - 10.0, top + 6.9)):
            ol.Append(FM(x), FM(y))
        b.Add(k)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(m.PCB, b)
    # stackup text
    txt = open(m.PCB, encoding="utf-8").read()
    mm = re.search(r"\n\t\t\(stackup\n.*?\n\t\t\)\n", txt, re.S)
    if mm:
        txt = txt[:mm.start() + 1] + STACKUP + txt[mm.end():]
    else:
        i = txt.index("\n\t(setup\n") + len("\n\t(setup\n")
        txt = txt[:i] + STACKUP + txt[i:]
    open(m.PCB, "w", encoding="utf-8").write(txt)

    # project rules: one track width, one via size
    d = json.load(open(PRO, encoding="utf-8"))
    ds = d["board"]["design_settings"]
    ds["track_widths"] = [0.0, TRACK]
    ds["via_dimensions"] = [{"diameter": VIA_D, "drill": VIA_H}]
    ds["rules"]["min_via_diameter"] = VIA_D
    ds["rules"]["min_via_annular_width"] = 0.2
    for cl in d["net_settings"]["classes"]:
        if cl["name"] == "Default":
            cl["track_width"] = TRACK
            cl["via_diameter"] = VIA_D
            cl["via_drill"] = VIA_H
            cl["clearance"] = CLEARANCE
    # Power class: boost output / battery / USB 5 V carry up to about 2 A
    classes = d["net_settings"]["classes"]
    if not any(cl["name"] == "Power" for cl in classes):
        pw = dict(next(cl for cl in classes if cl["name"] == "Default"))
        pw.update(name="Power", track_width=0.8, priority=0)
        classes.append(pw)
    d["net_settings"]["netclass_patterns"] = [{"netclass": "Power", "pattern": p} for p in ("+5V", "VBAT", "VBUS", "Net-(U2-SW)", "Net-(J2-Pin_1)")]
    ds["track_widths"] = [0.0, TRACK, 0.8]
    json.dump(d, open(PRO, "w", encoding="utf-8"), indent=2)
    print("4 layers: F.Cu / In1 GND / In2 +3V3 / B.Cu; Power class 0.8 mm; track", TRACK, "via", VIA_D, "/", VIA_H, "; backups in", BAK)


if __name__ == "__main__":
    main()
