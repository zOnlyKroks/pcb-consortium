"""Project rules + locked GND / +3V3 fan-out vias (the plane layers In1 = GND, In2 = +3V3 are not seen by Freerouting).

Run after make_pcb.py:  python tools/fanout.py
JLC standard tier: via 0.3 / 0.7 mm (0.2 ring), track/space >= 0.09 (we use 0.15 clearance), copper >= 0.2 mm from the edge.
"""
import json, math, os, sys
import pcbnew
from shapely.geometry import Point, LineString, box

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.normpath(os.path.join(HERE, ".."))
PCB = os.path.join(PRJ, "WK4.kicad_pcb")
PRO = os.path.join(PRJ, "WK4.kicad_pro")
FM, TM = pcbnew.FromMM, pcbnew.ToMM
X0, Y0, W, H = 79.99, 40.11, 100.23, 40.39
VIA_D, VIA_DR, CLR = 0.7, 0.3, 0.15
PLANE = {"GND": 0.3, "+3V3": 0.25}


def write_rules():
    pro = json.load(open(PRO, encoding="utf-8"))
    ds = pro["board"]["design_settings"]
    r = ds["rules"]
    r.update({"min_clearance": 0.1, "min_track_width": 0.1, "min_via_diameter": 0.7, "min_via_annular_width": 0.2,
              "min_through_hole_diameter": 0.3, "min_hole_clearance": 0.19, "min_hole_to_hole": 0.3,
              "min_copper_edge_clearance": 0.2, "min_silk_clearance": 0.0})
    ds["via_dimensions"] = [{"diameter": VIA_D, "drill": VIA_DR}]
    ns = pro.setdefault("net_settings", {})
    base = {"bus_width": 12, "clearance": 0.12, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2,
            "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1, "pcb_color": "rgba(0, 0, 0, 0.000)",
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.2, "via_diameter": VIA_D, "via_drill": VIA_DR,
            "wire_width": 6}
    classes = []
    for name, w in (("Default", 0.2), ("Power", 0.5), ("RF", 0.38)):
        c = dict(base); c.update({"name": name, "track_width": w, "priority": 0 if name == "Default" else 1})
        classes.append(c)
    ns["classes"] = classes
    ns["meta"] = {"version": 5}
    ns["netclass_patterns"] = [{"netclass": "Power", "pattern": p} for p in ("VBUS", "PA_VDD", "+3V3_RF", "+5V")]
    json.dump(pro, open(PRO, "w", encoding="utf-8"), indent=2)


def pad_poly(p, grow=0.0):
    bb = p.GetBoundingBox()
    return box(TM(bb.GetX()) - grow, TM(bb.GetY()) - grow, TM(bb.GetRight()) + grow, TM(bb.GetBottom()) + grow)


