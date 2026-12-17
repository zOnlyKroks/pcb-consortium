"""Adds a simple HDMI output (RK3568 HDMI 2.0 TX) on a new sheet, hdmi.kicad_sch.

usage: python add_hdmi.py <project dir> <tmp dir>
Writes hdmi.kicad_sch, adds its sheet block to the root sheet, swaps the no-connect flags of the eleven HDMI balls
on soc_unused.kicad_sch for short wires + global labels, and appends the two ESD box symbols to lib/NASG.kicad_sym.
Does not regenerate anything. Run once: it refuses a project that already has hdmi.kicad_sch.

Circuit after the Radxa ROCK 3A V1.31 schematic, page 19 (HDMI 2.0 TX):
- TMDS pairs straight from the balls to the connector, low-capacitance flow-through ESD at the connector
  (TPD4E05U06, the part the USB-A port already uses, in place of ROCK 3A's ESD5344D). No series parts, no AC caps.
- HPD: connector -> 100k to GND -> 1k series -> HDMI_TX_HPDIN (R113/R114 on ROCK 3A).
- +5V to the connector through a B5819WS (no back-feed from the display), 1u at the pin (D20/C251).
- DDC: HDMITX_SCL/SDA are GPIO4_C7/D0 in VCCIO7 = VCC_3V3 here (as on ROCK 3A, whose UM3204H runs VCCA at 3.3 V).
  ROCK 3A's UM3204H (CSP-12) is replaced by the plain two-MOSFET shifter (BSS138, gate at 3.3 V): 2k pull-ups to the
  HDMI 5 V on the connector side (HDMI asks 1.5-2k at the source), 4.7k to 3.3 V on the SoC side.
- HPD/SCL/SDA ESD: SRV05-4 (also already on the board) in place of four BTR04G02.
- CEC and the utility pin are left open (allowed for a source; a NAS has no use for CEC).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design as D  # noqa: E402
import gen_sch as G  # noqa: E402
import stdlib  # noqa: E402

PROJ = sys.argv[1]
TMP = sys.argv[2]
GG = G.G
CRLF = {}


def rd(n):
    s = open(os.path.join(PROJ, n), encoding='utf-8', newline='').read()
    CRLF[n] = '\r\n' in s
    return s.replace('\r\n', '\n')


def wr(n, s):
    open(os.path.join(PROJ, n), 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if CRLF.get(n) else s)


assert not os.path.exists(os.path.join(PROJ, 'hdmi.kicad_sch')), 'already added'
root, unused = rd('NAS-RK3568.kicad_sch'), rd('soc_unused.kicad_sch')
assert G.ROOT_ID in root

# ---- reference numbers continue after the highest one in the sheets
flg = 0
for fn in os.listdir(PROJ):
    if fn.endswith('.kicad_sch'):
        t = rd(fn)
        for r in re.findall(r'\(reference "([A-Z]+)(\d+)"\)', t):
            G.REFS[r[0]] = max(G.REFS.get(r[0], 0), int(r[1]))
        flg = max([flg] + [int(n) for n in re.findall(r'\(reference "#FLG(\d+)"\)', t)])
G.FLAGGED.update(D.POWER)
D.ICS.clear()
E, C = D.E, D.C


# ---- BSS138 is derived from Q_NMOS_GSD in the KiCad library: embed it flattened
def flatten(lib, name):
    s = open(os.path.join(stdlib.SYMDIR, lib + '.kicad_sym'), encoding='utf-8').read()
    blk = lambda n: stdlib._block(s, s.index('\n\t(symbol "%s"' % n) + 2)
    child = blk(name)
    base_name = re.search(r'\(extends "([^"]+)"\)', child).group(1)
    base = blk(base_name)

    def props(t):
        out, i = [], 0
        while True:
            i = t.find('\n\t\t(property ', i)
            if i < 0:
                return out
            b = stdlib._block(t, i + 3)
            out.append(b)
            i += 3 + len(b)

    for p in props(base):
        base = base.replace('\n\t\t' + p, '', 1)
    head = '(symbol "%s"' % base_name
    i = len(head)
    base = '(symbol "%s:%s"' % (lib, name) + base[i:i] + ''.join('\n\t\t' + p for p in props(child)) + base[i:]
    stdlib._cache['%s:%s' % (lib, name)] = base.replace('(symbol "%s_' % base_name, '(symbol "%s_' % name)


flatten('Transistor_FET', 'BSS138')


def std(ref, value, libid, fp, lcsc, entries, title):
    ic = D.IC('hdmi', ref, value, None, fp, lcsc, {'-': '-'}, std=(libid, 0))
    D.U(ic, title, left=entries)
    return ic


def draw_any(sh, ic, x, y, ang=0):
    """KiCad library symbol at (x, y); entries leave each pin in its own direction (vertical ones too)"""
    libid = ic['std'][0]
    sh.use(libid)
    pos = stdlib.place(libid, ang)
    u = ic['units'][0]
    sh.text('%s  %s - %s' % (ic['ref'], ic['value'], u['title']), (x - 12, y - 12), 1.5)
    sh.symbol(libid, ic['ref'], ic['value'], (x, y), angle=ang, fp=ic['fp'], lcsc=ic['lcsc'],
              rpos=(x + 3, y - 7), vpos=(x + 3, y - 5))
    for e in u['left'] + u['right']:
        dx, dy, d = pos[e['pins'][0]]
        assert all(pos[p][:2] == (dx, dy) for p in e['pins']), (ic['ref'], e)
        px, py = x + dx, y + dy
        if not d[1]:
            G.draw_entry(sh, ic, dict(e, pins=e['pins'][:1]), px, py, d[0] < 0)
            for p in e['pins'][1:]:
                G.node(e['net'], ic['ref'], p)
            continue
        assert not e['parts'], e
        net = e['net']
        if net == 'NC':
            sh.nc((px, py))
            continue
        for p in e['pins']:
            G.node(net, ic['ref'], p)
        end = (px, py + d[1] * GG)
        sh.wire((px, py), end)
        if net == 'GND' and d[1] > 0 or net in D.POWER and net != 'GND' and d[1] < 0:
            sh.power(net, end)
        else:
            sh.wire(end, (end[0] + GG, end[1]))
            G.end_net(sh, net, (end[0] + GG, end[1]), False)


def hpin(libid, ang):
    """(left pin, right pin) of a two-pin symbol turned horizontal"""
    pos = stdlib.place(libid, ang)
    lp = min(pos, key=lambda p: pos[p][0])
    return lp, [p for p in pos if p != lp][0]


# ------------------------------------------------------------------ parts
R0603 = 'Resistor_SMD:R_0603_1608Metric'
rl, rr = hpin('Device:R', 90)
two = {'1': '1', '2': '2'}


def res(val, lcsc, left, right, title):
    ic = D.IC('hdmi', G.new_ref('R'), val, None, R0603, lcsc, two, std=('Device:R', 90))
    D.U(ic, title, left=[E(rl, left)], right=[E(rr, right)])
    return ic


j = D.IC('hdmi', 'J%d' % (G.REFS['J'] + 1), 'HDMI-A 10029449-111RLF', None,
         'Connector_Video:HDMI_A_Amphenol_10029449-x01xLF_Horizontal', 'C427307', {'-': '-'}, std=('Connector:HDMI_A', 0))
D.U(j, 'HDMI output', left=[
    E('1', 'HDMI_TX2P'), E('3', 'HDMI_TX2N'), E('4', 'HDMI_TX1P'), E('6', 'HDMI_TX1N'),
    E('7', 'HDMI_TX0P'), E('9', 'HDMI_TX0N'), E('10', 'HDMI_TXCLKP'), E('12', 'HDMI_TXCLKN'),
    E('13', 'NC'), E('14', 'NC'), E('15', 'HDMI_DDC_SCL'), E('16', 'HDMI_DDC_SDA'), E('19', 'HDMI_HPD'),
    E('2', 'GND'), E('5', 'GND'), E('8', 'GND'), E('11', 'GND'), E('17', 'GND'), E('SH', 'GND'),
    E('18', 'HDMI_5V')])

dl, dr = hpin('Device:D_Schottky', 180)
dio = D.IC('hdmi', G.new_ref('D'), 'B5819WS', None, 'Diode_SMD:D_SOD-323', 'C64886', two,
           std=('Device:D_Schottky', 180))
D.U(dio, 'HDMI 5 V, no back-feed', left=[E(dl, '+5V')], right=[E(dr, 'HDMI_5V', C('1u'))])
assert (dl, dr) == ('2', '1')                     # anode on +5V, cathode to the connector

r_hs = res('1k', 'C21190', 'HDMI_HPD', 'HDMI_TX_HPDIN', 'HPD series')
r_hp = res('100k', 'C25803', 'HDMI_HPD', 'GND', 'HPD pull-down')

qs = []
for side in ('SCL', 'SDA'):
    q = D.IC('hdmi', G.new_ref('Q'), 'BSS138', None, 'Package_TO_SOT_SMD:SOT-23', 'C7420339', {'-': '-'},
             std=('Transistor_FET:BSS138', 0))
    D.U(q, 'DDC %s 3.3 V <-> 5 V' % side,
        left=[E('1', 'VCC_3V3'), E('3', 'HDMI_DDC_' + side), E('2', 'HDMI_' + side)])
    qs.append(q)
pull = [res('2k', 'C22975', 'HDMI_DDC_SCL', 'HDMI_5V', 'DDC pull-up 5 V'),
        res('2k', 'C22975', 'HDMI_DDC_SDA', 'HDMI_5V', 'DDC pull-up 5 V'),
        res('4.7k', 'C23162', 'HDMI_SCL', 'VCC_3V3', 'DDC pull-up 3.3 V'),
        res('4.7k', 'C23162', 'HDMI_SDA', 'VCC_3V3', 'DDC pull-up 3.3 V')]

TPD = {'1': 'D1+', '2': 'D1-', '3': 'GND', '4': 'D2+', '5': 'D2-', '6': 'NC6', '7': 'NC7', '8': 'GND',
       '9': 'NC9', '10': 'NC10'}
esd = []
for a, b in (('HDMI_TX2', 'HDMI_TX1'), ('HDMI_TX0', 'HDMI_TXCLK')):
    # flow-through: the NC pad opposite each line carries the same net
    u = D.IC('hdmi', G.new_ref('U'), 'TPD4E05U06DQAR', None, 'Package_SON:USON-10_2.5x1.0mm_P0.5mm', 'C138714', TPD)
    D.U(u, 'ESD, TMDS (at the connector)',
        left=[E('1 10', a + 'P'), E('2 9', a + 'N'), E('4 7', b + 'P'), E('5 6', b + 'N')], right=[E('3 8', 'GND')])
    esd.append(u)
srv = D.IC('hdmi', G.new_ref('U'), 'SRV05-4', None, 'Package_TO_SOT_SMD:SOT-23-6', 'C7420376', {'-': '-'},
           std=('Power_Protection:SRV05-4', 0))
D.U(srv, 'ESD, HPD + DDC (at the connector)', left=[
    E('1', 'HDMI_HPD'), E('3', 'HDMI_DDC_SCL'), E('4', 'HDMI_DDC_SDA'), E('6', 'NC'), E('2', 'GND'),
    E('5', 'HDMI_5V')])

# ------------------------------------------------------------------ draw the sheet
sh = G.Sheet('hdmi')
g = lambda n: n * GG
sh.text('HDMI output (RK3568 HDMI 2.0 TX), after ROCK 3A V1.31 p.19 - added 2026-12-15', (g(6), g(6)), 2.5)
draw_any(sh, dio, g(30), g(16))
# HDMI_5V needs a driver for ERC: the diode is passive
sh.use('power:PWR_FLAG')
sh.symbol('power:PWR_FLAG', '#FLG%02d' % (flg + 1), 'PWR_FLAG', (g(48), g(16)), show=False)
sh.wire((g(48), g(16)), (g(50), g(16)))
sh.label('HDMI_5V', (g(50), g(16)), False)
draw_any(sh, r_hs, g(30), g(32))
draw_any(sh, r_hp, g(30), g(40))
draw_any(sh, qs[0], g(28), g(56))
draw_any(sh, qs[1], g(28), g(70))
for i, r in enumerate(pull):
    draw_any(sh, r, g(56), g(32 + 8 * i))
y = g(12)
for u in esd:
    G.draw_unit(sh, u, 1, u['units'][0], g(96), y)
    sh.libs['NASG:' + u['ref']] = G.ic_symbol(u)
    y += (G.unit_size(u['units'][0])[2] + 9) * GG
draw_any(sh, srv, g(96), y + g(8))
draw_any(sh, j, g(140), g(40))

W, H = 400, 230
text = ('(kicad_sch (version 20250114) (generator "eeschema") (generator_version "10.0") (uuid %s)\n'
        '(paper "User" %s %s)\n(lib_symbols\n%s\n)\n%s\n)\n' % (
            G.q(G.uid('file', 'hdmi')), G.f(W), G.f(H), '\n'.join(sh.libs.values()), '\n'.join(sh.items)))
CRLF['hdmi.kicad_sch'] = CRLF['NAS-RK3568.kicad_sch']
wr('hdmi.kicad_sch', text)

# ---- sheet block on the root sheet: free fourth row
pages = [int(p) for p in re.findall(r'\(page "(\d+)"\)', root)]
x, y = 30, 160
block = ('\t(sheet (at %d %d) (size 45 25) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
         '(stroke (width 0.2) (type solid)) (fill (color 0 0 0 0)) (uuid %s) '
         '(property "Sheetname" "hdmi" (at %d %d 0) (effects (font (size 1.27 1.27)) (justify left bottom))) '
         '(property "Sheetfile" "hdmi.kicad_sch" (at %d %d 0) (effects (font (size 1.27 1.27)) (justify left top))) '
         '(instances (project %s (path %s (page "%d")))))\n' % (
             x, y, G.q(sh.id), x, y - 1, x, y + 26, G.q(G.PROJECT), G.q('/' + G.ROOT_ID), max(pages) + 1))
i = root.index('\t(sheet_instances')
root = root[:i] + block + root[i:]
wr('NAS-RK3568.kicad_sch', root)

# ---- SoC balls on the unused sheet: no-connect flag -> short wire + global label
SOC = {'AG22': ('HDMI_TX_D2P', 'HDMI_TX2P'), 'AH22': ('HDMI_TX_D2N', 'HDMI_TX2N'),
       'AG21': ('HDMI_TX_D1P', 'HDMI_TX1P'), 'AH21': ('HDMI_TX_D1N', 'HDMI_TX1N'),
       'AG20': ('HDMI_TX_D0P', 'HDMI_TX0P'), 'AH20': ('HDMI_TX_D0N', 'HDMI_TX0N'),
       'AH19': ('HDMI_TX_CLKP', 'HDMI_TXCLKP'), 'AG19': ('HDMI_TX_CLKN', 'HDMI_TXCLKN'),
       'AB18': ('HDMI_TX_HPDIN', 'HDMI_TX_HPDIN'),
       'AG8': ('HDMITX_SCL', 'HDMI_SCL'), 'AG7': ('HDMITX_SDA', 'HDMI_SDA')}
lib_u1 = unused[unused.index('(symbol "NASG:U1"'):]
placed = {int(m.group(4)): (float(m.group(1)), float(m.group(2)), int(m.group(3)))
          for m in re.finditer(r'\n\t\(symbol\n\t\t\(lib_id "NASG:U1"\)\n\t\t\(at ([-\d.]+) ([-\d.]+) (\d+)\)'
                               r'(?:(?!\n\t\(symbol\n).)*?\(unit (\d+)\)', unused, re.S)}
su = G.Sheet('soc_unused_hdmi')
for ball, (fn, net) in SOC.items():
    m = re.search(r'\(symbol "U1_(\d+)_1"(?:(?!\(symbol "U1_).)*?\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)'
                  r'(?:(?!\(pin ).)*?\(name "([^"]*)"(?:(?!\(pin ).)*?\(number "%s"' % ball, lib_u1, re.S)
    unit, px, py, ang, name = int(m.group(1)), float(m.group(2)), float(m.group(3)), int(m.group(4)), m.group(5)
    assert name.startswith(fn), (ball, name, fn)
    sx, sy, sang = placed[unit]
    assert sang == 0
    p = (sx + px, sy - py)
    left = ang == 0
    nc = [b for b in re.finditer(r'\n\t\(no_connect\n\t\t\(at ([-\d.]+) ([-\d.]+)\)\n\t\t\(uuid "[^"]+"\)\n\t\)',
                                 unused) if abs(float(b.group(1)) - p[0]) < 1e-3 and abs(float(b.group(2)) - p[1]) < 1e-3]
    assert len(nc) == 1, (ball, p, len(nc))
    unused = unused[:nc[0].start()] + unused[nc[0].end():]
    end = (p[0] + (-1 if left else 1) * 2 * GG, p[1])
    su.wire(p, end)
    su.label(net, end, left)
    G.node(net, 'U1', ball)
k = unused.rstrip().rindex(')')
unused = unused[:k] + '\n'.join(su.items) + '\n' + unused[k:]
wr('soc_unused.kicad_sch', unused)

# ---- project symbol library: the two generated ESD boxes
lib = rd('lib/NASG.kicad_sym')
k = lib.rstrip().rindex(')')
lib = lib[:k] + '\n'.join(t.replace('(symbol "NASG:', '(symbol "', 1) for n, t in sh.libs.items()
                          if n.startswith('NASG:')) + '\n' + lib[k:]
wr('lib/NASG.kicad_sym', lib)

print('added', [ic['ref'] for ic in D.ICS])
G.ROOT = PROJ
G.check(TMP)
