"""Placement plan, board 100 x 100 mm.  x right, y down, all coordinates are footprint-bbox centres.
Left column x 0..36: jack, pots, carrier, USB PD input, regulators, USB-C + fuse.
Right: channel L (y 0..50) and channel R (y 50..100), identical layout, terminals on the right edge."""
import json
import os

W, H = 100.0, 100.0
G = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gen_spec.json")))["keys"]
GAP = 0.6


def K(fname, key, inst=0):
    return G["%s.kicad_sch|%s" % (fname, key)][inst]


def pack(sizes, refs, rect, pos, rot_ok=False, order=True):
    """shelf-pack refs (centre coords) into rect = (x0, y0, x1, y1)"""
    x0, y0, x1, y1 = rect
    refs = sorted(refs, key=lambda r: -sizes[r][1]) if order else list(refs)
    x, y, rowh = x0, y0, 0
    for r in refs:
        w, h = sizes[r]
        if x + w > x1 + 1e-6:
            x, y, rowh = x0, y + rowh + GAP, 0
        if y + h > y1 + 0.3:
            print("PACK OVERFLOW", r, rect)
        pos[r] = (x + w / 2, y + h / 2, 0)
        x += w + GAP
        rowh = max(rowh, h)
    return y + rowh


def OUTLINE(pcbnew):
    def f(b):
        pts = [(0, 0), (W, 0), (W, H), (0, H)]
        for i in range(4):
            a, c = pts[i], pts[(i + 1) % 4]
            s = pcbnew.PCB_SHAPE(b)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]), pcbnew.FromMM(a[1])))
            s.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(c[0]), pcbnew.FromMM(c[1])))
            s.SetWidth(pcbnew.FromMM(0.1))
            b.Add(s)
    return [f]


def channel(sizes, pos, inst, ox, oy):
    k = lambda key: K("channel", key, inst)
    def at(key, x, y, rot=0):
        pos[k(key)] = (ox + x, oy + y, rot)
    # ---- analog strip y 0..13
    an = ["C_BY1", "C_IN", "R_IN", "R_FB", "C_FBA", "R_AUDO", "R_AIN", "C_AUD", "R_SWB", "C_ERN", "C_ERO", "R_ERN", "C_BY2",
          "R_SWA", "R_ERP", "C_ERP", "C_ERV", "R_ERV", "C_BY3", "TP_AUD", "TP_ERR", "TP_PWM_A", "TP_PWM_B"]
    at("U_AMP", 5, 6.5)
    at("U_ERR", 14, 6.5)
    at("U_CMP", 23, 6.5)
    pack(sizes, [k(a) for a in an], (28.5, 0.8, ox + 63.5 - ox, 12.8), pos)
    # shift the packed analog parts into the channel frame
    for a in an:
        x, y, r = pos[k(a)]
        pos[k(a)] = (x + ox, y + oy, r)
    # ---- power stage
    at("C_BULK0", 7.5, 20.5)
    at("C_BULK1", 22.5, 20.5)
    dc = ["C_DC10_0", "C_DC10_1", "C_DC10_2", "C_DC10_3", "C_DC1_0", "C_DC1_1", "C_DC100_0", "C_DC100_1"]
    tmp = {}
    pack(sizes, [k(a) for a in dc], (30, 14.5, 50, 26.5), tmp)
    for r, (x, y, rr) in tmp.items():
        pos[r] = (x + ox, y + oy, rr)
    at("J_SPK", 57, 20.5)
    for s, gx in (("A", 0), ("B", 30)):
        at("Q_HI_" + s, gx + 5, 29.8)
        at("Q_LO_" + s, gx + 5, 35.8)
        at("U_DRV_" + s, gx + 13, 32.8)
        sm = ["R_RDT_" + s, "C_VDD_" + s, "C_BS_" + s, "D_BS_" + s, "R_HO_" + s, "R_LO_" + s]
        tmp = {}
        pack(sizes, [k(a) for a in sm], (gx + 17.5, 27.5, gx + 30, 38.5), tmp)
        for r, (x, y, rr) in tmp.items():
            pos[r] = (x + ox, y + oy, rr)
        at("L_" + s, gx + 9.5, 44.9)
        tmp = {}
        pack(sizes, [k(a) for a in ("C_OUT_" + s, "R_ZOB_" + s, "C_ZOB_" + s, "TP_SW_" + s, "TP_OUT_" + s)],
             (gx + 17.5, 40.5, gx + 31, 49.5), tmp)
        for r, (x, y, rr) in tmp.items():
            pos[r] = (x + ox, y + oy, rr)


def build(sizes):
    pos = {}
    ks = lambda f, key: K(f, key)
    # ---- channels
    channel(sizes, pos, 0, 36, 0)
    channel(sizes, pos, 1, 36, 50)
    # ---- jack + pots + series resistors
    pos[ks("input", "J_IN")] = (9, 19, 90)
    pos[K("channel", "R_VOL", 0)] = (28.5, 8, 0)
    pos[K("channel", "R_VOL", 1)] = (28.5, 24, 0)
    pack(sizes, [ks("input", "R_INL"), ks("input", "R_INR")], (18, 31.5, 36, 35.5), pos)
    # ---- carrier
    cr = [r for key, refs in G.items() if key.startswith("carrier.") for r in refs]
    pack(sizes, cr, (0.8, 37, 35.5, 62.5), pos)
    # ---- USB input
    pi = [r for key, refs in G.items() if key.startswith("power_in.") and not key.endswith(("|J_USB", "|F_USB")) for r in refs]
    pack(sizes, pi, (0.8, 63.5, 35.5, 76.5), pos)
    # ---- regulators
    pos[ks("regulators", "U_5V")] = (7.5, 83, 0)
    rg = [r for key, refs in G.items() if key.startswith("regulators.") and not key.endswith("|U_5V") for r in refs]
    pack(sizes, rg, (14.5, 76.5, 35.7, 89.5), pos)
    pos[ks("power_in", "J_USB")] = (6.5, 95, 0)
    pos[ks("power_in", "F_USB")] = (24.8, 95.1, 0)
    return pos
