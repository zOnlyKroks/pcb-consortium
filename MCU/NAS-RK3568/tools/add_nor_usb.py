"""Adds the SPI NOR (behind a jumper) and the USB-A 3.0 host port to the hand-tidied sheets.

usage: python add_nor_usb.py <project dir> <tmp dir>
Edits boot.kicad_sch (new block to the right of the existing drawing), soc_unused.kicad_sch (the ten SoC balls lose
their no-connect flag and get a global label), lib/NASG.kicad_sym and lib/NAS.pretty. Does not regenerate anything.
Run once: it refuses a project that already has U17.

NOR: W25Q128JWSIQ, 1.8 V (the FSPI balls are in VCCIO2 = VCC_1V8). FSPI_D2 is the eMMC reset ball (F20), so the NOR
runs 1/2-bit: D0, D1, CLK, CS0; WP# and HOLD# pulled up. JP1 sits in the chip select: fitted = BootROM sees the NOR
(first in the boot order), open = CS# held high by its pull-up, NOR invisible, boot as before (eMMC, then USB).
USB-A 3.0: USB3_HOST1 (USB2 on P24/P25, SuperSpeed on MULTI_PHY1, free because SATA goes through the 88SE9215).
AC caps on the host's SSTX pair only (the device has its own). VBUS from +5V through AP2171 (1 A limit, always on).
"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design as D  # noqa: E402
import gen_sch as G  # noqa: E402
import parts  # noqa: E402
import stdlib  # noqa: E402

PROJ = sys.argv[1]
TMP = sys.argv[2]
EE = sys.argv[3] if len(sys.argv) > 3 else None      # easyeda2kicad output with the USB-A footprint + 3D model
GG = G.G
X0 = 270.0                       # new block starts right of the existing boot drawing (wires end at x 240)


CRLF = {}


def rd(n):
    """text with LF line ends; wr() puts back the file's own line ends (KiCad on Windows saves CRLF)"""
    s = open(os.path.join(PROJ, n), encoding='utf-8', newline='').read()
    CRLF[n] = '\r\n' in s
    return s.replace('\r\n', '\n')


def wr(n, s):
    open(os.path.join(PROJ, n), 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if CRLF.get(n) else s)


boot, unused = rd('boot.kicad_sch'), rd('soc_unused.kicad_sch')
assert '(reference "U17")' not in boot, 'already added'

# ---- reference numbers continue after the highest one in the sheets
for fn in os.listdir(PROJ):
    if fn.endswith('.kicad_sch'):
        for r in re.findall(r'\(reference "([A-Z]+)(\d+)"\)', rd(fn)):
            G.REFS[r[0]] = max(G.REFS.get(r[0], 0), int(r[1]))
G.FLAGGED.update(D.POWER)                       # every rail already has its PWR_FLAG
D.ICS.clear()

E, S, Rp, caps = D.E, D.S, D.Rp, D.caps
two = {'1': '1', '2': '2'}

nor = D.IC('boot', G.new_ref('U'), 'W25Q128JWSIQ 16MB 1.8V', None, 'Package_SO:SOIC-8_5.3x5.3mm_P1.27mm',
           'C7150045', {'1': 'CS#', '2': 'DO(IO1)', '3': 'WP#(IO2)', '4': 'GND', '5': 'DI(IO0)', '6': 'CLK',
                        '7': 'HOLD#(IO3)', '8': 'VCC'})
D.U(nor, 'SPI NOR, boot loader (x1/x2: FSPI_D2 is EMMC_RSTn)',
    left=[E('6', 'FSPI_CLK', S('R', '22')), E('5', 'FSPI_D0'), E('2', 'FSPI_D1'),
          E('1', 'NOR_CS', Rp('10k', 'VCC_1V8'))],
    right=[E('8', 'VCC_1V8', caps('100n')), E('3', 'VCC_1V8', S('R', '10k')), E('7', 'VCC_1V8', S('R', '10k')),
           E('4', 'GND')])
jp = D.IC('boot', 'JP%d' % (G.REFS.get('JP', 0) + 1), 'NOR_EN', None,
          'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical', 'C492401', two,
          std=('Jumper:Jumper_2_Open', 0))
D.U(jp, 'fitted = boot from NOR, open = NOR off', left=[E('1', 'FSPI_CS0n')], right=[E('2', 'NOR_CS')])

sw = D.IC('boot', G.new_ref('U'), 'AP2171WG-7', None, D.SOT235, 'C110466',
          {'1': 'OUT', '2': 'GND', '3': 'FLG#', '4': 'EN', '5': 'IN'})
