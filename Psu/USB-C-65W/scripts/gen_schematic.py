#!/usr/bin/env python3
"""Generate the KiCad 10 schematic for the 65 W USB-C PD active-clamp flyback charger.

Run with:  py -3 gen_schematic.py
Outputs USB-C-65W.kicad_sch next to the project folder.
"""
import math
import os
import uuid

PROJECT = "USB-C-65W"
ROOT_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL, "pcb-consortium/usb-c-65w/root"))
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.dirname(SCRIPT_DIR)
OUT_SCH = os.path.join(OUT_DIR, PROJECT + ".kicad_sch")

def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "pcb-consortium/usb-c-65w/" + key))

def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')

# ----------------------------------------------------------------------------
# Symbol library (embedded into the schematic; no external libraries required)
# Coordinates are KiCad library coordinates: X right, Y up. Origin at symbol centre.
# ----------------------------------------------------------------------------

SYMBOLS = {}

def add_symbol(name, pins, body, ref_prefix, description, pin_names_hide=False,
               pin_numbers_hide=False, width=0.254, rotate_ref=0):
    """pins: list of dicts {num, name, x, y, ang, length, etype}
    body: list of raw s-expr strings for graphics.
    """
    SYMBOLS[name] = dict(pins=pins, body=body, ref_prefix=ref_prefix,
                         description=description, pin_names_hide=pin_names_hide,
                         pin_numbers_hide=pin_numbers_hide, width=width)

def rect(x1, y1, x2, y2, fill="none", width=0.254):
    return ("(rectangle (start %g %g) (end %g %g) (stroke (width %g) (type default)) (fill (type %s)))"
            % (x1, y1, x2, y2, width, fill))

def poly(points, fill="none", width=0.254):
    pts = " ".join("(xy %g %g)" % p for p in points)
    return "(polyline (pts %s) (stroke (width %g) (type default)) (fill (type %s)))" % (pts, width, fill)

def circ(cx, cy, r, fill="none", width=0.254):
    return "(circle (center %g %g) (radius %g) (stroke (width %g) (type default)) (fill (type %s)))" % (cx, cy, r, width, fill)

def pin(num, name, x, y, ang, length=2.54, etype="passive"):
    return dict(num=str(num), name=name, x=x, y=y, ang=ang, length=length, etype=etype)

def ic_symbol(name, left, right, ref_prefix, description, extra_top=None, extra_bottom=None,
              width=25.4, pin_len=2.54, pin_names_hide=False, pin_numbers_hide=False):
    """left/right: list of (num, name[, etype]) ordered top to bottom."""
    def norm(lst):
        out = []
        for p in lst:
            if len(p) == 2:
                out.append((str(p[0]), p[1], "passive"))
            else:
                out.append((str(p[0]), p[1], p[2]))
        return out
    left = norm(left or [])
    right = norm(right or [])
    extra_top = norm(extra_top or [])
    extra_bottom = norm(extra_bottom or [])
    nrows = max(len(left), len(right), 1)
    pitch = 2.54
    half_w = width / 2.0
    top_y = (nrows - 1) * pitch / 2.0 + 2.54
    bottom_y = -top_y
    # extend for top/bottom pins
    if extra_top:
        top_y += 5.08 * len(extra_top)
    if extra_bottom:
        bottom_y -= 5.08 * len(extra_bottom)
    pins = []
    for i, (num, pname, etype) in enumerate(left):
        y = (len(left) - 1) * pitch / 2.0 - i * pitch
        pins.append(pin(num, pname, -half_w - pin_len, y, 0, pin_len, etype))
    for i, (num, pname, etype) in enumerate(right):
        y = (nrows - 1) * pitch / 2.0 - i * pitch
        pins.append(pin(num, pname, half_w + pin_len, y, 180, pin_len, etype))
    for i, (num, pname, etype) in enumerate(extra_top):
        x = -half_w + (i + 1) * width / (len(extra_top) + 1)
        pins.append(pin(num, pname, x, top_y, 270, pin_len, etype))
    for i, (num, pname, etype) in enumerate(extra_bottom):
        x = -half_w + (i + 1) * width / (len(extra_bottom) + 1)
        pins.append(pin(num, pname, x, bottom_y, 90, pin_len, etype))
    body = [rect(-half_w, bottom_y, half_w, top_y, fill="background")]
    add_symbol(name, pins, body, ref_prefix, description,
               pin_names_hide=pin_names_hide, pin_numbers_hide=pin_numbers_hide)

# --- two-pin passives --------------------------------------------------------
add_symbol("R", [pin(1, "~", 0, 3.81, 270), pin(2, "~", 0, -3.81, 90)],
           [rect(-1.016, -2.54, 1.016, 2.54)], "R", "Resistor",
           pin_names_hide=True, pin_numbers_hide=True)

add_symbol("C", [pin(1, "~", 0, 3.81, 270), pin(2, "~", 0, -3.81, 90)],
           [poly([(-2.032, 0.762), (2.032, 0.762)]),
            poly([(-2.032, -0.762), (2.032, -0.762)])], "C", "Capacitor",
           pin_names_hide=True, pin_numbers_hide=True)

add_symbol("CP", [pin(1, "+", 0, 3.81, 270), pin(2, "-", 0, -3.81, 90)],
           [poly([(-2.032, 0.762), (2.032, 0.762)]),
            poly([(-2.032, -0.762), (2.032, -0.762)]),
            poly([(-1.016, 1.016), (0.0, 1.016), (0.0, 2.032)]),
            ], "C", "Polarized capacitor",
           pin_names_hide=True, pin_numbers_hide=True)

add_symbol("L", [pin(1, "~", 0, 3.81, 270), pin(2, "~", 0, -3.81, 90)],
           [rect(-1.016, -2.54, 1.016, 2.54)], "L", "Inductor",
           pin_names_hide=True, pin_numbers_hide=True)

# Diode: pin 1 = A (anode), pin 2 = K (cathode), vertical, anode at bottom
add_symbol("D", [pin(1, "A", 0, -3.81, 90), pin(2, "K", 0, 3.81, 270)],
           [poly([(-1.27, -1.27), (1.27, -1.27), (0, 1.27), (-1.27, -1.27)], fill="none"),
            poly([(-1.27, 1.27), (1.27, 1.27)])], "D", "Diode",
           pin_names_hide=True, pin_numbers_hide=True)

add_symbol("DZ", [pin(1, "A", 0, -3.81, 90), pin(2, "K", 0, 3.81, 270)],
           [poly([(-1.27, -1.27), (1.27, -1.27), (0, 1.27), (-1.27, -1.27)], fill="none"),
            poly([(-1.27, 1.27), (1.27, 1.27), (1.778, 1.778), (1.27, 1.27), (1.778, 0.762)])],
           "D", "Zener / TVS diode", pin_names_hide=True, pin_numbers_hide=True)

add_symbol("FUSE", [pin(1, "~", 0, 3.81, 270), pin(2, "~", 0, -3.81, 90)],
           [rect(-1.016, -2.54, 1.016, 2.54)], "F", "Fuse",
           pin_names_hide=True, pin_numbers_hide=True)

add_symbol("NTC", [pin(1, "~", 0, 3.81, 270), pin(2, "~", 0, -3.81, 90)],
           [rect(-1.016, -2.54, 1.016, 2.54),
            poly([(-1.016, 1.016), (1.016, -1.016)])], "RT", "NTC thermistor",
           pin_names_hide=True, pin_numbers_hide=True)

add_symbol("MOV", [pin(1, "~", 0, 3.81, 270), pin(2, "~", 0, -3.81, 90)],
           [rect(-1.016, -2.54, 1.016, 2.54),
            poly([(-1.016, 0.762), (1.016, 0.762)]),
            poly([(-1.016, -0.762), (1.016, -0.762)])], "RV", "Metal oxide varistor",
           pin_names_hide=True, pin_numbers_hide=True)

# --- MOSFETs ----------------------------------------------------------------
# Generic N-MOS vertical: G left, D top, S bottom
def nmos_body():
    return [poly([(-1.016, 2.54), (1.016, 2.54), (1.016, -2.54), (-1.016, -2.54)]),
            poly([(-1.016, 0), (-2.54, 0)]),
            poly([(-2.54, 0), (-2.54, 1.27), (-1.016, 2.54)]),
            ]

add_symbol("Q_GDS", [pin(1, "G", -5.08, 0, 0), pin(2, "D", 0, 5.08, 270), pin(3, "S", 0, -5.08, 90)],
           [rect(-1.27, -3.81, 1.27, 3.81),
            poly([(-1.27, -2.54), (1.27, -2.54)]), poly([(-1.27, 2.54), (1.27, 2.54)]),
            poly([(-1.27, 0), (1.27, 0)]),
            poly([(-1.27, -3.81), (-1.27, 3.81)])],
           "Q", "N-channel MOSFET G-D-S", pin_names_hide=True, pin_numbers_hide=True)

add_symbol("Q_GSD", [pin(1, "G", -5.08, 0, 0), pin(2, "S", 0, -5.08, 90), pin(3, "D", 0, 5.08, 270)],
           [rect(-1.27, -3.81, 1.27, 3.81),
            poly([(-1.27, -2.54), (1.27, -2.54)]), poly([(-1.27, 2.54), (1.27, 2.54)]),
            poly([(-1.27, 0), (1.27, 0)]),
            poly([(-1.27, -3.81), (-1.27, 3.81)])],
           "Q", "N-channel MOSFET G-S-D", pin_names_hide=True, pin_numbers_hide=True)

add_symbol("Q_DFN8", [pin(4, "G", -5.08, 0, 0), pin(5, "D", 0, 5.08, 270), pin(1, "S", 0, -5.08, 90)],
           [rect(-1.27, -3.81, 1.27, 3.81),
            poly([(-1.27, -2.54), (1.27, -2.54)]), poly([(-1.27, 2.54), (1.27, 2.54)]),
            poly([(-1.27, 0), (1.27, 0)]),
            poly([(-1.27, -3.81), (-1.27, 3.81)])],
           "Q", "N-channel power MOSFET (DFN5x6/TDSON-8: D=5-8, G=4, S=1-3)",
           pin_names_hide=True, pin_numbers_hide=True)

# --- four-pin bridge --------------------------------------------------------
add_symbol("BRIDGE", [pin(1, "AC1", -5.08, 2.54, 0), pin(2, "AC2", -5.08, -2.54, 0),
                      pin(3, "+", 5.08, 2.54, 180), pin(4, "-", 5.08, -2.54, 180)],
           [rect(-2.54, -3.81, 2.54, 3.81),
            poly([(0, 1.27), (1.27, 0), (0, -1.27), (-1.27, 0), (0, 1.27)])],
           "BR", "Bridge rectifier", pin_names_hide=True, pin_numbers_hide=True)

# --- coupled common-mode choke ----------------------------------------------
add_symbol("CM_CHOKE", [pin(1, "L1", -5.08, 2.54, 0), pin(2, "L2", 5.08, 2.54, 180),
                         pin(3, "N1", -5.08, -2.54, 0), pin(4, "N2", 5.08, -2.54, 180)],
           [rect(-3.81, -3.81, 3.81, 3.81),
            poly([(-2.54, 2.54), (2.54, 2.54)]), poly([(-2.54, -2.54), (2.54, -2.54)]),
            poly([(-1.27, 2.54), (1.27, 2.54)]), poly([(-1.27, -2.54), (1.27, -2.54)])],
           "L", "Common-mode choke, 2 windings",
           pin_names_hide=True, pin_numbers_hide=False)

# --- Transformer ------------------------------------------------------------
# Pins follow RLTI-1273 style: 1-2 primary, A-B secondary, 5-6 auxiliary, 7 shield
add_symbol("XFMR", [pin(1, "PRI", -5.08, 5.08, 0), pin(2, "PRI", -5.08, 2.54, 0),
                    pin(5, "AUX", -5.08, -1.27, 0), pin(6, "AUX", -5.08, -3.81, 0),
                    pin(7, "SHLD", -5.08, -6.35, 0),
                    pin("A", "SEC", 5.08, 5.08, 180), pin("B", "SEC", 5.08, 2.54, 180)],
           [rect(-2.54, -7.62, 2.54, 6.35),
            poly([(-1.27, 5.08), (-1.27, 2.54)]),
            poly([(-1.27, 1.27), (-1.27, 3.81)]),
            poly([(1.27, 5.08), (1.27, 2.54)]),
            poly([(-1.27, -1.27), (-1.27, -3.81)]),
            poly([(-2.54, 0), (2.54, 0)]),
            poly([(-2.54, 0.635), (2.54, 0.635)])],
           "T", "Flyback transformer, 110 uH, custom",
           pin_names_hide=True, pin_numbers_hide=False)

