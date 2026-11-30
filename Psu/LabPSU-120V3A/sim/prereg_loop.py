"""Small-signal (continuous conduction) margins of the pre-regulator voltage loop, and a compensator search.
Plant: modulator Vbus/3 V, 200 uH (the 390 uH part at 5 A; 0.15 ohm), 470 uF with ESR, load R, 0.7 period delay.  Type III + integrator."""
import cmath, itertools, math

L, C = 200e-6, 470e-6
FP2 = 50e3
FREQS = [5 * 1.03 ** i for i in range(309)]            # 5 Hz .. ~45 kHz
PLANTS = []
for vb in (125, 150, 178):
    for R in (2.0, 25, 42, 1000):
        for esr in (0.08, 0.2, 0.5):
            row = []
            for fr in FREQS:
                s = 2j * math.pi * fr
                zp = 1 / (1 / (esr + 1 / (s * C)) + 1 / R)
                row.append((vb / 3.0) * zp / (zp + s * L + 0.15) * cmath.exp(-s * 0.7e-5))
            PLANTS.append(row)


def worst(fz1, fz2, K, fp1):
    comp = []
    for fr in FREQS:
        s = 2j * math.pi * fr
        w = lambda x: 2 * math.pi * x
        comp.append(K / s * (1 + s / w(fz1)) * (1 + s / w(fz2)) / ((1 + s / w(fp1)) * (1 + s / w(FP2))))
    pm, gm, lo, hi = 999.0, 99.0, 1e9, 0.0
    for plant in PLANTS:
        prev = ph = fc = None
        for fr, g, c in zip(FREQS, plant, comp):
            h = g * c
            p = math.degrees(cmath.phase(h))
            if ph is not None:
                while p - ph > 180:
                    p -= 360
                while p - ph < -180:
                    p += 360
                if abs(prev) >= 1 > abs(h):
                    fc = fr
                    pm = min(pm, 180 + p)
                if (ph + 180) * (p + 180) < 0 and abs(h) < 1:
                    gm = min(gm, -20 * math.log10(abs(h)))
            prev, ph = h, p
        lo, hi = min(lo, fc or 0), max(hi, fc or 0)
    return pm, gm, lo, hi


if __name__ == "__main__":
    res = []
    for fz1, fz2, K, fp1 in itertools.product((150, 250, 350), (350, 500, 700), (60, 100, 150, 220), (4000, 8000, 15000)):
        pm, gm, lo, hi = worst(fz1, fz2, K, fp1)
        if pm >= 50 and gm >= 10:
            res.append((lo, pm, gm, fz1, fz2, K, fp1, hi))
    res.sort(reverse=True)
    for r in res[:6]:
        print("crossover %4.0f..%4.0f Hz  PM %.0f deg  GM %.0f dB  zeros %d/%d Hz  K %d  pole %d Hz"
              % (r[0], r[7], r[1], r[2], r[3], r[4], r[5], r[6]))
    print("old values 350/600, K150, 4k:", "PM %.0f deg, GM %.0f dB, %d..%d Hz" % worst(350, 600, 150, 4000))
