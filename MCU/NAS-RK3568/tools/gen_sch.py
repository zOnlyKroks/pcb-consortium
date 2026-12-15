"""Draws the schematic described in design.py.

usage: python gen_sch.py <tmpdir>     (writes the project, then checks netlist and ERC)
Do not rerun once the sheets have been edited by hand.
"""
import json
import os
import re
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import design as D  # noqa: E402
import parts  # noqa: E402
import stdlib  # noqa: E402

PROJECT = 'NAS-RK3568'
CLI = r'C:\Program Files\KiCad\10.0\bin\kicad-cli.exe'
G = 2.54
HALF = 17.78                      # half width of an IC body


def uid(*k):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, PROJECT + '/' + '/'.join(map(str, k))))


def q(s):
    return '"%s"' % str(s).replace('\\', '\\\\').replace('"', '\\"')


def f(v):
    return ('%.2f' % v).rstrip('0').rstrip('.') or '0'


ROOT_ID = uid('root')

# ------------------------------------------------------------ passive values
PFX = {'C': 'C', 'CP': 'C', 'R': 'R', 'L42': 'L', 'L63': 'L', 'FB': 'FB', 'TVS': 'D'}


def angle_for(libid, pin, want):
    """rotation that puts the pin's connection point at offset want from the symbol origin"""
    for a in (0, 90, 180, 270):
        dx, dy, _ = stdlib.place(libid, a)[pin]
        if abs(dx - want[0]) < 1e-3 and abs(dy - want[1]) < 1e-3:
            return a
    raise AssertionError((libid, pin, want))


def power_lib(net):
    return {'GND': 'power:GND', '+12V': 'power:+12V', '+5V': 'power:+5V'}.get(net, 'power:VCC')


# ------------------------------------------------------------ generated IC symbols
def pin_sx(num, name, x, y, ang, length=G, hide=False):
    return ('(pin passive line (at %s %s %d) (length %s)%s (name %s (effects (font (size 1 1)))) '
            '(number %s (effects (font (size 1 1)))))' % (f(x), f(y), ang, f(length), ' (hide yes)' if hide else '',
                                                        q(name), q(num)))


def poly(pts, width=0.25):
    return '(polyline (pts %s) (stroke (width %s) (type default)) (fill (type none)))' % (
        ' '.join('(xy %s %s)' % (f(a), f(b)) for a, b in pts), width)


def rect(x0, y0, x1, y1):
    return '(rectangle (start %s %s) (end %s %s) (stroke (width 0.25) (type default)) (fill (type background)))' % (
        f(x0), f(y0), f(x1), f(y1))


# ------------------------------------------------------------ layout of one unit
def entry_rows(e):
    hang = any(p[0] not in ('ser', 'tap') for p in e['parts'])
    n = len(e['pins'])
    if hang:
        return max(n, 6) + 1
    if any(p[0] == 'tap' for p in e['parts']):
        return max(n, 3)
    if any(p[0] == 'ser' for p in e['parts']):
        return max(n, 2)
    return n + (1 if n > 1 else 0)


def side_width(entries):
    w = 12.0
    for e in entries:
        n = sum(10.16 for p in e['parts'] if p[0] != 'ser') + (12.7 if any(p[0] == 'ser' for p in e['parts']) else 0)
        label = 0 if e['net'] in ('NC',) else 1.05 * len(e['net']) + 6
        w = max(w, 5.08 + n + label + 4)
    return w


def unit_size(u):
    rows = max(sum(map(entry_rows, u['left'])), sum(map(entry_rows, u['right'])), 1)
    return side_width(u['left']), side_width(u['right']), rows


