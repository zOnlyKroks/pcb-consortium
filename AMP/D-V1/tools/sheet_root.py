from gen_common import *
from sheet_input_carrier import sheet_path


def build_root():
    S = Sheet("D-V1.kicad_sch", "A3", ["/" + ROOT])
    S.text("D-V1: stereo discrete class-D amplifier (2 x BTL, 8 ohm), USB-C PD powered", (20, 18), 3.0, True)
    S.text("Top level: signal flow  Input -> Channel L / R   (Carrier is shared)   Power sheets have no signal pins", (20, 24), 1.8)
    # ---- sheets
    ui, pi = S.sheet("Input", "input.kicad_sch", (20, 40), (30, 15),
                     [("IN_L", "output", "R", 5.08), ("IN_R", "output", "R", 10.16)], 2, excl_sim=True)
    uc, pc = S.sheet("Carrier", "carrier.kicad_sch", (20, 80), (30, 20),
                     [("TRI", "output", "R", 5.08), ("VBIAS", "output", "R", 10.16), ("EN", "output", "R", 15.24)], 3)
    cp = [("IN", "input", "L", 5.08), ("TRI", "input", "L", 10.16), ("VBIAS", "input", "L", 15.24), ("EN", "input", "L", 20.32)]
    ul, pl = S.sheet("Channel_L", "channel.kicad_sch", (160, 30), (50, 35), cp, 4)
    ur, pr = S.sheet("Channel_R", "channel.kicad_sch", (160, 110), (50, 35), cp, 5)
    S.sheet("Power_USB", "power_in.kicad_sch", (20, 130), (30, 15), [], 6, excl_sim=True)
    S.sheet("Regulators", "regulators.kicad_sch", (20, 160), (30, 15), [], 7, excl_sim=True)
    # ---- audio
    a, b = pi["IN_L"], pl["IN"]
    S.wire(a, (100.33, a[1]), (100.33, b[1]), b)
    a, b = pi["IN_R"], pr["IN"]
    S.wire(a, (105.41, a[1]), (105.41, b[1]), b)
    S.label("IN_L", (120.65, pl["IN"][1]), 0)
    S.label("IN_R", (120.65, pr["IN"][1]), 0)
    # ---- shared carrier nets (labels)
    for n in ("TRI", "VBIAS", "EN"):
        p = pc[n]
        S.wire(p, (p[0] + 10.16, p[1]))
        S.label(n, (p[0] + 10.16, p[1]), 0)
        for pp in (pl[n], pr[n]):
            S.wire(pp, (pp[0] - 10.16, pp[1]))
            S.label(n, (pp[0] - 10.16, pp[1]), 180, "right bottom")
    # ---- simulation stimulus (not on the PCB)
    S.text("Simulation sources (not on the PCB)", (250, 28), 1.8)
    x = 255.0
    for nm, old, rail in (("V_24", "V2", "+24V"), ("V_12", "V1", "+12V"), ("V_5", "V4", "+5V")):
        v = S.sym("Simulation_SPICE:VDC", nm, (x, 45), 0, old=old, lab=(3, -1, 3, 1.5, "left"))
        S.power(rail, v.p(1))
        S.gnd(v.p(2))
        x += 15.0
    y = 80.0
    for nm, net in (("V_INL", "IN_L"), ("V_INR", "IN_R")):
        v = S.sym("Simulation_SPICE:VSIN", nm, (260, y), 0, old="V3", lab=(3, -1, 3, 1.5, "left"))
        S.label(net, v.p(1), 0)
        S.gnd(v.p(2))
        y += 25.0
    return S, (ui, uc, ul, ur)
