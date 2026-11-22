"""Create WK4.kicad_pcb from the schematic netlist and place everything (RF-aware).  No tracks.

Run with KiCad's python:  "C:/Program Files/KiCad/10.0/bin/python.exe" tools/make_pcb.py [--force]
Refuses to overwrite an existing board unless --force (the user edits the board in KiCad).

Board 110 x 96 mm, 4 layers (F.Cu signal+RF, In1 GND, In2 power, B.Cu signal).  All parts on F.Cu.
RF signal path is one line:  SMA (east edge) -> pi LPF -> PE4259 -> 7-pole LPF -> RFM01U7P  (row 1, flows west)
                             RFM01U7P gate -> match -> Si4463 TX                             (row 2, flows east)
"""
import os, subprocess, sys, xml.etree.ElementTree as ET
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
PRJ = os.path.normpath(os.path.join(HERE, ".."))
PCB = os.path.join(PRJ, "WK4.kicad_pcb")
SCH = os.path.join(PRJ, "WK4.kicad_sch")
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
STOCK_FP = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
SCRATCH = os.path.join(os.environ.get("TEMP", "."), "wk4")
FM, TM = pcbnew.FromMM, pcbnew.ToMM
X0, Y0, W, H = 100.0, 100.0, 110.0, 96.0
V = lambda x, y: pcbnew.VECTOR2I(FM(x), FM(y))


def export_netlist():
    os.makedirs(SCRATCH, exist_ok=True)
    out = os.path.join(SCRATCH, "wk4.xml")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, SCH], check=True, capture_output=True)
    return ET.parse(out).getroot()