# --- Optocoupler ------------------------------------------------------------
add_symbol("OPTO", [pin(1, "A", 5.08, 1.27, 180), pin(2, "K", 5.08, -1.27, 180),
                    pin(4, "C", -5.08, 1.27, 0), pin(3, "E", -5.08, -1.27, 0)],
           [rect(-2.54, -2.54, 2.54, 2.54),
            poly([(-1.27, -1.27), (-1.27, 1.27), (0, 1.27)]),
            poly([(1.27, 0.635), (0.254, 0.635), (0.254, -0.635), (1.27, -0.635)])],
           "U", "Optocoupler (transistor output, 5 kV)",
           pin_names_hide=True, pin_numbers_hide=True)

# --- USB-C receptacle -------------------------------------------------------
usbc_left = [("A4", "VBUS", "passive"), ("A9", "VBUS", "passive"), ("B4", "VBUS", "passive"),
             ("B9", "VBUS", "passive"), ("A5", "CC1", "passive"), ("B5", "CC2", "passive"),
             ("A6", "DP1", "passive"), ("B6", "DP2", "passive"), ("A7", "DN1", "passive"),
             ("B7", "DN2", "passive"), ("A8", "SBU1", "passive"), ("B8", "SBU2", "passive")]
usbc_right = [("A1", "GND", "passive"), ("A12", "GND", "passive"), ("B1", "GND", "passive"),
              ("B12", "GND", "passive"), ("S1", "SHIELD", "passive"), ("A2", "SSTXP1", "passive"),
              ("B2", "SSTXN1", "passive"), ("A3", "SSTXP2", "passive"), ("B3", "SSTXN2", "passive"),
              ("A10", "SSRXN2", "passive"), ("B10", "SSRXP1", "passive"), ("A11", "SSRXN1", "passive")]
ic_symbol("USB_C", usbc_left, usbc_right, "J", "USB Type-C receptacle, 24-pin USB 2.0/charging",
          width=20.32)

# --- ICs --------------------------------------------------------------------
# UCC28780D SOIC-16
ic_symbol("UCC28780D",
          [("1", "VDD", "power_in"), ("2", "GND", "power_in"), ("3", "CS", "input"),
           ("4", "PWML", "output"), ("5", "PWMH", "output"), ("6", "RUN", "output"),
           ("7", "SWS", "input"), ("8", "HVG", "output")],
          [("16", "REF", "power_out"), ("15", "BUR", "input"), ("14", "RDM", "input"),
           ("13", "RTZ", "input"), ("12", "FB", "input"), ("11", "NTC", "input"),
           ("10", "SET", "input"), ("9", "VS", "input")],
          "U", "UCC28780 High-frequency active-clamp flyback controller (SOIC-16)",
          width=25.4)

# UCC27712D SOIC-8
ic_symbol("UCC27712D",
          [("1", "LI", "input"), ("2", "HI", "input"), ("3", "VDD", "power_in"), ("4", "COM", "power_in")],
          [("8", "HB", "passive"), ("7", "HO", "output"), ("6", "HS", "passive"), ("5", "LO", "output")],
          "U", "UCC27712 620-V high-side/low-side gate driver (SOIC-8)",
          width=22.86)

# UCC24612-2 SOT-23-5
ic_symbol("UCC24612",
          [("1", "VG", "output"), ("2", "VS", "power_in"), ("3", "REG", "power_out")],
          [("5", "VD", "input"), ("4", "VDD", "power_in")],
          "U", "UCC24612-2 synchronous rectifier controller (SOT-23-5)", width=22.86)

# TPS7B4250-Q1 SOT-23-5
ic_symbol("TPS7B4250",
          [("1", "ADJ/EN", "input"), ("2", "GND", "power_in"), ("3", "VIN", "power_in")],
          [("5", "GND", "power_in"), ("4", "VOUT", "power_out")],
          "U", "TPS7B4250-Q1 voltage-tracking LDO (SOT-23-5)", width=22.86)

# IP2726 QFN-24
ip_left = [("1", "VCC", "power_out"), ("2", "CMPV", "passive"), ("3", "CMPI/SDA", "passive"),
           ("4", "SCK", "passive"), ("5", "FB", "output"), ("6", "NC", "no_connect"),
           ("7", "NC", "no_connect"), ("8", "NC", "no_connect"), ("9", "NC", "no_connect"),
           ("10", "CSN", "input"), ("11", "CSP", "input"), ("12", "NC", "no_connect")]
ip_right = [("24", "VIN", "power_in"), ("23", "VOUT1G", "output"), ("22", "VOUT1", "input"),
            ("21", "NC", "no_connect"), ("20", "NC", "no_connect"), ("19", "NTC", "input"),
            ("18", "GND", "power_in"), ("17", "CC1", "passive"), ("16", "DM1", "passive"),
            ("15", "DP1", "passive"), ("14", "CC2", "passive"), ("13", "NC", "no_connect")]
ic_symbol("IP2726", ip_left, ip_right, "U",
          "IP2726 USB PD 2.0/3.0 + PPS source controller with optocoupler feedback (QFN-24)",
          width=27.94)

# --- AC input connector, test point ----------------------------------------
add_symbol("CONN2", [pin(1, "L", 0, 5.08, 270), pin(2, "N", 0, -5.08, 90)],
           [rect(-2.54, -3.81, 2.54, 3.81)], "J", "AC mains input terminal, 2-pin",
           pin_names_hide=False, pin_numbers_hide=False)

add_symbol("TP", [pin(1, "~", 0, -2.54, 90)], [circ(0, 0, 1.27)],
           "TP", "Test point", pin_names_hide=True, pin_numbers_hide=True)

def add_power_symbol(name, description):
    SYMBOLS[name] = dict(
        pins=[dict(num="1", name="", x=0, y=0, ang=270, length=0, etype="power_in")],
        body=[poly([(0, 0), (0, -1.27), (1.27, -1.27), (0, -2.54), (-1.27, -1.27), (0, -1.27)])],
        ref_prefix="#PWR", description=description,
        pin_names_hide=True, pin_numbers_hide=True, is_power=True)

add_power_symbol("PGND", "Primary high-dv/dt power ground")
add_power_symbol("SGND", "Secondary / SELV ground")
add_power_symbol("ICGND", "Controller analog ground")
SYMBOLS["PWR_FLAG"] = dict(
    pins=[dict(num="1", name="", x=0, y=0, ang=90, length=0, etype="power_out")],
    body=[poly([(0, 0), (0, 1.27), (-1.016, 1.905), (0, 2.54), (1.016, 1.905), (0, 1.27)])],
    ref_prefix="#FLG", description="Power flag for ERC",
    pin_names_hide=True, pin_numbers_hide=True, is_power=True)

# ----------------------------------------------------------------------------
# Symbol library text generation
# ----------------------------------------------------------------------------

def symbol_definition(name):
    s = SYMBOLS[name]
    lines = []
    lines.append('\t\t(symbol "charger:%s"' % esc(name))
    if s.get("is_power"):
        lines.append('\t\t\t(power global)')
    if s["pin_numbers_hide"]:
        lines.append('\t\t\t(pin_numbers\n\t\t\t\t(hide yes)\n\t\t\t)')
    if s["pin_names_hide"]:
        lines.append('\t\t\t(pin_names\n\t\t\t\t(hide yes)\n\t\t\t)')
    else:
        lines.append('\t\t\t(pin_names\n\t\t\t\t(offset 0.508)\n\t\t\t)')
    lines += [
        '\t\t\t(exclude_from_sim no)',
        '\t\t\t(in_bom yes)',
        '\t\t\t(on_board yes)',
        '\t\t\t(in_pos_files yes)',
        '\t\t\t(duplicate_pin_numbers_are_jumpers no)',
    ]
    props = [
        ("Reference", s["ref_prefix"], -2.54, 6.35),
        ("Value", name, -2.54, -6.35),
        ("Footprint", "", 0, 0),
        ("Datasheet", "", 0, 0),
        ("Description", s["description"], 0, 0),
    ]
    for pname, pval, px, py in props:
        hide = "\n\t\t\t\t(hide yes)" if pname in ("Footprint", "Datasheet", "Description") else ""
        lines.append('\t\t\t(property "%s" "%s"' % (pname, esc(pval)))
        lines.append('\t\t\t\t(at %g %g 0)' % (px, py))
        lines.append('\t\t\t\t(show_name no)')
        lines.append('\t\t\t\t(do_not_autoplace no)%s' % hide)
        lines.append('\t\t\t\t(effects\n\t\t\t\t\t(font\n\t\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t\t)\n\t\t\t\t)')
        lines.append('\t\t\t)')
    lines.append('\t\t\t(symbol "%s_0_1"' % esc(name))
    for b in s["body"]:
        lines.append('\t\t\t\t' + b)
    lines.append('\t\t\t)')
    lines.append('\t\t\t(symbol "%s_1_1"' % esc(name))
    for p in s["pins"]:
        etype = p["etype"]
        if not s.get("is_power") and etype in ("power_in", "power_out"):
            etype = "passive"
        lines.append('\t\t\t\t(pin %s line' % etype)
        lines.append('\t\t\t\t\t(at %g %g %g)' % (p["x"], p["y"], p["ang"]))
        lines.append('\t\t\t\t\t(length %g)' % p["length"])
        pname = p["name"]
        lines.append('\t\t\t\t\t(name "%s"\n\t\t\t\t\t\t(effects\n\t\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t\t\t\t)\n\t\t\t\t\t\t)\n\t\t\t\t\t)' % esc(pname))
        lines.append('\t\t\t\t\t(number "%s"\n\t\t\t\t\t\t(effects\n\t\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t\t\t\t)\n\t\t\t\t\t\t)\n\t\t\t\t\t)' % esc(p["num"]))
        lines.append('\t\t\t\t)')
    lines.append('\t\t\t)')
    lines.append('\t\t\t(embedded_fonts no)')
    lines.append('\t\t)')
    return "\n".join(lines)

# ----------------------------------------------------------------------------
# ----------------------------------------------------------------------------
# ----------------------------------------------------------------------------
# Hierarchical RK-style schematic generator
# ----------------------------------------------------------------------------

import copy
import sys
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
import stdlib

GRID = 1.27
def g(v):
    return round(round(v / GRID) * GRID, 3)

def rot_lib(x, y, angle):
    a = math.radians(angle)
    xr = x * math.cos(a) - y * math.sin(a)
    yr = x * math.sin(a) + y * math.cos(a)
    return xr, -yr

# --- custom IC symbols with variable pin rows ---------------------------------
def add_ic_var(name, ref_prefix, description, width, left, right, top=None, bottom=None):
    """left/right: list of (num, name, etype, dy_down_mm_from_top_row).
    top/bottom: list of (num, name, etype, dx_mm_from_centre).
    The symbol origin is on the top side-pin row (screen y = centre_y).
    """
    half_w = width / 2.0
    max_dy = 0.0
    pins = []
    for num, pname, et, dy in (left or []):
        pins.append(dict(num=str(num), name=pname, x=-(half_w + 2.54), y=-dy,
                         ang=0, length=2.54, etype=et))
        max_dy = max(max_dy, dy)
    for num, pname, et, dy in (right or []):
        pins.append(dict(num=str(num), name=pname, x=(half_w + 2.54), y=-dy,
                         ang=180, length=2.54, etype=et))
        max_dy = max(max_dy, dy)
    body_top = 2.54
    body_bottom = -(max_dy + 2.54)
    for num, pname, et, dx in (top or []):
        pins.append(dict(num=str(num), name=pname, x=dx, y=body_top + 2.54,
                         ang=270, length=2.54, etype=et))
    for num, pname, et, dx in (bottom or []):
        pins.append(dict(num=str(num), name=pname, x=dx, y=body_bottom - 2.54,
                         ang=90, length=2.54, etype=et))
    body = [rect(-half_w, body_bottom, half_w, body_top, fill="background")]
    add_symbol(name, pins, body, ref_prefix, description,
               pin_names_hide=False, pin_numbers_hide=False)