def main():
    write_rules()
    b = pcbnew.LoadBoard(PCB)
    pads = [(f.GetReference(), p) for f in b.GetFootprints() for p in f.Pads()]
    obst = []                                            # (geom, net)
    for ref, p in pads:
        if p.GetNumber() == "" and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
            continue                                      # paste-only apertures inside an exposed pad
        obst.append((pad_poly(p), p.GetNetname()))
        if p.GetDrillSize().x > 0:
            obst.append((Point(TM(p.GetPosition().x), TM(p.GetPosition().y)).buffer(TM(p.GetDrillSize().x) / 2 + 0.3), p.GetNetname()))
    for t in b.GetTracks():                               # RF routing done before the fan-out
        if t.Type() == pcbnew.PCB_VIA_T:
            obst.append((Point(TM(t.GetPosition().x), TM(t.GetPosition().y)).buffer(TM(t.GetWidth()) / 2), t.GetNetname()))
        else:
            obst.append((LineString([(TM(t.GetStart().x), TM(t.GetStart().y)), (TM(t.GetEnd().x), TM(t.GetEnd().y))]).buffer(TM(t.GetWidth()) / 2), t.GetNetname()))
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            pass
    inside = box(X0 + 0.6, Y0 + 0.6, X0 + W - 0.6, Y0 + H - 0.6)
    placed = []                                          # (geom, net)

    clr = [CLR + 0.02]

    def free(geom, net):
        if not inside.contains(geom):
            return False
        for g, n in obst + placed:
            if n != net and g.distance(geom) < clr[0]:
                return False
            if n == net and n != "" and False:
                pass
        return True

    vias = []

    def near_via(x, y, d=0.8):
        return any(math.hypot(x - vx, y - vy) < d for vx, vy in vias)

    def add_via(x, y, net, ni):
        vias.append((x, y))
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y)))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetWidth(FM(VIA_D)); v.SetDrill(FM(VIA_DR))
        v.SetNet(ni); v.SetLocked(True)
        b.Add(v)
        placed.append((Point(x, y).buffer(VIA_D / 2), net))

    def add_trk(x1, y1, x2, y2, w, net, ni):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(FM(x1), FM(y1))); t.SetEnd(pcbnew.VECTOR2I(FM(x2), FM(y2)))
        t.SetWidth(FM(w)); t.SetLayer(pcbnew.F_Cu); t.SetNet(ni); t.SetLocked(True)
        b.Add(t)
        placed.append((LineString([(x1, y1), (x2, y2)]).buffer(w / 2), net))

    nfan = 0
    skipped = []
    for ref, p in pads:
        net = p.GetNetname()
        if net not in PLANE or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or p.GetNumber() == "":
            continue
        if any(q.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and q.GetNetname() == net and p.HitTest(q.GetPosition()) for _, q in pads):
            continue                                      # exposed pad that already has its own thermal vias
        ni = p.GetNet()
        cx, cy = TM(p.GetPosition().x), TM(p.GetPosition().y)
        bb = p.GetBoundingBox()
        pw, ph = TM(bb.GetWidth()), TM(bb.GetHeight())
        w = PLANE[net]
        if pw > 2.4 and ph > 2.4:                       # exposed pad / tab: vias on a grid inside the pad
            n = 0
            gx = [cx + (i - (int(pw // 1.2) - 1) / 2) * 1.2 for i in range(int(pw // 1.2))]
            gy = [cy + (j - (int(ph // 1.2) - 1) / 2) * 1.2 for j in range(int(ph // 1.2))]
            for x in gx:
                for y in gy:
                    if not near_via(x, y) and free(Point(x, y).buffer(VIA_D / 2), net):
                        add_via(x, y, net, ni); n += 1
            nfan += n
            if n == 0:
                skipped.append(ref + "." + p.GetNumber())
            continue
        done = False
        rt = min(pw, ph) / 2
        for d in (1.25, 1.5, 1.8, 2.2, 2.7, 3.3, 1.0, 1.5, 2.0):
            clr[0] = CLR + 0.02 if d >= 1.25 and d != 2.0 else 0.11
            for k in range(16):
                a = k * math.pi / 8
                x, y = cx + d * math.cos(a), cy + d * math.sin(a)
                g = Point(x, y).buffer(VIA_D / 2)
                tr = LineString([(cx, cy), (x, y)]).buffer(w / 2)
                if not near_via(x, y) and free(g, net) and free(tr.difference(pad_poly(p, 0.01)), net):
                    add_trk(cx, cy, x, y, w, net, ni)
                    add_via(x, y, net, ni)
                    nfan += 1
                    done = True
                    break
            if done:
                break
        if not done and any(abs(vx - cx) < pw / 2 and abs(vy - cy) < ph / 2 for vx, vy in vias):
            done = True                                   # a via of this net already sits in the pad
        if not done and pw >= 1.0 and ph >= 1.0 and not near_via(cx, cy) and free(Point(cx, cy).buffer(VIA_D / 2), net):
            add_via(cx, cy, net, ni)                 # small exposed pad: via in pad
            nfan += 1
            done = True
        if not done:
            skipped.append(ref + "." + p.GetNumber())
    pcbnew.SaveBoard(PCB, b)
    print("fan-out vias:", nfan, " no room:", skipped)


if __name__ == "__main__":
    main()
