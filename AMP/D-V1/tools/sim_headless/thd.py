import numpy as np


def thd_report(path, f0, t0, t1, rload=8.0, fmax=20e3):
    """THD of V(OUT_A)-V(OUT_B) over [t0, t1) (an integer number of periods), resampled uniformly."""
    d = np.loadtxt(path, skiprows=1)
    t, va, vb = d[:, 0], d[:, 1], d[:, 2]
    m = (t >= t0) & (t < t1)
    t, v = t[m], (va - vb)[m]
    n = 2 ** 18
    tu = t0 + np.arange(n) * (t1 - t0) / n
    vu = np.interp(tu, t, v)
    X = np.fft.rfft(vu) / n * 2
    df = 1 / (t1 - t0)
    k1 = int(round(f0 / df))
    nh = int(fmax // f0)
    h = np.array([abs(X[k1 * i]) for i in range(1, nh + 1)])
    thd = np.sqrt((h[1:] ** 2).sum()) / h[0] * 100
    kb = int(fmax / df)
    band = np.abs(X[1:kb + 1]) ** 2
    thdn = np.sqrt(max(band.sum() - h[0] ** 2, 0)) / h[0] * 100
    vpk = h[0]
    return (f"Vout {vpk:.3f} V pk = {vpk ** 2 / 2 / rload:.2f} W into {rload:g} ohm | "
            f"THD(H2-H{nh}) {thd:.4f} % | THD+N(<{fmax / 1e3:.0f} kHz) {thdn:.4f} % | "
            f"H2 {h[1] / vpk * 100:.4f} %  H3 {h[2] / vpk * 100:.4f} %  H5 {h[4] / vpk * 100:.4f} % | DC {abs(X[0]) / 2 * 1e3:.1f} mV")
