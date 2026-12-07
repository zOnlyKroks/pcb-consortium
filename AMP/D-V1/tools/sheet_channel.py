from gen_common import *
from sheet_input_carrier import sheet_path

def decp(S, key, old, at, rail="+24V", value=None):
    c = S.sym("Device:C_Polarized_Small", key, at, 0, old=old, value=value)
    S.power(rail, c.p(1))
    S.gnd(c.p(2))
    return c


def half_bridge(S, sfx, Y, old):
    """one LM5106 half bridge; Y = y of the driver centre. old: dict of old refs"""
    k = lambda n: n + "_" + sfx
    u = S.sym("Driver_FET:LM5106SD", k("U_DRV"), (228.6, Y), 0, old=old["u"], lab=(-12, -15, -12, 15, "left"))
    S.power("+12V", u.p(1))
    # EN (left, top)
    ey = Y - 5.08
    S.wire(u.p(7), (213.36, ey))
    if sfx == "A":
        S.hlabel("EN", "input", (213.36, ey), 180)
    else:
        S.label("EN", (213.36, ey), 180, "right bottom")
    # dead-time resistor
    S.wire(u.p(6), (213.36, Y + 5.08))
    rr = R(S, k("R_RDT"), old["rdt"], (213.36, Y + 7.62), 0)
    S.gnd(rr.p(2))
    # exposed pad + VSS
    S.wire(u.p(9), u.p(11))
    S.gnd((228.6, Y + 12.7))
    # decoupling of the driver supply
    dec(S, k("C_VDD"), old["cvdd"], (210.82, Y - 12.7), rail="+12V")
    # bootstrap
    hb = u.p(2)
    cbs = C(S, k("C_BS"), old["cbs"], (243.84, Y - 12.7), 0)
    dbs = S.sym("Diode:1N4148", k("D_BS"), (248.92, Y - 7.62), 0, old=old["dbs"], lab=(-4, -3.5, -4, 3.5, "left"))
    S.wire(hb, (243.84, hb[1]), cbs.p(2))
    S.wire((243.84, hb[1]), dbs.p(1))
    S.power("+12V", dbs.p(2))
    S.label("SW_" + sfx, cbs.p(1), 90)
    # SW label at HS
    S.wire(u.p(4), (241.3, Y))
    S.label("SW_" + sfx, (241.3, Y), 0)
    # gate resistors
    rho = R(S, k("R_HO"), old["rho"], (248.92, Y - 2.54), 90)
    rlo = R(S, k("R_LO"), old["rlo"], (248.92, Y + 7.62), 90)
    S.wire(u.p(3), rho.p(1))
    S.wire(u.p(10), rlo.p(1))
    # FETs
    qh = S.sym("Transistor_FET:CSD18537NQ5A", k("Q_HI"), (266.7, Y - 7.62), 0, old=old["qh"], lab=(5, -4, 5, 4, "left"))
    ql = S.sym("Transistor_FET:CSD18537NQ5A", k("Q_LO"), (266.7, Y + 2.54), 0, old=old["ql"], lab=(5, -4, 5, 4, "left"))
    S.wire(rho.p(2), (256.54, rho.p(2)[1]), (256.54, qh.p(4)[1]), qh.p(4))
    S.wire(rlo.p(2), (256.54, rlo.p(2)[1]), (256.54, ql.p(4)[1]), ql.p(4))
    S.power("+24V", qh.p(5))
    S.gnd(ql.p(1))
    # switch node -> inductor -> output
    sw = ql.p(5)
    assert sw == qh.p(1), (sw, qh.p(1))
    ind = S.sym("Device:L", k("L"), (284.48, sw[1]), 90, old=old["l"], value="22 uH", fields={"LCSC": "C475917"})
    S.wire(sw, ind.p(1))
    S.label("SW_" + sfx, (sw[0] + 5.08, sw[1]), 0)
    tp(S, "SW_" + sfx, (sw[0] + 8.89, sw[1]), key="TP_SW_" + sfx)
    oy = sw[1]
    S.wire(ind.p(2), (302.26, oy))
    cout = C(S, k("C_OUT"), old["cout"], (292.1, oy + 5.08), 0)
    S.wire((292.1, oy), cout.p(1))
    S.gnd(cout.p(2))
    rz = R(S, k("R_ZOB"), old["rz"], (297.18, oy + 5.08), 0)
    S.wire((297.18, oy), rz.p(1))
    cz = C(S, k("C_ZOB"), old["cz"], (297.18, oy + 12.7), 0)
    S.wire(rz.p(2), cz.p(1))
    S.gnd(cz.p(2))
    tp(S, "OUT_" + sfx, (306.07, oy), key="TP_OUT_" + sfx)
    # nets
    spec(S, "EN", [k("U_DRV") + ".7"])
    spec(S, "RDT_" + sfx, [k("U_DRV") + ".6", k("R_RDT") + ".1"])
    spec(S, "HB_" + sfx, [k("U_DRV") + ".2", k("D_BS") + ".1", k("C_BS") + ".2"])
    spec(S, "SW_" + sfx, [k("U_DRV") + ".4", k("C_BS") + ".1", k("Q_HI") + ".1", k("Q_HI") + ".2", k("Q_HI") + ".3",
                          k("Q_LO") + ".5", k("L") + ".1", "TP_SW_" + sfx + ".1"])
    spec(S, "HO_" + sfx, [k("U_DRV") + ".3", k("R_HO") + ".1"])
    spec(S, "GHI_" + sfx, [k("R_HO") + ".2", k("Q_HI") + ".4"])
    spec(S, "LO_" + sfx, [k("U_DRV") + ".10", k("R_LO") + ".1"])
    spec(S, "GLO_" + sfx, [k("R_LO") + ".2", k("Q_LO") + ".4"])
    spec(S, "OUT_" + sfx, [k("L") + ".2", k("C_OUT") + ".1", k("R_ZOB") + ".1", "TP_OUT_" + sfx + ".1"])
    spec(S, "ZOB_" + sfx, [k("R_ZOB") + ".2", k("C_ZOB") + ".1"])
    spec(S, "+12V", [k("U_DRV") + ".1", k("D_BS") + ".2", k("C_VDD") + ".1"])
    spec(S, "+24V", [k("Q_HI") + ".5"])
    spec(S, "GND", [k("U_DRV") + ".9", k("U_DRV") + ".11", k("R_RDT") + ".2", k("C_VDD") + ".2", k("Q_LO") + ".1",
                    k("Q_LO") + ".2", k("Q_LO") + ".3", k("C_OUT") + ".2", k("C_ZOB") + ".2"])
    return u, ind


