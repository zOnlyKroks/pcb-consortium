from gen_common import *
from sheet_input_carrier import sheet_path


# ====================================================================== USB-C PD input
def build_power():
    S = Sheet("power_in.kicad_sch", "A3", [sheet_path("Power_USB")])
    S.text("USB-C PD input: HUSB238A (28 V EPR, falls back to 20 V), fuse, P-FET soft-start load switch, TVS, ferrite bead", (20, 25), 2.5, True)
    kw = dict(excl_sim="yes")
    # ---- connector
    j = S.sym("Connector:USB_C_Receptacle_USB2.0_16P", "J_USB", (50.8, 76.2), 0, old="J3", lab=(-10, -20, -10, -17, "left"), **kw)
    S.wire(j.p("SH"), j.p("A1"))
    S.gnd(j.p("A1"))
    S.nc(j.p("A8"))
    S.nc(j.p("B8"))
    # ---- fuse
    fh = S.sym("lcsc_imported:65600001009", "F_USB", (83.82, j.p("A4")[1]), 180, old="FH2", lab=(-5, -6, -5, 4, "left"), **kw)
    S.wire(j.p("A4"), fh.p(2))
    tp(S, "VBUS", (72.39, j.p("A4")[1]), key="TP_VBUS")
    # ---- HUSB238A
    u = S.sym("lcsc_imported:HUSB238A-BB001-QN16R", "U_PD", (140, 76.2), 0, old="U12", lab=(-25, -30, -25, 29, "left"), **kw)
    # CC lines
    S.wire(j.p("A5"), (96.52, j.p("A5")[1]), (96.52, u.p(3)[1]), u.p(3))
    S.wire(j.p("B5"), (99.06, j.p("B5")[1]), (99.06, u.p(4)[1]), u.p(4))
    # D-/D+  (the two pairs cross once)
    S.wire(j.p("A7"), (76.2, j.p("A7")[1]), (76.2, u.p(2)[1]), u.p(2))
    S.wire(j.p("B7"), (76.2, j.p("B7")[1]))
    S.wire(j.p("A6"), (73.66, j.p("A6")[1]), (73.66, u.p(1)[1]), u.p(1))
    S.wire(j.p("B6"), (73.66, j.p("B6")[1]))
    # strap pins
    r41 = R(S, "R_HVDCP", "R41", (106.68, u.p(7)[1] + 2.54), 0, **kw)
    S.wire(u.p(7), r41.p(1))
    S.gnd(r41.p(2))
    S.wire(u.p(12), (111.76, u.p(12)[1]))
    S.gnd((111.76, u.p(12)[1]))
    S.nc(u.p(13))
    S.wire(u.p(14), (111.76, u.p(14)[1]))
    S.gnd((111.76, u.p(14)[1]))
    r42 = R(S, "R_ISET", "R42", (109.22, u.p(10)[1] + 2.54), 0, **kw)
    S.wire(u.p(10), (109.22, u.p(10)[1]))
    S.gnd(r42.p(2))
    S.nc(u.p(9))
    r43 = R(S, "R_DBG", "R43", (109.22, u.p(6)[1] + 2.54), 0, **kw)
    S.wire(u.p(6), (109.22, u.p(6)[1]))
    S.gnd(r43.p(2))
    S.nc(u.p(8))
    S.nc(u.p(11))
    S.gnd(u.p(17))
    # supply of the chip
    S.wire(u.p(5), (170.18, u.p(5)[1]))
    c51 = C(S, "C_VDD", "C51", (170.18, u.p(5)[1] + 5.08), 0, **kw)
    S.wire((170.18, u.p(5)[1]), c51.p(1))
    S.gnd(c51.p(2))
    # protected rail  VBUS_F
    S.wire(fh.p(1), (91.44, fh.p(1)[1]))
    S.label("VBUS_F", (91.44, fh.p(1)[1]), 0)
    S.wire(u.p(16), (170.18, u.p(16)[1]))
    S.label("VBUS_F", (170.18, u.p(16)[1]), 0)
    c52 = C(S, "C_VBUS", "C52", (172.72, u.p(16)[1] + 5.08), 0, **kw)
    S.wire((170.18, u.p(16)[1]), (172.72, u.p(16)[1]), c52.p(1))
    S.gnd(c52.p(2))
    # ---- load switch
    gy = u.p(15)[1]
    q = S.sym("lcsc_imported:30P06_C18164395", "Q_PD", (230, gy), 0, old="Q6", mirror="x", lab=(5, -4, 5, 4, "left"), **kw)
    r45 = R(S, "R_GATE", "R45", (180.34, gy), 90, **kw)
    S.wire(u.p(15), r45.p(1))
    S.wire(r45.p(2), q.p("1"))
    r44 = R(S, "R_GPU", "R44", (198.12, gy - 7.62), 0, **kw)
    S.wire(r44.p(2), (198.12, gy))
    S.label("VBUS_F", r44.p(1), 90)
    d7 = S.sym("Device:D_Zener", "D_GATE", (205.74, gy - 6.35), 270, old="D7", lab=(2, -1, 2, 1.5, "left"), **kw)
    S.wire(d7.p(2), (205.74, gy))
    S.label("VBUS_F", d7.p(1), 90)
    c53 = C(S, "C_MILLER", "C53", (212.09, gy + 5.08), 0, **kw)
    S.wire((212.09, gy), c53.p(1))
    vy = q.p("2")[1]
    S.wire(c53.p(2), (212.09, vy + 5.08), (q.p("2")[0], vy + 5.08), q.p("2"))
    S.wire(q.p("3"), (q.p("3")[0], q.p("3")[1] - 5.08))
    S.label("VBUS_F", (q.p("3")[0], q.p("3")[1] - 5.08), 90)
    # ---- VIN: TVS + bead
    vin = vy + 5.08
    d6 = S.sym("lcsc_imported:SMBJ26A_C123820", "D_TVS", (240.03, vin + 5.08), 270, old="D6", lab=(2, -1, 2, 1.5, "left"), **kw)
    S.wire((q.p("2")[0], vin), d6.p(1))
    S.gnd(d6.p(2))
    tp(S, "VIN", (236.22, vin), key="TP_VIN")
    l3 = S.sym("lcsc_imported:BCMS403022I56010A", "L_BEAD", (254, vin), 0, old="L3", lab=(-5, -5, -5, 4, "left"), **kw)
    S.wire(d6.p(1), l3.p(1))
    S.label("VIN", (q.p("2")[0] + 2.54, vin), 0)
    S.power("+24V", l3.p(2))
    S.flag(l3.p(2))
    tp(S, "+24V", (l3.p(2)[0] + 5.08, vin), key="TP_24V")
    S.wire(l3.p(2), (l3.p(2)[0] + 5.08, vin))
    # ground flag + test point
    S.flag(j.p("A1"))
    tpg = tp(S, "GND", (63.5, 99.06), key="TP_GND")
    S.gnd((63.5, 99.06))
    # ---- spec
    spec(S, "VBUS", ["J_USB.A4", "J_USB.A9", "J_USB.B4", "J_USB.B9", "F_USB.2", "TP_VBUS.1"])
    spec(S, "VBUS_F", ["F_USB.1", "U_PD.16", "C_VBUS.1", "R_GPU.1", "D_GATE.1", "Q_PD.3"])
    spec(S, "CC1", ["J_USB.A5", "U_PD.3"])
    spec(S, "CC2", ["J_USB.B5", "U_PD.4"])
    spec(S, "DM", ["J_USB.A7", "J_USB.B7", "U_PD.2"])
    spec(S, "DP", ["J_USB.A6", "J_USB.B6", "U_PD.1"])
    spec(S, "HVDCP", ["U_PD.7", "R_HVDCP.1"])
    spec(S, "ISET", ["U_PD.10", "R_ISET.1"])
    spec(S, "DBG", ["U_PD.6", "R_DBG.1"])
    spec(S, "VDD", ["U_PD.5", "C_VDD.1"])
    spec(S, "GATE", ["U_PD.15", "R_GATE.1"])
    spec(S, "G", ["R_GATE.2", "Q_PD.1", "R_GPU.2", "D_GATE.2", "C_MILLER.1"])
    spec(S, "VIN", ["Q_PD.2", "C_MILLER.2", "D_TVS.1", "L_BEAD.1", "TP_VIN.1"])
    spec(S, "+24V", ["L_BEAD.2", "TP_24V.1"])
    spec(S, "GND", ["J_USB.A1", "J_USB.A12", "J_USB.B1", "J_USB.B12", "J_USB.SH", "U_PD.12", "U_PD.14", "U_PD.17",
                    "R_HVDCP.2", "R_ISET.2", "R_DBG.2", "C_VDD.2", "C_VBUS.2", "D_TVS.2", "TP_GND.1"])
    return S