# ------------------------------------------------------------ sheet writer
class Sheet:
    def __init__(self, name):
        self.name = name
        self.id = uid('sheet', name)
        self.path = '/%s/%s' % (ROOT_ID, self.id)
        self.items = []
        self.libs = {}
        self.units = []                       # (ic, unit index, unit)
        self.count = 0

    def k(self, *a):
        self.count += 1
        return uid(self.name, self.count, *a)

    def wire(self, a, b):
        if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
            return
        self.items.append('(wire (pts (xy %s %s) (xy %s %s)) (uuid %s))' % (
            f(a[0]), f(a[1]), f(b[0]), f(b[1]), q(self.k('w'))))

    def junction(self, p):
        self.items.append('(junction (at %s %s) (uuid %s))' % (f(p[0]), f(p[1]), q(self.k('j'))))

    def label(self, net, p, left):
        self.items.append('(global_label %s (shape passive) (at %s %s %d) (effects (font (size 1.27 1.27)) '
                          '(justify %s)) (uuid %s))' % (q(net), f(p[0]), f(p[1]), 180 if left else 0,
                                                        'right' if left else 'left', q(self.k('l'))))

    def nc(self, p):
        self.items.append('(no_connect (at %s %s) (uuid %s))' % (f(p[0]), f(p[1]), q(self.k('n'))))

    def symbol(self, libid, ref, value, p, angle=0, fp='', unit=1, lcsc='', show=True, vpos=None, rpos=None):
        x, y = p
        rp = rpos or (x, y - 3)
        vp = vpos or (x, y + 3)

        fa = 90 if angle in (90, 270) else 0       # field angles count from the symbol's: keep text level

        def prop(n, v, at, hide):
            return '(property %s %s (at %s %s %d) (effects (font (size 1 1))%s))' % (
                q(n), q(v), f(at[0]), f(at[1]), fa, ' (hide yes)' if hide else ' (justify left)')

        self.items.append(
            '(symbol (lib_id %s) (at %s %s %d) (unit %d) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
            '(uuid %s) %s %s %s %s (instances (project %s (path %s (reference %s) (unit %d)))))' % (
                q(libid), f(x), f(y), angle, unit, q(uid('sym', ref, unit)),
                prop('Reference', ref, rp, not show or ref.startswith('#')), prop('Value', value, vp, not show),
                prop('Footprint', fp, p, True), prop('LCSC', lcsc, p, True),
                q(PROJECT), q(self.path), q(ref), unit))

    def use(self, libid):
        self.libs[libid] = stdlib.text(libid)

    def power(self, net, p):
        libid = power_lib(net)
        self.use(libid)
        self.count += 1
        ref = '#PWR_%s_%04d' % (self.name, self.count)
        below = net == 'GND'
        if net not in FLAGGED:            # one PWR_FLAG per rail, on its first symbol
            FLAGGED.add(net)
            self.use('power:PWR_FLAG')
            self.symbol('power:PWR_FLAG', '#FLG%02d' % len(FLAGGED), 'PWR_FLAG', p, angle=0 if below else 180,
                        show=False)
        self.symbol(libid, ref, net, p, vpos=(p[0] - 1.2 - 0.4 * len(net), p[1] + (3.6 if below else -3.0)))

    def text(self, s, p, size=2.0):
        self.items.append('(text %s (exclude_from_sim no) (at %s %s 0) (effects (font (size %s %s) (bold yes)) '
                          '(justify left)) (uuid %s))' % (q(s), f(p[0]), f(p[1]), size, size, q(self.k('t'))))


REFS = {}
EXPECT = {}                                    # net key -> set of (ref, pin)
FLAGGED = set()


def new_ref(prefix):
    used = {ic['ref'] for ic in D.ICS}
    n = REFS.get(prefix, 0) + 1
    while '%s%d' % (prefix, n) in used:
        n += 1
    REFS[prefix] = n
    return '%s%d' % (prefix, n)


def node(key, ref, pin):
    EXPECT.setdefault(key, set()).add((ref, pin))


def end_net(sh, net, p, left):
    if net in D.POWER:
        sh.power(net, p)
    else:
        sh.label(net, p, left)


def hang(sh, ic, x, y, part, key):
    """vertical two-pin part from the wire at (x, y) down to its other net"""
    _, kind, val, to = part
    ref = new_ref(PFX[kind])
    libid, fp, lcsc, shown = parts.passive(kind, val, ic['ref'])
    sh.use(libid)
    sh.wire((x, y), (x, y + G))
    cy = y + G + 3.81
    sh.symbol(libid, ref, shown, (x, cy), angle=angle_for(libid, '1', (0, -3.81)), fp=fp, lcsc=lcsc,
              rpos=(x + 1.8, cy - 1.2), vpos=(x + 1.8, cy + 1.2))
    node(key, ref, '1')
    node(to, ref, '2')
    bottom = y + G + 7.62
    if to in D.POWER:
        sh.wire((x, bottom), (x, bottom + G))
        if to == 'GND':
            sh.power(to, (x, bottom + G))
        else:
            # rail below the part: a label reads better than an upside-down power symbol
            sh.wire((x, bottom + G), (x + G, bottom + G))
            sh.power(to, (x + G, bottom + G))
    else:
        sh.wire((x, bottom), (x, bottom + G))
        sh.label(to, (x, bottom + G), True)


