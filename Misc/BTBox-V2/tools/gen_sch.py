"""Generate the BTBox-V2 schematic: root + 5 sub-sheets (hierarchical).

  root BTBox-V2.kicad_sch : blocks + real wires (bus columns), no labels
  power.kicad_sch         : 12-24 V in, reverse FET, 5 V buck, 3.3 V, 3.3 V quiet
  esp32.kicad_sch         : ESP32-WROOM-32E, USB-C, CH340C, auto-reset, buttons, LED
  dsp.kicad_sch           : ADAU1701 (I2C slave, clock master), aux jack
  amp.kicad_sch           : TAS5825M, LC filters, speaker terminals
  ui.kicad_sch            : pots header, source jumper, USBi header

The ESP32 loads the ADAU1701 program over I2C at boot (SELFBOOT low).  Rails are global power symbols; every other
cross-sheet signal is a hierarchical label.  Regenerating makes new UUIDs: don't re-run after editing in KiCad.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schgen import *

PROJECT = "BTBox-V2"
ROOT_UUID = "b7e1c0de-5a11-4b2e-9c11-0d1a7b0b0001"
NAMES = ["power", "esp32", "dsp", "amp", "ui"]
SHEETS = {n: "b7e1c0de-5a11-4b2e-9c11-0d1a7b0b01%02d" % i for i, n in enumerate(NAMES)}
FILE_UUID = {n: "b7e1c0de-5a11-4b2e-9c11-0d1a7b0b02%02d" % i for i, n in enumerate(NAMES)}


def snap(v):
    return round(round(v / 1.27) * 1.27, 3)


_orig_add = Sheet.add


def _snapped_add(self, ref, lib_id, x, y, *a, **k):
    return _orig_add(self, ref, lib_id, snap(x), snap(y), *a, **k)


Sheet.add = _snapped_add
sh = None


def new_sheet(name, paper, ttl, base):
    global sh
    sh = Sheet(os.path.join(TOP, name + ".kicad_sch"), PROJECT, FILE_UUID[name],
               [("/%s/%s" % (ROOT_UUID, SHEETS[name]), lambda r: r)], paper=paper, title=ttl)
    sh.npwr = sh.nflg = base
    return sh


# ------------------------------------------------------------------ parts tables
R0402, C0402, C0603 = "Resistor_SMD:R_0402_1005Metric", "Capacitor_SMD:C_0402_1005Metric", "Capacitor_SMD:C_0603_1608Metric"
C0805, C1206 = "Capacitor_SMD:C_0805_2012Metric", "Capacitor_SMD:C_1206_3216Metric"
RES = {"0R": "C17168", "100R": "C25076", "475R": "C49065", "1k": "C11702", "2.2k": "C25879", "4.7k": "C25900",
       "5.1k": "C25905", "10k": "C25744", "18k": "C25762"}
CAPS = {"100nF": (C0402, "C1525"), "100nF/50V": (C0805, "C1711"), "1uF": (C0402, "C52923"),
        "4.7uF": (C0805, "C1779"), "10uF": (C0805, "C15850"), "22uF/25V": (C1206, "C12891"),
        "10uF/50V": (C1206, "C116702"), "470nF": (C0603, "C105526"), "0.68uF/50V": (C0805, "C967581"),
        "27pF": (C0402, "C1557"), "3.3nF": (C0402, "C301938"), "56nF": (C0402, "C6563226")}
SOT23, SOD123 = "Package_TO_SOT_SMD:SOT-23", "Diode_SMD:D_SOD-123"
SWFP = "BTBoxV2:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5"
HDR = "C492405"
HDRFP = "Connector_PinHeader_2.54mm:PinHeader_1x%02d_P2.54mm_Vertical"
RAIL = {"GND": ("GND", None), "+3V3": ("+3V3", None), "+5V": ("+5V", None), "+1V8": ("+1V8", None),
        "PVDD": ("+24V", "PVDD"), "+3V3A": ("+3V3", "+3V3A")}
_cnt = {}


def nref(p):
    _cnt[p] = _cnt.get(p, 0) + 1
    return "%s%d" % (p, _cnt[p])


def rail(net, at, rot=0):
    k, v = RAIL[net]
    sh.power(k, at, rot=rot, value=v)


def stubnet(spec, net, L=5.08):
    """Stub out of a pin, finished by a rail symbol or a local label."""
    ref, num = spec.rsplit(".", 1)
    ux, uy = sh.pin_out(ref, num)
    end = sh.stub(spec, ux * L, uy * L)
    if net in RAIL:
        rail(net, end)
    else:
        ang = 0 if ux > 0 else 180 if ux < 0 else (90 if uy < 0 else 270)
        sh.label(net, end, ang)
    return end


def hl(spec, name, L=10.16):
    """Stub out of a pin finished by a hierarchical label."""
    ref, num = spec.rsplit(".", 1)
    ux, uy = sh.pin_out(ref, num)
    end = sh.stub(spec, ux * L, uy * L)
    ang = 0 if ux > 0 else 180 if ux < 0 else (90 if uy < 0 else 270)
    sh.hlabel(name, end, ang)
    return end


def attach(ref, num, net, L=2.54):
    spec = "%s.%s" % (ref, num)
    if net is None:
        return
    if net == "NC":
        sh.nc(spec)
    elif net in RAIL:
        rail(net, sh.pin(ref, num))
    else:
        stubnet(spec, net, L)


def lr(ref):
    a, b = sh.pin(ref, "1"), sh.pin(ref, "2")
    return ("1", "2") if a[0] < b[0] else ("2", "1")


def Rv(val, x, y, a, b, L=2.54):
    ref = nref("R")
    sh.add(ref, "Device:R", x, y, 0, value=val, fp=R0402, lcsc=RES[val], fields="R")
    attach(ref, "1", a, L)
    attach(ref, "2", b, L)
    return ref


def Cv(val, x, y, a, b="GND", L=2.54):
    fp, lc = CAPS[val]
    ref = nref("C")
    sh.add(ref, "Device:C", x, y, 0, value=val, fp=fp, lcsc=lc, fields="R")
    attach(ref, "1", a, L)
    attach(ref, "2", b, L)
    return ref


def hpart(kind, val, right):
    """Horizontal R/C whose RIGHT pin sits at point `right`; returns (ref, left point)."""
    if kind == "R":
        ref = nref("R")
        sh.add(ref, "Device:R", right[0] - 3.81, right[1], 90, value=val, fp=R0402, lcsc=RES[val], fields="T")
    else:
        fp, lc = CAPS[val]
        ref = nref("C")
        sh.add(ref, "Device:C", right[0] - 3.81, right[1], 90, value=val, fp=fp, lcsc=lc, fields="T")
    l, r = lr(ref)
    return ref, sh.pin(ref, l)


def bank(vals, x, y, net, dx=7.62):
    for i, v in enumerate(vals):
        Cv(v, x + i * dx, y, net, "GND")


def stubcap(spec, L, val, up=False):
    """Horizontal stub from an IC pin, then a vertical cap to GND (hanging down, or standing up)."""
    fp, lc = CAPS[val]
    a = sh.P(spec)
    end = (r2(a[0] + L), a[1])
    ref = nref("C")
    if up:
        sh.add(ref, "Device:C", end[0], end[1] - 3.81, 0, value=val, fp=fp, lcsc=lc, fields="R")
        sh.wire(spec, end)
        rail("GND", sh.pin(ref, "1"), rot=180)
    else:
        sh.add(ref, "Device:C", end[0], end[1] + 3.81, 0, value=val, fp=fp, lcsc=lc, fields="R")
        sh.wire(spec, end)
        rail("GND", sh.pin(ref, "2"))
    return ref


def gnd_bus(specs, L=7.62):
    ends = sorted(sh.stub(s, 0, L) for s in specs)
    sh.wire(ends[0], ends[-1])
    rail("GND", ends[0])


def place(lib, val, fp, lc, x, y, rot=0, ref=None, prefix="X", fields="R", nets=None, L=2.54, mirror=None):
    ref = ref or nref(prefix)
    sh.add(ref, lib, x, y, rot, mirror=mirror, value=val, fp=fp, lcsc=lc, fields=fields)
    for num, net in (nets or {}).items():
        attach(ref, num, net, L)
    return ref


def nc_pins(ref, nums):
    for n in nums:
        sh.nc("%s.%s" % (ref, n))


def title(s, x, y, size=2.5):
    sh.text(s, x, y, size, True)


def note(s, x, y):
    sh.text(s, x, y, 1.27)


def vtop(lib, val, fp, lc, x, y, top_pin, top_net, bot_net, prefix):
    ref = nref(prefix)
    other = "2" if top_pin == "1" else "1"
    for rot in (90, 270):
        sh.add(ref, lib, x, y, rot, value=val, fp=fp, lcsc=lc, fields="R")
        if sh.pin(ref, top_pin)[1] < sh.pin(ref, other)[1]:
            break
        del sh.parts[ref]
        sh.order.remove(ref)
    attach(ref, top_pin, top_net)
    attach(ref, other, bot_net)
    return ref


def IC(lib, ref, val, fp, lc, x, y, mirror=None):
    sh.add(ref, lib, x, y, 0, mirror=mirror, value=val, fp=fp, lcsc=lc, fields="IC")
    return ref


def W(*pts):
    return sh.wire(*pts)


def finish_sheet():
    write(sh)
    print("wrote", os.path.basename(sh.path), len([r for r in sh.order if sh.parts[r]["fields"] != "pwr"]), "parts,",
          len(sh.labels), "local labels,", len(sh.hlabels), "hier labels")


# ================================================================== POWER
def power_sheet():
    new_sheet("power", "A3", "Power: 12-24 V in, 5 V, 3.3 V, 3.3 V quiet", 100)
    title("Power: 12-24 V in, 5 V buck, 3.3 V digital, 3.3 V quiet (ADAU analog)", 25.4, 30.48)
    note("PVDD (amp) is the raw input after the reverse-polarity FET: TAS5825M wants 4.5-26.4 V, abs max 30 V.", 25.4, 35.56)
    note("Use a regulated 12-24 V supply, not an unregulated adapter that can exceed 26 V.", 25.4, 38.1)
    sh.add("J1", "Connector:Barrel_Jack_Switch", 50.8, 76.2, 0, value="DC 5.5x2.1 12-24V",
           fp="Connector_BarrelJack:BarrelJack_CUI_PJ-102AH_Horizontal", lcsc="C3096093", fields="T")
    sh.nc("J1.3")
    end = sh.stub("J1.2", 5.08, 0)
    rail("GND", end)
    e2 = (r2(end[0] + 5.08), end[1])
    W(end, e2)
    sh.power("FLAG", e2)
    sh.add("F1", "Device:Fuse", 76.2, 73.66, 90, value="7A", fp="BTBoxV2:FUSE-SMD_L6.1-W2.5", lcsc="C3014110", fields="T")
    fl, fr = lr("F1")
    W("J1.1", "F1." + fl)
    sh.add("Q1", "Transistor_FET:Q_PMOS_GDS", 101.6, 83.82, 0, value="AOD409",
           fp="Package_TO_SOT_SMD:TO-252-3_TabPin2", lcsc="C36220", fields="R")
    d = sh.pin("Q1", "2")
    W("F1." + fr, (d[0], 73.66), d)
    g = sh.pin("Q1", "1")
    s = sh.pin("Q1", "3")
    Rv("10k", g[0] - 5.08, g[1] + 3.81, None, "GND")
    W(g, (g[0] - 5.08, g[1]), (g[0] - 10.16, g[1]), (g[0] - 10.16, s[1] + 7.62))
    sh.add("D1", "Device:D_Zener", g[0] + 3.81, s[1] + 7.62, 180, value="BZT52C15", fp=SOD123, lcsc="C56243171", fields="B")
    W((g[0] - 10.16, s[1] + 7.62), "D1.2")
    W("D1.1", (s[0], s[1] + 7.62))
    W(s, (s[0], s[1] + 7.62), (s[0] + 7.62, s[1] + 7.62))
    rail("PVDD", (s[0] + 7.62, s[1] + 7.62))
    W((s[0] + 7.62, s[1] + 7.62), (s[0] + 12.7, s[1] + 7.62))
    sh.power("FLAG", (s[0] + 12.7, s[1] + 7.62))
    _cnt["D"] = 3
    vtop("Device:D_Zener", "SMBJ24A", "Diode_SMD:D_SMB", "C19077578", 139.7, 91.44, "1", "PVDD", "GND", "D")
    note("SMBJ24A: ESD / transients only (clamps ~39 V), no defence against a 30 V adapter.", 119.38, 108.0)
    # --- 5 V buck
    title("5 V buck (AP63205, 2 A)", 25.4, 142.24, 1.8)
    IC("Regulator_Switching:AP63205WU", "U2", "AP63205WU-7", "Package_TO_SOT_SMD:TSOT-23-6", "C2071056", 71.12, 170.18)
    stubnet("U2.3", "PVDD", 5.08)
    stubnet("U2.2", "PVDD", 5.08)
    stubnet("U2.4", "GND", 5.08)
    stubnet("U2.1", "+5V", 5.08)
    sw = sh.stub("U2.5", 5.08, 0)
    sh.add("L1", "Device:L", sw[0] + 10.16, sw[1], 90, value="4.7uH", fp="BTBoxV2:IND-SMD_L5.8-W5.2", lcsc="C2929429",
           fields="T")
    ll, lrr = lr("L1")
    W(sw, "L1." + ll)
    ro = sh.pin("L1", lrr)
    W(ro, (r2(ro[0] + 5.08), ro[1]))
    rail("+5V", (r2(ro[0] + 5.08), ro[1]))
    sh.power("FLAG", (r2(ro[0] + 10.16), ro[1]))
    W((r2(ro[0] + 5.08), ro[1]), (r2(ro[0] + 10.16), ro[1]))
    # bootstrap cap: BST -> cap -> SW node (tap left of the inductor)
    bp = sh.pin("U2", "6")
    cb, cl = hpart("C", "100nF", (r2(sw[0] + 17.78), r2(sw[1] + 17.78)))
    cr = sh.pin(cb, lr(cb)[1])
    W(bp, (r2(bp[0] + 2.54), bp[1]), (r2(bp[0] + 2.54), cl[1]), cl)
    tap = (r2(sw[0] + 2.54), sw[1])
    W(tap, (tap[0], r2(sw[1] + 10.16)), (cr[0], r2(sw[1] + 10.16)), cr)
    bank(["10uF/50V", "100nF/50V"], 40.64, 190.5, "PVDD")
    bank(["22uF/25V", "22uF/25V"], 88.9, 190.5, "+5V", 10.16)
    # --- 3.3 V
    title("3.3 V (AP2112K, 600 mA)", 25.4, 205.74, 1.8)
    IC("Regulator_Linear:AP2112K-3.3", "U3", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", "C51118", 71.12, 223.52)
    stubnet("U3.1", "+5V", 5.08)
    stubnet("U3.3", "+5V", 5.08)
    stubnet("U3.2", "GND", 5.08)
    stubnet("U3.5", "+3V3", 5.08)
    sh.nc("U3.4")
    bank(["1uF"], 40.64, 238.76, "+5V")
    bank(["10uF", "100nF"], 88.9, 238.76, "+3V3")
    title("3.3 V quiet (LP5907, 82 dB PSRR): ADAU1701 AVDD / PLL", 25.4, 254.0, 1.8)
    IC("Regulator_Linear:LP5907MFX-3.3", "U4", "LP5907MFX-3.3", "Package_TO_SOT_SMD:SOT-23-5", "C5370990", 71.12, 271.78)
    stubnet("U4.1", "+5V", 5.08)
    stubnet("U4.3", "+5V", 5.08)
    stubnet("U4.2", "GND", 5.08)
    stubnet("U4.5", "+3V3A", 5.08)
    bank(["1uF"], 40.64, 287.02, "+5V")
    bank(["4.7uF", "100nF"], 88.9, 287.02, "+3V3A")
    finish_sheet()


# ================================================================== ESP32 + USB
def esp32_sheet():
    new_sheet("esp32", "A3", "ESP32 + USB-C + CH340C", 200)
    title("ESP32-WROOM-32E-N4 (Classic BT A2DP sink) + USB-C / CH340C programming", 25.4, 30.48)
    note("USB powers only the logic (5 V rail through D2); the amp needs the barrel supply.", 25.4, 35.56)
    # ---- USB-C
    IC("Connector:USB_C_Receptacle_USB2.0_16P", "J2", "USB-C", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
       "C165948", 50.8, 111.76)
    sh.parts["J2"]["fields"] = "T"
    pv = sh.pin("J2", "A4")
    W(pv, (pv[0] + 5.08, pv[1]))
    sh.add("D2", "Device:D_Schottky", pv[0] + 5.08 + 3.81, pv[1], 180, value="B5819W", fp=SOD123, lcsc="C8598",
           fields="T")
    W((pv[0] + 5.08, pv[1]), "D2.2")
    rail("+5V", sh.pin("D2", "1"))
    for p in ("A5", "B5"):
        a = sh.pin("J2", p)
        W(a, (a[0] + 2.54, a[1]))
        ref, left = hpart("R", "5.1k", (a[0] + 2.54 + 7.62, a[1]))
        W((a[0] + 2.54, a[1]), left)
    xr = sh.pin("J2", "A5")[0] + 2.54 + 7.62
    W((xr, sh.pin("J2", "A5")[1]), (xr, sh.pin("J2", "B5")[1]))
    rail("GND", (xr, sh.pin("J2", "B5")[1]))
    nc_pins("J2", ["A8", "B8"])
    gnd_bus(["J2.A1", "J2.SH"], 5.08)
    # ---- CH340C (mirrored vertically so D- / D+ land straight on UD- / UD+)
    IC("Interface_USB:CH340C", "U5", "CH340C", "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm", "C84681", 106.68, 111.76, mirror="x")
    udm, udp = sh.pin("U5", "6"), sh.pin("U5", "5")
    b7, a6, a7, b6 = (sh.pin("J2", p) for p in ("B7", "A6", "A7", "B6"))
    W(b7, udm)
    W(a6, udp)
    W(a7, (a7[0] + 5.08, a7[1]), (a7[0] + 5.08, b7[1]))
    W(b6, (b6[0] + 7.62, b6[1]), (b6[0] + 7.62, a6[1]))
    stubnet("U5.16", "+3V3", 5.08)
    stubnet("U5.4", "+3V3", 5.08)
    stubnet("U5.1", "GND", 5.08)
    nc_pins("U5", [15, 9, 10, 11, 12])
    bank(["100nF"], 125.0, 150.0, "+3V3")
    stubnet("U5.13", "DTR", 5.08)
    stubnet("U5.14", "RTS", 5.08)
    # ---- ESP32 (mirrored: GPIO on the left, EN on the right)
    IC("RF_Module:ESP32-WROOM-32E", "U1", "ESP32-WROOM-32E-N4", "RF_Module:ESP32-WROOM-32E", "C701341", 228.6, 127.0,
       mirror="y")
    stubnet("U1.2", "+3V3", 7.62)
    stubnet("U1.[1,15,38,39]", "GND", 5.08)
    bank(["10uF", "100nF"], 250.0, 78.0, "+3V3")
    nc_pins("U1", [4, 5, 24, 29, 14, 13, 23, 28, 8, 9, 6])
    # UART to the CH340C (river-routed, no crossings)
    tx, rx = sh.pin("U5", "2"), sh.pin("U5", "3")             # CH340 TXD / RXD
    rxd0, txd0 = sh.pin("U1", "34"), sh.pin("U1", "35")      # ESP RXD0 / TXD0
    xa, xb = r2(tx[0] + 30.48), r2(tx[0] + 38.1)
    W(rx, (xa, rx[1]), (xa, txd0[1]), txd0)
    W(tx, (xb, tx[1]), (xb, rxd0[1]), rxd0)
    # auto-reset + EN / IO0
    title("auto-reset", 40.0, 150.0, 1.5)
    qa = place("Transistor_BJT:Q_NPN_BEC", "S8050", SOT23, "C2146", 60.96, 175.26, 0, "Q2", nets={"3": "IO0", "2": "DTR"})
    qb = place("Transistor_BJT:Q_NPN_BEC", "S8050", SOT23, "C2146", 101.6, 175.26, 0, "Q3", nets={"3": "EN", "2": "RTS"})
    for q_, net in ((qa, "RTS"), (qb, "DTR")):
        bpin = sh.pin(q_, "1")
        ref, left = hpart("R", "10k", bpin)
        sh.label(net, left, 180)
    # EN: pull-up, 1 uF, reset button
    en = sh.pin("U1", "3")
    n = (r2(en[0] + 7.62), en[1])
    W(en, n)
    sh.label("EN", n, 0)
    Rv("10k", n[0], n[1] - 3.81, "+3V3", None)
    Cv("1uF", n[0] + 7.62, n[1] + 3.81, None, "GND")
    W(n, (n[0] + 7.62, n[1]))
    s1 = nref("SW")
    sh.add(s1, "BTBox:SW_Tact_4P", n[0] + 17.78, n[1] + 7.62, 90, value="RESET", fp=SWFP, lcsc="C318884", fields="R")
    tp, bp = (("1", "3") if sh.pin(s1, "1")[1] < sh.pin(s1, "3")[1] else ("3", "1"))
    W((n[0] + 7.62, n[1]), (n[0] + 17.78, n[1]), sh.pin(s1, tp))
    rail("GND", sh.pin(s1, bp))
    # IO0: pull-up + BOOT button
    io0 = sh.pin("U1", "25")
    W(io0, (r2(io0[0] - 15.24), io0[1]))
    sh.label("IO0", (r2(io0[0] - 15.24), io0[1]), 180)
    Rv("10k", io0[0] - 5.08, io0[1] - 3.81, "+3V3", None)
    s2 = nref("SW")
    sh.add(s2, "BTBox:SW_Tact_4P", io0[0] - 10.16, io0[1] - 5.08, 90, value="BOOT", fp=SWFP, lcsc="C318884", fields="L")
    tp, bp = (("1", "3") if sh.pin(s2, "1")[1] < sh.pin(s2, "3")[1] else ("3", "1"))
    W((io0[0] - 10.16, io0[1]), sh.pin(s2, bp))
    rail("GND", sh.pin(s2, tp))
    # buttons: stub, switch, GND
    for num, nm in ((26, "PLAY"), (16, "VOL+"), (27, "VOL-")):
        e = sh.stub("U1.%d" % num, -7.62, 0)
        s_ = nref("SW")
        sh.add(s_, "BTBox:SW_Tact_4P", e[0] - 5.08, e[1], 0, value=nm, fp=SWFP, lcsc="C318884", fields="T")
        W(e, sh.pin(s_, "3"))
        rail("GND", sh.pin(s_, "1"))
    # LED
    e = sh.stub("U1.30", -5.08, 0)
    ref, left = hpart("R", "1k", e)
    d3 = place("Device:LED", "RED", "LED_SMD:LED_0603_1608Metric", "C2286", left[0] - 3.81, left[1], 180, "D3", fields="T")
    W(left, sh.pin(d3, "2"))
    rail("GND", sh.pin(d3, "1"))
    # sheet interface
    hl("U1.10", "LRCLK", 25.4)
    hl("U1.11", "BCLK", 25.4)
    hl("U1.12", "ESP_SD", 25.4)
    hl("U1.33", "SDA", 25.4)
    hl("U1.36", "SCL", 25.4)
    hl("U1.31", "AMP_PDN", 25.4)
    hl("U1.37", "ADAU_RST", 25.4)
    hl("U1.7", "AMP_FAULT", 25.4)
    finish_sheet()


# ================================================================== DSP
def dsp_sheet():
    new_sheet("dsp", "A3", "ADAU1701 DSP", 300)
    title("ADAU1701: I2C slave (program loaded by the ESP32), clock master, I2S in/out, aux in", 25.4, 20.32)
    note("Clock master: 11.2896 MHz crystal (PLL_MODE0=0, PLL_MODE1=1 = 256 fs), 44.1 kHz.  Output LRCLK/BCLK (MP10/MP11)", 25.4, 25.4)
    note("are tied back to the input port (MP4/MP5, slave-only) in the root sheet.  SELFBOOT low: control port = I2C.", 25.4, 27.94)
    IC("DSP_AnalogDevices:ADAU1701", "U6", "ADAU1701JSTZ", "Package_QFP:LQFP-48_7x7mm_P0.5mm", "C3001875", 254.0, 139.7)
    P = lambda n: sh.pin("U6", str(n))
    tipL = P(2)[0]
    # ---- upper-left pins: river-routed lanes (all go up, lanes shift left for lower pins)
    lane_pins = [2, 4, 3, 31, 32, 35]
    dest_y = [30.48, 45.72, 60.96, 76.2, 91.44, 106.68]
    lanes = [r2(tipL - 1.27 - 2.54 * k) for k in range(6)]
    xD = r2(lanes[-1] - 7.62)
    for pn, dy, lx in zip(lane_pins, dest_y, lanes):
        a = P(pn)
        W(a, (lx, a[1]), (lx, dy), (xD, dy))
    chains = {}
    for k, nm in ((0, "L"), (1, "R")):
        r_, rl = hpart("R", "18k", (xD, dest_y[k]))
        c_, cl = hpart("C", "10uF", rl)
        chains[nm] = cl
    # aux jack (mirrored vertically: T on top, R, S) and its wires
    sh.add("J3", "Connector_Audio:AudioJack3", 170.18, 33.02, 0, mirror="x", value="AUX 3.5mm",
           fp="Connector_Audio:Jack_3.5mm_CUI_SJ1-3523N_Horizontal", lcsc="C20182914", fields="T")
    t, rr = sh.pin("J3", "T"), sh.pin("J3", "R")
    W(t, (chains["L"][0], t[1]), chains["L"])
    xj = r2(chains["L"][0] - 6.35)
    W(rr, (xj, rr[1]), (xj, chains["R"][1]), chains["R"])
    rail("GND", sh.stub("J3.S", 5.08, 0))
    # ADC_RES 18k to GND
    r_, rl = hpart("R", "18k", (xD, dest_y[2]))
    rail("GND", rl)
    # OSCO: R100 -> crystal -> MCLKI row
    r_, xa = hpart("R", "100R", (xD, dest_y[3]))
    xm = (xa[0], dest_y[4])
    ym = (dest_y[3] + dest_y[4]) / 2
    sh.add("Y1", "Device:Crystal", xa[0], ym, 90, value="11.2896MHz", fp="BTBoxV2:HC-49S_L11.4-W4.7-LS12.7",
           lcsc="C6487080", fields="R")
    ytop, ybot = (("1", "2") if sh.pin("Y1", "1")[1] < sh.pin("Y1", "2")[1] else ("2", "1"))
    W(xa, sh.pin("Y1", ytop))
    W(xm, sh.pin("Y1", ybot))
    W((xD, dest_y[4]), xm)
    for pt in (xa, xm):
        c = r2(pt[0] - 7.62)
        W(pt, (c, pt[1]))
        cref = nref("C")
        sh.add(cref, "Device:C", c, pt[1] + 3.81, 0, value="27pF", fp=C0402, lcsc="C1557", fields="R")
        rail("GND", sh.pin(cref, "2"))
    # PLL filter (datasheet fig 15): C 3.3n || (C 56n + R 475) to +3V3A
    ca, la = hpart("C", "3.3nF", (xD, dest_y[5]))
    rail("+3V3A", la)
    y2 = r2(dest_y[5] + 15.24)
    W((lanes[5], y2), (xD, y2))
    cb, lb = hpart("C", "56nF", (xD, y2))
    rb, lr_ = hpart("R", "475R", lb)
    rail("+3V3A", lr_)
    # ---- lower-left
    for n_ in (38, 7, 20, 21, 6):
        stubnet("U6.%d" % n_, "GND", 5.08)
    stubnet("U6.39", "+3V3", 5.08)
    hl("U6.22", "SDA", 12.7)
    hl("U6.23", "SCL", 12.7)
    e = sh.stub("U6.5", -17.78, 0)
    sh.hlabel("ADAU_RST", e, 180)
    rr_ = Rv("10k", e[0] + 5.08, e[1] + 3.81, None, "GND")
    W((e[0] + 5.08, e[1]), "%s.1" % rr_)
    stubcap("U6.47", -5.08, "100nF")
    stubcap("U6.47", -10.16, "10uF")
    W(P(47), (r2(P(47)[0] - 10.16), P(47)[1]))
    # ---- right
    nc_pins("U6", [46, 45, 44, 43, 10])
    for pn, nm in ((11, "ESP_SD"), (8, "LRCLK_IN"), (9, "BCLK_IN"), (15, "ADAU_SD"), (16, "LRCLK"), (19, "BCLK"),
                   (29, "POT1"), (28, "POT2"), (14, "SRC_SEL"), (27, "POT3"), (26, "POT0")):
        hl("U6.%d" % pn, nm, 12.7)
    stubcap("U6.40", 7.62, "100nF", up=True)
    stubcap("U6.40", 15.24, "22uF/25V", up=True)
    stubcap("U6.40", 22.86, "22uF/25V", up=True)
    W(P(40), (r2(P(40)[0] + 22.86), P(40)[1]))
    stubcap("U6.41", 7.62, "100nF")
    stubcap("U6.41", 15.24, "10uF")
    W(P(41), (r2(P(41)[0] + 15.24), P(41)[1]))
    # 1.8 V regulator (datasheet fig 16): PNP + 1k
    v = P(17)
    vend = (r2(v[0] + 38.1), v[1])
    W(v, vend)
    q4 = place("Transistor_BJT:Q_PNP_BEC", "SS8550", SOT23, "C8542", vend[0] + 5.08, vend[1], 0, "Q4", mirror="x",
               fields="R")
    W(vend, sh.pin(q4, "1"))
    rail("+3V3", sh.pin(q4, "2"))
    rail("+1V8", sh.pin(q4, "3"))
    Rv("1k", vend[0] - 5.08, vend[1] - 3.81, "+3V3", None)
    W((vend[0] - 5.08, vend[1]), vend)
    # ---- supplies
    stubnet("U6.36", "+3V3A", 17.78)
    stubnet("U6.34", "+3V3A", 12.7)
    stubnet("U6.18", "+3V3", 7.62)
    stubnet("U6.13", "+1V8", 5.08)
    gnd_bus(["U6.1", "U6.33", "U6.30", "U6.12"], 7.62)
    bank(["100nF", "100nF", "100nF", "10uF"], 262.0, 66.0, "+3V3A")
    bank(["100nF"], 255.0, 85.0, "+3V3")
    bank(["100nF", "100nF", "10uF"], 275.0, 85.0, "+1V8")
    sh.power("FLAG", (302.0, 85.0))
    rail("+1V8", (302.0, 85.0))
    finish_sheet()


# ================================================================== AMP
def amp_sheet():
    new_sheet("amp", "A3", "TAS5825M amplifier", 400)
    title("TAS5825M: I2S in (3-wire, no MCLK), stereo BTL, 2 x 4 ohm, straight from PVDD (12-24 V)", 25.4, 20.32)
    note("I2C 0x4C (ADR to GND).  PDN low = off at power-up; GPIO0 = FAULTZ/WARNZ (open drain, pulled up here).", 25.4, 25.4)
    IC("Amplifier_Audio:TAS5825MRHB", "U8", "TAS5825MRHBR",
       "Package_DFN_QFN:Texas_RHB0032E_VQFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm_ThermalVias", "C471049", 152.4, 152.4)
    P = lambda n: sh.pin("U8", str(n))
    for pn, nm, L in ((12, "LRCLK", 20.32), (13, "BCLK", 20.32), (14, "ADAU_SD", 20.32), (15, "SDA", 35.56),
                      (16, "SCL", 25.4), (17, "AMP_PDN", 15.24), (9, "AMP_FAULT", 40.64)):
        hl("U8.%d" % pn, nm, L)
    stubnet("U8.8", "GND", 5.08)
    nc_pins("U8", [10, 11])
    # pull-ups / pull-down: R standing up from a tap on the stub, far end lands on a free row
    for pin, x_off, val, kind in ((15, 30.48, "4.7k", "+3V3"), (16, 20.32, "4.7k", "+3V3"), (9, 30.48, "10k", "+3V3"),
                                  (17, 10.16, "10k", "GND")):
        p = P(pin)
        x = r2(p[0] - x_off)
        ref = Rv(val, x, p[1] - 3.81, kind if kind != "GND" else None, None)
        if kind == "GND":
            rail("GND", sh.pin(ref, "1"), rot=180)
    stubnet("U8.6", "+3V3", 7.62)
    stubnet("U8.3", "PVDD", 7.62)
    gnd_bus(["U8.5", "U8.20", "U8.25", "U8.33"], 7.62)
    stubcap("U8.7", 17.78, "1uF")
    stubcap("U8.19", 12.7, "1uF")
    stubcap("U8.18", 7.62, "1uF")
    bank(["4.7uF", "100nF"], 111.76, 100.0, "+3V3")
    bank(["10uF/50V"] * 4 + ["100nF/50V"] * 2, 111.76, 80.0, "PVDD", 10.16)
    for i in range(2):
        ref = nref("C")
        sh.add(ref, "Device:C_Polarized", 175.0 + 12.0 * i, 80.0, 0, value="470uF/35V",
               fp="Capacitor_SMD:CP_Elec_10x10.5", lcsc="C5263873", fields="R")
        attach(ref, "1", "PVDD")
        attach(ref, "2", "GND")
    _cnt["L"] = 1          # L1 is the buck inductor on the power sheet
    # outputs: bootstrap caps on the BST rows, then river-routed lanes to the LC filters
    outs = {"A+": (1, 2), "A-": (29, 30), "B+": (24, 23), "B-": (28, 27)}    # (BST pin, OUT pin)
    xcap = r2(P(2)[0] + 5.08)
    for nm, (bpn, opn) in outs.items():
        b, o = P(bpn), P(opn)
        cref, cl = hpart("C", "470nF", (xcap + 7.62, b[1]))
        W(b, cl)
        right = sh.pin(cref, lr(cref)[1])
        W(right, (right[0], o[1]))
        W(o, (right[0], o[1]))
    xl = {"A+": 0, "A-": 1, "B-": 2, "B+": 3}
    lane_x = {k: r2(xcap + 7.62 + 15.24 + 5.08 * v) for k, v in xl.items()}
    dest = {"A+": P(2)[1] - 38.1, "A-": P(2)[1] - 20.32, "B+": P(23)[1] + 35.56, "B-": P(23)[1] + 55.88}
    xL = r2(lane_x["B+"] + 12.7)
    ends = {}
    for nm, (bpn, opn) in outs.items():
        o = P(opn)
        W((r2(xcap + 7.62), o[1]), (lane_x[nm], o[1]), (lane_x[nm], dest[nm]), (xL, dest[nm]))
        lref = nref("L")
        sh.add(lref, "Device:L", xL + 3.81, dest[nm], 90, value="10uH/8A", fp="BTBoxV2:IND-SMD_L13.5-W12.5", lcsc="C840531",
               fields="T")
        l, rgt = lr(lref)
        W((xL, dest[nm]), sh.pin(lref, l))
        rp = sh.pin(lref, rgt)
        node = (r2(rp[0] + 5.08), rp[1])
        W(rp, node)
        Cv("0.68uF/50V", node[0], node[1] + 3.81, None, "GND")
        ends[nm] = node
    xt = r2(xL + 3.81 + 3.81 + 5.08 + 25.4)
    yl = r2(P(2)[1] - 29.21)
    yr = r2(P(23)[1] + 47.0)
    j6 = place("Connector:Screw_Terminal_01x02", "SPEAKER L (4R)", "BTBoxV2:CONN-TH_P5.08_KF128-5.08-2P", "C474952",
               xt + 5.08, yl, 0, "J6", fields="R")
    j7 = place("Connector:Screw_Terminal_01x02", "SPEAKER R (4R)", "BTBoxV2:CONN-TH_P5.08_KF128-5.08-2P", "C474952",
               xt + 5.08, yr, 0, "J7", fields="R")
    for nm, ref, pin, xj in (("A+", j6, "1", xt - 10.16), ("A-", j6, "2", xt - 5.08), ("B+", j7, "1", xt - 10.16),
                             ("B-", j7, "2", xt - 5.08)):
        n_ = ends[nm]
        pp = sh.pin(ref, pin)
        W(n_, (xj, n_[1]), (xj, pp[1]), pp)
    finish_sheet()


# ================================================================== UI
def ui_sheet():
    new_sheet("ui", "A4", "Pots, source select, USBi header", 500)
    title("Pots (aux ADC), source select, USBi header", 25.4, 25.4)
    note("J5: 10k pots between +3V3A and GND, wipers POT0..3 -> ADAU1701 aux ADC0..3.", 25.4, 30.48)
    j5 = place("Connector:Conn_01x06_Pin", "POTS", HDRFP % 6, HDR, 50.8, 63.5, 0, "J5", fields="T")
    rail("+3V3A", sh.pin(j5, "1"))
    rail("GND", sh.pin(j5, "2"))
    for i in range(4):
        hl("J5.%d" % (3 + i), "POT%d" % i, 25.4)
    note("JP2: MP7 low / high = BT or aux (decided by the SigmaStudio program).", 25.4, 100.0)
    jp = place("Connector:Conn_01x03_Pin", "SRC_SEL", HDRFP % 3, HDR, 50.8, 114.3, 0, "JP2", fields="T")
    rail("GND", sh.pin(jp, "1"))
    hl("JP2.2", "SRC_SEL", 25.4)
    rail("+3V3", sh.pin(jp, "3"))
    note("J4: SigmaStudio USBi (I2C master) - hold ADAU_RST low from the USBi while the ESP32 is idle.", 25.4, 140.0)
    j4 = place("Connector:Conn_01x05_Pin", "USBi", HDRFP % 5, HDR, 50.8, 160.02, 0, "J4", fields="T")
    rail("GND", sh.pin(j4, "1"))
    rail("+3V3", sh.pin(j4, "2"))
    hl("J4.3", "SDA", 25.4)
    hl("J4.4", "SCL", 25.4)
    hl("J4.5", "ADAU_RST", 25.4)
    finish_sheet()


# ================================================================== ROOT
BUS = ["ESP_SD", "LRCLK", "BCLK", "ADAU_RST", "SDA", "SCL", "AMP_PDN", "AMP_FAULT", "ADAU_SD", "POT0", "POT1", "POT2",
       "POT3", "SRC_SEL"]


def root_sheet():
    global sh
    sh = Sheet(os.path.join(TOP, PROJECT + ".kicad_sch"), PROJECT, ROOT_UUID, [("/" + ROOT_UUID, lambda r: r)],
               paper="A3", title="BTBox-V2: ESP32 A2DP + ADAU1701 + TAS5825M, 12-24 V, 2 x 4 ohm")
    sh.npwr = sh.nflg = 600
    title("BTBox-V2", 25.4, 20.32, 4)
    note("Phone -A2DP-> ESP32 -I2S-> ADAU1701 -I2S-> TAS5825M -BTL-> 2 x 4 ohm.  ESP32 loads the DSP program over I2C.", 25.4, 27.0)
    pitch = 5.08
    bx0 = 200.66
    bx = {n: r2(bx0 + 2.54 * i) for i, n in enumerate(BUS)}

    def pins(names, side, off0):
        return [(n, side, off0 + pitch * i) for i, n in enumerate(names)]
    esp_pins = pins(["ESP_SD", "LRCLK", "BCLK", "ADAU_RST", "SDA", "SCL", "AMP_PDN", "AMP_FAULT"], "R", 10.16)
    dsp_pins = pins(["ESP_SD", "LRCLK", "LRCLK_IN", "BCLK", "BCLK_IN", "ADAU_RST", "SDA", "SCL", "POT0", "POT1", "POT2", "POT3",
                     "SRC_SEL", "ADAU_SD"], "L", 10.16)
    amp_pins = pins(["SDA", "SCL", "AMP_PDN", "AMP_FAULT", "LRCLK", "BCLK", "ADAU_SD"], "L", 10.16)
    ui_pins = pins(["POT0", "POT1", "POT2", "POT3", "SRC_SEL", "SDA", "SCL", "ADAU_RST"], "R", 10.16)
    blocks = {
        "ESP32": sh.block("ESP32", "esp32.kicad_sch", 63.5, 50.8, 50.8, 66.0, esp_pins, "3", SHEETS["esp32"]),
        "DSP": sh.block("DSP", "dsp.kicad_sch", 276.86, 53.34, 50.8, 88.9, dsp_pins, "4", SHEETS["dsp"]),
        "UI": sh.block("UI", "ui.kicad_sch", 63.5, 160.02, 50.8, 50.8, ui_pins, "6", SHEETS["ui"]),
        "AMP": sh.block("AMP", "amp.kicad_sch", 276.86, 177.8, 50.8, 45.72, amp_pins, "5", SHEETS["amp"]),
        "POWER": sh.block("POWER", "power.kicad_sch", 276.86, 238.76, 50.8, 25.4, [], "2", SHEETS["power"]),
    }
    taps = {}
    for blk, plist in (("ESP32", esp_pins), ("UI", ui_pins), ("DSP", dsp_pins), ("AMP", amp_pins)):
        for (n, side, off) in plist:
            net = n.replace("_IN", "")
            x = bx[net]
            p = blocks[blk]["pins"][n]
            W(p, (x, p[1]))
            taps.setdefault(net, []).append(p[1])
    for net, lst in taps.items():
        W((bx[net], min(lst)), (bx[net], max(lst)))
    write(sh)
    print("wrote root:", len(sh.wires), "wire segments, labels:", len(sh.labels))


if __name__ == "__main__":
    power_sheet()
    esp32_sheet()
    dsp_sheet()
    amp_sheet()
    ui_sheet()
    root_sheet()
