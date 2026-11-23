"""Add on-board sensors, RTC, buzzer driver and a UART header to the *current* schematic and board as pure additions
(nothing the user moved or edited is touched, except that the no-connect flags on U1 IO3 / IO46 / TXD0 / RXD0 are
replaced by labels).

New circuits (all I2C parts share the touch bus TP_SDA / TP_SCL on GPIO4/5, which has its pull-ups on the screen module):
  U3 SHT40 (T/RH 0x44), U4 BH1750 (light 0x23), U5 BMP581 (pressure 0x46), U6 LIS2DW12 (accelerometer 0x18,
  INT1 -> GPIO3 'ACC_INT'), U7 DS3231M (RTC 0x68) + BT1 CR1220 holder (series diode D3 protects against a reversed cell),
  Q1 S8050 buzzer driver (GPIO46 'BUZZER', external buzzer on J4, flyback diode D2), J3 UART header (GPIO43/44).

Run with KiCad's python.  Backs up both files to $D43_SCRATCH/bak_sensors first.  Refuses to run twice.
"""
import os, re, shutil, subprocess, sys
import pcbnew
from shapely.geometry import box

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import schgen as g
from schgen import Sheet, finish, sym_instance, flat_symbol, fmt, uid, q, unq, dump, find, find_all
import make_pcb as m

SCH, PCB, PRJ = m.SCH, m.PCB, m.PRJ
BAK = os.path.join(os.environ.get("D43_SCRATCH", os.environ.get("TEMP", ".")), "bak_sensors")

R0603, C0805 = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric"
HDR4 = "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical"
HDR2 = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
IC = lambda n: f"Display43V1:{n}"


def balanced_end(text, start):
    depth, i, n = 0, start, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            i += 1
            while text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError("unbalanced")


