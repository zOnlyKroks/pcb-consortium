"""Export both netlists with kicad-cli and check them against the design tables (design.py).

Every expected net must land on exactly one actual net, and an actual net must not contain pins of other expected nets
(of the fully specified parts).  Usage: python tools/check_netlist.py
"""
import os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from design import NODE_NET, NODE_NC, CTRL_NET, CTRL_SWDIO, SLOT, HOST_NET, HOST_SWDIO, HOST_NC
TOP = os.path.normpath(os.path.join(HERE, ".."))
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"


def netlist(sch):
    out = os.path.join(tempfile.gettempdir(), "py32c_net.xml")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, sch], check=True,
                   capture_output=True)
    x = open(out, encoding="utf-8").read()
    nets = {}
    for m in re.finditer(r'<net code="\d+" name="([^"]*)"[^>]*>(.*?)</net>', x, re.S):
        nets[m.group(1)] = {f"{n.group(1)}.{n.group(2)}" for n in
                            re.finditer(r'<node ref="([^"]+)" pin="([^"]+)"', m.group(2))}
    return nets


def card_expect():
    W = {}

    def put(net, pin):
        W.setdefault(net, set()).add(pin)
    for k in range(16):
        u = "U%d" % (k + 1)
        r, c = divmod(k, 4)
        east, south = r * 4 + (c + 1) % 4, ((r + 1) % 4) * 4 + c
        for num, net in NODE_NET.items():
            if net in ("N", "E", "S", "W", "LED"):
                continue
            put({"SWDIO": "SWDIO%d" % k, "NRST": "N_NRST", "SWCLK": "N_SWCLK"}.get(net, net), "%s.%d" % (u, num))
        put("EW%d_%d" % (k, east), "%s.14" % u)
        put("EW%d_%d" % (k, east), "U%d.17" % (east + 1))
        put("NS%d_%d" % (k, south), "%s.16" % u)
        put("NS%d_%d" % (k, south), "U%d.13" % (south + 1))
        put("LED%d" % k, "%s.18" % u)
        put("LED%d" % k, "R%d.1" % (k + 1))
        put("LEDA%d" % k, "R%d.2" % (k + 1))
        put("LEDA%d" % k, "D%d.2" % (k + 1))
        put("GND", "D%d.1" % (k + 1))
        put("+3V3", "C%d.1" % (k + 1))
        put("GND", "C%d.2" % (k + 1))
    for num, net in CTRL_NET.items():
        put({"BOOT0": "BOOT0", "CLED": "CLED", "MISO_C": "MISO_C"}.get(net, net), "U17.%d" % num)
    put("BOOT0", "R18.1"), put("GND", "R18.2"), put("CLED", "R17.2")
    for num, net in SLOT.items():
        put(net, "J1.%d" % num)
    put("CS#", "U19.1"), put("MISO_C", "U19.2"), put("GND", "U19.3"), put("MISO", "U19.4"), put("+3V3", "U19.5")
    put("+5V", "U18.3"), put("+3V3", "U18.2"), put("GND", "U18.1")
    put("SCL", "R19.2"), put("SDA", "R20.2"), put("+3V3", "R19.1"), put("+3V3", "R20.1")
    full = {"U%d" % (k + 1) for k in range(19)} | {"J1"}
    nc = {"U%d.%d" % (k + 1, p) for k in range(16) for p in NODE_NC}
    return W, full, nc


def backplane_expect():
    W = {}

    def put(net, pin):
        W.setdefault(net, set()).add(pin)
    for num, net in HOST_NET.items():
        put(net, "U1.%d" % num)
    dec = {0: 15, 1: 14, 2: 13, 3: 12, 4: 11, 5: 10, 6: 9, 7: 7}
    for k in range(16):
        j = "J%d" % (k + 2)
        for num, net in SLOT.items():
            put({"CS#": "CS%d#" % k, "C_SWDIO": "C_SWDIO%d" % k, "C_NRST": "CARD_NRST"}.get(net, net),
                "%s.%d" % (j, num))
        put("CS%d#" % k, "%s.%d" % ("U4" if k < 8 else "U5", dec[k % 8]))
    for u, e2, e3 in (("U4", "A3", "+3V3"), ("U5", "GND", "A3")):
        for num, net in ((1, "A0"), (2, "A1"), (3, "A2"), (4, "CS_EN#"), (5, e2), (6, e3), (8, "GND"), (16, "+3V3")):
            put(net, "%s.%d" % (u, num))
    for p in ("A6", "B6"):
        put("USB_DP", "J1." + p)
    for p in ("A7", "B7"):
        put("USB_DM", "J1." + p)
    put("USB_DM", "U2.1"), put("USB_DM", "U2.6"), put("USB_DP", "U2.3"), put("USB_DP", "U2.4")
    put("VBUS", "U2.5"), put("GND", "U2.2"), put("VBUS", "J1.A4")
    put("SCK_H", "R7.1"), put("SCK", "R7.2"), put("MOSI_H", "R8.1"), put("MOSI", "R8.2")
    put("C_SWCLK_H", "R9.1"), put("C_SWCLK", "R9.2"), put("MISO", "R10.1"), put("CARD_NRST", "R11.2")
    put("USB_PU", "R6.1"), put("USB_DP", "R6.2"), put("OSC_IN", "Y1.1"), put("OSC_OUT", "Y1.3")
    put("+5V", "U3.3"), put("+3V3", "U3.2"), put("GND", "U3.1")
    for num, net in ((1, "+3V3"), (2, "H_SWDIO"), (3, "H_SWCLK"), (4, "NRST"), (5, "H_TX"), (6, "H_RX"), (7, "GND")):
        put(net, "J18.%d" % num)
    put("NRST", "SW1.1"), put("GND", "SW1.3"), put("BOOT0", "SW2.1"), put("+3V3", "SW2.3")
    full = {"U1", "U2", "U3", "U4", "U5"} | {"J%d" % (k + 2) for k in range(16)} | {"J18"}
    nc = {"U1.%d" % p for p in HOST_NC}
    return W, full, nc


def check(name, sch, want, full, nc):
    got = netlist(sch)
    where = {pin: n for n, pins in got.items() for pin in pins}
    bad = 0
    for net, pins in sorted(want.items()):
        actual = {where.get(p) for p in pins}
        if len(actual) != 1 or None in actual:
            bad += 1
            print(f"  {net}: split over {sorted(str(a) for a in actual)}")
            continue
        a = actual.pop()
        extra = {p for p in got[a] - pins if p.split(".")[0] in full}
        if extra:
            bad += 1
            print(f"  {net} (= {a}) also has {sorted(extra)}")
    for p in nc:
        n = where.get(p)
        if n and len(got[n]) > 1:
            bad += 1
            print("  should be unconnected:", p, n)
    print(f"{name}: {len(want)} nets checked, {len(got)} nets in netlist, mismatches: {bad}")
    return bad


if __name__ == "__main__":
    b = check("card", os.path.join(TOP, "Card", "PY32Card.kicad_sch"), *card_expect())
    b += check("backplane", os.path.join(TOP, "Backplane", "PY32Backplane.kicad_sch"), *backplane_expect())
    sys.exit(1 if b else 0)