add_ic_var("UCC28780D", "U", "UCC28780 active-clamp flyback controller (SOIC-16)", 25.4,
           [("3", "CS", "input", 0.0),
            ("4", "PWML", "output", 20.32),
            ("5", "PWMH", "output", 25.40),
            ("6", "RUN", "output", 30.48),
            ("7", "SWS", "input", 38.10),
            ("8", "HVG", "output", 60.96)],
           [("16", "REF", "power_out", 0.0),
            ("15", "BUR", "input", 20.32),
            ("14", "RDM", "input", 40.64),
            ("13", "RTZ", "input", 60.96),
            ("12", "FB", "input", 96.52),
            ("11", "NTC", "input", 116.84),
            ("10", "REF", "input", 142.24),
            ("9", "VS", "input", 147.32)],
           top=[("1", "VDD", "power_in", -5.08)],
           bottom=[("2", "GND", "power_in", -5.08)])

add_ic_var("IP2726", "U", "IP2726 USB PD 3.0/PPS controller (QFN-24)", 30.48,
           [("2", "CMPV", "passive", 0.0),
            ("3", "CMPI/SDA", "passive", 20.32),
            ("5", "FB", "passive", 45.72),
            ("11", "CSP", "passive", 50.80),
            ("10", "CSN", "passive", 68.58),
            ("4", "SCK", "no_connect", 76.20),
            ("12", "NC", "no_connect", 78.74),
            ("6", "NC", "no_connect", 81.28),
            ("7", "NC", "no_connect", 83.82),
            ("8", "NC", "no_connect", 86.36),
            ("9", "NC", "no_connect", 88.90)],
           [("23", "VOUT1G", "passive", 0.0),
            ("22", "VOUT1", "passive", 5.08),
            ("19", "NTC", "passive", 25.40),
            ("17", "CC1", "passive", 45.72),
            ("16", "DM1", "passive", 50.80),
            ("15", "DP1", "passive", 55.88),
            ("14", "CC2", "passive", 60.96),
            ("13", "NC", "no_connect", 68.58),
            ("20", "NC", "no_connect", 71.12),
            ("21", "NC", "no_connect", 73.66)],
           top=[("24", "VIN", "power_in", -5.08), ("1", "VCC", "power_out", 5.08)],
           bottom=[("18", "GND", "power_in", 0.0)])

add_ic_var("UCC27712D", "U", "UCC27712 high-side/low-side gate driver (SOIC-8)", 22.86,
           [("1", "LI", "input", 0.0),
            ("2", "HI", "input", 5.08),
            ("3", "VDD", "power_in", 10.16)],
           [("8", "HB", "passive", 0.0),
            ("7", "HO", "output", 17.78),
            ("6", "HS", "passive", 35.56),
            ("5", "LO", "output", 50.80)],
           bottom=[("4", "COM", "power_in", -5.08)])

add_ic_var("UCC24612", "U", "UCC24612-2 synchronous rectifier controller (SOT-23-5)", 22.86,
           [("5", "VD", "input", 0.0),
            ("4", "VDD", "power_in", 10.16)],
           [("1", "VG", "output", 0.0),
            ("3", "REG", "power_out", 10.16)],
           bottom=[("2", "GND", "power_in", 0.0)])

add_symbol("TPS7B4250",
           [pin("1", "ADJ/EN", -12.7, 0.0, 0, 2.54, "input"),
            pin("4", "VOUT", 12.7, 0.0, 180, 2.54, "power_out"),
            pin("3", "VIN", 0.0, 10.16, 270, 2.54, "power_in"),
            pin("2", "GND", -3.81, -10.16, 90, 2.54, "power_in"),
            pin("5", "GND", 3.81, -10.16, 90, 2.54, "power_in")],
           [rect(-10.16, -7.62, 10.16, 7.62, fill="background")],
           "U", "TPS7B4250-Q1 10 V tracking LDO (SOT-23-5)")

STOCK_MAP = {
    "R": "Device:R",
    "C": "Device:C",
    "CP": "Device:C_Polarized",
    "L": "Device:L",
    "FUSE": "Device:Fuse",
    "NTC": "Device:Thermistor_NTC",
    "MOV": "Device:Varistor",
}

GROUNDS = {"PGND", "SGND", "ICGND"}
RAILS = {"VBULK", "VDD_PRI", "VDD_DRV", "VOUT", "VBUS", "REF", "VCC", "IP_VIN"}
FLAGGED = set()
FLAG_N = [0]

def is_stock(lib):
    return lib in STOCK_MAP or lib.startswith(("Device:", "Connector:", "power:", "Isolator:", "Transistor_FET:"))

class Sheet:
    def __init__(self, name, paper="A4", title="", dry=False, pre=None, file_uuid=None, path=""):
        self.name = name
        self.paper = paper
        self.title = title
        self.dry = dry
        self.file_uuid = file_uuid or str(uuid.uuid5(uuid.NAMESPACE_URL, "pcb-consortium/usb-c-65w/sheet/" + name))
        self.path = path
        self.parts = []
        self.byref = {}
        self.wires = []
        self.glabels = []
        self.ncs = []
        self.texts = []
        self.libs = {}
        self.pwr_n = 0
        if pre is not None:
            for p in pre.parts:
                if p.get("is_power"):
                    continue
                self.parts.append(p)
                self.byref[p["ref"]] = p
            self.libs = dict(pre.libs)

    def _embed(self, libid):
        if libid in self.libs:
            return
        if libid.startswith("charger:"):
            self.libs[libid] = symbol_definition(libid.split(":", 1)[1])
        else:
            self.libs[libid] = stdlib.text(libid)

    def place(self, lib, ref, value, x, y, rot=0, fields=None, hide_ref=False,
              hide_value=False, hide_fields=False, dnp=False):
        if is_stock(lib):
            libid = STOCK_MAP.get(lib, lib)
        else:
            libid = "charger:" + lib
        if not self.dry and ref in self.byref and not libid.startswith("power:"):
            return self.byref[ref]
        x, y = g(x), g(y)
        pins = {}
        pinout = {}
        if is_stock(lib):
            self._embed(libid)
            pos = stdlib.place(libid, rot)
            for num, (dx, dy, d) in pos.items():
                pins[num] = (round(x + dx, 3), round(y + dy, 3))
                pinout[num] = (round(d[0], 6), round(d[1], 6))
            s = dict(description="")
        else:
            self._embed("charger:" + lib)
            s = SYMBOLS[lib]
            for p in s["pins"]:
                dx, dy = rot_lib(p["x"], p["y"], rot)
                cx, cy = x + dx, y + dy
                ox_lib = math.cos(math.radians(p["ang"] + 180))
                oy_lib = math.sin(math.radians(p["ang"] + 180))
                odx, ody = rot_lib(ox_lib, oy_lib, rot)
                pins[p["num"]] = (round(cx, 3), round(cy, 3))
                pinout[p["num"]] = (round(odx, 6), round(ody, 6))
        part = dict(lib=lib, lib_id=libid, ref=ref, value=value, x=x, y=y, rot=rot,
                    fields=fields, hide_ref=hide_ref, hide_value=hide_value,
                    hide_fields=hide_fields, dnp=dnp, pins=pins, pinout=pinout,
                    is_power=libid.startswith("power:"))
        self.parts.append(part)
        if not part["is_power"]:
            if ref in self.byref:
                raise ValueError("duplicate ref " + ref)
            self.byref[ref] = part
        return part

    def _power_part(self, libid, ref, value, x, y, rot, fields, hide_ref=True, hide_value=False):
        self._embed(libid)
        x, y = g(x), g(y)
        pos = stdlib.place(libid, rot)
        pins = {num: (round(x + dx, 3), round(y + dy, 3)) for num, (dx, dy, d) in pos.items()}
        pinout = {num: (round(d[0], 6), round(d[1], 6)) for num, (dx, dy, d) in pos.items()}
        part = dict(lib=libid, lib_id=libid, ref=ref, value=value, x=x, y=y, rot=rot,
                    fields=fields, hide_ref=hide_ref, hide_value=hide_value,
                    hide_fields=False, dnp=False, pins=pins, pinout=pinout, is_power=True)
        self.parts.append(part)
        return part

    def _flag(self, x, y, rail):
        if self.dry:
            return
        FLAG_N[0] += 1
        ref = "#FLG%03d" % FLAG_N[0]
        self._power_part("power:PWR_FLAG", ref, "PWR_FLAG", x, y,
                         180 if rail else 0,
                         ((x, y, None, True), (x, y, None, True)),
                         hide_ref=True, hide_value=True)

    def gnd(self, kind, at, rot=0):
        if self.dry:
            return
        x, y = self.P(at)
        self.pwr_n += 1
        ref = "#PWR_%s_%03d" % (self.name, self.pwr_n)
        if kind not in FLAGGED:
            FLAGGED.add(kind)
            self._flag(x, y, False)
        fields = ((x, y, None, True), (x, y + 3.81, None, False))
        self._power_part("power:GND", ref, kind, x, y, rot, fields)

    def rail(self, kind, at, rot=0):
        if self.dry:
            return
        x, y = self.P(at)
        self.pwr_n += 1
        ref = "#PWR_%s_%03d" % (self.name, self.pwr_n)
        if kind not in FLAGGED:
            FLAGGED.add(kind)
            self._flag(x, y, True)
        fields = ((x, y, None, True), (x, y - 3.81, None, False))
        self._power_part("power:VCC", ref, kind, x, y, rot, fields)

    def P(self, spec):
        if isinstance(spec, str):
            ref, num = spec.rsplit(".", 1)
            return self.byref[ref]["pins"][num]
        return (g(spec[0]), g(spec[1]))

    def wire(self, *pts):
        if self.dry:
            return None
        pts = [self.P(p) for p in pts]
        for a, b in zip(pts, pts[1:]):
            if abs(a[0] - b[0]) > 1e-6 and abs(a[1] - b[1]) > 1e-6:
                raise ValueError("diagonal wire %s -> %s" % (a, b))
            if abs(a[0] - b[0]) > 1e-6 or abs(a[1] - b[1]) > 1e-6:
                self.wires.append((round(a[0], 3), round(a[1], 3),
                                   round(b[0], 3), round(b[1], 3)))
        return pts[-1]

    def glabel(self, net, at, ang=0):
        if self.dry:
            return
        pt = self.P(at)
        self.glabels.append((net, round(pt[0], 3), round(pt[1], 3), ang))

    def lpin(self, spec, net, length=5.08):
        if self.dry:
            ref, num = spec.rsplit(".", 1)
            p = self.byref[ref]["pins"][num]
            dx, dy = self.byref[ref]["pinout"][num]
            return (round(p[0] + dx * length, 3), round(p[1] + dy * length, 3))
        ref, num = spec.rsplit(".", 1)
        p = self.byref[ref]["pins"][num]
        dx, dy = self.byref[ref]["pinout"][num]
        end = (round(p[0] + dx * length, 3), round(p[1] + dy * length, 3))
        self.wire(p, end)
        if abs(dx) > abs(dy):
            ang = 0 if dx > 0 else 180
        else:
            ang = 90 if dy < 0 else 270
        self.glabel(net, end, ang)
        return end

    def nc(self, spec):
        if self.dry:
            return
        p = self.P(spec)
        self.ncs.append((round(p[0], 3), round(p[1], 3)))

    def text(self, s, x, y, size=1.8, bold=True):
        self.texts.append((s, x, y, size, bold))

    def header(self, s, x, y):
        self.texts.append((s, x, y, 1.8, True))

    # --- drawing helpers -------------------------------------------------
    def hang_gnd(self, lib, ref, val, x, y, gnd, fields=None, value=None):
        """Vertical two-pin part hanging below (x,y) with its top pin on a wire
        node and its bottom pin to a ground symbol."""
        self.wire((x, y), (x, y + 2.54))
        self.place(lib, ref, value if value is not None else val, x, y + 6.35, 0, fields=fields)
        self.wire((x, y + 10.16), (x, y + 12.7))
        self.gnd(gnd, (x, y + 12.7), 0)

    def hang_up_rail(self, lib, ref, val, x, y, rail, fields=None):
        """Vertical two-pin part above (x,y) with bottom pin on node and top pin
        directly on a rail power arrow."""
        self.wire((x, y), (x, y - 2.54))
        self.place(lib, ref, val, x, y - 6.35, 0, fields=fields)
        self.rail(rail, (x, y - 10.16), 0)

    def hang_glabel(self, lib, ref, val, x, y, net, fields=None, side="R"):
        self.wire((x, y), (x, y + 2.54))
        self.place(lib, ref, val, x, y + 6.35, 0, fields=fields)
        py = y + 10.16
        if side == "R":
            self.wire((x, py), (x, y + 12.7), (x + 2.54, y + 12.7))
            self.glabel(net, (x + 2.54, y + 12.7), 0)
        else:
            self.wire((x, py), (x, y + 12.7), (x - 2.54, y + 12.7))
            self.glabel(net, (x - 2.54, y + 12.7), 180)

    def finish(self):
        pts = set()
        for part in self.parts:
            pts.update(part["pins"].values())
        pts.update((l[1], l[2]) for l in self.glabels)
        for w in self.wires:
            pts.add((w[0], w[1]))
            pts.add((w[2], w[3]))
        changed = True
        wires = list(dict.fromkeys(self.wires))
        while changed:
            changed = False
            out = []
            for w in wires:
                x1, y1, x2, y2 = w
                hits = []
                for (px, py) in pts:
                    if x1 == x2 == px and min(y1, y2) < py < max(y1, y2):
                        hits.append((0, py, px, py))
                    elif y1 == y2 == py and min(x1, x2) < px < max(x1, x2):
                        hits.append((1, px, px, py))
                if hits:
                    changed = True
                    if x1 == x2:
                        seq = sorted(set(h[1] for h in hits))
                        prev = (x1, y1)
                        for py in seq:
                            out.append((prev[0], prev[1], x1, py))
                            prev = (x1, py)
                        out.append((x1, prev[1], x2, y2))
                    else:
                        seq = sorted(set(h[1] for h in hits))
                        prev = (x1, y1)
                        for px in seq:
                            out.append((prev[0], prev[1], px, y1))
                            prev = (px, y1)
                        out.append((prev[0], y1, x2, y2))
                else:
                    out.append(w)
            wires = out
        self.wires = [w for w in dict.fromkeys(wires) if (w[0], w[1]) != (w[2], w[3])]
        count = {}
        for w in self.wires:
            for e in ((w[0], w[1]), (w[2], w[3])):
                count[e] = count.get(e, 0) + 1
        for part in self.parts:
            for e in part["pins"].values():
                count[e] = count.get(e, 0) + 1
        self.junctions = sorted([e for e, c in count.items() if c >= 3])
        pinpts = set()
        for part in self.parts:
            pinpts.update(part["pins"].values())
        lblpts = set((l[1], l[2]) for l in self.glabels)
        for e, c in count.items():
            if c == 1 and e not in lblpts and e not in pinpts:
                print("  WARNING: dangling wire end on sheet %s at %s" % (self.name, e))