D.U(sw, 'USB-A VBUS switch, 1 A, always on',
    left=[E('5 4', '+5V', caps('10u 100n'))],
    right=[E('1', 'USB_A_VBUS', caps('10u')), E('3', 'NC'), E('2', 'GND')])

ja = D.IC('boot', 'J%d' % (G.REFS['J'] + 1), 'USB-A 3.0 (stick)', None, 'NAS:USB-TH_USB3.0-A', 'C7501850',
          {'1': 'VBUS', '2': 'D-', '3': 'D+', '4': 'GND', '5': 'SSRX-', '6': 'SSRX+', '7': 'GND_DRAIN',
           '8': 'SSTX-', '9': 'SSTX+', '10': 'SHIELD'})
D.U(ja, 'USB 3.0 host port (HC-USB3.0-L168-WP)',
    left=[E('1', 'USB_A_VBUS', caps('22u*2 100n')), E('3', 'USB_HOST_DP'), E('2', 'USB_HOST_DM'),
          E('9', 'USB3_SSTXP_C'), E('8', 'USB3_SSTXN_C'), E('6', 'USB3_SSRXP'), E('5', 'USB3_SSRXN'),
          E('4 7 10', 'GND')])

# TPD4E05U06 is flow-through: the NC pad opposite each line carries the same net, so the trace can run across both
esd3 = D.IC('boot', G.new_ref('U'), 'TPD4E05U06DQAR', None, 'Package_SON:USON-10_2.5x1.0mm_P0.5mm', 'C138714',
            {'1': 'D1+', '2': 'D1-', '3': 'GND', '4': 'D2+', '5': 'D2-', '6': 'NC6', '7': 'NC7', '8': 'GND',
             '9': 'NC9', '10': 'NC10'})
D.U(esd3, 'ESD, SuperSpeed (at the connector)',
    left=[E('1 10', 'USB3_SSTXP_C'), E('2 9', 'USB3_SSTXN_C'), E('4 7', 'USB3_SSRXP'), E('5 6', 'USB3_SSRXN')],
    right=[E('3 8', 'GND')])
esd2 = D.IC('boot', G.new_ref('U'), 'SRV05-4', None, 'Package_TO_SOT_SMD:SOT-23-6', 'C7420376',
            {'1': 'IO1', '2': 'GND', '3': 'IO2', '4': 'IO3', '5': 'VCC', '6': 'IO4'})
D.U(esd2, 'ESD, USB 2.0 + VBUS (at the connector)',
    left=[E('1', 'USB_HOST_DP'), E('3', 'USB_HOST_DM'), E('5', 'USB_A_VBUS')],
    right=[E('4', 'NC'), E('6', 'NC'), E('2', 'GND')])

# SuperSpeed TX coupling caps, drawn as parts of their own
pos = stdlib.place('Device:C', 90)
lpin = min(pos, key=lambda p: pos[p][0])
rpin = '2' if lpin == '1' else '1'
acs = []
for pol in ('P', 'N'):
    c = D.IC('boot', G.new_ref('C'), '100n', None, 'Capacitor_SMD:C_0402_1005Metric', parts.C0402['100n'], two,
             std=('Device:C', 90))
    D.U(c, 'USB3 TX coupling', left=[E(lpin, 'USB3_SSTX%s' % pol)], right=[E(rpin, 'USB3_SSTX%s_C' % pol)])
    acs.append(c)

# ---- draw into the boot sheet
path = re.search(r'\(path "(/[^"]+)"', boot).group(1)
sh = G.Sheet('boot_nor_usb')
sh.path = path
sh.text('SPI NOR boot flash + USB-A 3.0 host port (added 2026-12-14)', (X0, 8 * GG), 2.5)
cols = [[nor, jp, sw], [ja, esd3, esd2] + acs]
x = X0
xmax = 0
for col in cols:
    lw = max(G.unit_size(ic['units'][0])[0] for ic in col)
    rw = max(G.unit_size(ic['units'][0])[1] for ic in col)
    cx = round((x + lw + G.HALF) / GG) * GG
    y = 12 * GG
    for ic in col:
        u = ic['units'][0]
        G.draw_unit(sh, ic, 1, u, cx, y)
        if not ic.get('std'):
            sh.libs['NASG:' + ic['ref']] = G.ic_symbol(ic)
        y += (G.unit_size(u)[2] + 9) * GG
    x = cx + G.HALF + rw + 10
    xmax = x