def load_fp(libid):
    lib, name = libid.split(":")
    d = os.path.join(PRJ, "lib", lib + ".pretty") if lib == "WK4" else os.path.join(STOCK_FP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(d, name)
    if fp is None:
        raise KeyError(libid)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def build_board(root):
    b = pcbnew.NewBoard(PCB)
    comps = {}
    for c in root.find("components"):
        ref = c.get("ref")
        fields = {f.get("name"): f.text for f in (c.find("fields") if c.find("fields") is not None else [])}
        comps[ref] = dict(value=c.findtext("value"), fp=c.findtext("footprint"), tstamp=c.findtext("tstamps"),
                          path=c.find("sheetpath").get("tstamps"), fields=fields)
    nets = {}
    for n in root.find("nets"):
        name = n.get("name")
        if name.startswith("Net-("):
            name = name.replace("/", "{slash}")
        nets[name] = [(nd.get("ref"), nd.get("pin")) for nd in n.findall("node")]
    netitems = {}
    for name in nets:
        ni = pcbnew.NETINFO_ITEM(b, name)
        b.Add(ni)
        netitems[name] = ni
    padnet = {(ref, pin): netitems[name] for name, nodes in nets.items() for ref, pin in nodes}
    for ref, c in sorted(comps.items()):
        fp = load_fp(c["fp"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"].rstrip("/") + "/" + c["tstamp"].lstrip("/")))
        lc = c["fields"].get("LCSC Part #")
        if lc:
            fld = pcbnew.PCB_FIELD(fp, fp.GetNextFieldOrdinal(), "LCSC Part #")
            fld.SetText(lc)
            fld.SetVisible(False)
            fld.SetLayer(pcbnew.F_Fab)
            fp.Add(fld)
        for pad in fp.Pads():
            ni = padnet.get((ref, pad.GetNumber()))
            if ni is not None:
                pad.SetNet(ni)
        b.Add(fp)
    return b


def fp(b, ref):
    f = b.FindFootprintByReference(ref)
    if f is None:
        raise KeyError(ref)
    return f


def put(b, ref, x, y, rot=0):
    f = fp(b, ref)
    f.SetOrientationDegrees(rot)
    f.SetPosition(V(x, y))
    return f


def line(b, layer, x1, y1, x2, y2, w=0.1):
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(V(x1, y1))
    s.SetEnd(V(x2, y2))
    s.SetLayer(layer)
    s.SetWidth(FM(w))
    b.Add(s)


def outline(b):
    for (a, c, d, e) in ((X0, Y0, X0 + W, Y0), (X0 + W, Y0, X0 + W, Y0 + H), (X0 + W, Y0 + H, X0, Y0 + H), (X0, Y0 + H, X0, Y0)):
        line(b, pcbnew.Edge_Cuts, a, c, d, e, 0.1)


# ------------------------------------------------------------------ RF chain placement
PITCH = 4.2
Y1 = 108.0            # row 1 centre line (antenna -> PA)
Y2 = 124.0            # row 2 centre line (PA gate -> Si4463 TX)


def place_row(b, seq, x, y, d, side, srot=0):
    """seq = [('s'|'p', ref)] ; series parts sit on the line (srot), shunts hang to `side` (+1 south, -1 north):
    pad 1 (signal) lands on the line, pad 2 (GND) away from it.  Rot 90 puts pad 1 south of the centre, rot 270 north."""
    pos = {}
    for kind, ref in seq:
        if kind == "s":
            x += d * PITCH / 2
            put(b, ref, x, y, srot)
            pos[ref] = (x, y)
            x += d * PITCH / 2
        else:
            put(b, ref, x, y + side * 0.775, 270 if side > 0 else 90)
            pos[ref] = (x, y + side * 0.775)
    return x, pos


def plane(b, layer, netname, inset=0.3):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNet(b.FindNet(netname))
    z.SetZoneName(netname + "_plane")
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetMinThickness(FM(0.15))
    z.SetLocalClearance(FM(0.2))
    ol = z.Outline()
    ol.NewOutline()
    for (x, y) in ((X0 + inset, Y0 + inset), (X0 + W - inset, Y0 + inset), (X0 + W - inset, Y0 + H - inset), (X0 + inset, Y0 + H - inset)):
        ol.Append(FM(x), FM(y))
    b.Add(z)


def finish_board(b):
    b.SetCopperLayerCount(4)
    b.SetLayerName(pcbnew.In1_Cu, "GND")
    b.SetLayerName(pcbnew.In2_Cu, "PWR")
    b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    b.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
    plane(b, pcbnew.In1_Cu, "GND")
    plane(b, pcbnew.In2_Cu, "+3V3")
    for f in list(b.GetFootprints()):
        for z in list(f.Zones()):                           # ESP32 antenna keepout: WiFi/BLE are not used
            if z.GetIsRuleArea():
                f.Remove(z)
        for p in list(f.Pads()):
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and (p.GetNumber() == "" or f.GetReference() == "U3"):
                if f.GetReference() == "MK1":               # acoustic port hole: non-plated, no net
                    p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
                    p.SetNet(b.FindNet(""))
                else:                                       # QFN thermal-via pads (0.15 mm ring): replaced by the fan-out vias
                    f.Remove(p)
    for f in b.GetFootprints():
        r, v = f.Reference(), f.Value()
        big = f.GetReference()[0] in ("U", "J", "S", "D", "Q", "Y", "M")
        r.SetLayer(pcbnew.F_SilkS if big else pcbnew.F_Fab)
        r.SetTextSize(V(1.0, 1.0))
        r.SetTextThickness(FM(0.15))
        v.SetLayer(pcbnew.F_Fab)
        v.SetVisible(False)


def main():
    force = "--force" in sys.argv
    if os.path.exists(PCB) and not force:
        sys.exit("board exists; pass --force to rebuild (this discards manual edits!)")
    import gen_sch as G
    G.build()
    R = G.ROWS
    b = build_board(export_netlist())
    outline(b)
    EDGE = X0 + W

    # ---- row 1: SMA at the east edge, signal flows west
    j2 = put(b, "J2", EDGE, Y1, 0)
    right = max(TM(p.GetBoundingBox().GetRight()) for p in j2.Pads())
    jx = EDGE - (right - EDGE) - 0.25                 # copper >= 0.2 mm from the routed edge (JLC)
    j2.SetPosition(V(jx, Y1))
    x = jx - 2.2
    ant = [("p", "C31"), ("s", "L12"), ("p", "C30"), ("s", "C29")]
    x, pos = place_row(b, ant, x, Y1, -1, -1)
    u2x = x - 2.5
    put(b, "U2", u2x, Y1, 0)                       # RFC (pin5) east-middle, RF1 (pin1) west-top, RF2 (pin3) west-bottom
    x = u2x - 2.2
    pre = [("s", "C23"), ("p", "C22"), ("s", "L11"), ("p", "C21"), ("s", "L10"), ("p", "C20"), ("s", "L9"),
           ("p", "C19"), ("s", "C18"), ("p", "C17"), ("s", "L8")]
    x, pos = place_row(b, pre, x, Y1 - 0.65, -1, -1)
    # PA: rot 90 -> gate pad west-south, drain pad east-south, tab north (source)
    qx = x - 1.5 - 1.0
    put(b, "Q1", qx, Y1 - 0.65 - 1.95, 90)
    # drain feed: L7 choke south of the drain pad, supply ferrite + bulk to the east of it
    put(b, "L7", qx + 1.5, Y1 + 5.0, 90)
    put(b, "FB2", qx + 7.0, Y1 + 6.5, 0)
    put(b, "C24", qx + 11.5, Y1 + 9.5, 0)
    put(b, "C25", qx + 8.0, Y1 + 9.5, 0)
    put(b, "C26", qx + 11.5, Y1 + 12.5, 0)

    # ---- row 2: gate -> Si4463 TX, flows east
    gx = qx - 1.5
    put(b, "R3", gx - 3.0, Y1 + 5.5, 90)          # gate damping R + C
    put(b, "C14", gx - 3.0, Y1 + 8.5, 90)
    row2 = [("s", "L5"), ("p", "C13"), ("s", "C12"), ("s", "L4"), ("p", "C11"), ("s", "L3"), ("p", "C10"), ("s", "L2"),
            ("s", "C9")]
    x, pos2 = place_row(b, row2, gx, Y2, 1, 1, 180)
    u3x, u3y = x + 3.2, Y2 - 0.5                   # Si4463 pin 4 (TX) at (-1.93, +0.5) -> on the row-2 line
    put(b, "U3", u3x, u3y, 0)
    # TX choke + decoupling north of the TX node
    put(b, "L1", x - 1.0, Y2 - 4.5, 90)
    put(b, "C8", x - 4.0, Y2 - 4.5, 90)
    put(b, "Y1", u3x + 6.5, u3y - 6.0, 0)
    put(b, "C6", u3x - 4.0, u3y + 9.0, 90)
    put(b, "C7", u3x - 1.0, u3y + 9.0, 90)
    # bias network below the gate
    put(b, "L6", gx - 6.5, Y2 + 4.0, 90)
    put(b, "R4", gx - 9.5, Y2 + 6.0, 90)
    put(b, "R5", gx - 12.5, Y2 + 6.0, 90)
    put(b, "C15", gx - 9.5, Y2 + 9.5, 90)
    put(b, "C16", gx - 12.5, Y2 + 9.5, 90)
    # RX path: RF2 down to the balun north-west of the Si4463
    put(b, "C27", u2x - 2.5, Y1 + 4.0, 90)
    put(b, "C34", u3x - 4.0, Y2 - 9.0, 0)
    put(b, "C33", u3x - 6.5, Y2 - 12.0, 0)
    put(b, "L14", u3x - 6.5, Y2 - 14.5, 0)
    put(b, "L13", u3x - 9.5, Y2 - 13.5, 90)
    put(b, "C32", u3x - 12.0, Y2 - 13.5, 90)
    put(b, "C28", u2x + 3.2, Y1 + 3.0, 90)         # PE4259 VDD decoupling

    # ---- radio supply (quiet 3.3 V)
    put(b, "FB1", u3x + 6.0, u3y + 7.5, 0)
    put(b, "C5", u3x + 9.5, u3y + 10.5, 90)

    # ---- digital / audio / power (south part of the board)
    put(b, "U4", 176.0, 168.0, 0)                  # ESP32-S3-MINI-1, right under the Si4463 so the SPI stays short
    put(b, "C35", 166.0, 152.5, 90)
    put(b, "C36", 169.0, 152.5, 90)
    put(b, "R6", 160.0, 156.0, 90)
    put(b, "C37", 157.0, 156.0, 90)
    for i, ref in enumerate(("SW1", "SW2", "SW3", "SW4", "SW5", "SW6")):
        put(b, ref, 108.0 + 11.0 * i, 190.0, 0)
    put(b, "R7", 154.0, 140.0, 90)
    put(b, "D1", 158.0, 140.0, 0)
    put(b, "MK1", 104.5, 140.0, 0)
    put(b, "C40", 108.5, 144.0, 90)
    put(b, "U5", 130.0, 168.0, 0)                  # MAX98357A
    put(b, "R13", 124.0, 162.0, 90)
    put(b, "C38", 130.0, 160.0, 0)
    put(b, "C39", 136.0, 160.0, 0)
    put(b, "J3", 146.0, 182.0, 90)                 # speaker pads
    put(b, "J1", EDGE - 3.0, 182.0, 90)            # USB-C, east edge
    put(b, "R1", 196.0, 166.0, 0)
    put(b, "R2", 196.0, 169.0, 0)
    put(b, "C1", 192.0, 176.0, 90)
    put(b, "C2", 192.0, 180.0, 90)
    put(b, "U1", 198.0, 156.0, 0)                  # AP2112K LDO
    put(b, "C3", 194.0, 160.0, 90)
    put(b, "C4", 202.0, 160.0, 90)
    # keep-alive load
    for i, ref in enumerate(("R8", "R9", "R10", "R11")):
        put(b, ref, 204.0, 140.0 + 3.2 * i, 0)
    put(b, "Q2", 197.0, 143.0, 0)
    put(b, "R12", 197.0, 148.0, 90)
    # remaining: (placed near their ICs by hand later)
    placed = set()
    for ref in [f.GetReference() for f in b.GetFootprints()]:
        pass
    finish_board(b)
    pcbnew.SaveBoard(PCB, b)
    print("wrote", PCB)


if __name__ == "__main__":
    main()
