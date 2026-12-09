"""D-V1 headless sim harness (KiCad ngspice.dll). Left channel only.
Exports a fresh SPICE netlist from ../../D-V1.kicad_sch with kicad-cli on every run; outputs go to ./out/.
usage: python sim.py --fet BSC066N06NS --vbus 28 --vin 0.2 --tag x [--tstop 5m] [--tstart 3m] [--diag]
Sim-only netlist changes: R9 10k / C7 47n (EN fix), 555 start kick, test points dropped,
right channel removed, 0 V current sensors in every FET drain.
"""
import argparse, ctypes, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
KI = "C:/Program Files/KiCad/10.0"
ap = argparse.ArgumentParser()
ap.add_argument("--fet", default="BSC066N06NS")
ap.add_argument("--vbus", type=float, default=28)
ap.add_argument("--vin", type=float, default=0.2)
ap.add_argument("--f", type=float, default=1000)
ap.add_argument("--tag", default="x")
ap.add_argument("--tstart", default="3m")
ap.add_argument("--tstop", default="5m")
ap.add_argument("--tmax", default="20n")
ap.add_argument("--opts", default="method=gear reltol=2e-3 abstol=1e-5 vntol=1e-4 chgtol=1e-12 itl4=200")
ap.add_argument("--diag", action="store_true")
ap.add_argument("--rload", default="8")
ap.add_argument("--ramp", action="store_true")
ap.add_argument("--only", default="", help="apply --opamp lib only to these refs, e.g. U2 or U102,U108")
ap.add_argument("--opamp", default="", help="alt OPA357_SIMPLE .lib in this folder, e.g. OPA_10M.lib")
a = ap.parse_args()

import subprocess
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
subprocess.run([KI + "/bin/kicad-cli.exe", "sch", "export", "netlist", "--format", "spice", "-o",
                os.path.join(OUT, "dv1.cir"), os.path.join(PROJ, "D-V1.kicad_sch")], check=True, capture_output=True)
src = open(os.path.join(OUT, "dv1.cir"), encoding="utf8").read()
lib = PROJ.replace("\\", "/") + "/"
fetlib = os.path.join(HERE, a.fet + ".lib").replace("\\", "/") if os.path.exists(os.path.join(HERE, a.fet + ".lib")) else lib + a.fet + ".lib"
if a.opamp and not a.only:
    src = src.replace(lib + "OPA357_simple.lib", HERE.replace("\\", "/") + "/" + a.opamp)
elif a.opamp:
    alt = open(os.path.join(HERE, a.opamp), encoding="utf8").read().replace("OPA357_SIMPLE", "OPA_ALT")
    open(os.path.join(HERE, "alt_" + a.opamp), "w", encoding="utf8").write(alt)
    src = src.replace(".include \"" + lib + "OPA357_simple.lib\"", ".include \"" + lib + "OPA357_simple.lib\"\n.include \"" + HERE.replace("\\", "/") + "/alt_" + a.opamp + "\"")
    for _ref in a.only.split(","):
        src = re.sub(rf"^(X{_ref} .*) OPA357_SIMPLE\s*$", r"\1 OPA_ALT", src, flags=re.M)
src = re.sub(r'\.include "[^"]*(CSD18537NQ5A|BSC066N06NS)\.lib"', '.include "' + fetlib + '"', src)
src = re.sub(r" (CSD18537NQ5A|BSC066N06NS)\s*$", " " + a.fet, src, flags=re.M)

RIGHT = re.compile(r"^(?:[A-Z]+1(?:19|[2-6]\d)\b|XQ10[5-8]|XU10[6-9]|XU110|D10[34]|L10[34]|Rload102|V5|AR119)")
lines, fets = [], {}
for ln in src.splitlines():
    if ln.strip() == ".end":
        break
    if re.match(r"TP\d+ ", ln) or RIGHT.match(ln) or ln.startswith(".model __R119"):
        continue
    m = re.match(r"X(Q10\d) (\S+) \S+ \S+ (\S+) (\S+) (\S+)$", ln)
    if m:
        q, s, g, d, model = m.groups()
        fets[q] = s
        lines += [f"V{q} {d} {q}_d DC 0", f"X{q} {s} {s} {s} {g} {q}_d {model}"]
        continue
    ln = ln.replace("V1 +24V GND DC 24", f"V1 +24V GND DC {a.vbus}")
    ln = ln.replace("SIN( 0 1 10k 0 0 0 )", f"SIN( 0 {a.vin} {a.f:g} 0 0 0 )")
    ln = ln.replace("R9 +5V /EN 100k", "R9 +5V /EN 10k").replace("C7 /EN GND 4.7n", "C7 /EN GND 47n")
    ln = re.sub(r"^(Rload101 \S+ \S+) 8$", r"\1 " + a.rload, ln)
    ln = ln.replace("Net-_R3-Pad2_", "Net-_D1-A_")   # 555 N1: DISC must join R3/R4 (sheet misses it)
    lines.append(ln)
# power-up: ramp the ideal supplies so the start point is all zeros (the DC op of the live circuit fails)
if a.ramp:
    lines = [re.sub(r"^(V[123]) (\S+) GND DC (\S+)\s*$", r"\1 \2 GND PWL(0 0 20u \3)", l) for l in lines]
# sim-only start helper: 1k from C4 (triangle AC coupling) to VBIAS for the first 1 ms, then open,
# so C4 starts at its steady-state charge instead of recovering through R5+R6 (tau ~4.8 ms)
lines += ["SHELP Net-_C4-Pad2_ /VBIAS hctl 0 SWHELP", ".model SWHELP SW(vt=0.5 vh=0.1 ron=1k roff=1e12)",
          "VHELP hctl 0 PWL(0 1 1m 1 1.001m 0)"]