def draw_entry(sh, ic, e, xpin, y, left):
    d = -1 if left else 1
    ys = [y + i * G for i in range(len(e['pins']))]
    net = e['net']
    if net == 'NC':
        for py in ys:
            sh.nc((xpin, py))
        return
    ser = [p for p in e['parts'] if p[0] == 'ser']
    pre = [p for p in e['parts'] if p[0] == 'pre']
    dn = [p for p in e['parts'] if p[0] == 'dn']
    tap = [p for p in e['parts'] if p[0] == 'tap']
    assert len(ser) <= 1
    # with a series element the pin side is its own net
    key = net if not ser else '%s.%s' % (ic['ref'], e['pins'][0])
    if tap:
        key = tap[0][1]
    for p in e['pins']:
        node(key, ic['ref'], p)
    x = xpin
    if len(ys) > 1:
        bx = xpin + d * G
        for py in ys:
            sh.wire((xpin, py), (bx, py))
        for a, b in zip(ys, ys[1:]):
            sh.wire((bx, a), (bx, b))
        for py in ys[:-1]:
            sh.junction((bx, py))
        x = bx
    cur = xpin + d * 7.62
    if tap:
        sh.wire((x, y), (cur, y))
        x = cur
        sh.wire((x, y), (x, y + 2 * G))
        sh.label(tap[0][1], (x, y + 2 * G), True)
        sh.junction((x, y))
        cur += d * 10.16
    for part in pre:
        sh.wire((x, y), (cur, y))
        x = cur
        hang(sh, ic, x, y, part, key)
        sh.junction((x, y))
        cur += d * 10.16
    if ser:
        _, kind, val, _t = ser[0]
        ref = new_ref(PFX[kind])
        libid, fp, lcsc, shown = parts.passive(kind, val, ic['ref'])
        sh.use(libid)
        sh.wire((x, y), (cur, y))
        cx = cur + d * 3.81
        # pin 1 faces the chip
        sh.symbol(libid, ref, shown, (cx, y), angle=angle_for(libid, '1', (-d * 3.81, 0)), fp=fp, lcsc=lcsc,
                  rpos=(cx - 3.0, y - 1.6), vpos=(cx + 0.6, y - 1.6))
        node(key, ref, '1')
        node(net, ref, '2')
        x = cur + d * 7.62
        cur = x + d * 5.08
        key = net
    for part in dn:
        sh.wire((x, y), (cur, y))
        x = cur
        hang(sh, ic, x, y, part, key)
        sh.junction((x, y))
        cur += d * 10.16
    end = x + d * G if (pre or dn) else cur if not ser else x + d * G
    sh.wire((x, y), (end, y))
    end_net(sh, net, (end, y), left)


def draw_std(sh, ic, u, x, y):
    """part drawn with a KiCad library symbol; each entry starts at its pin, in the pin's direction"""
    libid, ang = ic['std']
    sh.use(libid)
    pos = stdlib.place(libid, ang)
    y += 2 * G
    sh.text('%s  %s - %s' % (ic['ref'], ic['value'], u['title']), (x - HALF, y - 9), 1.8)
    sh.symbol(libid, ic['ref'], ic['value'], (x, y), angle=ang, fp=ic['fp'], lcsc=ic['lcsc'],
              rpos=(x - 3, y - 6.5), vpos=(x - 3, y - 4.5))
    for e in u['left'] + u['right']:
        at = {pos[p][:2] for p in e['pins']}
        assert len(at) == 1, (ic['ref'], e['pins'])          # pins of one entry share one point
        dx, dy, d = pos[e['pins'][0]]
        px, py = x + dx, y + dy
        if d[1]:
            # pin pointing down: only a power stub
            assert d[1] > 0 and e['net'] in D.POWER and not e['parts'], (ic['ref'], e)
            for p in e['pins']:
                node(e['net'], ic['ref'], p)
            sh.wire((px, py), (px, py + G))
            sh.power(e['net'], (px, py + G))
            continue
        draw_entry(sh, ic, dict(e, pins=e['pins'][:1]), px, py, d[0] < 0)
        for p in e['pins'][1:]:
            node(e['net'], ic['ref'], p)