# ====================================================================== linear regulators
def build_regs():
    S = Sheet("regulators.kicad_sch", "A4", [sheet_path("Regulators")])
    S.text("Supplies: +24 V -> TPS62933F buck (1.2 MHz, forced PWM) -> +12 V gate drive -> L7805 -> +5 V analogue", (20, 25), 2.5, True)
    kw = dict(excl_sim="yes")
    # ---- 12 V buck, RT = GND -> 1.2 MHz, FB divider 140k/10k -> 12.0 V
    Ux, Y = 95.25, 55.88
    u = S.sym("lcsc_imported:TPS62933FDRLR", "U_12V", (Ux, Y), 0, old="UBUCK", lab=(-8, -12, -8, 11, "left"), **kw)
    rt = u.p(1)
    S.wire(rt, (Ux - 12.7, rt[1]))
    S.gnd((Ux - 12.7, rt[1]))                                   # RT -> GND: 1.2 MHz
    S.nc(u.p(2))                                                  # EN open = enabled (EN max 6 V, cannot tie to VIN)
    vin = u.p(3)
    S.wire(vin, (Ux - 16.51, vin[1]))
    S.power("+24V", (Ux - 16.51, vin[1]))
    gp = u.p(4)
    S.wire(gp, (Ux - 12.7, gp[1]))
    S.gnd((Ux - 12.7, gp[1]))
    dec(S, "C_IN12", "C29", (Ux - 24.13, Y + 3.81), rail="+24V", **kw)          # 10 uF 50 V
    dec(S, "C_IN12B", "C13", (Ux - 29.21, Y + 3.81), rail="+24V", **kw)         # 100 nF
    # SW -> L, boot cap BST-SW
    sw, bst, ss, fb = u.p(5), u.p(6), u.p(7), u.p(8)
    xs = Ux + 11.43
    ys = Y + 10.16
    S.wire(sw, (xs, sw[1]), (xs, ys))
    xb = Ux + 16.51
    cb = C(S, "C_BST", "C13", (xb, bst[1] + 2.54), 0, **kw)
    S.wire(bst, cb.p(1))
    S.wire(cb.p(2), (xb, ys))
    ind = S.sym("lcsc_imported:SWPA4020S6R8MT", "L_12V", (Ux + 30.48, ys), 0, old="LBUCK", lab=(-4, -3.5, -4, 3, "left"), **kw)
    S.wire((xs, ys), ind.p(1))
    S.junction((xb, ys))
    # soft start cap
    xss = Ux + 22.86
    css = C(S, "C_SS", "C13", (xss, ss[1] + 2.54), 0, value="10 nF", **kw)
    S.wire(ss, css.p(1))
    S.gnd(css.p(2))
    # output
    S.power("+12V", ind.p(2))
    dec(S, "C_O12A", "C35", (Ux + 42.0, ys + 3.81), rail="+12V", **kw)
    dec(S, "C_O12B", "C35", (Ux + 47.0, ys + 3.81), rail="+12V", **kw)
    dec(S, "C_O12C", "C36", (Ux + 52.0, ys + 3.81), rail="+12V", **kw)
    S.wire(ind.p(2), (Ux + 42.0, ind.p(2)[1]))      # visual tie to the output caps' rail
    # feedback divider
    xfb = Ux + 17.78
    fnode = Y - 12.7
    rt1 = R(S, "R_FBT", "R13", (xfb, fnode - 2.54), 0, value="140k", fields={"LCSC": "C22875"}, **kw)
    rb1 = R(S, "R_FBB", "R13", (xfb, fnode + 2.54), 0, value="10k", **kw)
    S.power("+12V", rt1.p(1))
    S.gnd(rb1.p(2))
    S.wire(fb, (Ux + 11.43, fb[1]), (Ux + 11.43, fnode), (xfb, fnode))
    S.wire(rt1.p(2), rb1.p(1))
    tp(S, "+12V", (Ux + 58.0, ind.p(2)[1]), key="TP_12V")
    S.wire((Ux + 42.0, ind.p(2)[1]), (Ux + 58.0, ind.p(2)[1]))
    # ---- 5 V LDO from +12 V
    u11 = S.sym("Regulator_Linear:L7805", "U_5V", (76.2, 124.46), 0, old="U11", lab=(-8, -11, -8, 11, "left"), **kw)
    S.wire(u11.p(1), (58.42, u11.p(1)[1]))
    S.power("+12V", (58.42, u11.p(1)[1]))
    cin5 = C(S, "C_IN5", "C1", (60.96, u11.p(1)[1] + 5.08), 0, **kw)
    S.wire((60.96, u11.p(1)[1]), cin5.p(1))
    S.gnd(cin5.p(2))
    S.gnd(u11.p(2))
    S.wire(u11.p(3), (104.14, u11.p(3)[1]))
    S.power("+5V", (104.14, u11.p(3)[1]))
    c39 = C(S, "C_O5A", "C39", (93.98, u11.p(3)[1] + 5.08), 0, **kw)
    c40 = C(S, "C_O5B", "C40", (99.06, u11.p(3)[1] + 5.08), 0, **kw)
    S.wire((93.98, u11.p(3)[1]), c39.p(1))
    S.wire((99.06, u11.p(3)[1]), c40.p(1))
    S.gnd(c39.p(2))
    S.gnd(c40.p(2))
    tp(S, "+5V", (96.52 + 5.08 + 2.54, u11.p(3)[1]), key="TP_5V")
    S.flag(ind.p(2))
    spec(S, "+24V", ["U_12V.3", "C_IN12.1", "C_IN12B.1"])
    spec(S, "+12V", ["L_12V.2", "C_O12A.1", "C_O12B.1", "C_O12C.1", "R_FBT.1", "TP_12V.1", "U_5V.1", "C_IN5.1"])
    spec(S, "+5V", ["U_5V.3", "C_O5A.1", "C_O5B.1", "TP_5V.1"])
    spec(S, "SW", ["U_12V.5", "C_BST.2", "L_12V.1"])
    spec(S, "BST", ["U_12V.6", "C_BST.1"])
    spec(S, "SS", ["U_12V.7", "C_SS.1"])
    spec(S, "FB", ["U_12V.8", "R_FBT.2", "R_FBB.1"])
    spec(S, "GND", ["U_12V.1", "U_12V.4", "U_5V.2", "C_IN12.2", "C_IN12B.2", "C_SS.2", "R_FBB.2", "C_O12A.2", "C_O12B.2", "C_O12C.2",
                    "C_IN5.2", "C_O5A.2", "C_O5B.2"])
    return S
