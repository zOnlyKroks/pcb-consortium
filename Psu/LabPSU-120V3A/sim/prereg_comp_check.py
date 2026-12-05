"""Margins of the pre-regulator loop with the ACTUAL component network around the TL494 error amplifier
(ideal amplifier).  Reference values match tools/design.py: R6-R13, C15-C18."""
import cmath, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prereg_loop import FREQS, PLANTS

par = lambda *z: 1 / sum(1 / v for v in z)


def margins(r2=5.6e3, c2=68e-9, c3=10e-9, c1=680e-12, rtop=486e3, rbot=10e3, roff=243e3):
    comp = []
    for f in FREQS:
        s = 2j * math.pi * f
        top = par(rtop, 1 / (s * c1))
        lead = rbot / (rbot + top)                      # VPRE -> + input
        zg = par(rbot, roff, top)                       # - input node to ground (output held still)
        zf = par(r2, 1 / (s * c3)) + 1 / (s * c2)
        comp.append(lead * (1 + zf / zg))
    pm, gm, lo, hi = 999.0, 99.0, 1e9, 0.0
    for plant in PLANTS:
        prev = ph = fc = None
        for f, g, c in zip(FREQS, plant, comp):
            h = g * c
            p = math.degrees(cmath.phase(h))
            if ph is not None:
                while p - ph > 180:
                    p -= 360
                while p - ph < -180:
                    p += 360
                if abs(prev) >= 1 > abs(h):
                    fc = f
                    pm = min(pm, 180 + p)
                if (ph + 180) * (p + 180) < 0 and abs(h) < 1:
                    gm = min(gm, -20 * math.log10(abs(h)))
            prev, ph = h, p
        lo, hi = min(lo, fc or 0), max(hi, fc or 0)
    return "PM %.0f deg, GM %.0f dB, crossover %.0f..%.0f Hz" % (pm, gm, lo, hi)


if __name__ == "__main__":
    print("as drawn:", margins())