def draw_unit(sh, ic, index, u, x, y):
    """(x, y): top centre of the body"""
    if ic.get('std'):
        return draw_std(sh, ic, u, x, y)
    lw, rw, rows = unit_size(u)
    name = 'NASG:' + ic['ref']
    sh.text('%s  %s - %s' % (ic['ref'], ic['value'], u['title']), (x - HALF, y - 7), 1.8)
    sh.symbol(name, ic['ref'], ic['value'], (x, y), unit=index, fp=ic['fp'], lcsc=ic['lcsc'],
              rpos=(x - HALF, y - 4.3), vpos=(x - HALF + 8, y - 4.3))
    for entries, left in ((u['left'], True), (u['right'], False)):
        row = 0
        xpin = x + (-1 if left else 1) * (HALF + G)
        for e in entries:
            draw_entry(sh, ic, e, xpin, y + row * G, left)
            row += entry_rows(e)


def ic_symbol(ic):
    subs = []
    for i, u in enumerate(ic['units'], 1):
        rows = unit_size(u)[2]
        art = [rect(-HALF, G, HALF, -(rows - 0.0) * G)]
        pins = []
        for entries, x, ang in ((u['left'], -HALF - G, 0), (u['right'], HALF + G, 180)):
            row = 0
            for e in entries:
                for k, p in enumerate(e['pins']):
                    nm = ic['names'][p].split('/')[0] if ic['ref'] != 'U1' else short(ic['names'][p])
                    pins.append(pin_sx(p, nm, x, -(row + k) * G, ang))
                row += entry_rows(e)
        subs.append('(symbol "%s_%d_1" %s %s)' % (ic['ref'], i, ' '.join(art), ' '.join(pins)))
    return ('(symbol "NASG:%s" (pin_names (offset 0.6)) (exclude_from_sim no) (in_bom yes) (on_board yes) '
            '(property "Reference" %s (at 0 0 0)) (property "Value" %s (at 0 0 0)) %s)'
            % (ic['ref'], q(re.sub(r'\d+', '', ic['ref'])), q(ic['value']), ' '.join(subs)))


def short(name):
    """readable SoC pin name: LPDDR4 function for DDR balls, else the first function plus the GPIO"""
    m = re.search(r'LPDDR4_(\w+)', name)
    if m:
        return m.group(1)
    parts = name.split('/')
    g = [p for p in parts if p.startswith('GPIO')]
    return parts[0] if not g or parts[0].startswith('GPIO') else parts[0] + ' ' + g[0][:-2]


