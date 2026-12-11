"""Build LightningRound.kicad_pcb from the schematic netlist: 38 mm round outline, 4 layers, footprints with nets,
rough placement (bottom side = electronics, top side = OLED connector only). Run with KiCad's bundled python.

First hand-over generator: do NOT re-run once the board has been edited in KiCad.
"""
import math, os, re, subprocess, sys
import pcbnew

PRJ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
STOCK_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
KCLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
NET = os.path.join(PRJ, "tools", "_net.xml")
CX, CY, R = 100.0, 100.0, 19.0
mm = pcbnew.FromMM

subprocess.run([KCLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", NET, os.path.join(PRJ, "LightningRound.kicad_sch")],
               check=True, capture_output=True)
x = open(NET, encoding="utf-8").read()
comps = {}
for m in re.finditer(r'<comp ref="([^"]+)">(.*?)</comp>', x, re.S):
    fp = re.search(r'<footprint>([^<]*)</footprint>', m.group(2))
    val = re.search(r'<value>([^<]*)</value>', m.group(2))
    comps[m.group(1)] = (fp.group(1) if fp else "", val.group(1) if val else "")
pad_net = {}
for m in re.finditer(r'<net code="\d+" name="([^"]*)"[^>]*>(.*?)</net>', x, re.S):
    for ref, pin in re.findall(r'<node ref="([^"]+)" pin="([^"]+)"', m.group(2)):
        pad_net[(ref, pin)] = m.group(1)

# ref: (x, y, rotation, side)  -- mm relative to board centre, y down; side F = top, B = bottom
PLACE = {
    # top side: OLED connector only, on the right so it stays clear of the antenna keep-out
    "J3": (12.5, -3.5, 90, "F"), "C20": (7.5, -11.5, 0, "F"), "C21": (7.5, -13.7, 0, "F"),
    # lightning: antenna at the top edge, AS3935 close below it, away from USB-C and the ESP32
    "L1": (-1.0, -14.2, 0, "B"),
    "U5": (-10.0, -7.0, 0, "B"), "R10": (-10.5, -12.0, 0, "B"), "C18": (-14.0, -9.5, 90, "B"),
    "FB1": (-6.5, -2.5, 90, "B"), "C16": (-6.5, -5.5, 90, "B"), "C17": (-9.5, -2.0, 0, "B"),
    # MCU
    "U4": (3.0, -1.0, 0, "B"),
    "C7": (-1.5, -7.3, 0, "B"), "C8": (0.8, -7.3, 0, "B"), "C9": (3.0, -7.3, 0, "B"), "C10": (5.2, -7.3, 0, "B"),
    "C11": (7.4, -7.3, 0, "B"), "C6": (-1.0, -9.5, 0, "B"), "C12": (3.0, -9.5, 0, "B"),
    "Y1": (2.0, 5.6, 0, "B"), "C14": (5.3, 5.6, 90, "B"), "C15": (-1.3, 5.6, 90, "B"),
    "R6": (8.5, 4.0, 90, "B"), "C13": (10.5, 4.0, 90, "B"), "SW1": (14.5, 4.5, 0, "B"),
    "R5": (-2.5, 3.2, 0, "B"), "SW2": (11.5, -9.0, 90, "B"),
    "R7": (-6.5, 1.5, 0, "B"), "D2": (-10.0, 1.5, 0, "B"),
    # power: charger left, LDO / battery right, USB-C at the bottom edge
    "J1": (0.0, 14.5, 0, "B"), "U1": (-6.5, 7.0, 0, "B"), "R1": (-3.0, 4.6, 0, "B"), "R2": (1.0, 8.6, 0, "B"),
    "U2": (-11.5, 8.5, 0, "B"), "C1": (-7.0, 10.8, 90, "B"), "R3": (-12.0, 11.8, 90, "B"), "C2": (-9.5, 13.2, 90, "B"),
    "D1": (-14.5, 3.8, 0, "B"), "R4": (-14.5, 5.8, 0, "B"),
    "J2": (-15.0, -0.5, 90, "B"),
    "Q1": (9.0, 8.0, 0, "B"), "R8": (7.0, 12.0, 90, "B"), "R9": (9.0, 12.5, 90, "B"),
    "C5": (11.5, 13.0, 90, "B"), "U3": (10.5, 0.5, 0, "B"), "C3": (13.5, 0.0, 90, "B"), "C4": (13.5, -3.5, 90, "B"),
}
missing = [r for r in comps if r not in PLACE]
assert not missing, missing

board = pcbnew.CreateEmptyBoard()
board.SetCopperLayerCount(4)
ds = board.GetDesignSettings()
ds.SetBoardThickness(mm(1.6))

nets = {}


def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]


