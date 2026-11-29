"""Placement of LabPSU.kicad_pcb.  Run with KiCad's python from the project folder.  Overwrites all footprint positions;
refuses to run once the board has tracks.

Big parts: fixed coordinates (BIG).  Small parts: placed greedily next to the pads they connect to, inside a region
that keeps the voltage domains apart (GROUPS).  Coordinates in mm from the board's top-left corner."""
import math, os, sys
import pcbnew

TOP = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PCB = os.path.join(TOP, "LabPSU.kicad_pcb")
OX, OY, W, H = 40.0, 30.0, 250.0, 180.0
mm, MM = pcbnew.ToMM, pcbnew.FromMM

BIG = {  # ref: (x, y, rot) of the footprint anchor
    # heatsink row: all mounting faces 3.5 mm inside the top edge (BR1 face assumed, check its datasheet)
    "BR1": (22, 5.9, 0), "Q1": (56, 5.9, 0), "D1": (75, 6.7, 0), "Q3": (108, 5.45, 0), "Q4": (130, 5.45, 0), "Q5": (152, 5.45, 0),
    "Q6": (174, 5.45, 0), "Q2": (195, 6.7, 0), "Q7": (209, 6.7, 0), "Q8": (222, 5.88, 0),
    # transformer input, bulk capacitors
    "F1": (8, 31, 90), "J1": (8, 52, 270), "C1": (32, 36, 0), "C2": (32, 74, 0), "R1": (62, 84, 90), "R2": (62, 114, 90),
    "R14": (42, 99, 0),
    # buck
    "C23": (59, 14, 0), "R19": (62, 22, 0), "C21": (97, 20, 0), "U3": (59.5, 33, 0), "L1": (71, 45, 270), "C22": (86, 41, 0),
    "PS2": (68, 66, 0),
    # pass stage and shunt
    "R21": (118.9, 13, 270), "R23": (140.9, 13, 270), "R25": (162.9, 13, 270), "R27": (184.9, 13, 270),
    "R29": (150, 43, 0), "D2": (118, 43, 0),
    # output
    "R33": (216, 16, 270), "R32": (232, 16, 270), "C24": (224, 86, 0), "D3": (220, 101, 0), "J3": (243, 88, 90),
    "U4": (206, 80, 0),
    # mains (primary side): keep 8 mm to everything else
    "J2": (8, 148, 270), "F2": (22, 169, 0), "RV1": (12, 128, 0), "PS1": (26, 148, 0),
    # 12 V, floating supplies
    "C3": (68, 160, 0), "PS3": (122, 118, 0), "U11": (112, 139, 0),
    # control ICs
    "U2": (84, 116, 0), "U5": (166, 66, 0), "U9": (166, 116, 0), "U6": (196, 112, 0), "U7": (212, 112, 0),
    "U8": (224, 126, 0), "U1": (136, 124, 0),
    # panel (GNDD); U10 and PS4 straddle the barrier
    "U10": (196, 141, 270), "PS4": (158, 138, 0), "U13": (200, 160, 0), "U12": (170, 156, 0),
    "J5": (196, 175.8, 0), "SW1": (214, 171, 0), "J4": (236, 160, 0),
}
HOLES = [(5, 5), (245, 5), (245, 175), (62, 175)]

