"""Whole-supply behavioural simulation built straight from tools/design.py (ngspice.dll from KiCad).

Real: every resistor / capacitor of the control, sense, pass and output circuits, transistor and diode models (generic).
Behavioural: op-amps, comparators, optocouplers, TL494, and the buck switch (AVERAGED: no ripple, no spikes).
Not modelled: mains / rectifier (150 V source), DC-DC module noise, ADC, isolator.

python full_sim.py [scenario ...]
"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(TOP, "tools"))
sys.path.insert(0, os.path.normpath(os.path.join(TOP, "..", "..", "AMP", "D-V1", "tools")))
import design
from ngrun import run

SKIP = set("J1 F1 BR1 C1 C2 R1 R2 J2 F2 RV1 PS1 C3 PS2 C4 C5 PS3 R69 C6 U8 U10 J4 R65 R66 R67 R68 C36 J3 "
           "U3 Q1 D1 R17 R18 R19 C19 C20 C21 C23 L1 "
           "PS4 U12 U13 J5 C38 C39 C40 C41 C42 C43 D14 D15 R75 R76 R77 R78 SW1".split())

MODELS = """
.model npn_pass NPN(IS=3e-12 BF=110 BR=4 VAF=100 IKF=8 RB=1.5 RE=0.01 RC=0.03 CJE=2n CJC=500p TF=3n)
.model npn_drv  NPN(IS=1e-13 BF=90 VAF=100 IKF=2 RB=5 RC=0.1 CJE=400p CJC=120p TF=5n)
.model pnp_dp   PNP(IS=1e-13 BF=90 VAF=100 IKF=2 RB=5 RC=0.1 CJE=400p CJC=150p TF=5n)
.model pnp_sig  PNP(IS=1e-14 BF=120 VAF=100 RB=20 CJE=20p CJC=8p TF=1n)
.model nfet     NMOS(LEVEL=1 VTO=4 KP=20 RD=0.05)
.model d4148    D(IS=4n N=1.9 RS=0.6 CJO=4p TT=4n BV=100 IBV=1u)
.model d1n4007  D(IS=7n N=1.8 RS=0.04 CJO=10p BV=1000)
.model duf      D(IS=1n N=1.8 RS=0.02 CJO=60p TT=75n BV=1000)
.model dz18     D(IS=1n BV=18 IBV=5m RS=5)
.model dz15     D(IS=1n BV=15 IBV=5m RS=5)
.model dz47     D(IS=1n BV=4.7 IBV=5m RS=10)
.model dz51     D(IS=1n BV=5.1 IBV=5m RS=10)
.model dled     D(IS=1e-18 N=2 RS=5)
.model dideal   D(IS=1e-9 N=0.05)
.model dclamp   D(IS=1e-12 N=0.2 RS=10)

.subckt opamp inp inn out vp vn
B1 vn n1 I = max(-320u, min(320u, 1m*v(inp,inn)))
R1 n1 vn 100meg
C1 n1 vn 15.9p
Bhi hi vn V = max(0.2, v(vp,vn) - 0.2)
Blo lo vn V = 0.2
Dh n1 hi dclamp
Dl lo n1 dclamp
Bo o1 vn V = v(n1,vn)
Ro o1 out 60
Rin1 inp vn 1g
Rin2 inn vn 1g
.ends

.subckt comp inp inn out vss vcc
Bd d vss V = v(inn,inp) > 0 ? 1 : 0
Rd d c 1k
Cd c vss 1n
Bo out vss I = v(c,vss) > 0.5 ? (v(vcc,vss) > 3 ? v(out,vss)/60 : v(out,vss)/100meg) : v(out,vss)/100meg
Rin1 inp vss 100meg
Rin2 inn vss 100meg
.ends