# ------------------------------------------------------------------ the new circuits
def build_sheet():
    sh = Sheet()
    T = sh.text

    def cap(ref, x, y, val="100nF"):
        return sh.add(ref, "Device:C", x, y, value=val, fp=C0805, lcsc="C49678", fields="R")

    def lab_left(pin, net, d=5.08):
        sh.label(net, sh.stub(pin, -d, 0), 180)

    def lab_right(pin, net, d=5.08):
        sh.label(net, sh.stub(pin, d, 0), 0)

    def top_rail(ref, pins, cref):
        """stub every top pin up, join them, +3V3 symbol on the first, 100 nF to GND on the right."""
        ends = [sh.stub(f"{ref}.{p}", 0, -5.08) for p in pins]
        if len(ends) > 1:
            sh.wire(ends[0], ends[-1])
        sh.power("+3V3", ends[0])
        xr, yr = ends[-1]
        sh.wire((xr, yr), (xr + 7.62, yr))
        cap(cref, xr + 7.62, yr + 3.81)
        sh.power("GND", f"{cref}.2")

    def bottom_gnd(ref, pins):
        ends = [sh.stub(f"{ref}.{p}", 0, 5.08) for p in pins]
        if len(ends) > 1:
            sh.wire(ends[0], ends[-1])
        sh.power("GND", ends[0])

    Y = 254.0
    # ---------------- SHT40
    T("SHT40: temperature + humidity (I2C 0x44)", 25.4, 233.68, 1.27, True)
    sh.add("U3", IC("SHT40-N-NF"), 40.64, Y, value="SHT40-N-NF", fp="Display43V1:DFN-4_1.5x1.5mm_P0.8mm_SHT40",
           lcsc="C54946589", fields=((48.26, Y - 10.16, "left"), (48.26, Y + 10.16, "left")))
    lab_left("U3.1", "TP_SDA")
    lab_left("U3.2", "TP_SCL")
    top_rail("U3", ["3"], "C10")
    bottom_gnd("U3", ["4"])
    sh.nc("U3.5")
    # ---------------- BH1750
    T("BH1750: ambient light (I2C 0x23) -> auto backlight", 71.12, 233.68, 1.27, True)
    sh.add("U4", IC("BH1750FVI"), 86.36, Y, value="BH1750FVI", fp="Display43V1:WSOF-6_2.6x1.6mm_P0.5mm_BH1750",
           lcsc="C78960", fields=((93.98, Y - 10.16, "left"), (93.98, Y + 10.16, "left")))
    lab_left("U4.4", "TP_SDA")
    lab_left("U4.6", "TP_SCL")
    top_rail("U4", ["1"], "C11")
    bottom_gnd("U4", ["3", "2"])                              # GND and ADDR (address low)
    sh.nc("U4.7")
    e = sh.stub("U4.5", 7.62, 0)                              # DVI: reset after VCC through an RC
    sh.add("R5", "Device:R", e[0], e[1] - 3.81, value="10k", fp=R0603, lcsc="C25804", fields="R")
    sh.power("+3V3", "R5.1")
    sh.add("C12", "Device:C", e[0], e[1] + 3.81, value="100nF", fp=C0805, lcsc="C49678", fields="R")
    sh.power("GND", "C12.2")
    # ---------------- BMP581
    T("BMP581: air pressure (I2C 0x46)", 116.84, 233.68, 1.27, True)
    sh.add("U5", IC("BMP581"), 134.62, Y, value="BMP581", fp="Display43V1:LGA-10_2x2mm_P0.5mm_BMP581",
           lcsc="C5362283", fields=((142.24, Y - 12.7, "left"), (142.24, Y + 12.7, "left")))
    lab_left("U5.4", "TP_SDA")
    lab_left("U5.2", "TP_SCL")
    top_rail("U5", ["10", "1", "6"], "C13")                   # VDD, VDDIO, CSB (I2C mode) -> 3V3
    bottom_gnd("U5", ["3", "8", "9"])
    e1 = sh.stub("U5.5", 5.08, 0)                             # SDO low = 0x46, INT unused -> GND
    e2 = sh.stub("U5.7", 5.08, 0)
    sh.wire(e1, e2)
    sh.power("GND", e2)
    # ---------------- LIS2DW12
    T("LIS2DW12: accelerometer (I2C 0x18), INT1 -> GPIO3 (tap to wake)", 160.02, 233.68, 1.27, True)
    sh.add("U6", IC("LIS2DW12"), 181.61, Y, value="LIS2DW12", fp="Display43V1:LGA-12_2x2mm_P0.5mm_LIS2DW12",
           lcsc="C189624", fields=((189.23, Y - 12.7, "left"), (189.23, Y + 12.7, "left")))
    lab_left("U6.4", "TP_SDA")
    lab_left("U6.1", "TP_SCL")
    top_rail("U6", ["9", "10", "2"], "C14")                   # VDD, VDDIO, CS (I2C mode)
    bottom_gnd("U6", ["6", "8", "7", "3"])                    # GND, GND, RES, SA0 (address low)
    lab_right("U6.12", "ACC_INT", 7.62)
    sh.nc("U6.11")
    sh.nc("U6.5")
    # ---------------- DS3231M + CR1220
    T("DS3231M: RTC (I2C 0x68) + CR1220 backup", 205.74, 233.68, 1.27, True)
    sh.add("U7", IC("DS3231M"), 223.52, Y, value="DS3231MZ+", fp="Display43V1:SOIC-8_3.9x4.9mm_P1.27mm_DS3231M",
           lcsc="C722467", fields=((231.14, Y - 15.24, "left"), (231.14, Y + 15.24, "left")))
    lab_left("U7.7", "TP_SDA")
    lab_left("U7.8", "TP_SCL")
    for p in ("4", "3", "1"):                                 # RST (internal pull-up), INT/SQW, 32 kHz: unused
        sh.nc(f"U7.{p}")
    top_rail("U7", ["2"], "C15")
    bottom_gnd("U7", ["5"])
    e = sh.stub("U7.6", 5.08, 0)
    sh.add("D3", "Device:D", e[0] + 3.81, e[1], value="1N4148W", fp="Diode_SMD:D_SOD-123", lcsc="C81598",
           fields="T", extra={"Note": "blocks a reversed backup cell (low leakage, unlike a Schottky)"})
    sh.wire(e, "D3.1")
    sh.add("BT1", "Device:Battery_Cell", e[0] + 7.62, e[1] + 5.08, value="CR1220",
           fp="Display43V1:BatteryHolder_CR1220_XDCR-1220-006", lcsc="C7498147", fields="R",
           extra={"Note": "pad 1 = + is ASSUMED; the holder datasheet does not mark polarity"})
    sh.power("GND", "BT1.2")

    # ---------------- buzzer driver
    T("Alarm buzzer: external 3 V buzzer on J4 (+ to 3V3), driven low-side by Q1 from GPIO46", 109.22, 104.14, 1.27, True)
    sh.add("Q1", "Transistor_BJT:BC817", 152.4, 124.46, value="S8050", fp="Package_TO_SOT_SMD:SOT-23", lcsc="C2146",
           fields=((157.48, 119.38, "left"), (157.48, 129.54, "left")),
           extra={"Note": "SOT-23 S8050: 1 = B, 2 = E, 3 = C"})
    sh.power("GND", "Q1.2")
    sh.label("BUZZER", (116.84, 124.46), 180)
    sh.wire((116.84, 124.46), (125.73, 124.46))
    sh.add("R6", "Device:R", 129.54, 124.46, rot=90, value="1k", fp=R0603, lcsc="C21190", fields="T")
    sh.wire("R6.2", "Q1.1")
    sh.add("R7", "Device:R", 140.97, 128.27, value="10k", fp=R0603, lcsc="C25804", fields="R")
    sh.wire("R7.1", (140.97, 124.46))
    sh.power("GND", "R7.2")
    sh.wire("Q1.3", (154.94, 114.3))
    sh.wire((154.94, 114.3), (167.64, 114.3))
    sh.add("J4", "Connector_Generic:Conn_01x02", 172.72, 111.76, value="BUZZER", fp=HDR2,
           fields=((172.72, 106.68, None), (172.72, 119.38, None)), extra={"Pinout": "1 = 3V3 (+), 2 = driver"})
    sh.wire("J4.2", (167.64, 114.3))
    sh.power("+3V3", sh.stub("J4.1", -2.54, 0))
    sh.add("D2", "Device:D_Schottky", 160.02, 110.49, rot=270, value="SS34", fp="Diode_SMD:D_SMA", lcsc="C8678",
           fields="R", extra={"Note": "flyback diode for a magnetic buzzer"})
    sh.wire("D2.2", (160.02, 114.3))
    sh.power("+3V3", "D2.1")

    # ---------------- UART header
    T("UART0 (GPIO43/44): 1 = 3V3, 2 = TX, 3 = RX, 4 = GND", 109.22, 139.7, 1.27, True)
    sh.add("J3", "Connector_Generic:Conn_01x04", 124.46, 149.86, value="UART", fp=HDR4,
           fields=((124.46, 142.24, None), (124.46, 161.29, None)),
           extra={"Pinout": "1 = 3V3, 2 = TX (from ESP32), 3 = RX (to ESP32), 4 = GND"})
    sh.power("+3V3", sh.stub("J3.1", -2.54, 0))
    sh.label("UART_TX", sh.stub("J3.2", -5.08, 0), 180)
    sh.label("UART_RX", sh.stub("J3.3", -5.08, 0), 180)
    sh.power("GND", sh.stub("J3.4", -2.54, 0))

    # ---------------- U1 pins (existing symbol at 215.9, 132.08): replace the no-connect flags by labels
    for (x, y, net, d) in ((231.14, 109.22, "UART_TX", 7.62), (231.14, 111.76, "UART_RX", 7.62),
                           (231.14, 149.86, "BUZZER", 7.62), (200.66, 121.92, "ACC_INT", -7.62)):
        sh.wire((x, y), (x + d, y))
        sh.label(net, (x + d, y), 0 if d > 0 else 180)
    return sh