# (region x0, y0, x1, y1, "refs")  -- order matters: earlier parts attract later ones
GROUPS = [
    ((55, 24, 65.5, 56), "C19 C20 R17 R18"),
    ((58, 58, 84, 90), "R69 C6 C7 C8 C4 C5"),
    ((104, 11, 201, 40), "R20 R22 R24 R26"),
    ((100, 36, 150, 60), "R28"),
    ((190, 12, 209, 70), "R31 D13 R30 D4 R34 R35"),
    ((62, 96, 110, 142), "C12 C11 C14 R13 R15 R16 R3 R4 R5 C13 C17 C18 R8 R11 R6 R7 R9 R10 R12 R71 C15 C16"),
    ((126, 108, 146, 136), "C9 C10"),
    ((98, 124, 118, 146), "D12 R70"),
    ((118, 134, 134, 148), "R72"),
    ((150, 50, 204, 104), "C27 C28 R36 R43 R44 R37 R38 R39 R40 C37 R41 R42 C25 R45 R46 R47 C26 R48 D5 D6 D7 D8 D9 D10 Q9"),
    ((150, 106, 186, 136), "C34 R58 R59 R60 D11 R61 R62 R73 R74 R63 R64"),
    ((188, 100, 236, 136), "C30 C29 C31 C32 C33 R49 R50 R51 R52 R53 R54 R55 R56 R57 C35 R65 R66"),
    ((188, 145, 214, 153), "C36 R67 R68"),
    ((148, 148, 186, 176), "C39 R75 C40 D14 C38"),
    ((148, 128, 157, 140), "C38"),
    ((182, 148, 232, 172), "C42 C41 C43 R78 R76 R77 D15"),
]
# decoupling / feedback parts that must sit at one particular pin: ref -> (anchor ref, anchor pin)
HINT = {
    "C19": ("U3", "7"), "C20": ("U3", "13"), "R17": ("Q1", "1"), "C12": ("U2", "12"), "C27": ("U5", "8"),
    "C28": ("U5", "4"), "C34": ("U9", "8"), "C30": ("U6", "1"), "C31": ("U7", "8"), "C32": ("U7", "4"),
    "C33": ("U8", "8"), "C35": ("U10", "1"), "C36": ("U10", "8"), "C42": ("U13", "15"), "C43": ("U13", "16"),
    "C9": ("U1", "3"), "C10": ("U1", "1"), "R20": ("Q3", "1"), "R22": ("Q4", "1"), "R24": ("Q5", "1"), "R26": ("Q6", "1"),
    "C39": ("PS4", "4"), "C38": ("PS4", "2"), "C6": ("PS2", "4"), "R76": ("J5", "A5"), "R77": ("J5", "B5"),
}
GLOBAL = ("GND", "CGND", "GNDD", "+12V", "+12F", "-12F", "+5F", "+5D")
MARGIN = 0.7


def box(fp):
    """courtyard bounding box in board mm, relative to the board origin"""
    fp.BuildCourtyardCaches()
    bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
    if bb.GetWidth() == 0:
        bb = fp.GetBoundingBox(False)
    return (mm(bb.GetLeft()) - OX, mm(bb.GetTop()) - OY, mm(bb.GetRight()) - OX, mm(bb.GetBottom()) - OY)


def hit(a, b, m=0.0):
    return a[0] < b[2] + m and b[0] < a[2] + m and a[1] < b[3] + m and b[1] < a[3] + m


def put(fp, x, y, rot):
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))


def pads(fp):
    return [(p.GetNumber(), p.GetNetname().split("/")[-1], mm(p.GetPosition().x) - OX, mm(p.GetPosition().y) - OY)
            for p in fp.Pads() if p.GetNumber()]


