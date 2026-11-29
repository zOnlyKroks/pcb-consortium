"""Switching-level simulation of the pre-regulator (non-synchronous buck, voltage mode, idealised TL494).
Sense: Vpre and Vout through equal 487k/10k dividers into the TL494 error amp, 402k from 5 V REF to the + input.
The linear pass stage is a current sink on Vpre.  Idealised: error amp has no bandwidth/offset limit, integrator
clamps cleanly.  Usage: python prereg_sim.py"""
import math

L, DCR, C, ESR, RON, VD = 470e-6, 0.15, 470e-6, 0.2, 0.08, 1.5
T, DT = 1e-5, 5e-8
TARGET = 5.0 * 487 / 243                      # regulated Vpre - Vout (~10 V), 243k from 5 V REF
ILIM = 6.0                                    # cycle-by-cycle inductor current limit, A
BLEED_R, BLEED_ON = 1000.0, 20.0              # switched bleeder on Vpre while the pass stage sees more than BLEED_ON
K, FZ1, FZ2, FP1, FP2 = 100.0, 250.0, 350.0, 4000.0, 50e3      # from prereg_loop.py
W = lambda f: 2 * math.pi * f


def run(tend, vbus, setp, load, probe_from=0.0, vc0=None):
    """setp(t) -> commanded output voltage; load(t, vout) -> output current wanted."""
    il, vc = 0.0, (TARGET + setp(0)) if vc0 is None else vc0
    z1 = z2 = 0.0
    u, t, k, on_latch = 0.0, 0.0, 0, False
    n = int(round(T / DT))
    st = dict(hmin=1e9, hmax=-1e9, ilmax=0.0, vpmax=0.0, vpmin=1e9, dcm=False)
    ipass = 0.0
    vpre = vc
    while t < tend:
        phase = k % n
        vs = setp(t)
        vout = min(vs, max(0.0, vpre - 2.0))            # pass stage: 2 V minimum drop
        iload = load(t, vout) if vpre - vout > 1.0 else 0.0
        iout = iload + (1e-3 if vpre > 1 else 0.0)       # sense divider / small bleed
        if vc - vout > BLEED_ON:
            iout += vc / BLEED_R
        ic = il - iout
        vpre = vc + ESR * ic
        e = TARGET - (vpre - vout)
        z1 += DT * W(FP1) * (e - z1); y1 = z1 + (FP1 / FZ1) * (e - z1)
        z2 += DT * W(FP2) * (y1 - z2); y2 = z2 + (FP2 / FZ2) * (y1 - z2)
        u = min(3.3, max(0.0, u + DT * K * y2))
        # PWM: switch on at the start of the period until the ramp (0..3 V) passes u; max duty 97 %
        ramp = 3.0 * phase / n
        if phase == 0:
            on_latch = True
        if ramp >= u or phase >= 0.97 * n or il >= ILIM:
            on_latch = False
        if on_latch:
            vsw = vbus - il * RON
        else:
            vsw = -VD if il > 0 else vpre                # diode conducts, or switch node floats (DCM)
        il += DT * (vsw - vpre - il * DCR) / L
        if il <= 0 and not on_latch:
            il = 0.0
            if t >= probe_from:
                st["dcm"] = True
        vc += DT * ic / C
        if t >= probe_from:
            h = vpre - vout
            st["hmin"] = min(st["hmin"], h); st["hmax"] = max(st["hmax"], h)
            st["ilmax"] = max(st["ilmax"], il); st["vpmax"] = max(st["vpmax"], vpre); st["vpmin"] = min(st["vpmin"], vpre)
        t += DT; k += 1
    st["end_h"] = vpre - vout
    st["vpre_end"] = vpre
    return st


def show(name, s):
    print("%-44s headroom %6.1f .. %6.1f V | Vpre %5.1f..%5.1f | iL peak %4.1f A%s"
          % (name, s["hmin"], s["hmax"], s["vpmin"], s["vpmax"], s["ilmax"], "  (DCM)" if s["dcm"] else ""))


if __name__ == "__main__":
    res = lambda r: (lambda t, v: v / r)
    sink = lambda i: (lambda t, v: i if v > 0.5 else 0.0)
    ramp = lambda a, b, t0, tr: (lambda t: a if t < t0 else b if t > t0 + tr else a + (b - a) * (t - t0) / tr)
    for vb in (150, 178):
        print("-- bus %d V" % vb)
        show("steady 60 V, 3 A", run(0.12, vb, lambda t: 60, sink(3), 0.08))
        show("steady 60 V, 10 mA", run(0.25, vb, lambda t: 60, sink(0.01), 0.18))
        show("steady 1 V, 10 mA", run(0.25, vb, lambda t: 1, sink(0.01), 0.18))
        show("load step 10 mA -> 3 A at 60 V", run(0.16, vb, lambda t: 60, lambda t, v: 0.01 if t < 0.12 else 3.0, 0.1199))
        show("load step 3 A -> 10 mA at 60 V", run(0.16, vb, lambda t: 60, lambda t, v: 3.0 if t < 0.1 else 0.01, 0.0999))
    print("-- bus 150 V")
    show("load step 0.3 -> 3 A at 60 V", run(0.17, 150, lambda t: 60, lambda t, v: 0.3 if t < 0.12 else 3.0, 0.1199))
    show("set 5 -> 120 V in 100 ms, 40 ohm", run(0.2, 150, ramp(5, 120, 0.05, 0.1), res(40), 0.05))
    show("set 5 -> 120 V in 20 ms, 40 ohm", run(0.12, 150, ramp(5, 120, 0.05, 0.02), res(40), 0.05))
    show("set 120 -> 5 V in 5 ms, 10 mA load", run(0.25, 150, ramp(120, 5, 0.1, 0.005), sink(0.01), 0.1))
    for ms in (100, 300, 600, 1000):
        r = run(0.105 + ms / 1000, 150, ramp(120, 5, 0.1, 0.005), sink(0.01), 0.1)
        print("      %4d ms after turning down: %5.1f V across the pass stage" % (ms, r["end_h"]))
    # short circuit at 120 V: output collapses, 3 A for 100 us, then folded back to 1 A
    short_set = lambda t: 120 if t < 0.1 else 0.0
    ilim = lambda t, v: 3.0 if t < 0.1001 else 1.0
    s = run(0.1 + 0.15, 150, short_set, lambda t, v: ilim(t, v) if True else 0, 0.1)
    show("short at 120 V (3 A, fold to 1 A after 100 us)", s)
    for ms in (10, 25, 50, 100, 150):
        r = run(0.1 + ms / 1000, 150, short_set, ilim, 0.1)
        print("      %3d ms after the short: %5.1f V across the pass stage" % (ms, r["end_h"]))