# ----------------------------------------------------------------------------
# Writers
# ----------------------------------------------------------------------------

def prop_line(name, val, x, y, justify=None, hide=False, ang=0):
    lines = ['\t\t(property "%s" "%s"' % (esc(name), esc(val))]
    lines.append('\t\t\t(at %g %g %g)' % (x, y, ang))
    if hide:
        lines.append('\t\t\t(hide yes)')
    lines.append('\t\t\t(show_name no)')
    lines.append('\t\t\t(do_not_autoplace no)')
    if justify:
        lines.append('\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify %s)\n\t\t\t)' % justify)
    else:
        lines.append('\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t)')
    lines.append('\t\t)')
    return "\n".join(lines)


def field_pos(part):
    x, y, libid = part["x"], part["y"], part["lib_id"]
    if part["hide_fields"]:
        return ((x, y, None, True), (x, y, None, True))
    mode = part["fields"]
    if isinstance(mode, tuple):
        return mode
    if libid == "power:GND":
        return ((x, y, None, True), (x, y + 3.81, None, False))
    if libid == "power:VCC":
        return ((x, y, None, True), (x, y - 3.81, None, False))
    if libid == "power:PWR_FLAG":
        return ((x, y, None, True), (x, y, None, True))
    if mode == "T":
        return ((x, y - 5.715, None, False), (x, y - 3.81, None, False))
    if mode == "B":
        return ((x, y + 3.81, None, False), (x, y + 5.715, None, False))
    if mode == "R":
        return ((x + 2.54, y - 1.27, "left", False), (x + 2.54, y + 1.27, "left", False))
    if mode == "L":
        return ((x - 2.54, y - 1.27, "right", False), (x - 2.54, y + 1.27, "right", False))
    if mode == "TP":
        return ((x, y - 3.81, None, False), (x, y + 3.81, None, True))
    if mode == "IC":
        ys = [p[1] for p in part["pins"].values()]
        xs = [p[0] for p in part["pins"].values()]
        return ((x, min(ys) - 4.445, None, False), (x, max(ys) + 4.445, None, False))
    if part["rot"] in (90, 270):
        return field_pos(dict(part, fields="T"))
    return field_pos(dict(part, fields="R"))



FOOTPRINTS = {}
def _fp(refs, fp):
    for _r in refs.split():
        FOOTPRINTS[_r] = fp