# ------------------------------------------------------------------ schematic splice
NC_AT = [(200.66, 121.92), (231.14, 149.86), (231.14, 111.76), (231.14, 109.22)]


def remove_ncs(text):
    out, i, removed = [], 0, 0
    while True:
        j = text.find("(no_connect", i)
        if j < 0:
            out.append(text[i:])
            break
        e = balanced_end(text, j)
        blk = text[j:e]
        mm = re.search(r"\(at ([-\d.]+) ([-\d.]+)\)", blk)
        hit = mm and any(abs(float(mm.group(1)) - x) < 0.01 and abs(float(mm.group(2)) - y) < 0.01 for x, y in NC_AT)
        if hit:
            k = j
            while k > i and text[k - 1] in "\t \n":
                k -= 1
            out.append(text[i:k])
            removed += 1
        else:
            out.append(text[i:e])
        i = e
    return "".join(out), removed


def splice_schematic(sh):
    text = open(SCH, encoding="utf-8").read()
    if '"U3"' in text:
        sys.exit("U3 already in the schematic; nothing to do")
    text, removed = remove_ncs(text)
    if removed != 4:
        sys.exit(f"expected 4 no-connect flags on U1, found {removed}: the sheet changed, aborting (nothing written)")
    finish(sh)
    ls = text.index("(lib_symbols")
    ls_end = balanced_end(text, ls)
    have = set(re.findall(r'\n\t\t\(symbol "([^"]+)"', text[ls:ls_end]))
    newlibs = ""
    for lid in sh.lib_ids:
        if lid not in have:
            s = flat_symbol(lid)
            s[1] = q(lid)
            newlibs += "\t\t" + dump(s, 2) + "\n"
    items = []
    for (x, y) in sh.junctions:
        items.append(["junction", ["at", fmt(x), fmt(y)], ["diameter", "0"], ["color", "0", "0", "0", "0"], ["uuid", q(uid())]])
    for (x, y) in sh.ncs:
        items.append(["no_connect", ["at", fmt(x), fmt(y)], ["uuid", q(uid())]])
    for w in sh.wires:
        items.append(["wire", ["pts", ["xy", fmt(w[0]), fmt(w[1])], ["xy", fmt(w[2]), fmt(w[3])]],
                      ["stroke", ["width", "0"], ["type", "default"]], ["uuid", q(uid())]])
    for (name, x, y, ang) in sh.labels:
        just = {0: "left bottom", 90: "left bottom", 180: "right bottom", 270: "right bottom"}[ang]
        items.append(["label", q(name), ["at", fmt(x), fmt(y), str(ang)], ["fields_autoplaced", "yes"],
                      ["effects", ["font", ["size", "1.27", "1.27"]], ["justify"] + just.split()], ["uuid", q(uid())]])
    for (s, x, y, size, bold) in sh.texts:
        font = ["font", ["size", fmt(size), fmt(size)]]
        if bold:
            font += [["thickness", fmt(size * 0.2)], ["bold", "yes"]]
        items.append(["text", q(s), ["exclude_from_sim", "no"], ["at", fmt(x), fmt(y), "0"],
                      ["effects", font, ["justify", "left", "bottom"]], ["uuid", q(uid())]])
    for ref in sh.order:
        items.append(sym_instance(sh, sh.parts[ref]))
    body = "".join("\t" + dump(it, 1) + "\n" for it in items)
    ls = text.index("(lib_symbols")
    ls_end = balanced_end(text, ls)
    si = text.index("\t(sheet_instances")
    out = text[:ls_end - 1] + ("\n" + newlibs + "\t" if newlibs else "") + text[ls_end - 1:si] + body + text[si:]
    open(SCH, "w", encoding="utf-8").write(out)


