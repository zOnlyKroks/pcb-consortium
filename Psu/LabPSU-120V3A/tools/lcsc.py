"""LCSC part numbers per reference.  `python lcsc.py` writes the "LCSC Part #" field into the existing sheets IN PLACE
(only that field is touched).  JLC "Basic" parts are used where one fits the value, package and rating."""
import glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from footprints import refs

TOP = os.path.normpath(os.path.join(HERE, ".."))

BY_PART = {
    # 0603 resistors, 1 % (B = JLC basic)
    "C22859": "R17",                                   # 10R   B
    "C23164": "R20 R22 R24 R26",                       # 4.7R  B
    "C27592": "R30",                                   # 68R
    "C22775": "R31 R28",                               # 100R  B
    "C22962": "R47",                                   # 220R  B
    "C21190": "R4 R15 R41 R42 R45 R46 R56 R57 R64 R70",        # 1k    B
    "C4190": "R72",                                    # 2.2k  B
    "C137712": "R63",                                  # 4.3k  (basic C23159 out of stock)
    "C23162": "R35 R65 R66 R67 R68",                   # 4.7k  B
    "C23234": "R73",                                   # 7.5k  B
    "C98220": "R3 R18 R34 R48 R60 R62 R74 R78",            # 10k   (basic C25804 out of stock)
    "C25810": "R13 R16",                               # 18k   B
    "C23172": "R61",                                   # 43k
    "C25803": "R5 R58 R59",                            # 100k  B
    # 0603 0.1 %
    "C110776": "R54",                                  # 1k
    "C328433": "R55",                                  # 7.5k
    "C95204": "R8 R11 R44 R53",                        # 10k
    "C861185": "R36",                                  # 19.6k
    "C705720": "R37 R38 R39 R40 R49 R50 R51 R52",      # 120k
    "C861137": "R43",                                  # 154k
    "C861248": "R6 R7 R9 R10 R12 R71",                 # 243k
    # other resistors
    "C26030": "R69 R75",                                   # 1.5k 1206
    "C714661": "R1 R2",                                # 47k 3 W metal film
    "C6982492": "R19",                                 # 10R 5 W metal oxide (non-inductive)
    "C714164": "R21 R23 R25 R27",                      # 0.22R 3 W
    "C5808021": "R29",                                 # 0.1R 5 W (5 %: calibrate)
    "C334307": "R32",                                  # 470R 10 W
    "C46635896": "R14",                                # 50 mR 3 W 2512
    "C20166275": "R33",                                # 1k 10 W
    "C386339": "Q1 Q8",                                # IRFP4229PBF (C2690 was an IRFP4227)
    # front panel
    "C22387945": "PS2 PS4",
    "C23186": "R76 R77",                               # 5.1k  B
    "C2480": "D14 D15",                                # SS14  B
    "C165948": "J5",                                   # USB-C HRO TYPE-C-31-M-12
    "C111292": "U13",                                  # CH552G
    "C318884": "SW1",                                  # tactile 5.1 mm  B
    # ceramic capacitors
    "C14663": "C12 C14 C27 C28 C30 C31 C32 C33 C34 C35 C36 C42 C43",   # 100nF B
    "C163508": "C11",                                  # 1nF C0G
    "C1588": "C26",                                    # 1nF   B
    "C1604": "C18",                                    # 2.2nF B
    "C21122": "C17",                                   # 22nF  B
    "C156398": "C25",                                  # 220pF C0G
    "C501839": "C29",                                  # 150nF
    "C73142": "C9",                                    # 330nF
    "C28323": "C7 C8 C19 C20",                         # 1uF 50 V B
    "C19110": "C6 C13 C39",                                # 2.2uF
    "C1779": "C4 C5 C38",                                  # 4.7uF B
    "C15850": "C10 C40 C41",                                   # 10uF  B
    "C2857999": "C15 C16",                             # 1nF 250 V 1206
    "C6563255": "C21",                                 # 1nF 630 V C0G 1206
    "C507071": "C37",                                  # 220pF 500 V 1206
    "C47278975": "C23",                                # 100nF 630 V film, P15
    # electrolytics
    "C52195465": "C1 C2",                              # 2200uF 200 V (no 250 V part found)
    "C48227939": "C22",                                # 470uF 250 V
    "C350098": "C24",                                  # 100uF 250 V, 16 x 25
    "C49304910": "C3",                                 # 220uF 25 V
    # diodes, transistors, regulators
    "C81598": "D5 D6 D7 D8 D10 D13",                   # 1N4148W B
    "C5261026": "D2",                                  # 1N4007 DO-41
    "C65034": "D3",                                    # UF5408
    "C56243171": "D4",                                 # BZT52C15
    "C56243173": "D12",                                # BZT52C18
    "C56243160": "D9",                                 # BZT52C4V7
    "C19077401": "D11",                                # BZT52C5V1
    "C8326": "Q9",                                     # MMBT5401 B
    "C134071": "Q2",                                   # MJE15032G
    "C134072": "Q7",                                   # MJE15033G
    "C19882": "U2",                                    # TL494CDR
    "C71136": "U1 U12",                                    # 78L05 SOT-89 B
    # connectors, protection, magnetics
    "C2839518": "RV1",                                 # 10D471K
    "C474952": "J1 J2 J3",                             # 5.08 mm screw terminal
    "C124378": "J4",                                   # 1x4 pin header
    "C41371862": "F1 F2",                              # 5x20 fuse HOLDER (fuses bought separately)
    "C22447629": "L1",
}
LCSC = {r: n for n, spec in BY_PART.items() for r in refs(spec)}