# ------------------------------------------------------------ assembly
def main():
    tmp = sys.argv[1]
    sheets = {n: Sheet(n) for n in D.SHEETS}
    for ic in D.ICS:
        for i, u in enumerate(ic['units'], 1):
            sheets[u.get('sheet', ic['sheet'])].units.append((ic, i, u))

    sizes = {}
    for sh in sheets.values():
        # pack the units into columns
        total = sum(unit_size(u)[2] * G + 16 for _, _, u in sh.units)
        limit = max(380.0, min(700.0, total / 2.2))
        cols, cur, h = [], [], 0.0
        for item in sh.units:
            hh = unit_size(item[2])[2] * G + 16
            if cur and h + hh > limit:
                cols.append(cur)
                cur, h = [], 0.0
            cur.append(item)
            h += hh
        cols.append(cur)
        x, tallest = 15.0, 0.0
        for col in cols:
            lw = max(unit_size(u)[0] for _, _, u in col)
            rw = max(unit_size(u)[1] for _, _, u in col)
            cx = round((x + lw + HALF) / G) * G
            y = 10 * G
            for ic, i, u in col:
                draw_unit(sh, ic, i, u, cx, y)
                if not ic.get('std'):
                    sh.libs['NASG:' + ic['ref']] = ic_symbol(ic)
                y += (unit_size(u)[2] + 7) * G
            tallest = max(tallest, y)
            x = cx + HALF + rw + 10
        sizes[sh.name] = (max(297, x + 10), max(210, tallest + 40))

    os.makedirs(ROOT, exist_ok=True)
    for sh in sheets.values():
        W, H = sizes[sh.name]
        with open(os.path.join(ROOT, sh.name + '.kicad_sch'), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write('(kicad_sch (version 20250114) (generator "eeschema") (generator_version "10.0") (uuid %s)\n'
                     '(paper "User" %s %s)\n(lib_symbols\n%s\n)\n%s\n)\n' % (
                         q(uid('file', sh.name)), f(W), f(H), '\n'.join(sh.libs.values()), '\n'.join(sh.items)))
    blocks = []
    for n, name in enumerate(D.SHEETS):
        x, y = 30 + (n % 4) * 60, 40 + (n // 4) * 40
        blocks.append(
            '(sheet (at %d %d) (size 45 25) (stroke (width 0.2) (type solid)) (fill (color 0 0 0 0)) (uuid %s) '
            '(property "Sheetname" %s (at %d %d 0) (effects (justify left bottom))) '
            '(property "Sheetfile" %s (at %d %d 0) (effects (justify left top))) '
            '(instances (project %s (path %s (page %s)))))' % (
                x, y, q(sheets[name].id), q(name), x, y - 1, q(name + '.kicad_sch'), x, y + 26,
                q(PROJECT), q('/' + ROOT_ID), q(n + 2)))
    with open(os.path.join(ROOT, PROJECT + '.kicad_sch'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('(kicad_sch (version 20250114) (generator "eeschema") (generator_version "10.0") (uuid %s)\n'
                 '(paper "A4")\n(lib_symbols)\n%s\n(sheet_instances (path "/" (page "1")))\n)\n'
                 % (q(ROOT_ID), '\n'.join(blocks)))
    pro = os.path.join(ROOT, PROJECT + '.kicad_pro')
    if not os.path.exists(pro):
        json.dump({'meta': {'filename': PROJECT + '.kicad_pro', 'version': 3}}, open(pro, 'w'), indent=2)
    # library with the drawn symbols, so KiCad finds NASG:*
    syms = {}
    for sh in sheets.values():
        syms.update((k, v) for k, v in sh.libs.items() if k.startswith('NASG:'))
    with open(os.path.join(ROOT, 'lib', 'NASG.kicad_sym'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('(kicad_symbol_lib (version 20241209) (generator "gen_sch")\n%s\n)\n'
                 % '\n'.join(s.replace('(symbol "NASG:', '(symbol "', 1) for s in syms.values()))
    open(os.path.join(ROOT, 'sym-lib-table'), 'w').write(
        '(sym_lib_table\n  (version 7)\n' + ''.join(
            '  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/lib/%s.kicad_sym")(options "")(descr ""))\n' % (n, n)
            for n in ('NAS', 'NASG')) + ')\n')
    open(os.path.join(ROOT, 'fp-lib-table'), 'w').write(
        '(fp_lib_table\n  (version 7)\n  (lib (name "NAS")(type "KiCad")(uri "${KIPRJMOD}/lib/NAS.pretty")'
        '(options "")(descr ""))\n)\n')
    check(tmp)


def check(tmp):
    root = os.path.join(ROOT, PROJECT + '.kicad_sch')
    net = os.path.join(tmp, 'nas_net.xml')
    r = subprocess.run([CLI, 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', net, root],
                       capture_output=True, text=True)
    if r.returncode or not os.path.exists(net):
        print('netlist export failed', r.stdout, r.stderr)
        return
    t = ET.parse(net).getroot()
    got = {}
    for n in t.iter('net'):
        for x in n.findall('node'):
            got[(x.get('ref'), x.get('pin'))] = n.get('name')
    split, merged, missing = [], {}, []
    for key, nodes in EXPECT.items():
        names = {got.get(n) for n in nodes}
        if None in names:
            missing += [(key, n) for n in nodes if n not in got]
        if len(names - {None}) > 1:
            split.append((key, sorted(names - {None})[:4]))
        for nm in names - {None}:
            merged.setdefault(nm, set()).add(key)
    shorts = [(k, sorted(v)) for k, v in merged.items() if len(v) > 1]
    print('parts %d, nets %d, pins wired %d' % (len(t.findall('.//comp')), len(EXPECT), sum(map(len, EXPECT.values()))))
    print('split nets %d %s' % (len(split), split[:6]))
    print('shorted nets %d %s' % (len(shorts), shorts[:6]))
    print('missing pins %d %s' % (len(missing), missing[:6]))
    erc = os.path.join(tmp, 'nas_erc.json')
    subprocess.run([CLI, 'sch', 'erc', '--format', 'json', '--severity-all', '-o', erc, root], capture_output=True)
    e = json.load(open(erc, encoding='utf-8'))
    from collections import Counter
    v = [(x['severity'], x['type'], x['description'], x['items'][0]['description'], s['path'])
         for s in e['sheets'] for x in s['violations']]
    print('ERC', Counter((a, b) for a, b, *_ in v))
    seen = set()
    for a, b, c, d, p in v:
        if b not in seen:
            seen.add(b)
            print('   ', b, c, '|', d, p)


if __name__ == '__main__':
    main()
