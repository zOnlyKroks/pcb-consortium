"""Loop gain, transients and DC error of the analog circuits, built from the netlist KiCad exports (macOS).

python3 analog_sim.py ac|dc|<full_sim scenario> ...      OPAMP=TPA2672 (default) or OPA2192

Behavioural op-amps (TPA2672 figures from datasheets/TPA2672.pdf), generic transistors, AVERAGED buck,
output relay closed. DAC, ADC, isolator, fans and MCU are not modelled.
"""
import ctypes, math, os, re, subprocess, sys, tempfile, types
from ctypes import CFUNCTYPE, POINTER, Structure, c_bool, c_char_p, c_double, c_int, c_short, c_void_p

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
LIB = "/Applications/KiCad/KiCad.app/Contents/PlugIns/sim/libngspice.dylib"
OPAMP = os.environ.get("OPAMP", "TPA2672")
#          GBW,  slew V/us, 2nd pole, swing to + / - rail, offset typ / max
OPAMPS = {"TPA2672": (10e6, 15, 10e6, 1.2, 1.0, 0.5e-3, 3e-3),     # 2nd pole gives the datasheet's 52 deg
          "OPA2192": (10e6, 20, 30e6, 0.2, 0.2, 5e-6, 25e-6)}


class VecInfo(Structure):
    _fields_ = [("name", c_char_p), ("type", c_int), ("flags", c_short), ("realdata", POINTER(c_double)),
                ("compdata", c_void_p), ("length", c_int)]


SEND_CHAR = CFUNCTYPE(c_int, c_char_p, c_int, c_void_p)
SEND_STAT = CFUNCTYPE(c_int, c_char_p, c_int, c_void_p)
CTRL_EXIT = CFUNCTYPE(c_int, c_int, c_bool, c_bool, c_int, c_void_p)
LOG = []
_cb = (SEND_CHAR(lambda s, i, u: LOG.append(s.decode(errors="replace")) or 0), SEND_STAT(lambda *a: 0),
       CTRL_EXIT(lambda *a: 0))
_ng = ctypes.CDLL(LIB)
_ng.ngGet_Vec_Info.restype = POINTER(VecInfo)
_ng.ngGet_Vec_Info.argtypes = [c_char_p]
_ng.ngSpice_Init(_cb[0], _cb[1], _cb[2], None, None, None, None)


def run(netlist, wanted, extra_cmds=("run",)):
    del LOG[:]
    lines = netlist.splitlines() + [".end"]
    arr = (c_char_p * (len(lines) + 1))(*[l.encode() for l in lines], None)
    _ng.ngSpice_Circ(arr)
    for c in extra_cmds:
        _ng.ngSpice_Command(c.encode())
    out = {}
    for n in wanted:
        vi = _ng.ngGet_Vec_Info(n.encode())
        out[n] = vi.contents.realdata[:vi.contents.length] if vi and vi.contents.realdata else None
    _ng.ngSpice_Command(b"destroy all")
    _ng.ngSpice_Command(b"remcirc")
    return out, "\n".join(LOG)


sys.modules["ngrun"] = types.SimpleNamespace(run=run)
sys.path.insert(0, HERE)
import full_sim as fs  # noqa: E402  (models, test bench and scenarios)