def block(text, start):
    """The balanced (...) block starting at `start`."""
    depth, i, q = 0, start, False
    while True:
        c = text[i]
        if c == '"' and text[i - 1] != "\\":
            q = not q
        elif not q:
            depth += (c == "(") - (c == ")")
            if depth == 0:
                return text[start:i + 1]
        i += 1


def apply():
    from sexp import parse, find, find_all, unq
    for path in sorted(glob.glob(os.path.join(TOP, "*.kicad_sch"))):
        text = open(path, "rb").read().decode("utf-8")
        for ref, num in LCSC.items():
            m = re.search(r'\(property "Reference" "%s"' % ref, text)
            if not m:
                continue
            f = text.index('(property "Footprint"', m.end())
            end = text.find('(property "Reference"', m.end())
            end = len(text) if end < 0 else end
            have = text.find('(property "LCSC Part #"', m.end(), end)
            if have >= 0:
                old = block(text, have)
                new = re.sub(r'(\(property "LCSC Part #" )"[^"]*"', lambda g: g.group(1) + '"%s"' % num, old, count=1)
                text = text[:have] + new + text[have + len(old):]
            else:
                fp = block(text, f)
                new = re.sub(r'^\(property "Footprint" "[^"]*"', '(property "LCSC Part #" "%s"' % num, fp, count=1)
                lead = text[text.rfind("\n", 0, f) + 1:f]
                nl = "\r\n" if "\r\n" in text else "\n"
                text = text[:f + len(fp)] + nl + lead + new + text[f + len(fp):]
        open(path, "wb").write(text.encode("utf-8"))
    have, missing = 0, []
    for path in sorted(glob.glob(os.path.join(TOP, "*.kicad_sch"))):
        for s in find_all(parse(open(path, encoding="utf-8").read())[0], "symbol"):
            if find(s, "lib_id") is None:
                continue
            p = {unq(x[1]): unq(x[2]) for x in find_all(s, "property")}
            if p.get("Reference", "#").startswith("#"):
                continue
            if p.get("LCSC Part #"):
                have += 1
            else:
                missing.append("%s (%s)" % (p["Reference"], p["Value"]))
    print("parts with LCSC number: %d, without: %s" % (have, missing or "none"))


if __name__ == "__main__":
    apply()
