"""Debug: trace which pins a wire component touches. python trace.py <sheet_fn> x,y"""
import sys, io, contextlib, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_sch as g
fn, pt = sys.argv[1], tuple(float(v) for v in sys.argv[2].split(","))
with contextlib.redirect_stdout(io.StringIO()):
    getattr(g, fn)()
sh = g.sh
par = {}
def f(a):
    par.setdefault(a, a)
    while par[a] != a:
        par[a] = par[par[a]]; a = par[a]
    return a
for w in sh.wires:
    par[f((w[0], w[1]))] = f((w[2], w[3]))
pinat = {}
for ref in sh.order:
    for n in sh.parts[ref]["pins"]:
        pinat.setdefault(sh.pin(ref, n), []).append((ref, n))
root = f(pt)
comp = [w for w in sh.wires if f((w[0], w[1])) == root]
print("segments:", len(comp))
pts = {(w[0], w[1]) for w in comp} | {(w[2], w[3]) for w in comp}
for p in sorted(pts):
    if p in pinat:
        print(p, pinat[p])
