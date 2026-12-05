from gen_common import *


def sheet_path(name):
    return "/%s/%s" % (ROOT, U("sheet/" + name))


# ====================================================================== INPUT (jack + series resistors)
def build_input():
    S = Sheet("input.kicad_sch", "A4", [sheet_path("Input")])
    S.text("Audio input - 6.35 mm stereo jack: tip = left, ring = right, sleeve = GND", (20, 30), 2.5, True)
    j = S.sym("Connector_Audio:AudioJack4", "J_IN", (60, 60), 0, old="J2", lab=(-5, -12, -5, -9, "left"))
    S.wire(j.p("S"), j.p("R2"))          # sleeve + ring switch contact -> GND
    S.gnd(j.p("S"))
    rr = R(S, "R_INR", "R30", (75.24, j.p("R1")[1]), 90, value="1k")
    S.wire(j.p("R1"), rr.p(1))
    rl = R(S, "R_INL", "R29", (75.24, 70.16), 90, value="1k")
    S.wire(j.p("T"), (68.58, j.p("T")[1]), (68.58, 70.16), rl.p(1))
    S.wire(rr.p(2), (95, rr.p(2)[1]))
    S.wire(rl.p(2), (95, rl.p(2)[1]))
    S.hlabel("IN_R", "output", (95, rr.p(2)[1]), 0)
    S.hlabel("IN_L", "output", (95, rl.p(2)[1]), 0)
    spec(S, "TIP", "J_IN.T R_INL.1")
    spec(S, "RING", "J_IN.R1 R_INR.1")
    spec(S, "GND", "J_IN.S J_IN.R2")
    spec(S, "IN_L", "R_INL.2")
    spec(S, "IN_R", "R_INR.2")
    return S