# ------------------------------------------------------------------ board additions
def export_nets():
    import xml.etree.ElementTree as ET
    out = os.path.join(m.SCRATCH, "d43_sensors.xml")
    subprocess.run([m.CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out, SCH], check=True,
                   capture_output=True)
    root = ET.parse(out).getroot()
    comps = {}
    for c in root.find("components"):
        fields = {f.get("name"): f.text for f in (c.find("fields") if c.find("fields") is not None else [])}
        comps[c.get("ref")] = dict(value=c.findtext("value"), fp=c.findtext("footprint"), tstamp=c.findtext("tstamps"),
                                   path=c.find("sheetpath").get("tstamps"), fields=fields)
    nets = {}
    for n in root.find("nets"):
        name = n.get("name")
        if name.startswith("Net-("):
            name = name.replace("/", "{slash}")
        nets[name] = [(nd.get("ref"), nd.get("pin")) for nd in n.findall("node")]
    return comps, nets


# candidate positions (board mm) per new footprint; the first one that does not collide is used
PLACE = {
    "U3": [(201.0, 151.0)], "C10": [(197.5, 149.5, 90)],
    "U5": [(191.0, 151.0)], "C13": [(187.5, 149.5, 90)],
    "U6": [(181.0, 151.0)], "C14": [(177.5, 149.5, 90)],
    "U4": [(200.0, 105.0)], "C11": [(196.5, 105.0, 90)], "R5": [(200.0, 109.0, 90)], "C12": [(196.5, 109.0, 90)],
    "BT1": [(116.0, 146.5, 0), (118.0, 145.5, 0), (116.0, 145.0, 0), (114.0, 146.0, 0)],
    "U7": [(135.0, 143.0), (136.0, 141.0), (134.0, 141.5)],
    "C15": [(139.5, 141.5, 90), (139.5, 143.0, 90), (131.0, 143.0, 90)],
    "D3": [(135.0, 146.5, 0), (131.5, 146.5, 0), (135.0, 138.0, 0)],
    "Q1": [(188.0, 131.0)], "R6": [(192.5, 134.0, 90)], "R7": [(188.0, 135.5, 90)], "D2": [(196.0, 128.0, 90)],
    "J4": [(202.0, 136.0, 0)],
    "J3": [(202.0, 118.0, 0)],
}
NEW = ["U3", "U4", "U5", "U6", "U7", "BT1", "D2", "D3", "Q1", "R5", "R6", "R7", "J3", "J4",
       "C10", "C11", "C12", "C13", "C14", "C15"]


