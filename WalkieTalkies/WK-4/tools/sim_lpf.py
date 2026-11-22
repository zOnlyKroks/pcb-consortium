"""AC check of the two harmonic filters (PA output -> switch -> antenna) with lossy inductors (Q=40 at 446 MHz)
and the 0.3 dB switch loss added by hand.  S21 (dB) with 50 ohm source and load."""
import sys, math
sys.path.insert(0, ".")
import rf_design as D
from ngrun import run

def val(s):
    k = {"p": 1e-12, "n": 1e-9, "u": 1e-6}
    return float(s[:-1]) * k[s[-1]]

Q, F0 = 40.0, 446.1e6
def L(name, a, b, v):
    l = val(v); r = 2 * math.pi * F0 * l / Q
    return f"L{name} {a} m{name} {l}\nR{name} m{name} {b} {r:.4f}\n"
def C(name, a, b, v):
    return f"C{name} {a} {b} {val(v)}\n"

pre = D.LPF_PRE
net = "* lpf\nVin in 0 dc 0 ac 1\nRs in a 50\n"
net += C("1", "a", "0", pre["C1"]) + L("2", "a", "b", pre["L2"]) + C("3", "b", "0", pre["C3"]) + L("4", "b", "c", pre["L4"])
net += C("5", "c", "0", pre["C5"]) + L("6", "c", "d", pre["L6"]) + C("7", "d", "0", pre["C7"])
net += "Rsw d e 0.8\n"                                   # PE4259 insertion loss ~0.3 dB
post = D.LPF_POST
net += C("8", "e", "0", post["C1"]) + L("9", "e", "out", post["L2"]) + C("10", "out", "0", post["C3"]) + "Rl out 0 50\n.end\n"
vecs, log = run(net, ["fr", "m"], extra_cmds=("ac dec 100 10Meg 3G", "let m=db(v(out))+6.0206", "let fr=real(frequency)"))
f, m = vecs["fr"], vecs["m"]
def at(x):
    i = min(range(len(f)), key=lambda k: abs(f[k] - x)); return m[i]
for x in (146e6, 300e6, 446.1e6, 500e6, 600e6, 892.2e6, 1338e6, 1784e6, 2230e6):
    print("%7.1f MHz  S21 = %6.1f dB" % (x / 1e6, at(x)))
