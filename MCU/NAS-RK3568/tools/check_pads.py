"""every wired pin must have a pad; also compares the two RAM footprints. usage: python check_pads.py <netlist.xml>"""
import os, sys, xml.etree.ElementTree as ET
import pcbnew
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STD = r'C:\Program Files\KiCad\10.0\share\kicad\footprints'
t = ET.parse(sys.argv[1]).getroot()
fps = {c.get('ref'): c.findtext('footprint') for c in t.iter('comp')}
cache = {}
def load(name):
    if name not in cache:
        lib, n = name.split(':')
        path = os.path.join(ROOT, 'lib', 'NAS.pretty') if lib == 'NAS' else os.path.join(STD, lib + '.pretty')
        cache[name] = pcbnew.FootprintLoad(path, n)
    return cache[name]
bad = sorted({r + ': footprint missing ' + f for r, f in fps.items() if load(f) is None})
for net in t.iter('net'):
    for x in net.findall('node'):
        fp = load(fps[x.get('ref')])
        if fp and x.get('pin') not in {p.GetNumber() for p in fp.Pads()}:
            bad.append('%s pin %s has no pad' % (x.get('ref'), x.get('pin')))
print('problems:', len(bad), bad[:12])
def pads(n):
    fp = load(n)
    return {p.GetNumber(): (pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y), pcbnew.ToMM(p.GetSize().x)) for p in fp.Pads()}
a = pads('NAS:FBGA-200_L15.0-W10.0-BL_K4F6E3S4HM'); b = pads('NAS:FBGA-200_L14.5-W10.0_RS1G32LF4D2BDS-53BT')
print('RAM footprints: pads', len(a), len(b), 'same numbers', set(a) == set(b))
if set(a) == set(b):
    d = max(max(abs(a[k][0] - b[k][0]), abs(a[k][1] - b[k][1])) for k in a)
    print('max position difference %.3f mm, pad size %.2f vs %.2f' % (d, a['A1'][2] if 'A1' in a else 0, b['A1'][2] if 'A1' in b else 0))
