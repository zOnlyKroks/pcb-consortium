"""Which IC pin every passive belongs to: replays gen_sch.py in a scratch folder (the project's sheets are not
touched) and records, for each passive reference, the IC and pins of the schematic entry it hangs on.

usage: python owners.py <scratch dir> <netlist.xml of the real schematic>
writes tools/owners.json and checks that the real schematic still has the same references on the same nets.
"""
import json
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_sch as G  # noqa: E402

scratch, netlist = sys.argv[1], sys.argv[2]
G.ROOT = os.path.join(scratch, 'owners_replay')
os.makedirs(os.path.join(G.ROOT, 'lib'), exist_ok=True)
G.check = lambda tmp: None

OWN, CUR = {}, [None]
_draw_entry, _new_ref = G.draw_entry, G.new_ref


def draw_entry(sh, ic, e, *a, **k):
    CUR[0] = (ic['ref'], list(e['pins']))
    return _draw_entry(sh, ic, e, *a, **k)


def new_ref(prefix):
    r = _new_ref(prefix)
    OWN[r] = CUR[0]
    return r


G.draw_entry, G.new_ref = draw_entry, new_ref
sys.argv = [sys.argv[0], scratch]
G.main()

# the real schematic must still pair the same references with the same nets
t = ET.parse(netlist).getroot()
real = {}
for n in t.iter('net'):
    for x in n.findall('node'):
        real[(x.get('ref'), x.get('pin'))] = n.get('name')
gen = {}
for key, nodes in G.EXPECT.items():
    for node in nodes:
        gen[node] = key
m, bad = {}, []
for node, key in gen.items():
    if node not in real:
        bad.append(('missing', node))
        continue
    if m.setdefault(key, real[node]) != real[node]:
        bad.append(('net differs', node, key, real[node]))
print('owners', len(OWN), 'nodes compared', len(gen), 'mismatches', len(bad), bad[:5])
json.dump(OWN, open(os.path.join(HERE, 'owners.json'), 'w'), indent=0)