def load(fpid):
    lib, name = fpid.split(":")
    path = os.path.join(PRJ, "lib", "LightningRound.pretty") if lib == "LightningRound" else os.path.join(STOCK_FP, lib + ".pretty")
    f = pcbnew.FootprintLoad(path, name)
    assert f is not None, fpid
    return f


for ref, (fpid, val) in sorted(comps.items()):
    f = load(fpid)
    f.SetReference(ref)
    f.SetValue(val)
    px, py, rot, side = PLACE[ref]
    f.SetPosition(pcbnew.VECTOR2I(mm(CX + px), mm(CY + py)))
    f.SetOrientationDegrees(rot)
    board.Add(f)
    if side == "B":
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    for pad in f.Pads():
        n = pad_net.get((ref, pad.GetNumber()))
        if n:
            pad.SetNet(net(n))

edge = pcbnew.PCB_SHAPE(board)
edge.SetShape(pcbnew.SHAPE_T_CIRCLE)
edge.SetCenter(pcbnew.VECTOR2I(mm(CX), mm(CY)))
edge.SetEnd(pcbnew.VECTOR2I(mm(CX + R), mm(CY)))
edge.SetLayer(pcbnew.Edge_Cuts)
edge.SetWidth(mm(0.1))
board.Add(edge)

# GND pour on inner layer 1 and bottom, 3V3 on inner 2 is left to the user's routing
zs = pcbnew.SHAPE_POLY_SET()
pts = [pcbnew.VECTOR2I(mm(CX + (R - 0.5) * math.cos(a * math.pi / 32)), mm(CY + (R - 0.5) * math.sin(a * math.pi / 32))) for a in range(64)]
zs.NewOutline()
for p in pts:
    zs.Append(p)
z = pcbnew.ZONE(board)
z.SetLayer(pcbnew.In1_Cu)
z.SetNet(net("GND"))
z.SetOutline(zs)
z.SetMinThickness(mm(0.15))
z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_AREA)
board.Add(z)

out = os.path.join(PRJ, "LightningRound.kicad_pcb")
board.Save(out)

# report: courtyard containment and overlaps
bad = 0
boxes = {}
for f in board.GetFootprints():
    cy = f.GetCourtyard(pcbnew.F_CrtYd if f.GetLayer() == pcbnew.F_Cu else pcbnew.B_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
    boxes[f.GetReference()] = (f.GetLayer() == pcbnew.F_Cu, bb)
    for c in (bb.GetLeft(), bb.GetRight()):
        for d in (bb.GetTop(), bb.GetBottom()):
            dist = math.hypot(pcbnew.ToMM(c) - CX, pcbnew.ToMM(d) - CY)
            if dist > R - 0.3 and f.GetReference() != "J1":
                print("OUTSIDE  %-4s corner %.1f mm from centre" % (f.GetReference(), dist))
                bad += 1
                break
        else:
            continue
        break
refs = sorted(boxes)
for i, a in enumerate(refs):
    for b in refs[i + 1:]:
        if boxes[a][0] == boxes[b][0] and boxes[a][1].Intersects(boxes[b][1]):
            print("OVERLAP  %s / %s" % (a, b))
            bad += 1
print("footprints:", len(boxes), "issues:", bad)