lines.append("IKICK 0 Net-_D1-K_ PULSE(0 5m 1u 10n 10n 200n)")

GATE_R = {"R112": ("Net-_U104-HO_", "Net-_Q101-G_"), "R113": ("Net-_U104-LO_", "Net-_Q102-G_"),
          "R116": ("Net-_U105-HO_", "Net-_Q103-G_"), "R117": ("Net-_U105-LO_", "Net-_Q104-G_")}
for _r, (_na, _nb) in GATE_R.items():
    lines = [re.sub(rf"(?<=\s){re.escape(_na)}(?=\s|$)", f"g{_r}a", l) for l in lines]
    lines = [re.sub(rf"(?<=\s){re.escape(_nb)}(?=\s|$)", f"g{_r}b", l) for l in lines]
T0, T1 = a.tstart, a.tstop
ctrl = [f".options {a.opts}", f".tran 10n {T1} 0 {a.tmax}", ".control", "run"]
if a.diag:
    ctrl += [f"meas tran t1 WHEN v(net-_u1-out_)=2.5 RISE=1 from={T0}", f"meas tran t2 WHEN v(net-_u1-out_)=2.5 RISE=101 from={T0}"]
    for n in ["net-_u1-out_", "net-_d1-k_", "net-_d1-a_", "/carrier/cont", "/vbias", "/en", "/tri", "/channel_l/sw_a", "/channel_l/sw_b", "net-_u104-in_", "net-_u105-in_",
              "net-_d101-k_", "net-_d102-k_", "net-_u102-out_", "/channel_l/out_a", "/channel_l/out_b"]:
        ctrl.append(f"meas tran {re.sub('[^a-z0-9]', '_', n)[-14:]}_mx MAX v({n}) from={T0}")
        ctrl.append(f"meas tran {re.sub('[^a-z0-9]', '_', n)[-14:]}_mn MIN v({n}) from={T0}")
    ctrl.append("print length(time) time[length(time)-1]")
else:
    ctrl += ["let vout = v(/channel_l/out_a) - v(/channel_l/out_b)",
             f"meas tran vrms RMS vout from={T0} to={T1}",
             f"meas tran iin AVG i(v1) from={T0} to={T1}",
             f"meas tran trimx MAX v(/tri) from={T0} to={T1}", f"meas tran trimn MIN v(/tri) from={T0} to={T1}",
             f"meas tran errmx MAX v(net-_u102-out_) from={T0} to={T1}", f"meas tran errmn MIN v(net-_u102-out_) from={T0} to={T1}",
             f"meas tran f1 WHEN v(net-_u1-out_)=2.5 RISE=1 from={T0}", f"meas tran f2 WHEN v(net-_u1-out_)=2.5 RISE=101 from={T0}",
             f"meas tran vinrms RMS v(/in_l) from={T0} to={T1}"]
    for q, s in fets.items():
        vs = "" if s.upper() == "GND" else f" - v({s.lower()})"
        ctrl += [f"let p{q} = (v({q}_d){vs}) * i(v{q})", f"meas tran P_{q} AVG p{q} from={T0} to={T1}"]
    for r in GATE_R:
        ctrl += [f"let p{r} = (v(g{r}a) - v(g{r}b)) * (v(g{r}a) - v(g{r}b)) / 10", f"meas tran P_{r} AVG p{r} from={T0} to={T1}"]
if not a.diag:
    ctrl += ["set wr_singlescale", "set wr_vecnames", "option numdgt=9",
             f"wrdata sim_{a.tag}.dat v(/channel_l/out_a) v(/channel_l/out_b)"]
ctrl += ["quit", ".endc", ".end"]
name = f"sim_{a.tag}"
open(os.path.join(OUT, name + ".cir"), "w", encoding="utf8").write("\n".join(lines + ctrl) + "\n")

out = []
SC = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
OT = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p)
EX = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)
DA = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p)
BG = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)


def on_char(msg, _i, _u):
    t = msg.decode(errors="replace")
    out.append(t[7:] if t.startswith(("stdout ", "stderr ")) else t)
    return 0


os.add_dll_directory(KI + "/bin")
ng = ctypes.CDLL(KI + "/bin/ngspice.dll")
cbs = (SC(on_char), SC(lambda *_: 0), EX(lambda *_: 0), DA(lambda *_: 0), OT(lambda *_: 0), BG(lambda *_: 0))
ng.ngSpice_Init(*cbs, None)
for cm in ("spice2poly", "analog", "digital", "xtradev", "xtraevt", "table"):
    ng.ngSpice_Command(f"codemodel C:/PROGRA~1/KiCad/10.0/lib/ngspice/{cm}.cm".encode())
ng.ngSpice_Command(b"set ngbehavior=psa")
os.chdir(OUT)
ng.ngSpice_Command(f"source {name}.cir".encode())
log = "\n".join(out)
open(os.path.join(OUT, name + ".log"), "w", encoding="utf8").write(log)
for ln in log.splitlines():
    if re.search(r"^t1|^t2|^tri|^err|^f1|^f2|^vin|THD|^ *\d+ +\d|^vrms|^iin|^p_q|^p_r|_mx|_mn|length|too small|abort|singular", ln, re.I):
        print(ln.strip())


if not a.diag:
    from thd import thd_report
    sec = lambda x: float(x.replace("m", "e-3").replace("u", "e-6"))
    print(thd_report(os.path.join(OUT, f"sim_{a.tag}.dat"), a.f, sec(a.tstart), sec(a.tstop), float(a.rload)))
