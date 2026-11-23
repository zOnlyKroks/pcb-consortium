"""Shared bits for the card and backplane generators: JLC basic passives and a pin-stub helper."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schgen import *

R0402, C0402 = "Resistor_SMD:R_0402_1005Metric", "Capacitor_SMD:C_0402_1005Metric"
C0603, C0805 = "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric"
LED0603 = "LED_SMD:LED_0603_1608Metric"
# JLCPCB basic parts (checked with lcsc_find.py, Nov 2026)
LC = {"1k": "C11702", "2.2k": "C25879", "10k": "C25744", "5.1k": "C25905", "33R": "C25105", "1.5k": "C25867",
      "100nF": "C1525", "1uF": "C52923", "10uF": "C19702", "22uF": "C45783", "12pF": "C1547", "LED": "C2286"}
CFP = {"100nF": C0402, "1uF": C0402, "10uF": C0603, "22uF": C0805, "12pF": C0402}


def R(sh, ref, val, x, y, rot=0, fields="R"):
    return sh.add(ref, "Device:R", x, y, rot, value=val, fp=R0402, lcsc=LC[val], fields=fields)


def C(sh, ref, val, x, y, rot=0, fields="R"):
    return sh.add(ref, "Device:C", x, y, rot, value=val, fp=CFP[val], lcsc=LC[val], fields=fields)


def LED(sh, ref, x, y, rot=90, fields="R"):
    """rot 90: anode (2) on top, cathode (1) below."""
    return sh.add(ref, "Device:LED", x, y, rot, value="RED", fp=LED0603, lcsc=LC["LED"], fields=fields)


def direction(sh, ref, num):
    return sh.pin_out(ref, num)


def pin_net(sh, ref, num, net, L=5.08):
    """Stub out of a pin (away from the body) and finish it with a power symbol, label or no-connect."""
    spec = "%s.%s" % (ref, num)
    if net is None:
        sh.nc(spec)
        return
    ux, uy = direction(sh, ref, num)
    end = sh.stub(spec, ux * L, uy * L)
    if net == "GND":
        sh.power("GND", end)
    elif net in ("+3V3", "+5V", "VBUS"):
        sh.power(net, end)
    else:
        ang = 0 if ux > 0 else 180 if ux < 0 else (90 if uy < 0 else 270)
        sh.label(net, end, ang)


def gnd_cap(sh, ref, val, x, y_top):
    """Vertical cap whose pin 1 sits at (x, y_top); pin 2 to GND."""
    C(sh, ref, val, x, y_top + 3.81)
    sh.power("GND", "%s.2" % ref)


def vpart(sh, kind, ref, val, x, y, top, bot, L=2.54):
    """Vertical R or C at (x, y); pin 1 (top) and pin 2 (bottom) finished with power symbol / label / None."""
    (R if kind == "R" else C)(sh, ref, val, x, y)
    for num, net in (("1", top), ("2", bot)):
        if net is not None:
            if net in ("GND", "+3V3", "+5V", "VBUS"):
                sh.power(net, "%s.%s" % (ref, num))
            else:
                pin_net(sh, ref, num, net, L=L)


def hpart(sh, kind, ref, val, x, y, left, right, L=2.54):
    """Horizontal R or C at (x, y) with net labels on both ends."""
    (R if kind == "R" else C)(sh, ref, val, x, y, rot=90, fields="T")
    a, b = sh.pin(ref, "1"), sh.pin(ref, "2")
    lnum, rnum = ("1", "2") if a[0] < b[0] else ("2", "1")
    for num, net in ((lnum, left), (rnum, right)):
        if net is not None:
            pin_net(sh, ref, num, net, L=L)