# ====================================================================== CARRIER (555 + triangle integrator + bias + enable)
def build_carrier():
    S = Sheet("carrier.kicad_sch", "A3", [sheet_path("Carrier")])
    S.text("Carrier: TLC555 square wave -> OPA357 integrator -> triangle around VBIAS (shared by both channels)", (20, 25), 2.5, True)
    # ---------------- 555 astable
    u5 = S.sym("Timer:TLC555xD", "U_555", (100, 90), 0, old="U5", lab=(8, -12, 8, 13, "left"))
    S.power("+5V", u5.p(8))
    S.gnd(u5.p(1))
    ry = u5.p(4)[1]
    S.wire(u5.p(4), (84.76, ry))                       # RST -> +5V
    S.power("+5V", (84.76, ry))
    S.wire(u5.p(5), (100, 75.0))                       # CONT -> label
    S.label("CONT", (100, 75.0), 0)
    c12 = S.sym("Device:C_Small", "C_CONT", (110, 70.0), 0, old="C12")
    S.label("CONT", c12.p(1), 0)
    S.gnd(c12.p(2))
    dec(S, "C_555", "C13", (120, 70.0))                # 555 / integrator supply bypass
    n1 = u5.p(7)[1]
    n2 = u5.p(2)[1]
    r11 = R(S, "R_PU", "R11", (80, 80.38), 0)
    S.power("+5V", r11.p(1))
    r12 = R(S, "R_DIS", "R12", (80, 92.54), 0)
    d2 = S.sym("Diode:1N4148", "D_TIM", (76, 91.27), 90, old="D2", lab=(-9, -2, -9, 1, "left"))
    S.wire(r11.p(2), r12.p(1))
    S.junction((80, n1))
    S.wire(u5.p(7), (76, n1), d2.p(2))               # DISCH node -> D2 anode (passes x=80)
    S.wire(u5.p(2), (85, n2), (76, n2), d2.p(1))     # TRIG node -> D2 cathode (passes R12 bottom at x=80)
    S.wire(u5.p(6), (85, u5.p(6)[1]), (85, n2))        # THRES joins TRIG
    S.wire(r12.p(2), (80, n2))
    c10 = C(S, "C_TIM", "C10", (85, 100.54), 0)
    S.wire((85, n2), c10.p(1))
    S.gnd(c10.p(2))
    # ---------------- integrator
    c14 = C(S, "C_AC", "C14", (118, 90), 90)
    S.wire(u5.p(3), c14.p(1))
    r16 = R(S, "R_INT", "R16", (128, 90), 90)
    S.wire(c14.p(2), r16.p(1))
    u7 = S.sym("lcsc_imported:OPA357AIDBVR", "U_INT", (150, 92.54), 0, old="U7", lab=(8, -12, 8, 13, "left"))
    nm = u7.p(4)
    S.wire(r16.p(2), nm)
    r19 = R(S, "R_FB", "R19", (150, 72), 90)
    c17 = C(S, "C_FB", "C17", (150, 66), 90)
    S.wire((135, nm[1]), (135, 66), c17.p(1))
    S.wire((135, 72), r19.p(1))
    out = u7.p(1)
    S.wire(out, (165.2, out[1]), (165.2, 66), c17.p(2))
    S.wire((165.2, 72), r19.p(2))
    S.wire((165.2, out[1]), (185, out[1]))
    S.hlabel("TRI", "output", (185, out[1]), 0)
    tp(S, "TRI", (175, out[1]))
    S.wire(u7.p(5), (137.3, u7.p(5)[1]))               # EN -> +5V
    S.power("+5V", (137.3, u7.p(5)[1]))
    S.power("+5V", u7.p(6))
    S.gnd(u7.p(2))
    # ---------------- bias divider  (VBIAS = +5V / 2, 10 uF)
    base = 118.0
    r13 = R(S, "R_BH", "R13", (134, base), 0)
    r14 = R(S, "R_BL", "R14", (134, base + 5.08), 0)
    S.power("+5V", r13.p(1))
    S.gnd(r14.p(2))
    S.wire(r13.p(2), r14.p(1))
    c11 = C(S, "C_BIAS", "C11", (139, base + 5.08), 0)
    tap = r13.p(2)[1]
    S.wire((134, tap), (139, tap), c11.p(1))
    S.gnd(c11.p(2))
    u7p = u7.p(3)
    S.wire((134, tap), (130, tap), (130, u7p[1]), u7p)
    S.wire((139, tap), (165, tap))
    S.hlabel("VBIAS", "output", (165, tap), 0)
    tp(S, "VBIAS", (152, tap))
    # ---------------- enable sequencing: slow RC so the gate drivers start after the carrier runs
    r1 = R(S, "R_EN", "R1", (40, 121.27), 0)
    d1 = S.sym("Diode:1N4148", "D_EN", (46, 121.27), 270, old="D1", lab=(2, -1, 2, 1.5, "left"))
    S.power("+5V", r1.p(1))
    S.power("+5V", d1.p(1))
    ey = 127.3
    S.wire(r1.p(2), (40, ey), (46, ey))
    S.wire(d1.p(2), (46, ey))
    c2 = C(S, "C_EN", "C2", (52, ey + 2.54), 0)
    S.wire((46, ey), c2.p(1))
    S.gnd(c2.p(2))
    S.wire((52, ey), (65, ey))
    S.hlabel("EN", "output", (65, ey), 0)
    spec(S, "CONT", "U_555.5 C_CONT.1")
    spec(S, "+5V", "U_555.8 U_555.4 R_PU.1 U_INT.5 U_INT.6 R_BH.1 R_EN.1 D_EN.1 C_555.1")
    spec(S, "GND", "U_555.1 C_CONT.2 C_555.2 C_TIM.2 U_INT.2 R_BL.2 C_BIAS.2 C_EN.2")
    spec(S, "N1", "U_555.7 R_PU.2 R_DIS.1 D_TIM.2")
    spec(S, "N2", "U_555.2 U_555.6 R_DIS.2 D_TIM.1 C_TIM.1")
    spec(S, "OUT555", "U_555.3 C_AC.1")
    spec(S, "N_AC", "C_AC.2 R_INT.1")
    spec(S, "N_INV", "R_INT.2 C_FB.1 R_FB.1 U_INT.4")
    spec(S, "TRI", "C_FB.2 R_FB.2 U_INT.1 TP_TRI.1")
    spec(S, "VBIAS", "R_BH.2 R_BL.1 C_BIAS.1 U_INT.3 TP_VBIAS.1")
    spec(S, "EN", "R_EN.2 D_EN.2 C_EN.1")
    return S