def main():
    b = pcbnew.LoadBoard(PCB)
    if len(b.GetTracks()):
        sys.exit("board has tracks: not touching it")
    fps = {f.GetReference(): f for f in b.GetFootprints() if not f.GetReference().startswith("H")}
    small = [r for _, spec in GROUPS for r in spec.split()]
    unplanned = sorted(set(fps) - set(BIG) - set(small))
    if unplanned or set(BIG) - set(fps):
        sys.exit("not planned: %s  unknown: %s" % (unplanned, sorted(set(BIG) - set(fps))))
    taken, placed, netpads = [], {}, {}

    def commit(ref):
        taken.append((ref, box(fps[ref])))
        placed[ref] = pads(fps[ref])
        for num, net, x, y in placed[ref]:
            netpads.setdefault(net, []).append((ref, x, y))

    for ref, (x, y, rot) in BIG.items():
        put(fps[ref], x, y, rot)
        commit(ref)
    for i, (x, y) in enumerate(HOLES):
        taken.append(("H%d" % (i + 1), (x - 4, y - 4, x + 4, y + 4)))

    # parts with two entries in GROUPS: the later region wins
    region = {r: reg for reg, spec in GROUPS for r in spec.split()}
    order = []
    for reg, spec in GROUPS:
        order += [r for r in spec.split() if region[r] == reg]
    failed = []
    for ref in order:
        fp, (x0, y0, x1, y1) = fps[ref], region[ref]
        shapes = {}
        for rot in (0, 90, 180, 270):
            put(fp, 0, 0, rot)
            shapes[rot] = (box(fp), pads(fp))
        hint = HINT.get(ref)
        target = None
        if hint:
            target = [(n, x, y) for num, n, x, y in placed[hint[0]] if num == hint[1]][0]
        best = None
        step = 0.5
        for rot, (bx, pl) in shapes.items():
            xs = [x0 - bx[0] + step * i for i in range(int(max(0, (x1 - bx[2]) - (x0 - bx[0])) / step) + 1)]
            ys = [y0 - bx[1] + step * i for i in range(int(max(0, (y1 - bx[3]) - (y0 - bx[1])) / step) + 1)]
            for x in xs:
                for y in ys:
                    cost = 0.0
                    for num, net, px, py in pl:
                        qx, qy = x + px, y + py
                        others = netpads.get(net)
                        if others:
                            d = min(abs(qx - ox) + abs(qy - oy) for _, ox, oy in others)
                            cost += d * (0.15 if net in GLOBAL else 1.0)
                        if target and net == target[0]:
                            cost += 6 * (abs(qx - target[1]) + abs(qy - target[2]))
                    cost += 0.01 * (abs(x - (x0 + x1) / 2) + abs(y - (y0 + y1) / 2)) + (0.05 if rot % 180 else 0)
                    if best and cost >= best[0]:
                        continue
                    r = (x + bx[0], y + bx[1], x + bx[2], y + bx[3])
                    if r[0] < 1 or r[1] < 1 or r[2] > W - 1 or r[3] > H - 1 or any(hit(r, t, MARGIN) for _, t in taken):
                        continue
                    best = (cost, x, y, rot)
        if not best:
            failed.append(ref)
            continue
        put(fp, best[1], best[2], best[3])
        commit(ref)

    # outline, mounting holes, barrier markings
    for d in list(b.GetDrawings()):
        b.RemoveNative(d)

    def line(a, c, layer, width=0.1):
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pcbnew.VECTOR2I(MM(OX + a[0]), MM(OY + a[1])))
        s.SetEnd(pcbnew.VECTOR2I(MM(OX + c[0]), MM(OY + c[1])))
        s.SetLayer(layer)
        s.SetWidth(MM(width))
        b.Add(s)

    def text(t, x, y, layer, size=2.0):
        s = pcbnew.PCB_TEXT(b)
        s.SetText(t)
        s.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
        s.SetLayer(layer)
        s.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        s.SetTextThickness(MM(size / 7))
        b.Add(s)

    for a, c in (((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))):
        line(a, c, pcbnew.Edge_Cuts, 0.15)
    U = pcbnew.Cmts_User
    for a, c in (((0, 112), (46, 112)), ((46, 112), (46, H))):
        line(a, c, U, 0.5)
    text("MAINS - 8 mm to all other copper", 24, 116, U)
    for a, c in (((144, H), (144, 141.5)), ((144, 141.5), (240, 141.5)), ((240, 141.5), (240, H))):
        line(a, c, U, 0.5)
    text("ISOLATED PANEL (GNDD)", 228, 146, U, 1.5)
    text("HEATSINK EDGE - insulate every tab", 125, -4, U)
    have = {f.GetReference() for f in b.GetFootprints()}
    lib = os.path.join(os.environ.get("KICAD10_FOOTPRINT_DIR", r"C:\Program Files\KiCad\10.0\share\kicad\footprints"),
                       "MountingHole.pretty")
    for i, (x, y) in enumerate(HOLES):
        ref = "H%d" % (i + 1)
        if ref in have:
            continue
        h = pcbnew.FootprintLoad(lib, "MountingHole_3.2mm_M3")
        h.SetReference(ref)
        h.SetBoardOnly(True)
        h.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
        b.Add(h)

    # report
    clash = [(a, c) for i, (a, ra) in enumerate(taken) for c, rc in taken[i + 1:] if hit(ra, rc, -0.05)]
    outside = [r for r, t in taken if t[0] < -0.1 or t[1] < -0.1 or t[2] > W + 0.1 or t[3] > H + 0.1]
    pcbnew.SaveBoard(PCB, b)
    print("placed %d of %d; failed: %s" % (len(placed), len(fps), failed or "none"))
    print("courtyard overlaps:", clash or "none")
    print("outside the board:", outside or "none")


if __name__ == "__main__":
    main()
