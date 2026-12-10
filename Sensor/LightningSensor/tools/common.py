"""Shared helpers for the LightningSensor generators: passives with JLC basic LCSC numbers, rails, stubs."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schgen import *

PROJECT = "LightningSensor"
ROOT_UUID = "879495f5-a17a-4a7e-ab85-61d4cf091c1a"

R0603, C0603 = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric"
R1206, C0805 = "Resistor_SMD:R_1206_3216Metric", "Capacitor_SMD:C_0805_2012Metric"

# value -> (footprint, LCSC).  B = JLCPCB basic part (checked Dec 2026, see tools/check_bom.py)
RES = {
    "10": (R0603, "C22859"), "47": (R0603, "C23182"), "62": (R0603, "C23220"), "220": (R0603, "C22962"),
    "1k": (R0603, "C21190"), "1.5k": (R0603, "C22843"), "2.2k": (R0603, "C4190"), "4.7k": (R0603, "C23162"),
    "5.1k": (R0603, "C23186"), "10k": (R0603, "C25804"), "12.4k": (R0603, "C22808"), "22k": (R0603, "C31850"),
    "33k": (R0603, "C4216"), "100k": (R0603, "C25803"), "1M": (R0603, "C22935"),
    "47 1206": (R1206, "C17714"),
}
CAP = {
    "47pF": (C0603, "C1671"), "1nF": (C0603, "C1588"), "2.2nF": (C0603, "C1604"), "10nF": (C0603, "C57112"),
    "100nF": (C0603, "C14663"), "1uF": (C0603, "C15849"), "2.2uF": (C0603, "C23630"), "4.7uF": (C0603, "C19666"),
    "10uF": (C0603, "C19702"), "10uF 25V": (C0805, "C15850"), "22uF": (C0805, "C45783"),
}

RAIL = {"+5VA": "power:+5VA", "-5VA": "power:-5VA", "+3V3": "power:+3V3", "+12V": "power:+12V",
        "VBUS": "power:VBUS", "+1V2": "power:+1V2", "+5V_ADC": "power:+5V", "GND": "power:GND"}


def R(sh, ref, val, x, y, rot=0, fields="R"):
    fp, lc = RES[val]
    return sh.add(ref, "Device:R_Small", x, y, rot, value=val.split()[0], fp=fp, lcsc=lc, fields=fields)


def C(sh, ref, val, x, y, rot=0, fields="R"):
    fp, lc = CAP[val]
    return sh.add(ref, "Device:C_Small", x, y, rot, value=val.split()[0], fp=fp, lcsc=lc, fields=fields)


def rail(sh, net, at, d):
    """Power symbol at `at`; d = direction the stub points (U/D/L/R) so the symbol faces away."""
    if net == "GND":
        rot = {"D": 0, "U": 180, "R": 90, "L": 270}[d]
    else:
        rot = {"U": 0, "D": 180, "L": 90, "R": 270}[d]
    sh.power(RAIL[net].split(":")[1], at, rot=rot, value=None if net != "+5V_ADC" else "+5V_ADC")


VEC = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}


def pstub(sh, spec, net, d, L=2.54):
    """Short wire out of a pin in direction d, finished with a rail symbol (or no-connect if net is None)."""
    if net is None:
        sh.nc(spec)
        return
    dx, dy = VEC[d]
    end = sh.stub(spec, dx * L, dy * L)
    rail(sh, net, end, d)
    return end


def g(v):
    return round(round(v / 2.54) * 2.54, 3)


def vcap(sh, ref, val, x, ytop, top="+3V3", bot="GND"):
    """Vertical cap with pin 1 at (x, ytop); rails on both ends (None = leave the end for wiring)."""
    x, ytop = g(x), g(ytop)
    C(sh, ref, val, x, ytop + 2.54)
    if top:
        rail(sh, top, (x, ytop), "U")
    if bot:
        rail(sh, bot, (x, ytop + 5.08), "D")


def decap_row(sh, refs_vals, x0, y, net, step=5.08):
    """Row of decoupling caps between `net` (top, rail symbol) and GND (bottom)."""
    for i, (ref, val) in enumerate(refs_vals):
        vcap(sh, ref, val, x0 + i * step, y, top=net)


# ---------------------------------------------------------------- sheet uuids + reference maps
import uuid as _uuid
SHEET_UUID = {k: str(_uuid.uuid5(_uuid.NAMESPACE_URL, "LightningSensor/" + k))
              for k in ("POWER", "GPS", "DIGITAL", "HLOOP1", "HLOOP2")}
PWR_OFF = {"POWER": 100, "HLOOP1": 200, "HLOOP2": 300, "DIGITAL": 400, "GPS": 500}


def refmap(sheet, inst_off=0):
    """Template ref -> real ref.  #PWR/#FLG numbers get a per-sheet offset (KiCad wants unique refs),
    ordinary refs get `inst_off` added to their number (second H-loop instance: +100)."""
    import re

    def f(ref):
        m = re.match(r"^(#PWR|#FLG)(\d+)$", ref)
        if m:
            return "%s%03d" % (m.group(1), int(m.group(2)) + PWR_OFF[sheet])
        m = re.match(r"^([A-Z]+)(\d+)$", ref)
        return "%s%d" % (m.group(1), int(m.group(2)) + inst_off)
    return f


def new_sheet(name, fname, paper="A3", title="", inst=None):
    path = os.path.join(TOP, fname)
    insts = inst or [("/%s/%s" % (ROOT_UUID, SHEET_UUID[name]), refmap(name))]
    return Sheet(path, PROJECT, str(_uuid.uuid5(_uuid.NAMESPACE_URL, "LightningSensor/file/" + fname)), insts,
                 paper=paper, title=title)


def lab(sh, spec, name, d, L=2.54):
    """Stub out of a pin in direction d, then a net label."""
    dx, dy = VEC[d]
    return sh.lstub(spec, name, dx * L, dy * L)


def end(sh, pt, net, d):
    """Terminate a strip end: rail symbol right at the pin for known rails, else stub + net label."""
    if net is None:
        return
    if net in RAIL:
        rail(sh, net, pt, d)
    else:
        dx, dy = VEC[d]
        sh.lstub(pt, net, dx * 2.54, dy * 2.54)


def strip(sh, kind, ref, val, x, ytop, top, bot):
    """Vertical R or C with pin 1 at (x, ytop); both ends terminated by end()."""
    x, ytop = g(x), g(ytop)
    (R if kind == "R" else C)(sh, ref, val, x, ytop + 2.54)
    end(sh, (x, ytop), top, "U")
    end(sh, (x, ytop + 5.08), bot, "D")


def opamp_nc(sh, ref, x, y, value="OPA1641", lcsc="C2057597"):
    """Unit 2 of the OPA1641 (three NC pins) parked at (x, y)."""
    x, y = g(x), g(y)
    sh.add(ref + "@2", "lcsc_imported:OPA1641AIDR", x, y, value=value, fp="lcsc_footprints:C2057597_SOIC-8_L4_9-W3_9-P1_27-LS5_9-BL",
           lcsc=lcsc, fields="T")
    for n in (1, 5, 8):
        sh.nc("%s@2.%d" % (ref, n))
