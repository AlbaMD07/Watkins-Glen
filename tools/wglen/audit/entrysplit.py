"""Where pit_1 leaves the race track's road: along pit_1, how far its point stands outside the main list's track limits
(point2/point3 quads; <= 0 = on the road), against the entry zone and the limiter.  python entrysplit.py <erps>"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import kmt_run; kmt_run.install()
import numpy as np
from matplotlib.path import Path as MP
from egoformats.erp import Erp
from egoformats import bxml
from kuwaitpkg.aigen import ts_knots
import pit_space as PS
res = [r for p in sys.argv[1:] for r in Erp.read(p).resources]
by = {r.name: r for r in res}
K = ts_knots(bxml.parse(next(r for n, r in by.items() if n.endswith('_ai_track.trackspacespline')).fragments[0].data()))
F = PS.PitFrame(np.array(K['pit_1'])[:, [0, 2]])
L = F.ss[-1]
z = {}
for r in res:
    if r.name.endswith('.trackmarkup'):
        for m in bxml.parse(r.fragments[0].data()).root.iter():
            if m.name == 'MarkupElement' and m.get('SplineName') == 'pit_1':
                for a in m.iter():
                    if a.name == 'Attribute':
                        z.setdefault(a.get('Type'), (float(m.get('Start')) * L, float(m.get('End')) * L))
doc = bxml.parse(next(r for n, r in by.items() if n.endswith('.trackspacedata')).fragments[0].data())
road = []
for vl in doc.root.elements('VolumeList'):
    if vl.get('type') != 'main':
        continue
    for v in vl.elements():
        g = v.find('Gates').elements()
        pt = lambda a, k: np.array([float(c) for c in g[a].get(f'point{k}').split(',')])[[0, 2]]   # noqa: E731
        road.append(MP(np.array([pt(0, 2), pt(0, 3), pt(1, 3), pt(1, 2)])))
on = np.array([any(q.contains_point(p) for q in road) for p in F.P[::2]])
ss = F.ss[::2]
first_off = ss[np.argmax(~on & (ss > 5))] if (~on & (ss > 5)).any() else None
last_on = ss[np.where(on & (ss < L / 2))[0].max()] if (on & (ss < L / 2)).any() else None
ez = z.get('pit_lane_entry_zone') or z.get('pit_ent_osd')
print(f"pit_1 {L:.0f} m: on the race road until pit s {last_on}; entry zone {ez[0]:.1f}-{ez[1]:.1f}; "
      f"limiter from {z.get('pit_lim_on', (np.nan,))[0]:.1f}; takeover (plr_pit_trgr) from {z.get('plr_pit_trgr', (np.nan,))[0]:.1f}")
for a in range(0, int(ez[1]) + 60, 20):
    k = (ss >= a) & (ss < a + 20)
    print(f"   s {a:4d}-{a+20:4d}: pit_1 on the race road {100*on[k].mean():5.0f} %")
