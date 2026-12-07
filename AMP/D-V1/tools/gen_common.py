"""helpers shared by the sheet generators"""
from kgen import *

TPFP = "TestPoint:TestPoint_Pad_D1.5mm"


def R(S, key, old, at, rot=90, value=None, **kw):
    return S.sym("Device:R_Small", key, at, rot, old=old, value=value, **kw)


def C(S, key, old, at, rot=90, value=None, **kw):
    return S.sym("Device:C_Small", key, at, rot, old=old, value=value, **kw)


def dec(S, key, old, at, rail="+5V", value=None, **kw):
    """decoupling cap: vertical, rail symbol on top pin, GND on bottom pin (no wires)"""
    c = S.sym("Device:C_Small", key, at, 0, old=old, value=value, **kw)
    S.power(rail, c.p(1))
    S.gnd(c.p(2))
    return c


def tp(S, name, at, key=None):
    """test point sitting on a wire/pin at `at`"""
    t = S.sym("Connector:TestPoint", key or ("TP_" + name), at, 0, old="TP9", value=name, hide_ref=True,
              lab=(2.0, -1.0, 2.0, 1.5, "left"))
    return t


def pot_ref(S, key, at):
    return S.sym("Simulation_SPICE:Potentiometer", key, at, 0, old="R15")


SPEC = {}      # sheet file -> list of (group, [(key, pin)])


def spec(S, name, pins):
    if not isinstance(pins, str):
        pins = " ".join(pins)
    SPEC.setdefault(S.fname, []).append((name, [tuple(p.split(".")) for p in pins.split()]))