libs_block = boot[boot.index('(lib_symbols'):]
have = set(re.findall(r'\n\t\t\(symbol "([^"]+)"', libs_block[:libs_block.index('\n\t)')]))
add_libs = [t for k, t in sh.libs.items() if k not in have]
i = boot.index('(lib_symbols') + len('(lib_symbols')
boot = boot[:i] + '\n' + '\n'.join(add_libs) + boot[i:]
j = boot.rstrip().rindex(')')
boot = boot[:j] + '\n'.join(sh.items) + '\n' + boot[j:]
W, H = map(float, re.search(r'\(paper "User" ([\d.]+) ([\d.]+)\)', boot).groups())
boot = boot.replace('(paper "User" %s %s)' % (G.f(W), G.f(H)), '(paper "User" %s %s)' % (G.f(max(W, xmax + 60)), G.f(H)), 1)
wr('boot.kicad_sch', boot)

# ---- SoC balls on the unused sheet: no-connect flag -> short wire + global label
SOC = {'A22': 'FSPI_CLK', 'C24': 'FSPI_D0', 'D23': 'FSPI_D1', 'C23': 'FSPI_CS0n',
       'P24': 'USB_HOST_DP', 'P25': 'USB_HOST_DM', 'V28': 'USB3_SSTXP', 'V27': 'USB3_SSTXN',
       'U28': 'USB3_SSRXP', 'U27': 'USB3_SSRXN'}
lib_u1 = unused[unused.index('(symbol "NASG:U1"'):]
placed = {int(m.group(4)): (float(m.group(1)), float(m.group(2)), int(m.group(3)))
          for m in re.finditer(r'\n\t\(symbol\n\t\t\(lib_id "NASG:U1"\)\n\t\t\(at ([-\d.]+) ([-\d.]+) (\d+)\)'
                               r'(?:(?!\n\t\(symbol\n).)*?\(unit (\d+)\)', unused, re.S)}
su = G.Sheet('soc_unused_nor_usb')
for ball, net in SOC.items():
    m = re.search(r'\(symbol "U1_(\d+)_1"(?:(?!\(symbol "U1_).)*?\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)'
                  r'(?:(?!\(pin ).)*?\(number "%s"' % ball, lib_u1, re.S)
    unit, px, py, ang = int(m.group(1)), float(m.group(2)), float(m.group(3)), int(m.group(4))
    sx, sy, sang = placed[unit]
    assert sang == 0
    p = (sx + px, sy - py)
    left = ang == 0                       # pin pointing right into the body sits on the left side
    nc = [b for b in re.finditer(r'\n\t\(no_connect\n\t\t\(at ([-\d.]+) ([-\d.]+)\)\n\t\t\(uuid "[^"]+"\)\n\t\)',
                                 unused) if abs(float(b.group(1)) - p[0]) < 1e-3 and abs(float(b.group(2)) - p[1]) < 1e-3]
    assert len(nc) == 1, (ball, p, len(nc))
    unused = unused[:nc[0].start()] + unused[nc[0].end():]
    end = (p[0] + (-1 if left else 1) * 2 * GG, p[1])
    su.wire(p, end)
    su.label(net, end, left)
    G.node(net, 'U1', ball)
j = unused.rstrip().rindex(')')
unused = unused[:j] + '\n'.join(su.items) + '\n' + unused[j:]
wr('soc_unused.kicad_sch', unused)

# ---- project symbol library and footprint
lib = rd('lib/NASG.kicad_sym')
j = lib.rstrip().rindex(')')
lib = lib[:j] + '\n'.join(t.replace('(symbol "NASG:', '(symbol "', 1) for k, t in sh.libs.items()
                          if k.startswith('NASG:')) + '\n' + lib[j:]
wr('lib/NASG.kicad_sym', lib)
if EE:
    fp = open(os.path.join(EE, 'NAS.pretty', 'USB-TH_USB3.0-A.kicad_mod'), encoding='utf-8').read()
    fp = re.sub(r'\(model "[^"]*/(USB-TH_USB3\.0-A\.wrl)"', r'(model "${KIPRJMOD}/lib/NAS.3dshapes/\1"', fp)
    wr('lib/NAS.pretty/USB-TH_USB3.0-A.kicad_mod', fp)
    for ext in ('wrl', 'step'):
        shutil.copy(os.path.join(EE, 'NAS.3dshapes', 'USB-TH_USB3.0-A.' + ext),
                    os.path.join(PROJ, 'lib', 'NAS.3dshapes'))

print('added', [ic['ref'] for ic in D.ICS], 'passives', {k: v for k, v in G.REFS.items()})
G.ROOT = PROJ
G.check(TMP)