def kicad_netlist():
    path = os.path.join(tempfile.mkdtemp(), "n.net")
    subprocess.run([CLI, "sch", "export", "netlist", "-o", path, os.path.join(HERE, "..", "LabPSU.kicad_sch")],
                   check=True, capture_output=True)
    s = open(path).read()
    comps = {}
    for c in re.split(r"\(comp\s*\(ref ", s)[1:]:
        ref = re.match(r'"([^"]+)"', c)[1]
        comps[ref] = (re.search(r'\(value "([^"]*)"', c)[1],
                      re.search(r'\(sheetpath\s*\(names "([^"]*)"', c)[1].strip("/"), {})
    for blk in re.split(r"\(net\s*\(code ", s)[1:]:
        name = re.search(r'\(name "([^"]*)"\)', blk)[1]
        for ref, pin in re.findall(r'\(node\s*\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk):
            comps[ref][2][pin] = name
    return comps


COMPS = kicad_netlist()
NAMES = {"GND": "0", "CGND": "cgnd", "GNDD": "gndd", "+12F": "p12f", "-12F": "m12f", "+5F": "p5f", "+3V3D": "p3v3",
         "+12V": "p12v", "VBUS": "vbus", "VPRE": "vpre", "/mains/BUSN": "busn", "/cv_cc/E": "e", "/cv_cc/DRV": "drv",
         "/cv_cc/VSET": "vset_n", "/cv_cc/ISET_D": "iset_n", "/prereg_control/DTC": "dtc",
         "/prereg_power/DRV_EN": "drv_en", "Net-(D3-A)": "outn"}


def node(net):
    return NAMES.get(net) or "n_" + re.sub(r"\W", "_", net.replace("+", "p").replace("-", "m")).lower()


fs.node = lambda sheet, net: node({"VSET": "/cv_cc/VSET", "ISET_D": "/cv_cc/ISET_D"}[net])
SHEETS = ("cv_cc", "pass_stage", "output", "foldback", "protect", "digital", "prereg_control", "prereg_power",
          "supplies")
SKIP = set("J3 K1 Q16 D20 R112 U6 U8 U10 C36 R65 R66 R67 R68 U3 Q1 D1 R17 R18 R19 C19 C20 C21 C23 C5 R69 "
           "PS1 PS2 PS3 PS5 F2 RV1 C49 C50".split())
SMALL = ".model npn_sig NPN(IS=1e-14 BF=200 VAF=100 RB=20 CJE=10p CJC=4p TF=0.4n)\n"


def netlist(override=None, sheets=SHEETS, brk=None):
    out = ["Rk1 outn 0 0.02"]
    for ref, (val, sheet, pins) in COMPS.items():
        if sheet not in sheets and ref != "U1" or ref in SKIP:
            continue
        n = {int(k): node(v) for k, v in pins.items()}
        if ref.startswith(("R", "C")) and ref != "RV1":
            out.append("%s %s %s %g" % (ref, n[1], n[2], fs.value(val)))
        elif ref.startswith("L"):
            pass                                                    # L1 is part of the averaged buck
        elif ref.startswith("D"):
            mod = {"1N4148W": "d4148", "1N4007": "d1n4007", "UF5408": "duf", "18V": "dz18", "15V": "dz15",
                   "4.7V": "dz47", "5.1V": "dz51"}[val]
            out.append("%s %s %s %s" % (ref, n[2], n[1], mod))
        elif val in ("MJL4281A", "MJE15032"):
            out.append("%s %s %s %s %s" % (ref, n[2], n[1], n[3], "npn_pass" if "4281" in val else "npn_drv"))
        elif val == "MJE15033":
            out.append("%s %s %s %s pnp_dp" % (ref, n[2], n[1], n[3]))
        elif val in ("MMBT5401", "MMBT3906"):
            out.append("%s %s %s %s pnp_sig" % (ref, n[3], n[1], n[2]))
        elif val == "MMBT3904":
            out.append("%s %s %s %s npn_sig" % (ref, n[3], n[1], n[2]))
        elif val == "IRFP4229":
            out.append("M%s %s %s %s %s nfet" % (ref, n[2], n[1], n[3], n[3]))
        elif val == "TPA2672":
            for half, (ip, im, o) in (("a", (3, 2, 1)), ("b", (5, 6, 7))):
                onode = n[o]
                if brk == ref + half:                               # loop broken here for the AC analysis
                    out.append("Vinj %s oa_out DC 0 AC 1" % n[o])
                    onode = "oa_out"
                out.append("X%s%s %s %s %s %s %s opamp" % (ref, half, n[ip], n[im], onode, n[8], n[4]))
        elif val == "LM393":
            out.append("X%sa %s %s %s %s %s comp" % (ref, n[3], n[2], n[1], n[4], n[8]))
            out.append("X%sb %s %s %s %s %s comp" % (ref, n[5], n[6], n[7], n[4], n[8]))
        elif val == "PC817C":
            out.append("X%s %s %s %s %s pc817" % (ref, n[1], n[2], n[3], n[4]))
        elif ref == "U1":
            out.append("B78 %s %s V = max(0, min(5, v(%s,%s) - 2))" % (n[1], n[2], n[3], n[2]))
        elif ref == "U2":
            vcc, vref, fb, dtc = n[12], n[14], n[3], n[4]
            out.append("Btlref %s 0 V = max(0, min(5, v(%s) - 2))" % (vref, vcc))
            for k, (ip, im) in enumerate(((n[1], n[2]), (n[16], n[15]))):
                out += ["Bea%d 0 ea%d I = max(-80u, min(80u, 5m*v(%s,%s)))" % (k, k, ip, im),
                        "Rea%d ea%d 0 10meg" % (k, k), "Cea%d ea%d 0 1n" % (k, k),
                        "Deah%d ea%d hi_ea dclamp" % (k, k), "Deal%d 0 ea%d dclamp" % (k, k),
                        "Beab%d eab%d 0 V = v(ea%d)" % (k, k, k), "Dor%d eab%d %s dideal" % (k, k, fb)]
            out += ["Vhiea hi_ea 0 3.6", "Ifb %s 0 0.3m" % fb, "Rfbmin %s 0 1meg" % fb,
                    "Ven en_src 0 3.3", "Ren en_src drv_en 100k",
                    "Bduty duty 0 V = v(%s) > 8 && v(drv_en) > 1.5 ? max(0, min(0.97, min((3.3 - v(%s))/3.0, "
                    "(3.0 - v(%s))/3.0))) : 0" % (vcc, fb, dtc),
                    "Bswv swa 0 V = v(duty)*max(0, v(vbus))", "Dsw swa swb dideal", "Vil swb swc 0",
                    "RLdcr swc swd 0.15", "L1 swd vpre %s" % os.environ.get("L1", "390u"),
                    "Bibus vbus busn I = v(duty)*max(0, i(Vil))"]
        else:
            raise ValueError("no model for %s (%s)" % (ref, val))
    return out


def opamp_subckt(name, vos=0.0):
    gbw, sr, p2, hi, lo = OPAMPS[name][:5]
    gm = 1e-3
    c1 = gm / (2 * math.pi * gbw)
    return """.subckt opamp inp inn out vp vn
Vos inp ip %g
B1 vn n1 I = max(%g, min(%g, 1m*v(ip,inn)))
R1 n1 vn 1g
C1 n1 vn %g
Bhi hi vn V = max(%g, v(vp,vn) - %g)
Blo lo vn V = %g
Dh n1 hi dclamp
Dl lo n1 dclamp
Bp2 p2s vn V = v(n1,vn)
Rp2 p2s p2 1k
Cp2 p2 vn %g
Bo o1 vn V = v(p2,vn)
Ro o1 out 60
Rin1 ip vn 1g
Rin2 inn vn 1g
.ends
""" % (vos, -sr * 1e6 * c1, sr * 1e6 * c1, c1, lo, hi, lo, 1 / (2 * math.pi * 1e3 * p2))


BASE_MODELS = fs.MODELS


def models(name):
    head, rest = BASE_MODELS.split(".subckt opamp", 1)
    # LM393 is specified from 2 V; a higher threshold here trips the over-voltage latch falsely at power-up
    return (head + SMALL + opamp_subckt(name) + rest.split(".ends", 1)[1]).replace("v(vcc,vss) > 3 ?", "v(vcc,vss) > 2 ?")


fs.MODELS = models(OPAMP)
fs.netlist = netlist
DIV, ISC = 480 / 16.0, 0.1 * (124 + 10) / 10.0
fs.VS = lambda volts: "DC %g" % (volts / DIV)
fs.IS = lambda amps: "DC %g" % (amps * ISC)
_circuit = fs.circuit

def circuit(**kw):
    """full_sim's bench, with the load behind the relay and a DAC that can drive VSET (full_sim assumes 100 ohm)."""
    c = _circuit(**kw).replace("Vlm lm 0 0", "Vlm lm outn 0")
    return re.sub(r"(R[vi]set [vi]set_s \S+) 100\n", r"\1 1\n", c)


fs.circuit = circuit


def simulate(name, **kw):
    want = ["time", "v(cgnd)", "v(vpre)", "v(e)", "i(vlm)", "v(drv)", "v(duty)", "v(p12f)", "v(dtc)", "v(drv_en)"]
    vecs, log = run(fs.circuit(**kw), want)
    if vecs["time"] is None or vecs["time"][-1] < kw["t_end"] * 0.98:
        tail = [l for l in log.splitlines() if "rror" in l or "too small" in l or "singular" in l.lower()]
        raise RuntimeError("%s: stopped early %s" % (name, tail[:4]))
    low = min(x for t, x in zip(vecs["time"], vecs["v(drv_en)"]) if t > 60e-3)
    if low < 1.5:
        print("   !! over-voltage latch tripped in this run")
    return vecs


fs.simulate = simulate


def stress(v, a, b):
    ip = [(e - o) / 0.1 for t, e, o in zip(v["time"], v["v(e)"], v["v(cgnd)"]) if a <= t <= b]
    pw = [(p - e) * (e - o) / 0.1 / 3 for t, p, e, o in zip(v["time"], v["v(vpre)"], v["v(e)"], v["v(cgnd)"]) if a <= t <= b]
    return max(ip), max(pw)


fs.pass_stress = stress


def stability():
    print("set-point step -5 % and back: overshoot and remaining oscillation")
    for vv, rl, cl, il in ((60, 1e5, 0, 3), (60, 20, 0, 3), (120, 40, 0, 3), (3, 1, 0, 3), (30, 1e5, 100, 3),
                           (30, 30, 4700, 3)):
        base = vv / DIV
        pwl = "PWL(0 %g 120m %g 120.01m %g 135m %g 135.01m %g)" % (base, base, base * 0.95, base * 0.95, base)
        extra = ["Cxl cgnd cxm %gu" % cl, "Rxl cxm outn 0.05"] if cl else []
        v = simulate("st", vset=pwl, iset=fs.IS(il), load=fs.R(rl), t_end=150e-3, extra=extra)
        tail = fs.win(v, 148e-3, 150e-3, "v(cgnd)")
        print("   %4g V, %7g ohm, %5g uF: final %7.2f V  overshoot %5.2f V  oscillation %6.3f Vpp"
              % (vv, rl, cl, fs.avg(tail), max(fs.win(v, 135e-3, 142e-3, "v(cgnd)")) - fs.avg(tail),
                 max(tail) - min(tail)))


fs.SCEN["stability"] = stability

# ------------------------------------------------------------------ AC loop gain
AC_SHEETS = ("cv_cc", "pass_stage", "output", "foldback", "digital")


def loop(amp, vset, iset, rload, cload=0.0):
    """amp 'U5a' = voltage loop, 'U5b' = current loop. Returns operating point, crossover, phase and gain margin."""
    vo = min(vset, iset * rload)
    cir = ["ac", models(OPAMP)] + netlist(sheets=AC_SHEETS, brk=amp)
    cir += ["Vpre vpre 0 %g" % (vo + 10), "V12 p12v 0 12", "Vp12 p12f cgnd 12", "Vm12 cgnd m12f 12", "Vp5 p33 gndd 3.3",
            "Rgd gndd 0 1", "Vvs vset_n cgnd %g" % (vset / DIV), "Vis iset_n cgnd %g" % (iset * ISC),
            "Rload cgnd outn %g" % rload, "Rleak cgnd 0 10meg", ".nodeset v(cgnd)=%g v(e)=%g" % (vo, vo)]
    if cload:
        cir += ["Cxl cgnd cxm %g" % cload, "Rxl cxm outn 0.05"]
    net = node(COMPS["U5"][2]["1" if amp == "U5a" else "7"])
    cir += [".options gmin=1e-10 itl1=500"]
    want = ["f", "db_", "ph", "vop", "eop"]
    v, log = run("\n".join(cir), want, extra_cmds=(
        "op", "let vop_ = v(cgnd)", "let eop_ = v(e)", "ac dec 100 1 100meg",
        "let f = real(frequency)", "let t = -v(oa_out)/v(%s)" % net, "let db_ = db(t)",
        "let ph = 180/pi*cph(t)", "let vop = op1.vop_", "let eop = op1.eop_"))
    if v["db_"] is None:
        raise RuntimeError("AC failed: %s" % [l for l in log.splitlines() if "rror" in l][:5])
    f, db, ph = v["f"], v["db_"], v["ph"]
    shift = 360 * round(ph[0] / 360)
    ph = [p - shift for p in ph]
    cross = [k for k in range(1, len(f)) if db[k - 1] > 0 >= db[k]]
    pm = min((180 + ph[k], f[k]) for k in cross) if cross else (None, None)
    gm = [-db[k] for k in range(1, len(f)) if (ph[k - 1] + 180) * (ph[k] + 180) <= 0]
    return v["vop"][0], (v["eop"][0] - v["vop"][0]) / 0.1, pm, min(gm, key=abs) if gm else None, db[0]


def ac():
    print("loop gain, %s" % OPAMP)
    cases = [("U5a", "CV", v, 3.0, r, c) for v, r, c in
             ((5, 1e5, 0), (5, 5, 0), (60, 1e5, 0), (60, 600, 0), (60, 20, 0), (120, 1e5, 0), (120, 40, 0),
              (30, 1e5, 100e-6), (30, 30, 4700e-6))]
    cases += [("U5b", "CC", 60, i, r, c) for i, r, c in
              ((0.05, 100, 0), (0.1, 1, 0), (1, 0.1, 0), (1, 10, 0), (3, 0.1, 0), (3, 10, 0), (1, 10, 1000e-6))]
    for amp, kind, vs, il, rl, cl in cases:
        try:
            vo, io, (pm, fc), gm, dc = loop(amp, vs, il, rl, cl)
        except RuntimeError as ex:
            print("   %s %g V %g A %g ohm: %s" % (kind, vs, il, rl, ex))
            continue
        print("   %s set %5g V %5g A, %7g ohm, %5g uF | op %7.2f V %6.3f A | crossover %s  PM %s  GM %s  (DC %3.0f dB)"
              % (kind, vs, il, rl, cl * 1e6, vo, io, "%8.1f kHz" % (fc / 1e3) if fc else "    none    ",
                 "%4.0f deg" % pm if pm is not None else "  -", "%5.1f dB" % gm if gm is not None else "   -", dc))


def dc():
    typ, worst = OPAMPS[OPAMP][5:]
    print("error from op-amp input offset alone, %s (typ / max at 25 C)" % OPAMP)
    for what, gain, unit in (("output voltage (U5A, x31)", 1 + DIV, "mV"),
                             ("current limit (U5B, 0.1 ohm shunt)", 10.0, "mA"),
                             ("voltage readback (U7A, x49)", 1 + 480 / 10.0, "mV"),
                             ("current readback (U7B, 0.1 ohm)", 10.0, "mA")):
        print("   %-36s %6.1f / %6.1f %s" % (what, typ * gain * 1e3, worst * gain * 1e3, unit))


if __name__ == "__main__":
    for s in sys.argv[1:] or ["ac", "dc"]:
        try:
            {"ac": ac, "dc": dc}.get(s, fs.SCEN.get(s))()
        except Exception as ex:
            print("   FAILED:", s, ex)
        sys.stdout.flush()