def build_channel():
    S = Sheet("channel.kicad_sch", "A3", [sheet_path("Channel_L"), sheet_path("Channel_R")])
    S.text("Class-D BTL channel: input stage, error integrator, PWM comparators, 2x half bridge, output filter", (20, 18), 2.5, True)

    # ------------------------------------------------------------------ VREF buffer (MCP6022 unit A)
    S.text("Local reference buffer", (20, 28), 1.8)
    ua = S.sym("Amplifier_Operational:MCP6022", "U_AMP", (45.72, 38.1), 0, unit=1, old="U6", lab=(-5, -9, -5, 9, "left"))
    S.hlabel("VBIAS", "input", (20.32, 35.56), 180)
    S.wire((20.32, 35.56), ua.p(3))
    S.wire(ua.p(2), (35.56, ua.p(2)[1]), (35.56, 45.72), (55.88, 45.72), (55.88, ua.p(1)[1]), ua.p(1))
    S.wire((55.88, ua.p(1)[1]), (60.96, ua.p(1)[1]))
    S.label("VREF", (60.96, ua.p(1)[1]), 0)
    up = S.sym("Amplifier_Operational:MCP6022", "U_AMP", (78.74, 38.1), 0, unit=3, old="U6", lab=(5, -1, 5, 2, "left"))
    S.power("+5V", up.p(8))
    S.gnd(up.p(4))
    dec(S, "C_BY1", "C26", (96.52, 38.1))

    # ------------------------------------------------------------------ input stage (pot, coupling, inverting amp)
    S.text("Input stage", (20, 62), 1.8)
    vol = pot_ref(S, "R_VOL", (35.56, 76.2))
    vol.props["Value"] = "10k"
    S.hlabel("IN", "input", (20.32, vol.p(1)[1]), 180)
    S.wire((20.32, vol.p(1)[1]), vol.p(1))
    S.gnd(vol.p(3))
    cin = C(S, "C_IN", "C15", (45.72, 76.2), 90)
    S.wire(vol.p(2), cin.p(1))
    rin = R(S, "R_IN", "R17", (53.34, 76.2), 90)
    S.wire(cin.p(2), rin.p(1))
    ub = S.sym("Amplifier_Operational:MCP6022", "U_AMP", (68.58, 73.66), 0, unit=2, old="U6", lab=(-5, -9, -5, 9, "left"))
    S.wire(rin.p(2), ub.p(6))
    S.wire(ub.p(5), (58.42, ub.p(5)[1]))
    S.label("VREF", (58.42, ub.p(5)[1]), 180, "right bottom")
    rfb = R(S, "R_FB", "R18", (68.58, 83.82), 90)
    cfb = C(S, "C_FBA", "C16", (68.58, 88.9), 90)
    nin = ub.p(6)
    S.wire((58.42, nin[1]), (58.42, 88.9))
    S.wire((58.42, 83.82), rfb.p(1))
    S.wire((58.42, 88.9), cfb.p(1))
    S.wire(rfb.p(2), (81.28, 83.82))
    S.wire(cfb.p(2), (81.28, 88.9))
    S.wire((81.28, 88.9), (81.28, ub.p(7)[1]))
    S.wire(ub.p(7), (81.28, ub.p(7)[1]))
    rao = R(S, "R_AUDO", "R20", (88.9, 73.66), 90)
    S.wire((81.28, 73.66), rao.p(1))
    rain = R(S, "R_AIN", "R23", (101.6, 73.66), 90)
    S.wire(rao.p(2), rain.p(1))
    caud = C(S, "C_AUD", "C18", (96.52, 78.74), 0)
    S.wire((96.52, 73.66), caud.p(1))
    S.gnd(caud.p(2))
    tp(S, "AUD", (93.98, 73.66), key="TP_AUD")

    # ------------------------------------------------------------------ error integrator (OPA357)
    S.text("Error integrator (differential, fed back from both switch nodes)", (104, 46), 1.8)
    ue = S.sym("lcsc_imported:OPA357AIDBVR", "U_ERR", (134.62, 73.66), 0, old="U9", lab=(7, -13, 7, 14, "left"))
    em, ep = ue.p(4), ue.p(3)
    # inverting side
    S.wire(rain.p(2), (109.22, 73.66), (109.22, em[1]), em)
    rsb = R(S, "R_SWB", "R25", (109.22, 64.77), 0)
    S.wire(rsb.p(2), (109.22, em[1]))
    S.label("SW_B", rsb.p(1), 90)
    S.wire((119.38, em[1]), (119.38, 58.42))
    cern = C(S, "C_ERN", "C23", (129.54, 58.42), 90)
    cero = C(S, "C_ERO", "C22", (139.7, 58.42), 90)
    S.wire((119.38, 58.42), cern.p(1))
    S.wire(cern.p(2), cero.p(1))
    rern = R(S, "R_ERN", "R27", (132.08, 50.8), 0)
    S.wire(rern.p(2), (132.08, 58.42))
    S.label("VREF", rern.p(1), 90)
    S.wire(ue.p(5), (121.92, ue.p(5)[1]))
    S.power("+5V", (121.92, ue.p(5)[1]))
    S.power("+5V", ue.p(6))
    S.gnd(ue.p(2))
    dec(S, "C_BY2", "C26", (147.32, 83.82))
    # non-inverting side
    S.wire((121.92, ep[1]), ep)
    rsa = R(S, "R_SWA", "R26", (114.3, ep[1]), 90)
    S.wire(rsa.p(2), (121.92, ep[1]))
    S.wire(rsa.p(1), (106.68, ep[1]))
    S.label("SW_A", (106.68, ep[1]), 180, "right bottom")
    rerp = R(S, "R_ERP", "R24", (121.92, 86.36), 0)
    S.wire((121.92, ep[1]), rerp.p(1))
    S.label("VREF", rerp.p(2), 270)
    cerp = C(S, "C_ERP", "C25", (129.54, 78.74), 90)
    S.wire((121.92, 78.74), cerp.p(1))
    cerv = C(S, "C_ERV", "C24", (132.08, 93.98), 0)
    S.wire(cerp.p(2), (132.08, 78.74), cerv.p(1))
    S.label("VREF", cerv.p(2), 270)
    rerv = R(S, "R_ERV", "R28", (139.7, 91.44), 0)
    S.wire((132.08, 88.9), rerv.p(1))
    S.label("VREF", rerv.p(2), 270)
    # error output
    eo = ue.p(1)
    S.wire(eo, (165.1, eo[1]))
    S.wire(cero.p(2), (149.86, 58.42), (149.86, eo[1]))
    tp(S, "ERR", (157.48, eo[1]), key="TP_ERR")

    # ------------------------------------------------------------------ PWM comparators (TLV3502)
    S.text("PWM comparators", (160, 46), 1.8)
    c1 = S.sym("lcsc_imported:TLV3502AID", "U_CMP", (177.8, 63.5), 0, unit=1, old="U8", lab=(-5, -9, -5, 9, "left"))
    c2 = S.sym("lcsc_imported:TLV3502AID", "U_CMP", (177.8, 101.6), 0, unit=2, old="U8", lab=(-5, -9, -5, 9, "left"))
    c3 = S.sym("lcsc_imported:TLV3502AID", "U_CMP", (203.2, 81.28), 0, unit=3, old="U8", lab=(5, -1, 5, 2, "left"))
    S.power("+5V", c3.p(8))
    S.gnd(c3.p(5))
    dec(S, "C_BY3", "C26", (193.04, 81.28))
    S.wire((165.1, c1.p(2)[1]), (165.1, c2.p(3)[1]))
    S.wire((165.1, c1.p(2)[1]), c1.p(2))
    S.wire((165.1, c2.p(3)[1]), c2.p(3))
    S.wire((162.56, c1.p(1)[1]), c1.p(1))
    S.hlabel("TRI", "input", (162.56, c1.p(1)[1]), 180)
    S.wire(c2.p(4), (167.64, c2.p(4)[1]))
    S.label("TRI", (167.64, c2.p(4)[1]), 180, "right bottom")
    tp(S, "PWM_A", (193.04, 63.5), key="TP_PWM_A")
    tp(S, "PWM_B", (193.04, 101.6), key="TP_PWM_B")

    # ------------------------------------------------------------------ half bridges
    S.text("Half bridge A", (205, 40), 1.8)
    S.text("Half bridge B", (205, 78.1), 1.8)
    oldA = dict(u="U1", rdt="R2", rho="R4", rlo="R3", qh="Q1", ql="Q2", dbs="D3", cbs="C3", cvdd="C1", l="L1",
                cout="C5", rz="R21", cz="C20")
    oldB = dict(u="U2", rdt="R5", rho="R6", rlo="R7", qh="Q3", ql="Q4", dbs="D4", cbs="C7", cvdd="C6", l="L2",
                cout="C9", rz="R31", cz="C41")
    ua_, la = half_bridge(S, "A", 63.5, oldA)
    ub_, lb = half_bridge(S, "B", 101.6, oldB)
    S.wire(c1.p(7), ua_.p(8))
    S.wire(c2.p(6), ub_.p(8))

    # ------------------------------------------------------------------ speaker terminal + sim load
    j1 = S.sym("Connector:Screw_Terminal_01x02", "J_SPK", (320.04, 80.01), 0, old="J1", lab=(0, -6, 0, -3.5, "left"))
    yA, yB = la.p(2)[1], lb.p(2)[1]
    S.wire((302.26, yA), (309.88, yA), (309.88, j1.p(1)[1]), j1.p(1))
    S.wire((302.26, yB), (312.42, yB), (312.42, j1.p(2)[1]), j1.p(2))
    S.label("OUT_A", (309.88, 69.85), 0)
    S.label("OUT_B", (312.42, 90.17), 0)
    rl = S.sym("Device:R_Small", "R_LOAD", (330.2, 81.28), 0, old="Rload1", lab=(2, -1, 2, 1.5, "left"))
    S.label("OUT_A", rl.p(1), 0)
    S.label("OUT_B", rl.p(2), 0)
    S.text("(simulation load, not on the PCB)", (326, 90), 1.2)
    spec(S, "OUT_A", ["J_SPK.1", "R_LOAD.1"])
    spec(S, "OUT_B", ["J_SPK.2", "R_LOAD.2"])

    # ------------------------------------------------------------------ DC-link decoupling bank
    S.text("DC-link decoupling (per channel)", (225, 138), 1.8)
    x = 230.0
    bank = []
    for i in range(2):
        bank.append(decp(S, "C_BULK%d" % i, "C27", (x, 150), value="470u"))
        x += 7.62
    for i in range(4):
        bank.append(dec(S, "C_DC10_%d" % i, "C29", (x, 150), rail="+24V"))
        x += 7.62
    for i in range(2):
        bank.append(dec(S, "C_DC1_%d" % i, "C4", (x, 150), rail="+24V"))
        x += 7.62
    for i in range(2):
        bank.append(dec(S, "C_DC100_%d" % i, "C34", (x, 150), rail="+24V"))
        x += 7.62

    # ------------------------------------------------------------------ remaining nets (spec)
    spec(S, "VBIAS", ["U_AMP.3"])
    spec(S, "VREF", ["U_AMP.2", "U_AMP.1", "U_AMP.5", "R_ERN.1", "R_ERP.2", "C_ERV.2", "R_ERV.2"])
    spec(S, "VOL", ["R_VOL.2", "C_IN.1"])
    spec(S, "IN", ["R_VOL.1"])
    spec(S, "N_CIN", ["C_IN.2", "R_IN.1"])
    spec(S, "N_INV", ["R_IN.2", "U_AMP.6", "R_FB.1", "C_FBA.1"])
    spec(S, "N_AUDO", ["U_AMP.7", "R_FB.2", "C_FBA.2", "R_AUDO.1"])
    spec(S, "AUD", ["R_AUDO.2", "C_AUD.1", "R_AIN.1", "TP_AUD.1"])
    spec(S, "N_ERN", ["R_AIN.2", "R_SWB.2", "U_ERR.4", "C_ERN.1"])
    spec(S, "SW_B", ["R_SWB.1"])
    spec(S, "X_N", ["C_ERN.2", "C_ERO.1", "R_ERN.2"])
    spec(S, "ERR", ["C_ERO.2", "U_ERR.1", "U_CMP.2", "U_CMP.3", "TP_ERR.1"])
    spec(S, "N_ERP", ["R_SWA.2", "R_ERP.1", "U_ERR.3", "C_ERP.1"])
    spec(S, "SW_A", ["R_SWA.1"])
    spec(S, "Y_P", ["C_ERP.2", "C_ERV.1", "R_ERV.1"])
    spec(S, "TRI", ["U_CMP.1", "U_CMP.4"])
    spec(S, "PWM_A", ["U_CMP.7", "U_DRV_A.8", "TP_PWM_A.1"])
    spec(S, "PWM_B", ["U_CMP.6", "U_DRV_B.8", "TP_PWM_B.1"])
    spec(S, "+5V", ["U_ERR.5", "U_ERR.6", "U_AMP.8", "U_CMP.8", "C_BY1.1", "C_BY2.1", "C_BY3.1"])
    spec(S, "GND", ["U_AMP.4", "U_CMP.5", "U_ERR.2", "C_BY1.2", "C_BY2.2", "C_BY3.2", "R_VOL.3", "C_AUD.2"])
    spec(S, "+24V", ["C_BULK0.1", "C_BULK1.1", "C_DC10_0.1", "C_DC10_3.1", "C_DC1_0.1", "C_DC100_1.1"])
    spec(S, "GND", ["C_BULK0.2", "C_BULK1.2", "C_DC10_0.2", "C_DC10_3.2", "C_DC1_0.2", "C_DC100_1.2"])
    return S