.subckt pc817 a k e c
Vs a an 0
D1 an k dled
Bx 0 x I = max(0, i(Vs))*1m
Rx x 0 1k
Cx x 0 20n
Bc c e I = v(c,e) > 0 ? min(1.5*v(x), v(c,e)/150) : 0
Rleak c e 100meg
.ends
"""


def node(sheet, net):
    if net == "GND":
        return "0"
    key = net if (net in design.RAILS or net in design.HIER.get(sheet, [])) else sheet + "_" + net
    return key.replace("+", "p").replace("-", "m").lower()


def value(v):
    t = v.split()[0].split("/")[0]
    m = re.match(r"([0-9.]+)([pnumkMR]?)", t)
    mult = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6, "R": 1, "": 1}[m.group(2)]
    return float(m.group(1)) * mult


def netlist(override=None):
    override = override or {}
    out = []
    for sheet, parts in design.SHEETS.items():
        for p in parts:
            ref, lib, val, pins = p[0], p[1], override.get(p[0], p[2]), p[6]
            if ref in SKIP:
                continue
            n = {k: node(sheet, v) for k, v in pins.items() if v != "NC"}
            if lib.startswith("Device:R"):
                out.append("R%s %s %s %g" % (ref, n[1], n[2], value(val)))
            elif lib.startswith("Device:C"):
                out.append("C%s %s %s %g" % (ref, n[1], n[2], value(val)))
            elif lib.startswith("Device:D"):
                mod = {"1N4148W": "d4148", "1N4007": "d1n4007", "UF5408": "duf", "18V": "dz18", "15V": "dz15",
                       "4.7V": "dz47", "5.1V": "dz51"}[val]
                out.append("D%s %s %s %s" % (ref, n[2], n[1], mod))          # symbol pin 1 = cathode
            elif "Q_NPN" in lib:
                out.append("Q%s %s %s %s %s" % (ref, n[2], n[1], n[3], "npn_pass" if "4281" in val else "npn_drv"))
            elif "Q_PNP_BEC" in lib:
                out.append("Q%s %s %s %s pnp_sig" % (ref, n[3], n[1], n[2]))
            elif "Q_PNP" in lib:
                out.append("Q%s %s %s %s pnp_dp" % (ref, n[2], n[1], n[3]))
            elif "Q_NMOS" in lib:
                out.append("M%s %s %s %s %s nfet" % (ref, n[2], n[1], n[3], n[3]))
            elif "Dual_OpAmp" in lib:
                out.append("X%sa %s %s %s %s %s opamp" % (ref, n[3], n[2], n[1], n[8], n[4]))
                out.append("X%sb %s %s %s %s %s opamp" % (ref, n[5], n[6], n[7], n[8], n[4]))
            elif "Dual_Comparator" in lib:
                out.append("X%sa %s %s %s %s %s comp" % (ref, n[3], n[2], n[1], n[4], n[8]))
                out.append("X%sb %s %s %s %s %s comp" % (ref, n[5], n[6], n[7], n[4], n[8]))
            elif "PC817" in lib:
                out.append("X%s %s %s %s %s pc817" % (ref, n[1], n[2], n[3], n[4]))
            elif ref == "U1":      # 78L05
                out.append("B78 %s %s V = max(0, min(5, v(%s,%s) - 2))" % (n[1], n[2], n[3], n[2]))
            elif ref == "U2":      # TL494, averaged buck
                vcc, ref_, fb, dtc = n[12], n[14], n[3], n[4]
                out.append("Btlref %s 0 V = max(0, min(5, v(%s) - 2))" % (ref_, vcc))
                for k, (ip, im) in enumerate(((n[1], n[2]), (n[16], n[15]))):
                    out += ["Bea%d 0 ea%d I = max(-80u, min(80u, 5m*v(%s,%s)))" % (k, k, ip, im),
                            "Rea%d ea%d 0 10meg" % (k, k), "Cea%d ea%d 0 1n" % (k, k),
                            "Deah%d ea%d hi_ea dclamp" % (k, k), "Deal%d 0 ea%d dclamp" % (k, k),
                            "Beab%d eab%d 0 V = v(ea%d)" % (k, k, k), "Dor%d eab%d %s dideal" % (k, k, fb)]
                out += ["Vhiea hi_ea 0 3.6", "Ifb %s 0 0.3m" % fb, "Rfbmin %s 0 1meg" % fb,
                        "Bduty duty 0 V = v(%s) > 8 ? max(0, min(0.97, min((3.3 - v(%s))/3.0, (3.0 - v(%s))/3.0))) : 0"
                        % (vcc, fb, dtc),
                        "Bswv swa 0 V = v(duty)*max(0, v(vbus))", "Dsw swa swb dideal", "Vil swb swc 0",
                        "RLdcr swc swd 0.15", "L1 swd vpre 470u",
                        "Bibus vbus busn I = v(duty)*max(0, i(Vil))"]
            elif ref == "U6":      # DAC: sources added by the scenario
                pass
            elif ref in ("U7",):
                pass
            elif lib.startswith("Isolator:ISO"):
                pass
            else:
                raise ValueError("no model for %s (%s)" % (ref, lib))
    return out


def circuit(vset, iset, load, t_end, mains_off=None, override=None, extra=()):
    aux = "PWL(0 0 3m 12)" if mains_off is None else "PWL(0 0 3m 12 %g 12 %g 0)" % (mains_off, mains_off + 20e-3)
    cir = ["labpsu", MODELS] + netlist(override)
    cir += ["Vbus vbus_src busn PWL(0 0 2m 150)", "Rbus vbus_src vbus 0.4",
            "Vaux p12v 0 " + aux,
            # isolated modules follow the 12 V rail
            "Bp12f p12f_s cgnd V = v(p12v)", "Rp12f p12f_s p12f 3", "Bm12f cgnd m12f_s V = v(p12v)", "Rm12f m12f_s m12f 3",
            "B3v3 p3v3 gndd V = 3.3", "Rgndd gndd 0 1",
            "Bvset vset_s cgnd V = v(p5f,cgnd) > 3 ? v(vsc) : 0", "Rvset vset_s %s 100" % node("cv_cc", "VSET"),
            "Biset iset_s cgnd V = v(p5f,cgnd) > 3 ? v(isc) : 0", "Riset iset_s %s 100" % node("cv_cc", "ISET_D"),
            "Vvsc vsc 0 " + vset, "Visc isc 0 " + iset,
            "Bload cgnd lm I = " + load, "Vlm lm 0 0",
            "Rleak cgnd 0 10meg"]
    cir += list(extra)
    cir += [".options method=gear reltol=2e-3 abstol=1u vntol=100u itl4=200 gmin=1e-10",
            ".tran 2u %g 0 2u uic" % t_end]
    return "\n".join(cir)


def simulate(name, **kw):
    drv, e = "v(drv)", "v(e)"
    want = ["time", "v(cgnd)", "v(vpre)", "v(e)", "i(vlm)", drv, "v(duty)", "v(p12f)", "v(dtc)"]
    vecs, log = run(circuit(**kw), want)
    if vecs["time"] is None or vecs["time"][-1] < kw["t_end"] * 0.98:
        tail = [l for l in log.splitlines() if "rror" in l or "too small" in l or "singular" in l.lower()]
        raise RuntimeError("%s: simulation stopped early (%s) %s" % (name, vecs["time"] and vecs["time"][-1], tail[:4]))
    return vecs


# ------------------------------------------------------------------ helpers
def win(v, a, b, key):
    return [x for t, x in zip(v["time"], v[key]) if a <= t <= b]


def avg(x):
    return sum(x) / len(x)


def vpass(v, a, b):
    return [p - e for t, p, e in zip(v["time"], v["v(vpre)"], v["v(e)"]) if a <= t <= b]


def report(name, v, a, b, label=""):
    o = win(v, a, b, "v(cgnd)")
    i = win(v, a, b, "i(vlm)")
    vp = vpass(v, a, b)
    print("   %-22s Vout %7.2f V (ripple/osc %6.3f Vpp)  Iout %6.3f A (%.3f App)  pass %5.1f V"
          % (label or name, avg(o), max(o) - min(o), avg(i), max(i) - min(i), avg(vp)))


R = lambda ohm: "v(cgnd)/%g" % ohm
DC = lambda x: "DC %g" % x
VS = lambda volts: DC(volts / (480 / 19.6))            # DAC voltage for an output voltage
IS = lambda amps: DC(amps * 0.1 * (154 + 10) / 10)     # DAC voltage for a current limit


def sc_startup():
    print("power-up, set 60 V / 1 A, 60 ohm load")
    v = simulate("startup", vset=VS(60), iset=IS(2), load=R(60), t_end=90e-3)
    print("   peak Vout during power-up: %.1f V" % max(v["v(cgnd)"]))
    report("startup", v, 80e-3, 90e-3, "settled")


def sc_step():
    print("CV: set 60 V, load 600 ohm -> 22 ohm at 80 ms -> 600 ohm at 100 ms")
    v = simulate("step", vset=VS(60), iset=IS(3), load="v(cgnd)/(time>80m ? (time<100m ? 22 : 600) : 600)", t_end=120e-3)
    report("", v, 70e-3, 80e-3, "light load")
    print("   dip at load step: %.2f V   overshoot at release: %.2f V"
          % (60 - min(win(v, 80e-3, 85e-3, "v(cgnd)")), max(win(v, 100e-3, 110e-3, "v(cgnd)")) - 60))
    report("", v, 92e-3, 100e-3, "2.7 A")


def sc_cc():
    print("CC: set 60 V, limit 1 A, load 20 ohm")
    v = simulate("cc", vset=VS(60), iset=IS(1), load=R(20), t_end=100e-3)
    report("", v, 90e-3, 100e-3, "current limiting")


def sc_levels():
    for vv, rl in ((0.5, 100), (5, 5), (120, 40), (120, 1e5)):
        print("CV: set %g V, load %g ohm" % (vv, rl))
        v = simulate("lv", vset=VS(vv), iset=IS(3.0), load=R(rl), t_end=130e-3)
        report("", v, 115e-3, 130e-3, "settled")


def sc_short():
    print("short circuit at 60 V / 3 A at 80 ms (0.1 ohm)")
    v = simulate("short", vset=VS(60), iset=IS(3), load="v(cgnd)/(time>80m ? 0.1 : 60)", t_end=130e-3)
    print("   peak short-circuit current: %.1f A   after 1 ms: %.2f A   after 40 ms: %.2f A"
          % (max(win(v, 80e-3, 130e-3, "i(vlm)")), avg(win(v, 80.9e-3, 81.1e-3, "i(vlm)")), avg(win(v, 120e-3, 130e-3, "i(vlm)"))))
    print("   pass-stage voltage after 1 / 10 / 40 ms: %.0f / %.0f / %.0f V"
          % tuple(avg(vpass(v, 80e-3 + d, 80.3e-3 + d)) for d in (1e-3, 10e-3, 40e-3)))


def sc_down():
    print("down-programming: 60 V -> 5 V at 80 ms, no load")
    v = simulate("down", vset="PWL(0 %g 80m %g 80.1m %g)" % (60 / 24.49, 60 / 24.49, 5 / 24.49), iset=IS(3),
                 load=R(1e5), t_end=200e-3)
    o = v["v(cgnd)"]
    t5 = next((t for t, x in zip(v["time"], o) if t > 80e-3 and x < 6), None)
    print("   below 6 V after: %s   minimum %.2f V   final %.2f V"
          % ("%.1f ms" % ((t5 - 80e-3) * 1e3) if t5 else "not within 120 ms", min(win(v, 80e-3, 200e-3, "v(cgnd)")),
             avg(win(v, 190e-3, 200e-3, "v(cgnd)"))))


def sc_poweroff():
    print("mains off at 80 ms, set 24 V, 100 ohm")
    v = simulate("off", vset=VS(24), iset=IS(1), load=R(100), t_end=140e-3, mains_off=80e-3)
    print("   highest Vout after mains off: %.1f V (set 24 V)" % max(win(v, 80e-3, 140e-3, "v(cgnd)")))


def sc_capload():
    print("capacitive load 1000 uF at 30 V, load step 0.1 -> 1 A")
    v = simulate("cap", vset=VS(30), iset=IS(3), load="v(cgnd)/(time>100m ? 30 : 300)", t_end=140e-3,
                 extra=["Cxl cgnd cxm 1000u", "Rxl cxm 0 0.05"])
    report("", v, 125e-3, 140e-3, "settled")


def pass_stress(v, a, b):
    """peak current through the shunt and peak (V x I) per pass transistor."""
    ip = [(e - o) / 0.1 for t, e, o in zip(v["time"], v["v(e)"], v["v(cgnd)"]) if a <= t <= b]
    pw = [(p - e) * (e - o) / 0.1 / 4 for t, p, e, o in zip(v["time"], v["v(vpre)"], v["v(e)"], v["v(cgnd)"]) if a <= t <= b]
    return max(ip), max(pw)


def sc_stability():
    print("set-point step -5 % / back under various loads: overshoot and remaining oscillation")
    for vv, rl, cl, il in ((60, 1e5, 0, 3), (60, 600, 0, 3), (60, 20, 0, 3.2), (120, 1e5, 0, 3), (120, 40, 0, 3.2),
                           (3, 1e5, 0, 3), (3, 1, 0, 3.2), (30, 1e5, 100, 3), (30, 30, 4700, 3)):
        base = vv / (480 / 19.6)
        pwl = "PWL(0 %g 120m %g 120.01m %g 135m %g 135.01m %g)" % (base, base, base * 0.95, base * 0.95, base)
        extra = ["Cxl cgnd cxm %gu" % cl, "Rxl cxm 0 0.05"] if cl else []
        v = simulate("st", vset=pwl, iset=IS(il), load=R(rl), t_end=150e-3, extra=extra)
        tail = win(v, 148e-3, 150e-3, "v(cgnd)")
        up = max(win(v, 135e-3, 142e-3, "v(cgnd)")) - avg(tail)
        print("   %5g V, %8g ohm, %5g uF: final %7.2f V  overshoot %6.2f V  oscillation %6.3f Vpp"
              % (vv, rl, cl, avg(tail), up, max(tail) - min(tail)))


def sc_ccstab():
    print("current limit stability")
    for amps, rl, cl in ((0.01, 100, 0), (0.1, 1, 0), (1, 0.1, 0), (3, 0.1, 0), (3, 30, 0), (1, 10, 1000)):
        extra = ["Cxl cgnd cxm %gu" % cl, "Rxl cxm 0 0.05"] if cl else []
        v = simulate("cc", vset=VS(60), iset=IS(amps), load=R(rl), t_end=140e-3, extra=extra)
        i = [(e - o) / 0.1 for t, e, o in zip(v["time"], v["v(e)"], v["v(cgnd)"]) if t >= 130e-3]
        print("   limit %5g A into %5g ohm, %4g uF: %6.3f A, oscillation %6.3f App" % (amps, rl, cl, avg(i), max(i) - min(i)))


def sc_stress():
    for vv, load0 in ((60, 60.0), (120, 40.0), (120, 1e5)):
        print("hard short at %g V (load before: %g ohm)" % (vv, load0))
        v = simulate("sh", vset=VS(vv), iset=IS(3), load="v(cgnd)/(time>120m ? 0.1 : %g)" % load0, t_end=200e-3)
        ip, pw = pass_stress(v, 120e-3, 200e-3)
        print("   pass transistors: peak total current %.1f A, peak %.0f W per device, max voltage %.0f V"
              % (ip, pw, max(vpass(v, 120e-3, 200e-3))))
        t_ = v["time"]
        for lim in (3.6, 5.0):
            dur = sum(t_[k + 1] - t_[k] for k in range(len(t_) - 1)
                      if 120e-3 <= t_[k] and (v["v(e)"][k] - v["v(cgnd)"][k]) / 0.1 > lim)
            print("      time above %.1f A total: %.0f us" % (lim, dur * 1e6))
        for d in (0.2e-3, 5e-3, 20e-3, 60e-3):
            i = avg([(e - o) / 0.1 for t, e, o in zip(v["time"], v["v(e)"], v["v(cgnd)"]) if 120e-3 + d <= t <= 120.3e-3 + d])
            print("      +%5.1f ms: %5.2f A at %5.1f V" % (d * 1e3, i, avg(vpass(v, 120e-3 + d, 120.3e-3 + d))))
    print("short removed again at 60 V / 3 A")
    v = simulate("rec", vset=VS(60), iset=IS(3), load="v(cgnd)/(time>100m ? (time<130m ? 0.1 : 60) : 60)", t_end=200e-3)
    print("   overshoot after release: %.1f V above set" % (max(win(v, 130e-3, 200e-3, "v(cgnd)")) - 60))


def sc_startup_hi():
    for vv in (120, 5):
        print("power-up with set %g V, no load" % vv)
        v = simulate("su", vset=VS(vv), iset=IS(3), load=R(1e5), t_end=120e-3)
        print("   peak %.1f V (set %g V)" % (max(v["v(cgnd)"]), vv))


def sc_transition():
    for vv, amps in ((60, 1.0), (120, 0.5), (12, 0.2)):
        r_heavy, r_light = vv / amps / 3.0, vv / amps * 10.0
        print("CV <-> CC at %g V / %g A: load %g -> %g -> %g ohm" % (vv, amps, r_light, r_heavy, r_light))
        v = simulate("tr", vset=VS(vv), iset=IS(amps),
                     load="v(cgnd)/(time>120m ? (time<150m ? %g : %g) : %g)" % (r_heavy, r_light, r_light), t_end=200e-3)
        i = [(e - o) / 0.1 for t, e, o in zip(v["time"], v["v(e)"], v["v(cgnd)"]) if 120e-3 <= t <= 150e-3]
        print("   in CC: %.3f A, %.1f V   pass-current peak %.2f A   overshoot back in CV: %.2f V"
              % (avg([(e - o) / 0.1 for t, e, o in zip(v["time"], v["v(e)"], v["v(cgnd)"]) if 145e-3 <= t <= 150e-3]),
                 avg(win(v, 145e-3, 150e-3, "v(cgnd)")), max(i), max(win(v, 150e-3, 200e-3, "v(cgnd)")) - vv * 0.9947))


SCEN = {"transition": sc_transition, "stability": sc_stability, "ccstab": sc_ccstab, "stress": sc_stress, "startup_hi": sc_startup_hi,
        "startup": sc_startup, "step": sc_step, "cc": sc_cc, "levels": sc_levels, "short": sc_short, "down": sc_down,
        "poweroff": sc_poweroff, "capload": sc_capload}

if __name__ == "__main__":
    for s in (sys.argv[1:] or list(SCEN)):
        try:
            SCEN[s]()
        except Exception as ex:
            print("   FAILED:", ex)
        sys.stdout.flush()