_fp('J1', 'USB-C-65W:USB_C_Receptacle_Wuerth_632723300011')
_fp('J2', 'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal')
_fp('F1', 'Fuse:Fuse_Littelfuse_372_D8.50mm')
_fp('RV1', 'Varistor:RV_Disc_D15.5mm_W5mm_P7.5mm')
_fp('RT1', 'USB-C-65W:InrushNTC_Disc_D15.5mm_W5mm_P7.5mm')
_fp('TP1 TP2 TP3 TP4 TP5 TP6', 'TestPoint:TestPoint_Keystone_5010-5014_Multipurpose')
_fp('T1', 'USB-C-65W:RLTI-1273_Transformer')
_fp('L2', 'Inductor_THT:L_CommonMode_Wuerth_WE-CMB-S')
_fp('L1', 'Inductor_SMD:L_Taiyo-Yuden_NR-80xx')
_fp('L3', 'Inductor_SMD:L_Sumida_CDMC6D28_7.25x6.5mm')
_fp('U1', 'Package_TO_SOT_SMD:SOT-23-5')
_fp('U2', 'Package_SO:SOIC-16_3.9x9.9mm_P1.27mm')
_fp('U3', 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm')
_fp('U4', 'Package_SO:SOP-4_4.4x2.6mm_P1.27mm')
_fp('U6', 'Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.5x2.5mm')
_fp('U7', 'Package_TO_SOT_SMD:SOT-23-5')
_fp('Q1', 'Package_TO_SOT_SMD:SOT-223-3_TabPin2')
_fp('Q2', 'Package_TO_SOT_SMD:TO-252-3_TabPin2')
_fp('Q3 Q4 Q5', 'Package_TO_SOT_SMD:SOT-23')
_fp('Q6', 'USB-C-65W:VSON-8_3.3x3.3mm_P0.65mm_NexFET_SourceGateDrain')
_fp('Q7', 'USB-C-65W:TDSON-8-1_SourceGateDrain')
_fp('BR1', 'USB-C-65W:Diode_Bridge_Vishay_GBU')
_fp('D1 D5 D12 D13 D14 D15 D16 D17 D100', 'USB-C-65W:D_SOD-323')
_fp('D6 D7 D11', 'USB-C-65W:D_SOD-523')
_fp('D4', 'USB-C-65W:D_SOD-123F')
_fp('D2 D9', 'USB-C-65W:D_SMA')
_fp('D10', 'USB-C-65W:D_SMB')
_fp('C1 C2', 'Capacitor_THT:C_Rect_L18.0mm_W5.0mm_P15.00mm_FKS3_FKP3')
_fp('C3 C4', 'Capacitor_THT:CP_Radial_D18.0mm_P7.50mm')
_fp('C5 C6 C7 C8 C9 C10 C29 C35 C38 C39 C40', 'Capacitor_SMD:C_1210_3225Metric')
_fp('C22 C36 C44', 'Capacitor_SMD:C_1206_3216Metric')
_fp('C37', 'Capacitor_THT:CP_Radial_D10.0mm_P5.00mm')
_fp('C16', 'Capacitor_THT:CP_Radial_D5.0mm_P2.00mm')
_fp('C15', 'Capacitor_THT:C_Disc_D10.5mm_W5.0mm_P10.00mm')
_fp('C42', 'Capacitor_SMD:C_0805_2012Metric')
_fp('C11 C18 C19 C28 C32 C43', 'Capacitor_SMD:C_0603_1608Metric')
_fp('C12 C13 C14 C17 C20 C21 C23 C24 C30 C31 C33 C34 C45 C46 C47 C102', 'Capacitor_SMD:C_0402_1005Metric')
_fp('R1 R2 R3 R5 R21 R34', 'Resistor_SMD:R_1206_3216Metric')
_fp('R15', 'Resistor_SMD:R_0805_2012Metric')
_fp('R11 R17 R40', 'Resistor_SMD:R_0603_1608Metric')
_fp('RT2 RT3', 'Resistor_SMD:R_0805_2012Metric')
_fp('R6 R7 R8 R9 R10 R12 R13 R14 R16 R18 R19 R20 R22 R23 R24 R30 R39 R42 R43 R44 R45 R46 R47 R48 R50 R51 R52 R53 R101', 'Resistor_SMD:R_0402_1005Metric')

def placed_symbol(part, sheet_path):
    libid = part["lib_id"]
    x, y, rot = part["x"], part["y"], part["rot"]
    out = []
    out.append('\t(symbol')
    out.append('\t\t(lib_id "%s")' % esc(libid))
    out.append('\t\t(at %g %g %g)' % (x, y, rot))
    out.append('\t\t(unit 1)')
    out.append('\t\t(body_style 1)')
    out.append('\t\t(exclude_from_sim no)')
    out.append('\t\t(in_bom %s)' % ("no" if part["is_power"] else "yes"))
    out.append('\t\t(on_board %s)' % ("no" if part["is_power"] else "yes"))
    out.append('\t\t(in_pos_files %s)' % ("no" if part["is_power"] else "yes"))
    out.append('\t\t(dnp %s)' % ("yes" if part["dnp"] else "no"))
    out.append('\t\t(uuid "%s")' % uid("sym/%s/%s" % (sheet_path, part["ref"])))
    (rx, ry, rj, rhide), (vx, vy, vj, vhide) = field_pos(part)
    rhide = rhide or part.get("hide_ref", False)
    vhide = vhide or part.get("hide_value", False)
    fa = 90 if rot in (90, 270) else 0
    out.append(prop_line("Reference", part["ref"], rx, ry, rj, rhide, fa))
    out.append(prop_line("Value", part["value"], vx, vy, vj, vhide, fa))
    out.append(prop_line("Footprint", FOOTPRINTS.get(part["ref"], ""), x, y, None, True, 0))
    out.append(prop_line("Datasheet", "", x, y, None, True, 0))
    out.append(prop_line("Description", "", x, y, None, True, 0))
    for num in part["pins"]:
        out.append('\t\t(pin "%s"' % esc(num))
        out.append('\t\t\t(uuid "%s")' % uid("pin/%s/%s/%s" % (sheet_path, part["ref"], num)))
        out.append('\t\t)')
    out.append('\t\t(instances')
    out.append('\t\t\t(project "%s"' % PROJECT)
    out.append('\t\t\t\t(path "%s"' % sheet_path)
    out.append('\t\t\t\t\t(reference "%s")' % esc(part["ref"]))
    out.append('\t\t\t\t\t(unit 1)')
    out.append('\t\t\t\t)')
    out.append('\t\t\t)')
    out.append('\t\t)')
    out.append('\t)')
    return "\n".join(out)


def write_sheet(sh):
    sh.finish()
    out = []
    out.append('(kicad_sch')
    out.append('\t(version 20260306)')
    out.append('\t(generator "eeschema")')
    out.append('\t(generator_version "10.0")')
    out.append('\t(uuid "%s")' % sh.file_uuid)
    out.append('\t(paper "%s")' % sh.paper)
    out.append('\t(title_block')
    out.append('\t\t(title "%s")' % esc(sh.title))
    out.append('\t\t(date "2026-12-19")')
    out.append('\t\t(rev "A")')
    out.append('\t\t(company "pcb-consortium")')
    out.append('\t\t(comment 1 "230 Vac nominal, 65 W max, 5/9/15/20 V USB PD + PPS")')
    out.append('\t)')
    out.append('\t(lib_symbols')
    for libid in sorted(sh.libs):
        out.append(sh.libs[libid])
    out.append('\t)')
    for (x, y) in sh.junctions:
        out.append('\t(junction')
        out.append('\t\t(at %g %g)' % (x, y))
        out.append('\t\t(diameter 0)')
        out.append('\t\t(color 0 0 0 0)')
        out.append('\t\t(uuid "%s")' % uid("j/%s/%g/%g" % (sh.name, x, y)))
        out.append('\t)')
    for (x, y) in sh.ncs:
        out.append('\t(no_connect')
        out.append('\t\t(at %g %g)' % (x, y))
        out.append('\t\t(uuid "%s")' % uid("nc/%s/%g/%g" % (sh.name, x, y)))
        out.append('\t)')
    for w in sh.wires:
        out.append('\t(wire')
        out.append('\t\t(pts')
        out.append('\t\t\t(xy %g %g) (xy %g %g)' % (w[0], w[1], w[2], w[3]))
        out.append('\t\t)')
        out.append('\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)')
        out.append('\t\t(uuid "%s")' % uid("w/%s/%g/%g/%g/%g" % ((sh.name,) + w)))
        out.append('\t)')
    for (net, x, y, ang) in sh.glabels:
        just = "right" if ang in (180, 270) else "left"
        out.append('\t(global_label "%s"' % esc(net))
        out.append('\t\t(shape passive)')
        out.append('\t\t(at %g %g %g)' % (x, y, ang))
        out.append('\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify %s)\n\t\t)' % just)
        out.append('\t\t(uuid "%s")' % uid("gl/%s/%s/%g/%g/%g" % (sh.name, net, x, y, ang)))
        out.append('\t)')
    for (txt, x, y, size, bold) in sh.texts:
        font = "\t\t\t\t(size %g %g)\n" % (size, size)
        if bold:
            font += "\t\t\t\t(bold yes)\n"
        out.append('\t(text "%s"' % esc(txt))
        out.append('\t\t(exclude_from_sim no)')
        out.append('\t\t(at %g %g 0)' % (x, y))
        out.append('\t\t(effects\n\t\t\t(font\n%s\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)' % font)
        out.append('\t\t(uuid "%s")' % uid("txt/%s/%s/%g/%g" % (sh.name, txt[:40], x, y)))
        out.append('\t)')
    for part in sh.parts:
        out.append(placed_symbol(part, sh.path))
    out.append('\t(embedded_fonts no)')
    out.append(')')
    with open(os.path.join(OUT_DIR, sh.name + ".kicad_sch"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


def write_root(sheets_info):
    out = []
    out.append('(kicad_sch')
    out.append('\t(version 20260306)')
    out.append('\t(generator "eeschema")')
    out.append('\t(generator_version "10.0")')
    out.append('\t(uuid "%s")' % ROOT_UUID)
    out.append('\t(paper "A4")')
    out.append('\t(title_block')
    out.append('\t\t(title "65 W USB-C PD 3.0 Active-Clamp Flyback Charger")')
    out.append('\t\t(date "2026-12-19")')
    out.append('\t\t(rev "A")')
    out.append('\t\t(company "pcb-consortium")')
    out.append('\t\t(comment 1 "230 Vac nominal, 65 W max, 5/9/15/20 V USB PD + PPS")')
    out.append('\t)')
    out.append('\t(lib_symbols)')
    for i, (name, file_base, suuid, sx, sy) in enumerate(sheets_info):
        out.append('\t(sheet')
        out.append('\t\t(at %g %g)' % (sx, sy))
        out.append('\t\t(size 60 30)')
        out.append('\t\t(exclude_from_sim no)')
        out.append('\t\t(in_bom yes)')
        out.append('\t\t(on_board yes)')
        out.append('\t\t(dnp no)')
        out.append('\t\t(stroke\n\t\t\t(width 0.2)\n\t\t\t(type solid)\n\t\t)')
        out.append('\t\t(fill\n\t\t\t(color 0 0 0 0)\n\t\t)')
        out.append('\t\t(uuid "%s")' % suuid)
        out.append('\t\t(property "Sheetname" "%s"' % esc(name))
        out.append('\t\t\t(at %g %g 0)' % (sx, sy - 1))
        out.append('\t\t\t(show_name no)')
        out.append('\t\t\t(do_not_autoplace no)')
        out.append('\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left bottom)\n\t\t\t)')
        out.append('\t\t)')
        out.append('\t\t(property "Sheetfile" "%s.kicad_sch"' % esc(file_base))
        out.append('\t\t\t(at %g %g 0)' % (sx, sy + 31))
        out.append('\t\t\t(show_name no)')
        out.append('\t\t\t(do_not_autoplace no)')
        out.append('\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left top)\n\t\t\t)')
        out.append('\t\t)')
        out.append('\t\t(instances')
        out.append('\t\t\t(project "%s"' % PROJECT)
        out.append('\t\t\t\t(path "/%s"' % ROOT_UUID)
        out.append('\t\t\t\t\t(page "%d")' % (i + 2))
        out.append('\t\t\t\t)')
        out.append('\t\t\t)')
        out.append('\t\t)')
        out.append('\t)')
    out.append('\t(sheet_instances')
    out.append('\t\t(path "/"')
    out.append('\t\t\t(page "1")')
    out.append('\t\t)')
    out.append('\t)')
    out.append('\t(embedded_fonts no)')
    out.append(')')
    with open(os.path.join(OUT_DIR, PROJECT + ".kicad_sch"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


# ----------------------------------------------------------------------------
# SHEETS
# ----------------------------------------------------------------------------

def sheet_input(sh):
    sh.header("J2 / F1 / RV1 / L2 / BR1  -  230 Vac input, EMI filter, bridge and bulk capacitors", 15, 18)
    # stock L_Coupled used directly
    # place all parts first
    sh.place("CONN2", "J2", "AC 230V L/N", 20, 72, 0, fields="R")
    sh.place("FUSE", "F1", "3.15A 250V slow-blow", 40, 42, 90, fields="T")
    sh.place("MOV", "RV1", "S14K275 275Vac", 64, 72, 0, fields="L")
    sh.place("C", "C1", "0.1uF X2 275Vac", 80, 72, 0, fields="R")
    sh.place("R", "R1", "2.0M 1206", 104, 72, 90, fields="T")
    sh.place("R", "R2", "2.0M 1206", 118, 72, 90, fields="T")
    sh.place("R", "R3", "2.0M 1206", 132, 72, 90, fields="T")
    sh.place("Device:L_Coupled", "L2", "2x1.3mH 1.6A", 165, 72, 0,
             fields=((165.1, 62.23, None, False), (165.1, 64.77, None, False)))
    sh.place("C", "C2", "0.1uF X2 275Vac", 196, 71, 0, fields="R")
    sh.place("NTC", "RT1", "5R 3A NTC", 214, 52, 90, fields="T")
    sh.place("BRIDGE", "BR1", "GBU4J 600V 4A", 242, 72, 0,
             fields=((242, 58.42, None, False), (242, 60.96, None, False)))
    sh.place("L", "L1", "22uH 2A 0.09R", 258, 69.46, 90, fields="T")
    for ref, lib, val, ry in (("C3", "CP", "56uF 450V 105C", 122),
                               ("C4", "CP", "56uF 450V 105C", 137),
                               ("C5", "C", "0.1uF 630V X7R", 152),
                               ("C6", "C", "0.1uF 630V X7R", 167)):
        sh.place(lib, ref, val, 260, ry, 90, fields="T")
    sh.place("Connector:TestPoint", "TP1", "VBULK", 238, 113, 0, fields="TP", hide_value=True)
    sh.place("Connector:TestPoint", "TP4", "PGND", 282, 113, 0, fields="TP", hide_value=True)
    sh.text("DANGER: PRIMARY SIDE IS MAINS-REFERENCED. Keep 6.4 mm creepage/clearance across isolation barrier (T1, U4, C15).",
            15, 200, 1.6, False)
    # wiring
    top, bot = 42, 102
    sh.wire("J2.1", (20, top), "F1.1")
    sh.wire("J2.2", (20, bot), (146, bot), (146, 74.54), "L2.3")
    sh.wire("F1.2", (152, top), (152, 69.46), "L2.1")
    for ref in ("RV1", "C1"):
        p = sh.byref[ref]["pins"]
        x = p["1"][0]
        sh.wire((x, top), ref + ".1")
        sh.wire(ref + ".2", (x, bot))
    sh.wire("R1.1", (sh.P("R1.1")[0], top))
    sh.wire("R1.2", "R2.1")
    sh.wire("R2.2", "R3.1")
    sh.wire("R3.2", (sh.P("R3.2")[0], bot))
    sh.wire("L2.2", (180, 69.46), (180, 52), "RT1.1")
    sh.wire("L2.4", (185, 74.54), (185, 90), (231, 90), (231, 74.54), "BR1.2")
    p = sh.P("C2.1"); sh.wire((196, 52), p)
    p = sh.P("C2.2"); sh.wire(p, (196, 90))
    sh.wire("RT1.2", (229, 52), (229, 69.46), "BR1.1")
    sh.wire("BR1.3", "L1.1")
    # bridge negative to primary ground
    p4 = sh.P("BR1.4")
    sh.wire("BR1.4", (p4[0] + 5.08, p4[1]), (p4[0] + 5.08, p4[1] + 7.62))
    sh.gnd("PGND", (p4[0] + 5.08, p4[1] + 7.62), 0)
    sh.wire("L1.2", (270, 69.46), (270, 105), (226, 105))
    sh.rail("VBULK", (226, 105), 0)
    sh.wire((226, 105), (238, 105))
    sh.wire((238, 105), (238, 122))
    sh.wire((238, 122), (238, 167))
    sh.wire((282, 113), (282, 167))
    sh.gnd("PGND", (282, 167), 0)
    for ref, ry in (("C3", 122), ("C4", 137), ("C5", 152), ("C6", 167)):
        sh.wire((ref + ".1"), (238, ry))
        sh.wire((ref + ".2"), (282, ry))


def sheet_primary_power(sh):
    sh.header("U3  UCC27712D - half-bridge gate driver, clamp bank and ACF half-bridge", 15, 18)
    sh.place("UCC27712D", "U3", "UCC27712D", 75, 65, 0, hide_ref=True, hide_value=True)
    sh.header("C7-C10 / R5  -  active-clamp capacitor bank and bleed", 150, 18)
    sh.place("R", "R10", "15", 101, 82.78, 90, fields="T")
    sh.place("D", "D2", "ES1JAF 600V", 126, 65, 90, fields="T")
    sh.place("R", "R7", "4.7", 113, 65, 270, fields="T")
    sh.place("R", "R15", "47 0805", 102, 115.8, 90, fields="T")
    sh.place("D", "D100", "BAS316", 104, 130, 90, fields="T")
    for ref, val, ry in (("C7", "0.22uF 250V X7R 1210", 42),
                         ("C8", "0.22uF 250V X7R 1210", 56),
                         ("C9", "0.22uF 250V X7R 1210", 70),
                         ("C10", "0.22uF 250V X7R 1210", 84),
                         ("R5", "3.3M 1206", 98)):
        lib = "R" if ref == "R5" else "C"
        sh.place(lib, ref, val, 195, ry, 90, fields="T")
    sh.place("Q_GDS", "Q1", "IPN70R2K0P7 700V", 258, 110, 0, fields="R")
    sh.place("Q_GDS", "Q2", "IPD60R280P7 600V", 258, 145, 0, fields="R")
    sh.place("R", "R21", "0.15 1% 0.5W", 258, 156.35, 0, fields="R")
    sh.place("R", "R18", "0 (ICGND tie)", 30, 150, 90, fields="T")
    # U3 left side
    sh.lpin("U3.1", "PWML", 10.16)
    sh.lpin("U3.2", "PWMH", 10.16)
    p3 = sh.P("U3.3")
    sh.wire("U3.3", (50, p3[1]))
    sh.hang_gnd("C", "C102", "0.1uF 25V", 50, p3[1], "PGND", fields="L")
    sh.wire((50, p3[1]), (37, p3[1]))
    sh.rail("VDD_DRV", (37, p3[1]), 0)
    p4 = sh.P("U3.4")
    sh.wire("U3.4", (p4[0], p4[1] + 2.54))
    sh.gnd("PGND", (p4[0], p4[1] + 2.54), 0)
    # high side
    p8 = sh.P("U3.8")
    sh.wire("U3.8", (105, p8[1]))
    sh.hang_glabel("C", "C11", "47nF 50V X7R", 105, p8[1], "VSW", fields="L", side="R")
    sh.wire((105, p8[1]), "R7.2")
    sh.wire("R7.1", "D2.2")
    sh.wire("D2.1", (139, p8[1]))
    sh.rail("VDD_DRV", (139, p8[1]), 0)
    p7 = sh.P("U3.7")
    sh.wire("U3.7", "R10.1")
    sh.wire("R10.2", (120, p7[1]))
    sh.glabel("HGATE", (120, p7[1]), 0)
    sh.hang_glabel("R", "R12", "10k", 110, p7[1], "VSW", fields="L", side="R")
    p6 = sh.P("U3.6")
    sh.wire("U3.6", (105, p6[1]))
    sh.glabel("VSW", (105, p6[1]), 0)
    # low side
    p5 = sh.P("U3.5")
    sh.wire("U3.5", "R15.1")
    sh.wire("R15.2", (128, p5[1]))
    sh.glabel("LGATE", (128, p5[1]), 0)
    sh.wire((93, p5[1]), (93, 130), "D100.2")
    sh.wire("D100.1", (118, 130), (118, p5[1]))
    sh.hang_gnd("R", "R16", "10k", 122, p5[1], "PGND", fields="R")
    # clamp bank (separate VBULK and CLAMP vertical buses)
    sh.wire((155, 42), (155, 98))
    sh.wire((235, 42), (235, 98), (235, 101.6), (258, 101.6), "Q1.2")
    sh.rail("VBULK", (155, 42), 0)
    for ref, ry in (("C7", 42), ("C8", 56), ("C9", 70), ("C10", 84), ("R5", 98)):
        sh.wire((ref + ".1"), (155, ry))
        sh.wire((ref + ".2"), (235, ry))
    # Q1/Q2/R21
    sh.lpin("Q1.1", "HGATE", 10.16)
    sh.wire("Q1.3", "Q2.2")
    sh.wire((258, 130), (246, 130))
    sh.glabel("VSW", (246, 130), 180)
    sh.lpin("Q2.1", "LGATE", 10.16)
    sh.wire("Q2.3", "R21.1")
    sh.wire((258, 150.08), (246, 150.08))
    sh.glabel("CS_NODE", (246, 150.08), 180)
    sh.wire("R21.2", (258, 162.7))
    sh.gnd("PGND", (258, 162.7), 0)
    # ICGND-PGND tie
    p1 = sh.P("R18.1"); p2 = sh.P("R18.2")
    sh.wire(p1, (p1[0], p1[1] + 5.08))
    sh.gnd("ICGND", (p1[0], p1[1] + 5.08), 0)
    sh.wire(p2, (p2[0], p2[1] + 5.08))
    sh.gnd("PGND", (p2[0], p2[1] + 5.08), 0)

def sheet_secondary(sh):
    sh.header("T1 / Q7 / U7  -  secondary synchronous rectification and output filter", 15, 18)
    sh.place("XFMR", "T1", "RLTI-1273 110uH", 48.26, 58.42, 0,
             hide_ref=True, hide_value=True)
    sh.header("T1  RLTI-1273 110uH - ACF transformer", 28, 40)
    sh.place("C", "C35", "22uF 25V X7R 1210", 124.46, 45.72, 90, fields="T")
    sh.place("C", "C38", "22uF 25V X7R 1210", 124.46, 60.96, 90, fields="T")
    sh.place("C", "C39", "22uF 25V X7R 1210", 124.46, 76.2, 90, fields="T")
    sh.place("C", "C40", "22uF 25V X7R 1210", 124.46, 91.44, 90, fields="T")
    sh.place("L", "L3", "330nH 21A 3.5mR", 165.1, 35.56, 90, fields="T")
    sh.place("CP", "C37", "680uF 25V polymer", 215.9, 45.72, 90, fields="T")
    sh.place("C", "C36", "0.22uF 50V", 215.9, 60.96, 90, fields="T")
    sh.place("R", "R40", "10M", 215.9, 76.2, 90, fields="T")
    sh.place("Q_DFN8", "Q7", "BSC093N15NS5 150V", 170, 120.65, 0, fields="R")
    sh.place("UCC24612", "U7", "UCC24612-2DBVT", 125, 120.65, 0,
             hide_ref=True, hide_value=True)
    sh.header("Q7 / U7  BSC093N15NS5 + UCC24612-2 - synchronous rectifier", 55, 108)
    sh.place("R", "R43", "10", 148, 120.65, 90, fields="T")
    sh.place("R", "R42", "10", 98, 120.65, 90, fields="T")
    sh.place("DZ", "D9", "SMAJ100CA 100V TVS", 72, 150, 90, fields="T")
    sh.place("C", "C15", "2200pF Y1 250Vac", 45, 150, 90, fields="T")
    sh.place("Connector:TestPoint", "TP2", "VOUT", 190.5, 88.9, 0, fields="TP", hide_value=True)
    sh.place("Connector:TestPoint", "TP5", "SGND", 242.57, 88.9, 0, fields="TP", hide_value=True)
    # primary side of T1
    sh.wire("T1.1", (25, sh.P("T1.1")[1]))
    sh.rail("VBULK", (25, sh.P("T1.1")[1]), 0)
    sh.lpin("T1.2", "VSW", 10.16)
    sh.lpin("T1.5", "VAUX_RAW", 10.16)
    p6 = sh.P("T1.6"); p7 = sh.P("T1.7")
    sh.wire("T1.6", (29.21, p6[1]))
    sh.wire("T1.7", (29.21, p7[1]))
    sh.wire((29.21, p6[1]), (29.21, 69.85))
    sh.gnd("PGND", (29.21, 69.85), 0)
    # VNI / VOUT buses
    a = sh.P("T1.A")
    sh.wire("T1.A", (101.6, a[1]))
    sh.wire((101.6, 91.44), (101.6, 35.56), (161.29, 35.56))
    sh.wire((80.01, a[1]), (80.01, 48.26))
    sh.glabel("VNI", (80.01, 48.26), 90)
    sh.wire("L3.2", (190.5, 35.56), (190.5, 88.9))
    sh.rail("VOUT", (180.34, 35.56), 0)
    sh.wire((147.32, 45.72), (147.32, 100.33))
    sh.gnd("SGND", (147.32, 100.33), 0)
    for ref, ry in (("C35", 45.72), ("C38", 60.96), ("C39", 76.2), ("C40", 91.44)):
        sh.wire((ref + ".1"), (101.6, ry))
        sh.wire((ref + ".2"), (147.32, ry))
    sh.wire((242.57, 45.72), (242.57, 95.25))
    sh.gnd("SGND", (242.57, 95.25), 0)
    for ref, ry in (("C37", 45.72), ("C36", 60.96), ("R40", 76.2)):
        sh.wire((ref + ".1"), (190.5, ry))
        sh.wire((ref + ".2"), (242.57, ry))
    # T1.B / VDRN and SR stage
    sh.lpin("T1.B", "VDRN", 5.08)
    sh.wire("U7.1", "R43.1")
    sh.wire("R43.2", "Q7.4")
    sh.wire("R42.2", "U7.5")
    sh.lpin("R42.1", "VDRN", 5.08)
    q7d = sh.P("Q7.5")
    sh.wire("Q7.5", (q7d[0], q7d[1] - 3.81), (q7d[0] - 12, q7d[1] - 3.81))
    sh.glabel("VDRN", (q7d[0] - 12, q7d[1] - 3.81), 180)
    sh.gnd("SGND", "Q7.1", 0)
    p4 = sh.P("U7.4")
    sh.wire("U7.4", (98, p4[1]))
    sh.rail("VOUT", (98, p4[1]), 0)
    sh.hang_gnd("C", "C43", "1uF 25V", 104, p4[1], "SGND", fields="L")
    p3 = sh.P("U7.3")
    sh.wire("U7.3", (148, p3[1]))
    sh.glabel("VSR_REG", (148, p3[1]), 0)
    sh.hang_gnd("C", "C42", "2.2uF 25V", 148, p3[1], "SGND", fields="R")
    p2 = sh.P("U7.2")
    sh.wire(p2, (p2[0], p2[1] + 2.54))
    sh.gnd("SGND", (p2[0], p2[1] + 2.54), 0)
    # D9 VDRN -> SGND
    d9s = sh.P("D9.2")
    sh.wire("D9.2", (d9s[0] - 8, d9s[1]))
    sh.glabel("VDRN", (d9s[0] - 8, d9s[1]), 180)
    sh.wire("D9.1", (sh.P("D9.1")[0] + 5.08, d9s[1]))
    sh.gnd("SGND", (sh.P("D9.1")[0] + 5.08, d9s[1]), 0)
    # C15 PGND - SGND
    c1 = sh.P("C15.1"); c2 = sh.P("C15.2")
    sh.wire(c1, (c1[0], c1[1] + 5.08))
    sh.gnd("PGND", (c1[0], c1[1] + 5.08), 0)
    sh.wire(c2, (c2[0], c2[1] + 5.08))
    sh.gnd("SGND", (c2[0], c2[1] + 5.08), 0)

def sheet_primary_control(sh):
    sh.header("U2  UCC28780D - active-clamp flyback controller / bias / startup", 15, 18)
    # ---------------- U1 LDO cluster ----------------
    sh.header("U1  TPS7B4250-Q1 - 10 V gate-drive tracking LDO", 15, 32)
    sh.place("TPS7B4250", "U1", "TPS7B4250QDBVRQ1", 92, 58, 0,
             hide_ref=True, hide_value=True)
    sh.place("R", "R6", "100k", 45, 58, 90, fields="T")
    sh.place("C", "C22", "10uF 35V", 140, 55, 0, fields="R")
    # ---------------- auxiliary bias pre-regulator ----------------
    sh.header("Q3  BSS123 / D4 / R11 - auxiliary bias pre-regulator", 15, 114)
    sh.place("R", "R11", "0", 45, 135, 90, fields="T")
    sh.place("D", "D4", "RFU02VSM8STR 800V", 62, 135, 270, fields="T")
    sh.place("Q_GSD", "Q3", "BSS123 100V", 120.65, 170, 0, fields="R")
    sh.place("R", "R17", "1.0M", 115.57, 144.78, 0, fields="R")
    # ---------------- U2 controller and fixed-position parts ----------------
    sh.place("UCC28780D", "U2", "UCC28780D", 230, 90, 0,
             hide_ref=True, hide_value=True)
    sh.header("U2  UCC28780D - high-frequency active-clamp flyback controller", 175, 38)
    p15 = sh.P("U2.15")
    p12 = sh.P("U2.12")
    p9 = sh.P("U2.9")
    sh.place("R", "R19", "1.78k 1%", 180, sh.P("U2.3")[1], 90, fields="T")
    sh.place("R", "R24", "118", 180, sh.P("U2.7")[1], 90, fields="T")
    sh.place("R", "R101", "100k", 292, p15[1], 270, fields="T")
    sh.place("R", "R30", "39.2k", 280, p12[1], 90, fields="T")
    sh.place("R", "R14", "200k", 268, p12[1] - 6.35, 0, fields="R")
    sh.place("R", "R20", "56.2k", 274, p9[1] - 6.35, 0, fields="L")
    sh.place("Q_GSD", "Q4", "BSS126H6327 600V dep.", 105, 200, 0, fields="R")
    sh.place("C", "C19", "1uF 25V", 290, 65, 0, fields="R")
    sh.place("Connector:TestPoint", "TP6", "RUN", 198, sh.P("U2.6")[1], 0,
             fields="TP", hide_value=True)
    # ---------------- U1 LDO wiring ----------------
    p1 = sh.P("U1.1")
    sh.wire("U1.1", "R6.2")
    sh.hang_gnd("C", "C17", "0.1uF 25V", 52, p1[1], "PGND", fields="L")
    sh.hang_gnd("DZ", "D1", "10V MMSZ5240B", 72.39, p1[1], "PGND", fields="L")
    sh.wire("R6.1", (32, p1[1]))
    sh.rail("VDD_PRI", (32, p1[1]), 0)
    p3 = sh.P("U1.3")
    sh.wire("U1.3", (p3[0], p3[1] - 2.54))
    sh.rail("VDD_PRI", (p3[0], p3[1] - 2.54), 0)
    sh.rail("VDD_PRI", sh.P("C22.1"), 0)
    sh.gnd("PGND", sh.P("C22.2"), 0)
    p4 = sh.P("U1.4")
    sh.wire("U1.4", (120, p4[1]))
    sh.rail("VDD_DRV", (120, p4[1]), 0)
    sh.hang_gnd("C", "C18", "1uF 25V", 108, p4[1], "PGND", fields="R")
    for num in ("2", "5"):
        pp = sh.P("U1." + num)
        sh.wire(pp, (pp[0], pp[1] + 2.54))
        sh.gnd("PGND", (pp[0], pp[1] + 2.54), 0)
    # ---------------- auxiliary bias wiring ----------------
    sh.wire("R11.1", (30, 135))
    sh.glabel("VAUX_RAW", (30, 135), 180)
    sh.wire("R11.2", "D4.1")
    yaux = sh.P("D4.2")[1]
    sh.wire("D4.2", (120.65, yaux), (120.65, sh.P("Q3.3")[1]))
    sh.hang_gnd("C", "C16", "4.7uF 100V", 78, yaux, "PGND", fields="R")
    sh.hang_gnd("C", "C44", "0.1uF 100V", 98, yaux, "PGND", fields="R")
    sh.wire("R17.1", (115.57, yaux))
    sh.wire("R17.2", (115.57, sh.P("Q3.1")[1]))
    sh.wire("Q3.1", (105, sh.P("Q3.1")[1]))
    sh.hang_gnd("DZ", "D5", "15V MMSZ5245B", 105, sh.P("Q3.1")[1], "PGND", fields="L")
    q3s = sh.P("Q3.2")
    sh.wire("Q3.2", (q3s[0], q3s[1] + 2.54), (136, q3s[1] + 2.54))
    sh.rail("VDD_PRI", (136, q3s[1] + 2.54), 0)
    # ---------------- U2 left side networks ----------------
    # pin1 VDD top
    ptop = sh.P("U2.1")
    sh.wire("U2.1", (ptop[0], ptop[1] - 2.54))
    sh.rail("VDD_PRI", (ptop[0], ptop[1] - 2.54), 0)
    sh.rail("VDD_PRI", sh.P("C19.1"), 0)
    sh.gnd("ICGND", sh.P("C19.2"), 0)
    # pin2 GND bottom
    pbot = sh.P("U2.2")
    sh.wire("U2.2", (pbot[0], pbot[1] + 2.54))
    sh.gnd("ICGND", (pbot[0], pbot[1] + 2.54), 0)
    # pin3 CS
    pa = sh.P("U2.3")
    sh.wire("U2.3", "R19.2")
    sh.hang_gnd("C", "C21", "100pF C0G", 195, pa[1], "ICGND", fields="L")
    sh.lpin("R19.1", "CS_NODE", 10.16)
    # pin4 PWML / pin5 PWMH
    sh.lpin("U2.4", "PWML", 6.35)
    sh.lpin("U2.5", "PWMH", 6.35)
    # pin6 RUN + TP6
    pb = sh.P("U2.6")
    sh.wire("U2.6", (190, pb[1]))
    sh.glabel("RUN", (190, pb[1]), 180)
    # pin7 SWS
    pc = sh.P("U2.7")
    sh.wire("U2.7", "R24.2")
    sh.hang_gnd("C", "C24", "24pF", 195, pc[1], "PGND", fields="L")
    sh.hang_gnd("DZ", "D6", "18V", 205, pc[1], "PGND", fields="L")
    sh.lpin("R24.1", "START_SRC", 10.16)
    # pin8 HVG
    pd = sh.P("U2.8")
    sh.wire("U2.8", (145, pd[1]))
    sh.hang_gnd("C", "C23", "2200pF 50V", 200, pd[1], "ICGND", fields="L")
    sh.hang_gnd("DZ", "D7", "22V", 186, pd[1], "PGND", fields="L")
    sh.hang_glabel("R", "R22", "137k", 170, pd[1], "START_SRC", fields="L", side="L")
    # Q4 gate connection around the lower-left area
    q4g = sh.P("Q4.1")
    sh.wire((145, pd[1]), (145, 210.82), (90, 210.82), (90, q4g[1]), q4g)
    q4d = sh.P("Q4.3")
    sh.wire(q4d, (q4d[0], q4d[1] - 2.54), (88, q4d[1] - 2.54))
    sh.glabel("VSW", (88, q4d[1] - 2.54), 180)
    q4s = sh.P("Q4.2")
    sh.wire("Q4.2", (q4s[0], q4s[1] + 2.54), (q4s[0] + 2.54, q4s[1] + 2.54))
    sh.glabel("START_SRC", (q4s[0] + 2.54, q4s[1] + 2.54), 0)
    # ---------------- U2 right side networks ----------------
    # pin16 REF
    r16 = sh.P("U2.16")
    sh.wire("U2.16", (270, r16[1]))
    sh.rail("REF", (270, r16[1]), 0)
    sh.hang_gnd("C", "C12", "0.1uF 25V", 258, r16[1], "ICGND", fields="R")
    # pin15 BUR
    r15 = sh.P("U2.15")
    sh.wire("U2.15", "R101.2")
    sh.hang_gnd("R", "R13", "48.7k", 258, r15[1], "ICGND", fields="L")
    sh.hang_gnd("C", "C13", "100pF", 272, r15[1], "ICGND", fields="R")
    sh.wire("R101.1", (306, r15[1]))
    sh.rail("REF", (306, r15[1]), 0)
    # pin14 RDM
    r14 = sh.P("U2.14")
    sh.wire("U2.14", (258, r14[1]))
    sh.hang_gnd("R", "R9", "130k", 258, r14[1], "ICGND", fields="L")
    # pin13 RTZ
    r13 = sh.P("U2.13")
    sh.wire("U2.13", (258, r13[1]))
    sh.hang_gnd("R", "R8", "200k", 258, r13[1], "ICGND", fields="L")
    # pin12 FB
    r12 = sh.P("U2.12")
    sh.wire("U2.12", "R30.1")
    sh.hang_gnd("C", "C14", "100pF", 258, r12[1], "ICGND", fields="L")
    sh.wire("R14.2", (268, r12[1]))
    sh.wire("R14.1", (268, r12[1] - 12.7))
    sh.rail("REF", (268, r12[1] - 12.7), 0)
    sh.wire("R30.2", (296, r12[1]))
    sh.glabel("OPTO_C", (296, r12[1]), 0)
    # pin11 NTC
    r11 = sh.P("U2.11")
    sh.wire("U2.11", (258, r11[1]))
    sh.hang_gnd("NTC", "RT3", "100k NTC", 258, r11[1], "PGND", fields="L")
    # pin10 REF
    r10 = sh.P("U2.10")
    sh.wire("U2.10", (258, r10[1]))
    sh.rail("REF", (258, r10[1]), 0)
    # pin9 VS
    r9 = sh.P("U2.9")
    sh.wire("U2.9", (274, r9[1]))
    sh.hang_gnd("R", "R23", "13.3k", 252, r9[1], "ICGND", fields="L")
    sh.hang_gnd("C", "C20", "3.3pF (DNP)", 262, r9[1], "ICGND", fields="R")
    sh.wire("R20.2", (274, r9[1]))
    sh.wire("R20.1", (274, r9[1] - 12.7), (282, r9[1] - 12.7))
    sh.glabel("VAUX_RAW", (282, r9[1] - 12.7), 0)

def sheet_usb_pd(sh):
    sh.header("U6  IP2726 - USB PD 3.0 / PPS controller", 150, 28)
    sh.place("IP2726", "U6", "IP2726", 200, 70, 0, hide_ref=True, hide_value=True)
    # -------- U6 left/right fixed-position parts --------
    sh.place("R", "R50", "1k", 168, 70, 270, fields="T")
    sh.place("R", "R51", "1k", 168, 90.32, 270, fields="T")
    sh.place("R", "R52", "100", 155, 120.8, 90, fields="T")
    sh.place("C", "C33", "100pF", 170, 129.69, 0, fields="R")
    sh.place("R", "R53", "100", 155, 138.58, 90, fields="T")
    sh.place("R", "R39", "100k", 250, 89.05, 0, fields="L")
    # -------- Q6 / R34 load switch --------
    sh.header("Q6  CSD17575Q3 - VBUS load switch and 5 mR shunt", 15, 28)
    sh.place("Q_DFN8", "Q6", "CSD17575Q3 30V 3.2mR", 50, 55, 90,
             hide_ref=True, hide_value=True)
    sh.place("R", "R34", "5mR 1% 0.5W", 68, 55, 90, fields="T")
    sh.place("R", "R44", "10", 35, 68, 90, fields="T")
    sh.place("R", "R45", "100k", 58, 74.35, 0, fields="R")
    sh.place("DZ", "D11", "12V", 68, 74.35, 0, fields="R")
    sh.place("Connector:TestPoint", "TP3", "VBUS", 90, 45, 0, fields="TP", hide_value=True)
    # -------- VBUS decoupling bank --------
    sh.header("C29 / C30 / D10  -  VBUS decoupling and TVS", 300, 28)
    sh.place("C", "C29", "10uF 35V X7R 1210", 315, 52, 0, fields="R")
    sh.place("C", "C30", "0.1uF 50V", 345, 52, 0, fields="R")
    sh.place("DZ", "D10", "SMBJ22CA 22V TVS", 375, 52, 0, fields="R")
    # -------- VIN / VBUS sense filters --------
    sh.header("R47 / C28  -  IP2726 VIN filter", 300, 88)
    sh.place("R", "R47", "10", 325, 100, 90, fields="T")
    sh.header("R48 / C31  -  VBUS voltage sense", 300, 132)
    sh.place("R", "R48", "100", 325, 145, 90, fields="T")
    sh.place("C", "C32", "2.2uF 10V", 330, 186, 0, fields="R")
    # -------- optocoupler feedback --------
    sh.header("U4 / R46  -  optocoupler feedback", 15, 178)
    sh.place("OPTO", "U4", "VOL618A-2T 5kV", 40, 195, 0,
             hide_ref=True, hide_value=True)
    sh.place("R", "R46", "1k", 57, 193.73, 270, fields="T")
    # ===================== U6 wiring =====================
    p24 = sh.P("U6.24")
    sh.wire("U6.24", (p24[0], p24[1] - 2.54))
    sh.rail("IP_VIN", (p24[0], p24[1] - 2.54), 0)
    p1 = sh.P("U6.1")
    sh.wire("U6.1", (p1[0], p1[1] - 2.54))
    sh.rail("VCC", (p1[0], p1[1] - 2.54), 0)
    p18 = sh.P("U6.18")
    sh.wire("U6.18", (p18[0], p18[1] + 2.54))
    sh.gnd("SGND", (p18[0], p18[1] + 2.54), 0)
    # CMPV
    sh.wire("U6.2", "R50.1")
    sh.wire("R50.2", (152, 70))
    sh.glabel("CMPV_RC", (152, 70), 180)
    sh.hang_gnd("C", "C45", "15nF", 158, 70, "SGND", fields="L")
    # CMPI
    p3 = sh.P("U6.3")
    sh.wire("U6.3", "R51.1")
    sh.wire("R51.2", (152, p3[1]))
    sh.glabel("CMPI_RC", (152, p3[1]), 180)
    sh.hang_gnd("C", "C46", "15nF", 158, p3[1], "SGND", fields="L")
    # FB
    sh.lpin("U6.5", "IP_FB", 8.89)
    # CSP/CSN filter
    p11 = sh.P("U6.11"); p10 = sh.P("U6.10")
    sh.wire("U6.11", (170, p11[1]), "C33.1")
    sh.wire("U6.10", (170, p10[1]), "C33.2")
    sh.wire("R52.2", (170, p11[1]))
    sh.lpin("R52.1", "SHUNT_PRE", 7.62)
    sh.wire("R53.2", (170, p10[1]))
    sh.wire("R53.1", (143, p10[1]))
    sh.rail("VBUS", (143, p10[1]), 0)
    for n in (4, 12, 6, 7, 8, 9):
        sh.nc("U6.%d" % n)
    # right side
    p23 = sh.P("U6.23"); sh.wire("U6.23", (225, p23[1])); sh.glabel("IP_VG", (225, p23[1]), 0)
    p22 = sh.P("U6.22"); sh.wire("U6.22", (225, p22[1])); sh.glabel("VBUS_SENSE", (225, p22[1]), 0)
    p19 = sh.P("U6.19")
    sh.wire("U6.19", (250, p19[1]))
    sh.wire((250, p19[1]), "R39.2")
    sh.rail("VCC", sh.P("R39.1"), 0)
    sh.hang_gnd("NTC", "RT2", "100k NTC", 250, p19[1], "SGND", fields="R")
    for n, net in ((17, "CC1"), (16, "DM"), (15, "DP"), (14, "CC2")):
        pn = sh.P("U6.%d" % n)
        sh.wire("U6.%d" % n, (225, pn[1]))
        sh.glabel(net, (225, pn[1]), 0)
    for n in (13, 20, 21):
        sh.nc("U6.%d" % n)
    # ===================== Q6 / R34 wiring =====================
    q6d = sh.P("Q6.5")
    sh.wire("Q6.5", (27, q6d[1]))
    sh.rail("VOUT", (27, q6d[1]), 0)
    sh.wire("Q6.1", "R34.1")
    sh.wire("R34.2", (90, 55))
    sh.rail("VBUS", (80, 55), 0)
    tp3 = sh.P("TP3.1")
    sh.wire(tp3, (tp3[0], 55))
    sh.wire((60, 55), (60, 45))
    sh.glabel("SHUNT_PRE", (60, 45), 90)
    sh.wire("R44.2", (68, 68))
    sh.wire("Q6.4", (50, 68))
    sh.wire("R44.1", (23, 68))
    sh.glabel("IP_VG", (23, 68), 180)
    sh.wire("R45.1", (58, 68))
    sh.wire("D11.2", (68, 68))
    sh.wire("R45.2", (58, 80.7))
    sh.wire("D11.1", (68, 80.7))
    sh.wire((58, 80.7), (68, 80.7), (72, 80.7))
    sh.glabel("SHUNT_PRE", (72, 80.7), 0)
    # ===================== right-side clusters =====================
    for ref in ("C29", "C30"):
        sh.rail("VBUS", sh.P(ref + ".1"), 0)
        sh.gnd("SGND", sh.P(ref + ".2"), 0)
    sh.rail("VBUS", sh.P("D10.2"), 0)
    sh.gnd("SGND", sh.P("D10.1"), 0)
    # R47/C28
    sh.wire("R47.1", (313, 100))
    sh.rail("VOUT", (313, 100), 0)
    p472 = sh.P("R47.2")
    sh.wire("R47.2", (350, p472[1]))
    sh.hang_gnd("C", "C28", "1uF 25V", 337, p472[1], "SGND", fields="R")
    sh.rail("IP_VIN", (350, p472[1]), 0)
    # R48/C31
    sh.wire("R48.1", (313, 145))
    sh.rail("VBUS", (313, 145), 0)
    p482 = sh.P("R48.2")
    sh.wire("R48.2", (352, p482[1]))
    sh.hang_gnd("C", "C31", "100pF", 337, p482[1], "SGND", fields="R")
    sh.glabel("VBUS_SENSE", (352, p482[1]), 0)
    # C32 bypass
    sh.rail("VCC", sh.P("C32.1"), 0)
    sh.gnd("SGND", sh.P("C32.2"), 0)
    # ===================== U4 / R46 =====================
    sh.lpin("U4.4", "OPTO_C", 9.0)
    u43 = sh.P("U4.3")
    sh.wire("U4.3", (28, u43[1]), (28, u43[1] + 5.08))
    sh.gnd("ICGND", (28, u43[1] + 5.08), 0)
    sh.wire("U4.1", "R46.2")
    sh.wire("R46.1", (72, sh.P("R46.1")[1]))
    sh.rail("VOUT", (72, sh.P("R46.1")[1]), 0)
    sh.lpin("U4.2", "IP_FB", 6.35)

def sheet_usb_c(sh):
    sh.header("J1  USB Type-C receptacle - 5/9/15/20 V PD source port", 105, 72)
    sh.place("USB_C", "J1", "USB Type-C receptacle", 150, 100, 0, hide_fields=True)
    sh.header("C34 / C47 / D12-D15  -  CC, DP, DM ESD and filtering", 20, 126)
    sh.place("C", "C34", "470pF", 35, 156, 0, fields="L")
    sh.place("DZ", "D12", "PESD24VL1BA", 75, 156, 0, fields="L")
    sh.place("C", "C47", "470pF", 115, 156, 0, fields="L")
    sh.place("DZ", "D13", "PESD24VL1BA", 155, 156, 0, fields="L")
    sh.place("DZ", "D14", "PESD5V0S1BA", 45, 186, 0, fields="L")
    sh.place("DZ", "D15", "PESD5V0S1BA", 85, 186, 0, fields="L")
    y0 = 86.03
    for num, k in (("A4", 0), ("A9", 1), ("B4", 2), ("B9", 3)):
        py = y0 + k * 2.54
        sh.wire("J1." + num, (129.54, py))
    sh.wire((129.54, y0), (129.54, y0 + 3 * 2.54))
    sh.wire((129.54, y0), (129.54, 80.01))
    sh.rail("VBUS", (129.54, 80.01), 0)
    sh.lpin("J1.A5", "CC1", 6.35)
    sh.lpin("J1.B5", "CC2", 16.51)
    ydp = y0 + 6 * 2.54
    sh.wire("J1.A6", (131, ydp))
    sh.wire("J1.B6", (131, ydp + 2.54))
    sh.wire((131, ydp), (131, ydp + 2.54))
    sh.wire((131, ydp), (124, ydp))
    sh.glabel("DP", (124, ydp), 180)
    ydm = y0 + 8 * 2.54
    sh.wire("J1.A7", (131, ydm))
    sh.wire("J1.B7", (131, ydm + 2.54))
    sh.wire((131, ydm), (131, ydm + 2.54))
    sh.wire((131, ydm), (124, ydm))
    sh.glabel("DM", (124, ydm), 180)
    sh.nc("J1.A8"); sh.nc("J1.B8")
    for num, k in (("A1", 0), ("A12", 1), ("B1", 2), ("B12", 3), ("S1", 4)):
        py = y0 + k * 2.54
        sh.wire("J1." + num, (171, py))
    sh.wire((171, y0), (171, y0 + 4 * 2.54 + 2.54))
    sh.gnd("SGND", (171, y0 + 4 * 2.54 + 2.54), 0)
    for num, k in (("A2", 5), ("B2", 6), ("A3", 7), ("B3", 8),
                   ("A10", 9), ("B10", 10), ("A11", 11)):
        sh.nc("J1." + num)
    def esd_top(ref, pin_top, pin_bot, net):
        pt = sh.P(ref + "." + pin_top)
        pb = sh.P(ref + "." + pin_bot)
        sh.wire(pt, (pt[0], 143.5), (pt[0] - 7.62, 143.5))
        sh.glabel(net, (pt[0] - 7.62, 143.5), 180)
        sh.wire(pb, (pb[0], pb[1] + 2.54))
        sh.gnd("SGND", (pb[0], pb[1] + 2.54), 0)
    esd_top("C34", "1", "2", "CC1")
    esd_top("D12", "2", "1", "CC1")
    esd_top("C47", "1", "2", "CC2")
    esd_top("D13", "2", "1", "CC2")
    def esd_bottom(ref, pin_top, pin_bot, net):
        pt = sh.P(ref + "." + pin_top)
        pb = sh.P(ref + "." + pin_bot)
        sh.wire(pt, (pt[0], 173.5), (pt[0] - 7.62, 173.5))
        sh.glabel(net, (pt[0] - 7.62, 173.5), 180)
        sh.wire(pb, (pb[0], pb[1] + 2.54))
        sh.gnd("SGND", (pb[0], pb[1] + 2.54), 0)
    esd_bottom("D14", "2", "1", "DP")
    esd_bottom("D15", "2", "1", "DM")

def output_library():
    # only custom symbols (stock symbols are embedded per sheet)
    used = set()
    for fn in ALL_SHEETS:
        pass
    lib_path = os.path.join(OUT_DIR, PROJECT + ".kicad_sym")
    out = ['(kicad_symbol_lib', '\t(version 20241209)',
           '\t(generator "kicad_symbol_editor")', '\t(generator_version "10.0")']
    custom_names = ["D", "DZ", "Q_GDS", "Q_GSD", "Q_DFN8", "BRIDGE", "XFMR", "OPTO",
                    "USB_C", "CONN2", "UCC28780D", "IP2726", "UCC27712D",
                    "UCC24612", "TPS7B4250"]
    for name in custom_names:
        defn = symbol_definition(name)
        out.append("\n".join(line[1:] if line.startswith("\t") else line for line in defn.splitlines()))
    out.append(')')
    with open(lib_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    with open(os.path.join(OUT_DIR, "sym-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write('(sym_lib_table\n  (version 7)\n'
                '  (lib (name "charger")(type "KiCad")(uri "${KIPRJMOD}/%s.kicad_sym")(options "")(descr "USB-C-65W charger symbols"))\n'
                ')\n' % PROJECT)


def output_project():
    pro = {
        "board": {"3dviewports": [], "layer_pairs": [], "layer_presets": [], "viewports": []},
        "boards": [],
        "cvpcb": {"equivalence_files": []},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": PROJECT + ".kicad_pro", "version": 3},
        "net_settings": {"classes": [{
            "bus_width": 12, "clearance": 0.2, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.2, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
            "name": "Default", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483647,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.2, "tuning_profile": "",
            "via_diameter": 0.6, "via_drill": 0.3, "wire_width": 6}],
            "meta": {"version": 5}, "net_colors": None, "netclass_assignments": None,
            "netclass_patterns": []},
        "pcbnew": {"last_paths": {"idf": "", "netlist": "", "plot": "", "specctra_dsn": "",
                                   "step": "", "vrml": ""}, "page_layout_descr_file": ""},
        "schematic": {"bus_aliases": {}, "legacy_lib_dir": "", "legacy_lib_list": [],
                       "top_level_sheets": []},
        "sheets": [], "text_variables": {},
        "tuning_profiles": {"meta": {"version": 0}, "tuning_profiles_impedance_geometric": []},
    }
    import json
    with open(os.path.join(OUT_DIR, PROJECT + ".kicad_pro"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(pro, f, indent=2)
        f.write("\n")


SHEETS = [
    ("input", "input", sheet_input, "A4", "65 W USB-C PD charger - Input, EMI and bulk"),
    ("primary_power", "primary_power", sheet_primary_power, "A4", "65 W USB-C PD charger - Primary power stage"),
    ("primary_control", "primary_control", sheet_primary_control, "A3", "65 W USB-C PD charger - Primary control and bias"),
    ("secondary", "secondary", sheet_secondary, "A4", "65 W USB-C PD charger - Secondary SR and output filter"),
    ("usb_pd", "usb_pd", sheet_usb_pd, "A3", "65 W USB-C PD charger - USB PD controller"),
    ("usb_c", "usb_c", sheet_usb_c, "A4", "65 W USB-C PD charger - USB-C receptacle and ESD"),
]
ALL_SHEETS = [s[1] for s in SHEETS]


def run():
    built = []
    for name, fbase, fn, paper, title in SHEETS:
        dry = Sheet(name, paper, title, dry=True)
        fn(dry)
        path = "/%s/%s" % (ROOT_UUID, dry.file_uuid)
        sh = Sheet(name, paper, title, dry=False, pre=dry, file_uuid=dry.file_uuid, path=path)
        fn(sh)
        write_sheet(sh)
        built.append((name, fbase, dry.file_uuid))
    # root sheet blocks laid out in a 3 x 2 grid on A4
    info = []
    positions = [(35, 45), (115, 45), (195, 45), (35, 105), (115, 105), (195, 105)]
    for (name, fbase, suuid), (sx, sy) in zip(built, positions):
        info.append((name, fbase, suuid, sx, sy))
    write_root(info)
    output_library()
    output_project()
    print("Wrote hierarchical schematic:", OUT_SCH)


if __name__ == "__main__":
    run()
