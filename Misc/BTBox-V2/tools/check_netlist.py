"""Export the hierarchical netlist with kicad-cli and check key nets against the design (signals between ICs/connectors,
rails, speaker path).  Usage: python check_netlist.py"""
import os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.normpath(os.path.join(HERE, ".."))
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"

SIG = {   # net -> pins that must be on it (and no other IC / connector / transistor pins)
    "LRCLK": "U6.16 U6.8 U8.12 U1.10", "BCLK": "U6.19 U6.9 U8.13 U1.11", "ESP_SD": "U1.12 U6.11",
    "ADAU_SD": "U6.15 U8.14", "SDA": "U1.33 U6.22 U8.15 J4.3", "SCL": "U1.36 U6.23 U8.16 J4.4",
    "ADAU_RST": "U1.37 U6.5 J4.5", "AMP_PDN": "U1.31 U8.17", "AMP_FAULT": "U1.7 U8.9",
    "POT0": "J5.3 U6.26", "POT1": "J5.4 U6.29", "POT2": "J5.5 U6.28", "POT3": "J5.6 U6.27", "SRC_SEL": "JP2.2 U6.14",
    "CH_TX": "U5.2 U1.34", "CH_RX": "U5.3 U1.35", "DTR": "U5.13 Q2.2", "RTS": "U5.14 Q3.2", "EN": "U1.3 Q3.3",
    "IO0": "U1.25 Q2.3", "USB_DP": "J2.A6 J2.B6 U5.5", "USB_DM": "J2.A7 J2.B7 U5.6",
    "OUT_A+": "U8.2", "OUT_A-": "U8.30", "OUT_B+": "U8.23", "OUT_B-": "U8.27",
    "SPKL_P": "J6.1", "SPKL_N": "J6.2", "SPKR_P": "J7.1", "SPKR_N": "J7.2",
    "ADC0": "U6.2", "ADC1": "U6.4", "MCLKI": "U6.32 Y1.1", "VDRIVE": "U6.17 Q4.1",
}
RAILS = {
    "GND": "U6.1 U6.33 U6.30 U6.12 U8.5 U8.20 U8.25 U8.33 U8.8 U1.1 U1.15 U1.38 U1.39 U5.1 U2.4 U3.2 U4.2 J1.2 J2.A1 J2.SH J3.S "
           "JP2.1 J5.2 J4.1 U6.38 U6.7 U6.20 U6.21 U6.6",
    "+3V3A": "U6.36 U6.48 U6.34 U4.5 J5.1",
    "+1V8": "U6.13 U6.24 Q4.3",
    "+3V3": "U3.5 U6.18 U6.39 U8.6 U1.2 U5.16 U5.4 Q4.2 J4.2 JP2.3",
    "+5V": "U3.1 U3.3 U4.1 U4.3 U2.1",
    "PVDD": "Q1.3 U2.3 U2.2 U8.3 U8.4 U8.21 U8.22",
}
IC = re.compile(r"^(U|J|Q|JP|Y)\d+$")


def netlist():
    out = os.path.join(tempfile.gettempdir(), "btbox_net.xml")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadxml", "-o", out,
                    os.path.join(TOP, "BTBox-V2.kicad_sch")], check=True, capture_output=True)
    x = open(out, encoding="utf-8").read()
    nets = {}
    for m in re.finditer(r'<net code="\d+" name="([^"]*)"[^>]*>(.*?)</net>', x, re.S):
        nets[m.group(1)] = {f"{n.group(1)}.{n.group(2)}" for n in re.finditer(r'<node ref="([^"]+)" pin="([^"]+)"', m.group(2))}
    return nets


def main():
    nets = netlist()
    where = {p: n for n, ps in nets.items() for p in ps}
    bad = 0
    def ic_members(n):
        return {p for p in nets[n] if IC.match(p.rsplit(".", 1)[0])}
    for name, pins in {**SIG, **RAILS}.items():
        pins = set(pins.split(" ")) if " " in pins or pins else {pins}
        # pin names containing commas never contain spaces
        got = {where.get(p) for p in pins}
        if len(got) != 1 or None in got:
            bad += 1
            print("  %-10s split over %s" % (name, sorted(str(g) for g in got)))
            continue
        n = got.pop()
        if name in SIG:
            extra = ic_members(n) - pins
            if extra:
                bad += 1
                print("  %-10s (= %s) also has %s" % (name, n, sorted(extra)))
    # rails must stay apart
    rn = {k: where.get(next(iter(set(v.split(" "))))) for k, v in RAILS.items()}
    if len(set(rn.values())) != len(rn):
        bad += 1
        print("  rails merged:", rn)
    print("nets checked: %d, nets in netlist: %d, mismatches: %d" % (len(SIG) + len(RAILS), len(nets), bad))
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
