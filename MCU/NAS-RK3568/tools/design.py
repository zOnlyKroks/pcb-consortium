"""NAS-RK3568 netlist. Every passive is declared at the IC pin it serves.

Sources: Radxa ROCK 3A V1.31 (SoC, RAM, PMIC, CPU buck, eMMC, PCIe clock),
Marvell MV-S108451 Fig 4-1 (88SE9215), RTL8125BG datasheet 1.5 (pinout),
TI TPS56637 Fig 17.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PINS = json.load(open(os.path.join(HERE, 'pins.json')))

ICS = []                      # parts that get their own symbol


def IC(sheet, ref, value, pinsrc, fp, lcsc='', pinnames=None, std=None):
    """std = (KiCad library symbol, angle): draw with that symbol instead of a generated box"""
    names = pinnames or PINS[pinsrc]
    d = dict(sheet=sheet, ref=ref, value=value, names=names, fp=fp, lcsc=lcsc, units=[], std=std)
    ICS.append(d)
    return d


def U(ic, title, left=(), right=()):
    ic['units'].append(dict(title=title, left=list(left), right=list(right)))


def find(ic, rx):
    """pin numbers whose name fully matches the regex, in natural order"""
    r = [n for n, v in ic['names'].items() if re.fullmatch(rx, v)]
    assert r, (ic['ref'], rx)
    return sorted(r, key=lambda s: [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', s)])


# ---- entry: pins sharing one net, plus the parts drawn on their wire ----
def E(pins, net, *parts):
    if isinstance(pins, str):
        pins = pins.split()
    flat = []
    for p in parts:
        flat += p if isinstance(p, list) else [p]
    return dict(pins=list(pins), net=net, parts=flat)


def C(v, to='GND', n=1):
    return [('dn', 'C', v, to)] * n


def Cp(v, to='GND', n=1):
    return [('pre', 'C', v, to)] * n


def R(v, to):
    return ('dn', 'R', v, to)


def Rp(v, to):
    return ('pre', 'R', v, to)


def S(kind, v):
    """series element between the pin and the far net"""
    return ('ser', kind, v, None)


def caps(spec):
    """'100n*3 4.7u' -> hanging capacitors"""
    out = []
    for t in spec.split():
        v, _, n = t.partition('*')
        out += C(v, n=int(n or 1))
    return out


def lib(n):
    return 'NAS:' + n


SOT235 = 'Package_TO_SOT_SMD:SOT-23-5'
SATA_FP = lib('CONN-SMD_XUTS-2201-042')                  # LCSC C7498164, 22-pin receptacle, drive plugs in
XTAL_FP = 'Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm'
BTN_FP = lib('KH-6X6X5H-STM')                            # pads A+B -> 1, C+D -> 2
XTAL = ('Device:Crystal_GND24', 0)

# ====================================================== 12 V input
two = {'1': '1', '2': '2'}
j1 = IC('input', 'J1', '12V IN 10A', None, lib('CONN-TH_2P-P5.00_WJ500V-5.08-2P'), 'C8465', {'1': '+', '2': '-'},
        std=('Connector:Screw_Terminal_01x02', 0))
U(j1, '12 V in', right=[E('1', 'VIN_RAW'), E('2', 'GND')])
f1 = IC('input', 'F1', '12A', None, lib('FUSE-SMD_L6.1-W2.6'), 'C151123', two, std=('Device:Fuse', 90))
U(f1, 'fuse', left=[E('1', 'VIN_RAW')], right=[E('2', 'VIN_F', C('SMBJ12A'))])
# TVS is drawn as its own part
C_tvs = f1['units'][0]['right'][0]['parts']
C_tvs[0] = ('dn', 'TVS', 'SMBJ12A', 'GND')
q1 = IC('input', 'Q1', 'AOD4185', 'AOD4185_C400894', lib('TO-252-3_L6.6-W6.1-P4.57-LS9.9-BR-CW'), 'C400894')
U(q1, 'reverse polarity', left=[E('2', 'VIN_F'), E('1', 'Q_GATE', R('100k', 'GND'))],
  right=[E('3', '+12V', caps('22u 100n'), ('dn', 'CP', '470u/25V', 'GND'))])
j9 = IC('input', 'J9', 'FAN 12V', None, 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical', 'C492401',
        two, std=('Connector_Generic:Conn_01x02', 0))
U(j9, 'fan', left=[E('1', '+12V'), E('2', 'GND')])

# ====================================================== main regulators


def tps(ref, out, rtop, rbot, title):
    # Vout = 0.6 V * (1 + rtop/rbot); EN divider starts at 1.21 V * (1 + 220k/47k) = 6.9 V
    u = IC('regulators', ref, 'TPS56637', 'TPS56637RPAR', lib('VQFN-HR-10_L3.0-W3.0_RPA'), 'C841386')
    U(u, title,
      left=[E(find(u, 'VIN'), '+12V', caps('22u*2 100n')),
            E(find(u, 'EN'), ref + '_EN', Rp('220k', '+12V'), Rp('47k', 'GND')),
            E(find(u, 'MODE|AGND|PGND'), 'GND')],
      right=[E(find(u, 'BOOT'), ref + '_SW', S('C', '100n')),
             E(find(u, 'SW'), out, ('tap', ref + '_SW'), S('L63', '3.3u'), caps('22u*4 100n')),
             E(find(u, 'FB'), ref + '_FB', Rp(rbot, 'GND'), Rp(rtop, out)),
             E(find(u, 'PG|NC'), 'NC')])


tps('U11', '+5V', '110k', '15k', '5.00 V 6 A (drives, CPU buck)')
tps('U12', 'VCC3V3_SYS', '68k', '15k', '3.32 V 6 A (system)')


def sy(ref, out, rtop, rbot, en_entry, title, extra=()):
    u = IC('regulators', ref, 'SY8089AAC', 'SY8089AAC', lib('SOT-23-5_L2.9-W1.6-P0.95-LS2.8-BL'), 'C5187495')
    fb = [Rp(rbot, 'GND'), Rp(rtop, out)] + list(extra)
    U(u, title, left=[E(find(u, 'IN'), 'VCC3V3_SYS', caps('10u')), en_entry(find(u, 'EN')),
                      E(find(u, 'GND'), 'GND')],
      right=[E(find(u, 'LX'), out, S('L42', '2.2u'), caps('22u 10u 100n')),
             E(find(u, 'FB'), ref + '_FB', fb)])


sy('U13', 'VCC0V6_DDR', '2k', '100k', lambda p: E(p, 'U13_EN', Rp('100k', 'VDD1V8_DDR'), Cp('100n')),
   'LPDDR4X VDDQ 0.6 V', Cp('100p', 'VCC0V6_DDR'))
sy('U14', 'SATA_1V0_RAW', '6.8k', '10k', lambda p: E(p, 'U14_EN', Rp('100k', 'VCC3V3_SYS'), Cp('100n')),
   '1.0 V for 88SE9215')
sy('U15', 'VDD_0V95', '3.6k', '6.2k', lambda p: E(p, 'ETH_SWR_EN', Rp('100k', 'GND')), '0.948 V for RTL8125BG')
u16 = IC('regulators', 'U16', 'AP2112K-1.8', None, SOT235, 'C176944',
         {'1': 'VIN', '2': 'GND', '3': 'EN', '4': 'NC', '5': 'VOUT'})
U(u16, 'LPDDR4X VDD1 1.8 V', left=[E('1', 'VCC3V3_SYS', caps('1u')), E('3', 'U16_EN', Rp('10k', 'VCC3V3_PMU')),
                                     E('2', 'GND')],
  right=[E('5', 'VDD1V8_DDR', caps('4.7u')), E('4', 'NC')])

# CPU buck (ROCK 3A p24, SYR827 fits the TCS4525 footprint)
u4 = IC('regulators', 'U4', 'SYR827', 'SYR827PKC', lib('WLCSP-20_L2.0-W1.6-P0.40-R5-C4-BL'), 'C111839')
U(u4, 'VDD_CPU buck',
  left=[E(find(u4, 'VIN'), '+5V', caps('22u*2')),
        E(find(u4, 'EN'), 'CPUBUCK_EN', Rp('51k', 'VCC3V3_PMU'), Cp('100n')),
        E(find(u4, 'VSEL'), 'PMIC_SLEEP'),
        E(find(u4, 'SCL'), 'I2C0_SCL'), E(find(u4, 'SDA'), 'I2C0_SDA'),
        E(find(u4, 'GND|AGND'), 'GND')],
  right=[E(find(u4, 'SW'), 'VDD_CPU', S('L42', '470n'), caps('100n 22u*4')),
         E(find(u4, 'VOUT'), 'VDD_CPU_COM', R('100', 'VDD_CPU'))])

# ====================================================== RK809 PMIC (ROCK 3A p23)
u3 = IC('pmic', 'U3', 'RK809-5', 'RK809-5', lib('QFN-68_L7.0-W7.0-P0.35-BL-EP5.5'), 'C2939628')
P = lambda n: str(n)


def buck(vcc, cin, sw, rail, out, fb, fbparts, fbnet):
    return [E(P(vcc), 'VCC3V3_SYS', caps(cin)), E(P(sw), rail, S('L42', '470n'), caps(out)),
            E(P(fb), fbnet, fbparts)]


U(u3, 'bucks',
  left=buck(11, '22u', 12, 'VDD_LOGIC', '22u*2 100n', 13, [Rp('100', 'VDD_LOGIC')], 'PMIC_FB1') +
  buck(10, '10u', 9, 'VDD_GPU', '22u*2 100n', 8, [Rp('100', 'VDD_GPU')], 'PMIC_FB2') +
  [E('69 47', 'GND')],
  right=buck(66, '10u', 65, 'VDD_NPU', '22u*2 100n', 64, [Rp('100', 'VDD_NPU')], 'PMIC_FB4') +
  [E('24', 'VCC3V3_SYS', caps('10u')), E('25', 'VCC_DDR', S('L42', '470n'), caps('22u 10u')),
   E('26', 'VCC_DDR'), E('27', 'PMIC_FB3', Rp('120k', 'GND'), Rp('47k', 'VCC_DDR')),
   E('54', 'VCC3V3_SYS', caps('10u')), E('53', 'VCC_1V8', S('L42', '470n'), caps('22u*2')),
   E('59', 'VCC_1V8')])
U(u3, 'LDOs and switches',
  left=[E('22', 'VCC3V3_SYS', caps('1u')), E('30', 'VCC3V3_SYS', caps('1u')), E('4', 'VCC3V3_SYS', caps('1u')),
        E('57', 'VCC3V3_SYS', caps('1u'))],
  right=[E('23', 'VDDA0V9_IMAGE', caps('1u')), E('21', 'VDDA_0V9', caps('1u')),
         E('20', 'VDDA0V9_PMU', caps('1u')), E('28', 'VCCIO_ACODEC', caps('4.7u')),
         E('29', 'VCCIO_SD', caps('1u')), E('31', 'VCC3V3_PMU', caps('1u')), E('3', 'VCCA_1V8', caps('1u')),
         E('5', 'VCCA1V8_PMU', caps('1u')), E('6', 'VCCA1V8_IMAGE', caps('1u')),
         E('58', 'VCC3V3_SD', caps('1u')), E('55', 'VCC_3V3', caps('10u'))])
U(u3, 'control',
  left=[E('46', 'PMIC_VREF', Cp('1u')), E('45', 'VCC3V3_SYS', caps('1u')),
        E('61', 'PMIC_VDC', Rp('100k', '+12V'), Rp('27k', 'GND'), Cp('100n')),
        E('2', 'I2C0_SDA', S('R', '22')), E('1', 'I2C0_SCL', S('R', '22')),
        E('50', 'PMIC_XIN', Cp('18p')), E('51', 'PMIC_XOUT', Cp('18p'))],
  right=[E('7', 'PMIC_INT_L'), E('49', 'PMIC_SLEEP'),
         E('67', 'RESETn', Rp('10k', 'VCC3V3_PMU'), Cp('100n')),
         E('52', 'PWRON', Cp('100n')), E('56 62 63', 'GND'), E('60 68', 'NC')])
U(u3, 'audio (unused, supplies only)',
  left=[E('33', '+5V', caps('10u')),
        E('36', 'PMIC_CPN', S('C', '2.2u')), E('38', 'PMIC_CPVDD', Cp('1u')),
        E('35', 'PMIC_CPVSS', Cp('2.2u')), E('48', 'PMIC_1V8D', Cp('1u')), E('44', 'PMIC_1V8A', Cp('1u'))],
  right=[E('37', 'PMIC_CPN'), E('14 15 16 17 18 19 32 34 39 40 41 42 43', 'NC')])
y2 = IC('pmic', 'Y2', '32.768kHz 12.5pF', None, 'Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm', 'C32346', two,
        std=('Device:Crystal', 0))
U(y2, 'RTC crystal', left=[E('1', 'PMIC_XIN')], right=[E('2', 'PMIC_XOUT')])

# ====================================================== SoC
u1 = IC('soc_power', 'U1', 'RK3568', 'RK3568', lib('BGA-636_L19.0-W19.0-P0.65-BL'), 'C2938930')


def pw(rx, net, cap=''):
    return E(find(u1, rx + r"(_\d+)?"), net, caps(cap))


U(u1, 'core power',
  left=[pw(r'VDD_CPU_\d+', 'VDD_CPU', '100n 4.7u 22u*3'), pw('VDD_CPU_COM', 'VDD_CPU_COM'),
        pw(r'VDD_LOGIC_\d+', 'VDD_LOGIC', '100n 4.7u 1u*2 22u*2 10u')],
  right=[pw(r'VDD_GPU_\d+', 'VDD_GPU', '100n 4.7u 22u*2 10u'), pw(r'VDD_NPU_\d+', 'VDD_NPU', '100n 22u*2 10u'),
         pw(r'DDRPHY_VDDQ_\d+', 'VCC_DDR', '100n*2 4.7u*2 10u'),
         pw(r'DDRPHY_VDDQL_\d+', 'VCC0V6_DDR', '100n*2 4.7u*3')])
U(u1, 'IO and PLL power',
  left=[pw('VCCIO1', 'VCC_3V3', '100n'), pw('VCCIO2', 'VCC_1V8', '100n'), pw('VCCIO3', 'VCCIO_SD', '100n'),
        pw('VCCIO4', 'VCC_1V8', '100n'), pw('VCCIO5', 'VCC_3V3', '100n'), pw('VCCIO6', 'VCC_1V8', '100n 1u'),
        pw('VCCIO7', 'VCC_3V3', '100n'), pw('PMUIO1', 'VCC3V3_PMU', '100n'), pw('PMUIO2', 'VCC3V3_PMU', '100n'),
        pw('PMU_VDD_LOGIC_0V9', 'VDDA0V9_PMU', '100n 1u'), pw('PMUPLL_AVDD_0V9', 'VDDA0V9_PMU', '100n 1u'),
        pw('PMUPLL_AVDD_1V8', 'VCCA1V8_PMU', '100n 1u'), pw('SYSPLL_AVDD_0V9', 'VDDA_0V9', '100n 1u'),
        pw('SYSPLL_AVDD_1V8', 'VCCA_1V8', '100n 1u'), pw('OTP_VCC18', 'VCC_1V8', '100n'),
        pw('SARADC_AVDD_1V8', 'VCCA_1V8', '100n')],
  right=[pw('USB3_AVDD_0V9', 'VDDA_0V9', '100n'), pw('USB3_AVDD_1V8', 'VCCA_1V8', '100n'),
         pw('USB3_AVDD_3V3', 'VCC_3V3', '100n'), pw('USB2_AVDD_0V9', 'VDDA_0V9', '100n'),
         pw('USB2_AVDD_1V8', 'VCCA_1V8', '100n'), pw('USB2_AVDD_3V3', 'VCC_3V3', '100n'),
         pw(r'MULTI_PHY_AVDD_0V9', 'VDDA_0V9', '100n 4.7u'), pw('MULTI_PHY_AVDD_1V8', 'VCCA_1V8', '100n 4.7u'),
         pw(r'PCIE30_AVDD_0V9_\d', 'VDDA_0V9', '100n 4.7u'), pw('PCIE30_AVDD_1V8', 'VCCA_1V8', '100n 4.7u'),
         pw('MIPI_CSI_RX_AVDD_0V9', 'VDDA0V9_IMAGE', '100n'), pw('MIPI_CSI_RX_AVDD_1V8', 'VCCA1V8_IMAGE', '100n'),
         pw(r'MIPI_DSI.*AVDD_0V9', 'VDDA0V9_IMAGE', '100n*2'), pw(r'MIPI_DSI.*AVDD_1V8', 'VCCA1V8_IMAGE', '100n*2'),
         pw('EDP_TX_AVDD_0V9', 'VDDA0V9_IMAGE', '100n 1u'), pw('EDP_TX_AVDD_1V8', 'VCCA1V8_IMAGE', '100n 1u'),
         pw(r'HDMI_TX_AVDD_0V9', 'VDDA0V9_IMAGE', '100n 4.7u'), pw('HDMI_TX_AVDD_1V8', 'VCCA1V8_IMAGE', '100n 4.7u')])
gnd = find(u1, r'VSS.*|AVSS.*|.*_AVSS|.*_AVSS_\d+|TVSS')
U(u1, 'ground', left=[E(gnd[:len(gnd) // 2], 'GND')], right=[E(gnd[len(gnd) // 2:], 'GND')])

# ---- DDR: map SoC pins and RAM pins through the LPDDR4 function in the SoC name
DDR = {}
for num, name in u1['names'].items():
    m = re.search(r'LPDDR4_(\w+)', name)
    if m and not m.group(1).startswith("ODT1"):   # NC on ROCK 3A
        DDR[m.group(1)] = num
u2 = IC('ram', 'U2', 'K4UBE3D4AB 4GB / K4U6E3S4AA 2GB', 'K4UBE3D4AB-MGCL',
        lib('FBGA-200_L14.5-W10.0_RS1G32LF4D2BDS-53BT'), 'C5827966')


def ram_sig(pin):
    """RAM pin name -> LPDDR4 signal name"""
    m = re.fullmatch(r'DQ(\d+)_([ab])', pin)
    if m and not m.group(1).startswith("ODT1"):   # NC on ROCK 3A
        return 'DQ%s_%s' % (m[1], m[2].upper())
    m = re.fullmatch(r'DMI(\d)_([ab])', pin)
    if m and not m.group(1).startswith("ODT1"):   # NC on ROCK 3A
        return 'DM%s_%s' % (m[1], m[2].upper())
    m = re.fullmatch(r'DQS(\d)_([tc])_([ab])', pin)
    if m and not m.group(1).startswith("ODT1"):   # NC on ROCK 3A
        return 'DQS%s%s_%s' % (m[1], 'P' if m[2] == 't' else 'N', m[3].upper())
    m = re.fullmatch(r'CA(\d)_([ab])', pin)
    if m and not m.group(1).startswith("ODT1"):   # NC on ROCK 3A
        return 'A%s_%s' % (m[1], m[2].upper())
    m = re.fullmatch(r'CK_([tc])_([ab])', pin)
    if m and not m.group(1).startswith("ODT1"):   # NC on ROCK 3A
        return 'CLK%s_%s' % ('P' if m[1] == 't' else 'N', m[2].upper())
    m = re.fullmatch(r'CKE(\d)_([ab])', pin)
    if m and not m.group(1).startswith("ODT1"):   # NC on ROCK 3A
        return 'CKE%s_%s' % (m[1], m[2].upper())
    m = re.fullmatch(r'CS(\d)_([ab])', pin)
    if m and not m.group(1).startswith("ODT1"):   # NC on ROCK 3A
        return 'CS%sn_%s' % (m[1], m[2].upper())
    m = re.fullmatch(r'ODT_CA_([ab]).*', pin)
    if m and not m.group(1).startswith("ODT1"):   # NC on ROCK 3A
        return 'ODT0_CA_%s' % m[1].upper()
    if pin == 'RESET_n':
        return 'RESETn'
    return None


def natural(s):
    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', s)]


ram_of = {}
for num, name in u2['names'].items():
    s = ram_sig(name)
    if s:
        assert s in DDR, (name, s)
        ram_of[s] = num
assert set(DDR) == set(ram_of), set(DDR) ^ set(ram_of)


def order(s):
    g = ['DQS', 'DQ', 'DM', 'A', 'CLK', 'CKE', 'CS', 'ODT', 'RESET']
    return (s[-1] if s != 'RESETn' else 'Z', [i for i, p in enumerate(g) if s.startswith(p)][0], natural(s))


def ddr_units(ic, table, group, title):
    sel = sorted([s for s in DDR if group(s)], key=order)
    h = (len(sel) + 1) // 2
    U(ic, title, left=[E(table[s], 'DDR_' + s) for s in sel[:h]], right=[E(table[s], 'DDR_' + s) for s in sel[h:]])


is_data = lambda ch: (lambda s: s.startswith(('DQ', 'DM')) and s.endswith(ch))
is_ca = lambda s: not s.startswith(('DQ', 'DM'))
u1['sheet_of'] = {}
for grp, title in ((is_data('A'), 'DDR channel A data'), (is_data('B'), 'DDR channel B data'),
                   (is_ca, 'DDR command and clock')):
    ddr_units(u1, DDR, grp, title)
    u1['units'][-1]['sheet'] = 'soc_ddr'
    ddr_units(u2, ram_of, grp, title.replace('DDR ', ''))
U(u1, 'DDR calibration', left=[E(find(u1, 'DDR_RZQ'), 'DDR_RZQ', Rp('120', 'VCC_DDR'))])
u1['units'][-1]['sheet'] = 'soc_ddr'

U(u2, 'supplies',
  left=[E(find(u2, 'VDD1'), 'VDD1V8_DDR', caps('10u*2 100n*6')),
        E(find(u2, 'VDD2'), 'VCC_DDR', caps('22u 10u*2 1u 100n*18')),
        E(find(u2, 'ZQ0'), 'RAM_ZQ0', Rp('240', 'VCC0V6_DDR')),
        E(find(u2, 'ZQ1'), 'RAM_ZQ1', Rp('240', 'VCC0V6_DDR'))],
  right=[E(find(u2, 'VDDQ'), 'VCC0V6_DDR', caps('22u 10u*2 1u 100n*16')),
         E(find(u2, 'VSS'), 'GND')])

# ---- SoC: clock, boot, PMU domain
NC_REST = 'NC'
U(u1, 'clock, reset, PMU IO',
  left=[E(['AF27'], 'X24_OUT', Rp('1M', 'X24_IN')), E(['AF28'], 'X24_IN'), E(['AH27'], 'RESETn', Cp('100n')),
        E(['AG26'], 'RESETn', S('R', '0')), E(['AG28'], 'PMIC_SLEEP'), E(['AA22'], 'PMIC_INT_L'),
        E(['AG25'], 'FLASH_VOL_SEL', Rp('10k', 'VCC3V3_PMU'))],
  right=[E(['AF24'], 'I2C0_SCL', Rp('2.2k', 'VCC3V3_PMU')), E(['AB21'], 'I2C0_SDA', Rp('2.2k', 'VCC3V3_PMU')),
         E(['AC20'], 'UART2_RX'), E(['AH24'], 'UART2_TX'), E(['AH26'], 'LED_STATUS')])
u1['units'][-1]['sheet'] = 'soc_io'
U(u1, 'eMMC, SARADC',
  left=[E(['A24'], 'EMMC_D0', Rp('10k', 'VCC_1V8')), E(['C21'], 'EMMC_D1'), E(['B24'], 'EMMC_D2'),
        E(['D21'], 'EMMC_D3'), E(['A25'], 'EMMC_D4'), E(['E21'], 'EMMC_D5'), E(['E22'], 'EMMC_D6'),
        E(['B25'], 'EMMC_D7'), E(['B22'], 'EMMC_CMD', Rp('10k', 'VCC_1V8')),
        E(['A23'], 'EMMC_CLK', S('R', '22')), E(['A26'], 'EMMC_DS')],
  right=[E(['B27'], 'ADC_RECOVERY', Rp('10k', 'VCCA_1V8'), Cp('1n')),
         E(['C26'], 'ADC_HWID', Rp('10k', 'VCCA_1V8')),
         E(['E23'], 'ADC_BOMID', Rp('100k', 'VCCA_1V8'), Rp('100k', 'GND'))])
u1['units'][-1]['sheet'] = 'soc_io'
U(u1, 'PCIe, USB',
  left=[E(find(u1, 'PCIE30_TX0P'), 'PCIE_SATA_TXP', S('C', '100n')),
        E(find(u1, 'PCIE30_TX0N'), 'PCIE_SATA_TXN', S('C', '100n')),
        E(find(u1, 'PCIE30_RX0P'), 'PCIE_SATA_RXP'), E(find(u1, 'PCIE30_RX0N'), 'PCIE_SATA_RXN'),
        E(find(u1, 'PCIE30_REFCLKP_IN'), 'CLK_SOC_P'), E(find(u1, 'PCIE30_REFCLKN_IN'), 'CLK_SOC_N'),
        E(find(u1, 'PCIE30_RESREF'), 'PCIE30_RESREF', Rp('200', 'GND')),
        E(['AD6'], 'SATA_PERSTn', S('R', '22')), E(['AF6'], 'SATA_WAKEn', Rp('4.7k', 'VCC_3V3'))],
  right=[E(find(u1, r'PCIE20_TXP.*'), 'PCIE_ETH_TXP', S('C', '100n')),
         E(find(u1, r'PCIE20_TXN.*'), 'PCIE_ETH_TXN', S('C', '100n')),
         E(find(u1, r'PCIE20_RXP.*'), 'PCIE_ETH_RXP'), E(find(u1, r'PCIE20_RXN.*'), 'PCIE_ETH_RXN'),
         E(find(u1, 'PCIE20_REFCLKP'), 'CLK_ETH_P'), E(find(u1, 'PCIE20_REFCLKN'), 'CLK_ETH_N'),
         E(['AD1'], 'ETH_PERSTn'), E(['AG6'], 'ETH_CLKREQn', Rp('10k', 'VCC_3V3')),
         E(['AD7'], 'ETH_WAKEn', Rp('10k', 'VCC_3V3')),
         E(find(u1, 'USB3_OTG0_DP'), 'USB_DP'), E(find(u1, 'USB3_OTG0_DM'), 'USB_DM'),
         E(find(u1, 'USB3_OTG0_VBUSDET'), 'USB_VBUSDET', Rp('10k', 'USB_VBUS'), Rp('18k', 'GND'))])
u1['units'][-1]['sheet'] = 'soc_io'
U(u1, 'misc', left=[E(find(u1, 'HDMI_TX_REXT'), 'HDMI_REXT', Rp('1.62k', 'GND'))])
u1['units'][-1]['sheet'] = 'soc_io'

y1 = IC('soc_io', 'Y1', '24MHz 12pF', 'X322524MOB4SI', XTAL_FP, 'C70590', std=XTAL)
U(y1, '24 MHz', left=[E('1', 'X24_X1', Cp('18p'), Rp('22', 'X24_OUT')), E('2 4', 'GND')],
  right=[E('3', 'X24_IN', caps('18p'))])

# ====================================================== eMMC, USB, console, buttons
u5 = IC('boot', 'U5', 'KLM8G1GETF 8GB', 'KLM8G1GETF-B041', lib('FBGA-153_L13.0-W11.5-P0.50_KLMAG1JETD-B041'), 'C499918')
U(u5, 'eMMC',
  left=[E(find(u5, 'DAT%d' % i), 'EMMC_D%d' % i) for i in range(8)] +
  [E(find(u5, 'CMD'), 'EMMC_CMD'), E(find(u5, 'CLK'), 'EMMC_CLK'), E(find(u5, 'DataStrobe'), 'EMMC_DS'),
   E(find(u5, 'RSTN'), 'EMMC_RSTN', Rp('10k', 'VCC_1V8'))],
  right=[E(find(u5, 'VCC|VDDF'), 'VCC_3V3', caps('10u 100n*3')), E(find(u5, 'VCCQ'), 'VCC_1V8', caps('4.7u 100n*3')),
         E(find(u5, 'VDDI'), 'EMMC_VDDI', Cp('1u')), E(find(u5, 'VSS'), 'GND')])
j7 = IC('boot', 'J7', 'USB-C (flashing)', 'TYPE-C-31-M-12', lib('USB-C_SMD-TYPE-C-31-M-12_1'), 'C165948')
U(j7, 'USB device port',
  left=[E(find(j7, 'GND|EH'), 'GND')],
  right=[E(find(j7, 'VBUS'), 'USB_VBUS', caps('1u')), E(find(j7, 'CC1'), 'USB_CC1', Rp('5.1k', 'GND')),
         E(find(j7, 'CC2'), 'USB_CC2', Rp('5.1k', 'GND')), E(find(j7, 'DP[12]'), 'USB_DP'),
         E(find(j7, 'DN[12]'), 'USB_DM'), E(find(j7, 'SBU[12]'), 'NC')])
j8 = IC('boot', 'J8', 'UART 1.5Mbaud', None, 'Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical',
        'C2937625', {'1': 'GND', '2': 'TX', '3': 'RX'}, std=('Connector_Generic:Conn_01x03', 180))  # GND pin at the bottom
U(j8, 'debug console', right=[E('1', 'GND'), E('2', 'UART2_TX'), E('3', 'UART2_RX')])


def button(ref, name, net, r='22'):
    b = IC('boot', ref, name, None, BTN_FP, 'C2837531', two, std=('Switch:SW_Push', 0))
    U(b, name, left=[E('1', net, S('R', r))], right=[E('2', 'GND')])


button('SW1', 'POWER', 'PWRON')
button('SW2', 'RESET', 'RESETn')
button('SW3', 'RECOVERY', 'ADC_RECOVERY')
button('SW4', 'MASKROM', 'EMMC_CLK')
LED = ('LED_SMD:LED_0603_1608Metric', 'C2286')          # KT-0603R red, JLC basic
for ref, col in (('D2', 'PWR'), ('D3', 'STATUS')):
    # anode on the left: LED rotated 180
    d = IC('boot', ref, col, None, LED[0], LED[1], {'1': 'K', '2': 'A'}, std=('Device:LED', 180))
    if ref == 'D2':
        U(d, col + ' LED', left=[E('2', 'VCC_3V3')], right=[E('1', 'GND', S('R', '1k'))])
    else:
        U(d, col + ' LED', left=[E('2', 'LED_STATUS', S('R', '1k'))], right=[E('1', 'GND')])

# ====================================================== PCIe clock (ROCK 3A p21)
u10 = IC('sata', 'U10', 'PI6C557-03', 'PI6C557-03BLE', lib('TSSOP-16_L5.0-W4.4-P0.65-LS6.4-BL'), 'C150743')


def clk(pin, net):
    return E(find(u10, pin), net, S('R', '33'), R('49.9', 'GND'))


U(u10, 'PCIe 100 MHz clock',
  left=[E(find(u10, 'S0'), 'CLK_S0', Rp('10k', 'VCC3V3_CLK')), E(find(u10, 'S1'), 'CLK_S1', Rp('10k', 'GND')),
        E(find(u10, 'SS0'), 'CLK_SS0', Rp('10k', 'GND')), E(find(u10, 'SS1'), 'CLK_SS1', Rp('10k', 'GND')),
        E(find(u10, 'OE'), 'CLK_OE', Rp('10k', 'VCC3V3_CLK')), E(find(u10, 'IREF'), 'CLK_IREF', Rp('470', 'GND')),
        E(find(u10, 'X1/CLK'), 'CLK_X1', Cp('18p')), E(find(u10, 'X2'), 'CLK_X2', S('R', '22'))],
  right=[E(find(u10, 'VDDX'), 'VCC3V3_CLK', caps('1u 100n')),
         E(find(u10, 'VDDA'), 'CLK_VDDA', Cp('1u'), Cp('100n'), Cp('4.7u'), Rp('2.2', 'VCC3V3_CLK')),
         clk('CLK0', 'CLK_SATA_P'), clk(r'~\{CLK0\}', 'CLK_SATA_N'),
         clk('CLK1', 'CLK_SOC_P'), clk(r'~\{CLK1\}', 'CLK_SOC_N'),
         E(find(u10, 'GNDX|GNDA'), 'GND')])
BEAD = ('120R 2A', 'Inductor_SMD:L_0603_1608Metric', 'C14709', ('Device:FerriteBead', 90))   # BLM18PG121SN1D, basic
fb0 = IC('sata', 'FB1', BEAD[0], None, BEAD[1], BEAD[2], two, std=BEAD[3])
U(fb0, 'clock supply bead', left=[E('1', 'VCC_3V3')], right=[E('2', 'VCC3V3_CLK', caps('10u'))])
# 25 MHz crystals: X322525MOB4SI, 12 pF load, JLC basic; 18 pF caps (9 pF + ~3 pF stray)
XT25 = ('25MHz 12pF', 'X322525MOB4SI', XTAL_FP, 'C9006')
y3 = IC('sata', 'Y3', XT25[0], 'X322525MSB4SI', XT25[2], XT25[3], std=XTAL)
U(y3, 'clock crystal', left=[E('1', 'CLK_X1'), E('2 4', 'GND')], right=[E('3', 'CLK_X2R', caps('18p'))])
# the 22R sits between pin X2 and the crystal
u10['units'][0]['left'][-1] = E(find(u10, 'X2'), 'CLK_X2R', S('R', '22'))

# ====================================================== SATA controller (Marvell Fig 4-1)
u7 = IC('sata', 'U7', '88SE9215', '88SE9215A1-NAA2C000', lib('QFN-76_L9.0-W9.0-P0.40-TL-EP4.9'), 'C713244')
VAA = [('5', 'SATA_VAA2_3'), ('11', 'SATA_VAA2_2'), ('26', 'SATA_VAA2_1'), ('32', 'SATA_VAA2_0'),
       ('39', 'SATA_VAA1'), ('53', 'SATA_AVDD0')]
U(u7, 'power',
  left=[E('1 19 23 36 44 62 71', 'SATA_1V0', caps('2.2u 100n*2 10n*6')),
        E('16 68', 'VCC_3V3', caps('100n*4')),
        E('8 29 45 56 77', 'GND'), E('22', 'SATA_TESTMODE', Rp('10k', 'GND')),
        E('42', 'SATA_ISET', Rp('6.04k', 'GND'))],
  right=[E(p, n, caps('2.2u 100n 10n 1n')) for p, n in VAA])
beads = [('FB2', 'SATA_1V0_RAW', 'SATA_1V0')] + [('FB%d' % (i + 3), 'VCC_1V8', n) for i, (p, n) in enumerate(VAA)]
for ref, a, b in beads:
    f = IC('sata', ref, BEAD[0], None, BEAD[1], BEAD[2], two, std=BEAD[3])
    U(f, b, left=[E('1', a)], right=[E('2', b)])


def sata_port(n):
    return ['SATA%d_TXP' % n, 'SATA%d_TXN' % n, 'SATA%d_RXP' % n, 'SATA%d_RXN' % n]


ports = {0: ('34', '33', '30', '31'), 1: ('28', '27', '24', '25'), 2: ('13', '12', '9', '10'), 3: ('7', '6', '3', '4')}
U(u7, 'SATA pairs',
  left=[E(ports[p][i], sata_port(p)[i], S('C', '10n')) for p in (0, 1) for i in range(4)],
  right=[E(ports[p][i], sata_port(p)[i], S('C', '10n')) for p in (2, 3) for i in range(4)])
U(u7, 'PCIe, SPI, clock, LEDs',
  left=[E('55', 'PCIE_SATA_TXP'), E('54', 'PCIE_SATA_TXN'), E('52', 'PCIE_SATA_RXP', S('C', '100n')),
        E('51', 'PCIE_SATA_RXN', S('C', '100n')), E('58', 'CLK_SATA_P'), E('59', 'CLK_SATA_N'),
        E('61', 'SATA_PERSTn'), E('60', 'SATA_WAKEn'),
        E('40', 'SATA_XI', Cp('18p')), E('41', 'SATA_XO', Cp('18p'))],
  right=[E('14', 'SATA_SPI_CS'), E('17', 'SATA_SPI_CLK'), E('15', 'SATA_SPI_MISO'), E('2', 'SATA_SPI_MOSI'),
         E('69', 'SATA_LED0'), E('70', 'SATA_LED1'), E('18', 'SATA_LED2'), E('20', 'SATA_LED3'),
         E('21 35 37 38 43 46 47 48 49 50 57 63 64 65 66 67 72 73 74 75 76', 'NC')])
u8 = IC('sata', 'U8', 'W25X40CL', 'W25X40CLSNIGT', lib('SOIC-8_L5.0-W4.0-P1.27-LS6.0-BL'), 'C113674')
U(u8, '9215 option ROM', left=[E('1', 'SATA_SPI_CS'), E('6', 'SATA_SPI_CLK'), E('5', 'SATA_SPI_MOSI'),
                                  E('2', 'SATA_SPI_MISO')],
  right=[E('8 3 7', 'VCC_3V3', caps('100n')), E('4', 'GND')])
y4 = IC('sata', 'Y4', XT25[0], 'X322525MSB4SI', XT25[2], XT25[3], std=XTAL)
U(y4, '9215 crystal', left=[E('1', 'SATA_XI'), E('2 4', 'GND')], right=[E('3', 'SATA_XO')])
for i in range(4):
    d = IC('sata', 'D%d' % (4 + i), 'SATA%d' % i, None, LED[0], LED[1], {'1': 'K', '2': 'A'}, std=('Device:LED', 180))
    U(d, 'drive %d activity' % i, left=[E('2', 'VCC_3V3')], right=[E('1', 'SATA_LED%d' % i, S('R', '100'))])

# ====================================================== drive receptacles
# pads: S1-S7 signal, 1-15 = power P1-P15, 23/24 = mounting lugs
SN = {k: ('P' + k if k.isdigit() and int(k) < 16 else 'MP' if k in ('23', '24') else k)
      for k in ['S%d' % i for i in range(1, 8)] + [str(i) for i in range(1, 16)] + ['23', '24']}
for i in range(4):
    j = IC('drives', 'J%d' % (3 + i), 'SATA drive %d' % i, None, SATA_FP, 'C7498164', SN)
    U(j, 'bay %d' % i,
      left=[E('S2', 'SATA%d_TXP_C' % i), E('S3', 'SATA%d_TXN_C' % i), E('S6', 'SATA%d_RXP_C' % i),
            E('S5', 'SATA%d_RXN_C' % i),
            E('S1 S4 S7 4 5 6 10 11 12 23 24', 'GND')],
      right=[E('7 8 9', '+5V', caps('22u 100n')), E('13 14 15', '+12V', caps('22u 100n')),
             E('1 2 3', 'NC')])

# the series capacitors on U7 lead to the connector nets
for e in u7['units'][1]['left'] + u7['units'][1]['right']:
    e['net'] += '_C'

# ====================================================== 2.5 GbE
u9 = IC('network', 'U9', 'RTL8125BG', 'RTL8125BG-CG', lib('TQFN-48_L6.0-W6.0-P0.40-BL-EP4.5'), 'C3013605')
U(u9, 'PCIe, clock, LEDs',
  left=[E('41', 'PCIE_ETH_TXP'), E('42', 'PCIE_ETH_TXN'), E('38', 'PCIE_ETH_RXP', S('C', '100n')),
        E('39', 'PCIE_ETH_RXN', S('C', '100n')), E('44', 'CLK_ETH_P'), E('45', 'CLK_ETH_N'),
        E('36', 'ETH_PERSTn'), E('48', 'ETH_CLKREQn'), E('2', 'ETH_WAKEn'),
        E('10', 'ETH_XI', Cp('18p')), E('9', 'ETH_XO', Cp('18p')),
        E('12', 'ETH_RSET', Rp('2.49k', 'GND')), E('1', 'ETH_ISOLATEB', Rp('1k', 'VCC_3V3'), Rp('15k', 'GND')),
        E('6', 'ETH_SWR_EN'), E('3', 'ETH_GPI', Rp('10k', 'GND'))],
  right=[E('13', 'MDI0_P'), E('14', 'MDI0_N'), E('17', 'MDI1_P'), E('18', 'MDI1_N'),
         E('20', 'MDI2_P'), E('21', 'MDI2_N'), E('23', 'MDI3_P'), E('24', 'MDI3_N'),
         E('30', 'ETH_LED0'), E('27', 'ETH_LED1'), E('4 5 7 25 26 31 32 35', 'NC')])
U(u9, 'power',
  left=[E('15 19 33 34 29 46 43', 'VCC_3V3', caps('10u 4.7u 100n*7'))],
  right=[E('11 16 22 8 28 47 37', 'VDD_0V95', caps('22u 1u 100n*7')), E('40 49', 'GND')])
j2 = IC('network', 'J2', '2.5G RJ45 with magnetics', 'DGUK111Q340AB2A1D2', lib('RJ45-TH_DGUK111Q340AB2A1D2-2.5G'),
        'C19725125')
U(j2, 'RJ45',
  left=[E('1', 'MDI0_P'), E('2', 'MDI0_N'), E('3', 'MDI1_P'), E('4', 'MDI1_N'),
        E('7', 'MDI2_P'), E('8', 'MDI2_N'), E('9', 'MDI3_P'), E('10', 'MDI3_N'),
        E('5', 'ETH_CT1', Cp('100n')), E('6', 'ETH_CT2', Cp('100n'))],
  right=[E('11', 'VCC_3V3', ), E('12', 'ETH_LED0', S('R', '470')), E('13', 'VCC_3V3'),
         E('14', 'ETH_LED1', S('R', '470')), E('15 16', 'CHASSIS', Cp('1n'), Rp('1M', 'GND'))])
y5 = IC('network', 'Y5', XT25[0], 'X322525MSB4SI', XT25[2], XT25[3], std=XTAL)
U(y5, 'PHY crystal', left=[E('1', 'ETH_XI'), E('2 4', 'GND')], right=[E('3', 'ETH_XO')])

# every pin not mentioned above is left open, in extra units
for ic in ICS:
    used = [p for u in ic['units'] for e in u['left'] + u['right'] for p in e['pins']]
    dup = {p for p in used if used.count(p) > 1}
    assert not dup, (ic['ref'], dup)
    missing = set(used) - set(ic['names'])
    assert not missing, (ic['ref'], missing)
    rest = sorted(set(ic['names']) - set(used), key=natural)
    for k in range(0, len(rest), 120):
        chunk = rest[k:k + 120]
        U(ic, 'unused %d' % (k // 120 + 1), left=[E([p], 'NC') for p in chunk[:60]],
          right=[E([p], 'NC') for p in chunk[60:]])
        if ic['ref'] == 'U1':
            ic['units'][-1]['sheet'] = 'soc_unused'

POWER = ['GND', '+12V', '+5V', 'VCC3V3_SYS', 'VCC_3V3', 'VCC3V3_PMU', 'VCC_1V8', 'VCCA_1V8', 'VCCA1V8_PMU',
         'VCCA1V8_IMAGE', 'VDDA_0V9', 'VDDA0V9_PMU', 'VDDA0V9_IMAGE', 'VDD_CPU', 'VDD_LOGIC', 'VDD_GPU',
         'VDD_NPU', 'VCC_DDR', 'VCC0V6_DDR', 'VDD1V8_DDR', 'VDD_0V95', 'SATA_1V0', 'SATA_1V0_RAW', 'VCCIO_SD',
         'VCCIO_ACODEC', 'VCC3V3_SD', 'VCC3V3_CLK', 'USB_VBUS']
SHEETS = ['input', 'regulators', 'pmic', 'soc_power', 'soc_ddr', 'ram', 'soc_io', 'soc_unused', 'boot', 'sata',
          'drives', 'network']
