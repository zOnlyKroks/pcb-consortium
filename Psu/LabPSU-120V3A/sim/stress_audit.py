"""Worst-case resistor dissipation and voltage, taken from full_sim waveforms (averaged buck: switching losses are
computed by hand below).  A 10 ms sliding average is compared with the package rating."""
import full_sim as f
import design
import footprints_path  # noqa: F401  (adds ../tools to sys.path)
import footprints

RATING = {"0603": (0.1, 75), "0805": (0.125, 150), "1206": (0.25, 200), "2512": (1.0, 200)}
SPECIAL = {"R1": (5, 350), "R2": (5, 350), "R32": (10, 500), "R33": (10, 500), "R29": (5, 100), "R19": (5, 350)}


def rating(ref, val):
    if ref in SPECIAL:
        return SPECIAL[ref]
    fp = footprints.FOOTPRINT.get(ref, "Resistor_SMD:R_0603_1608Metric")
    if "DIN0516" in fp:
        return (3, 350)
    for k, v in RATING.items():
        if k in fp:
            return v
    return (2, 250)


SC = {
    "120 V, 3 A": dict(vset=f.VS(120), iset=f.IS(3.1), load=f.R(40), t_end=120e-3),
    "120 V, no load": dict(vset=f.VS(120), iset=f.IS(3), load=f.R(1e5), t_end=120e-3),
    "short at 120 V": dict(vset=f.VS(120), iset=f.IS(3), load="v(cgnd)/(time>100m ? 0.1 : 40)", t_end=250e-3),
    "120 -> 5 V": dict(vset="PWL(0 4.9 100m 4.9 100.1m 0.204)", iset=f.IS(3), load=f.R(1e5), t_end=400e-3),
}

res = [(p[0], p[2], f.node(s, p[6][1]), f.node(s, p[6][2])) for s, parts in design.SHEETS.items() for p in parts
       if p[1] == "Device:R" and p[0] not in f.SKIP]
nodes = sorted({n for r in res for n in r[2:] if n != "0"})
worst = {}
for name, kw in SC.items():
    v, log = f.run(f.circuit(**kw), ["time"] + ["v(%s)" % n for n in nodes])
    t = v["time"]
    get = lambda n: [0.0] * len(t) if n == "0" else v["v(%s)" % n]
    for ref, val, a, b in res:
        dv = [x - y for x, y in zip(get(a), get(b))]
        r = f.value(val)
        # skip the first 10 ms (supplies ramping), then a 10 ms sliding mean of v^2/r
        e, acc, j, best, vmax = [0.0], 0.0, 0, 0.0, 0.0
        for k in range(1, len(t)):
            e.append(e[-1] + (dv[k] ** 2 / r) * (t[k] - t[k - 1]))
            while t[k] - t[j] > 10e-3:
                j += 1
            if t[j] > 10e-3:
                best = max(best, (e[k] - e[j]) / (t[k] - t[j]))
                vmax = max(vmax, abs(dv[k]))
        w = worst.setdefault(ref, [0.0, "", 0.0, val])
        if best > w[0]:
            w[0], w[1] = best, name
        w[2] = max(w[2], vmax)

print("resistors above 60 % of their power or voltage rating:")
for ref, (p, sc, vm, val) in sorted(worst.items(), key=lambda kv: int(kv[0][1:])):
    pr, vr = rating(ref, val)
    if p > 0.6 * pr or vm > 0.8 * vr:
        print("  %-4s %-10s %6.3f W of %.3f W   %5.0f V of %3d V   (%s)" % (ref, val, p, pr, vm, vr, sc))

# switching parts, not in the averaged model (100 kHz, worst bus 178 V, driver supply 13.5 V)
F, VB, VDRV = 100e3, 178.0, 13.5
print("switching-stage parts (by calculation):")
print("  R19 snubber resistor: C21*V^2*f = %.2f W (value says 2 W)" % (1e-9 * VB ** 2 * F))
print("  R17 gate resistor:    <= Qg*V*f = %.3f W (shared with the driver)" % (72e-9 * VDRV * F))
print("  R4 TL494 output load: %.3f W at 97 %% duty (rated %.3f W)" % (11.0 ** 2 / 1e3 * 0.97, rating("R4", "1k")[0]))