def add_footprints():
    comps, nets = export_nets()
    b = pcbnew.LoadBoard(PCB)
    have = {f.GetReference() for f in b.GetFootprints()}
    existing = [f for f in b.GetFootprints()]
    hulls = {f.GetReference(): m.hull(f) for f in existing}
    inside = box(m.X0, m.Y0, m.X0 + m.W, m.Y0 + m.H)
    netitems = {n.GetNetname(): n for n in b.GetNetInfo().NetsByName().values()}
    for name in nets:
        if name not in netitems:
            ni = pcbnew.NETINFO_ITEM(b, name)
            b.Add(ni)
            netitems[name] = ni
    padnet = {}
    for name, nodes in nets.items():
        for ref, pin in nodes:
            padnet[(ref, pin)] = netitems[name]
    bad = 0
    for ref in NEW:
        if ref in have:
            continue
        c = comps[ref]
        f = m.load_fp(c["fp"])
        f.SetReference(ref)
        f.SetValue(c["value"])
        f.SetPath(pcbnew.KIID_PATH(c["path"].rstrip("/") + "/" + c["tstamp"].lstrip("/")))
        lc = c["fields"].get("LCSC Part #")
        if lc:
            fld = pcbnew.PCB_FIELD(f, f.GetNextFieldOrdinal(), "LCSC Part #")
            fld.SetText(lc)
            fld.SetVisible(False)
            fld.SetLayer(pcbnew.F_Fab)
            f.Add(fld)
        for pad in f.Pads():
            ni = padnet.get((ref, pad.GetNumber()))
            if ni is not None:
                pad.SetNet(ni)
        b.Add(f)
        placed = False
        for cand in PLACE[ref]:
            x, y = cand[0], cand[1]
            rot = cand[2] if len(cand) > 2 else 0
            f.SetOrientationDegrees(rot)
            f.SetPosition(pcbnew.VECTOR2I(m.FM(x), m.FM(y)))
            h = m.hull(f)
            if any(h.intersects(o) and h.intersection(o).area > 0.01 for o in hulls.values()):
                continue
            if not inside.buffer(0.01).contains(m.hull(f, pads_only=True)):
                continue
            hulls[ref] = h
            placed = True
            break
        if not placed:
            print("could not place", ref, "without overlap (left at last candidate)")
            hulls[ref] = m.hull(f)
            bad += 1
    pcbnew.SaveBoard(PCB, b)
    return bad


def main():
    os.makedirs(BAK, exist_ok=True)
    for p in (SCH, PCB):
        shutil.copy2(p, os.path.join(BAK, os.path.basename(p)))
    sh = build_sheet()
    splice_schematic(sh)
    bad = add_footprints()
    print("backups in", BAK, "- unplaced:", bad)


if __name__ == "__main__":
    main()
