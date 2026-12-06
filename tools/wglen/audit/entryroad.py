"""Race-track road the game can take for the pit entry: road (between the main list's track limits) that a pit volume
holds and that projects onto pit_1 inside the pit_lane_entry_zone / pit_ent_osd (the 'slow down for the pit lane' banner).

    python entryroad.py <erp with trackspace + markup> [<more erps>]"""
import re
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
pit = np.array(K['pit_1'])[:, [0, 2]]
F = PS.PitFrame(pit)
L = F.ss[-1]
zone = None
for r in res:
    if not r.name.endswith('.trackmarkup'):
        continue
    for m in bxml.parse(r.fragments[0].data()).root.iter():
        if m.name == 'MarkupElement' and m.get('SplineName') == 'pit_1':
            t = {a.get('Type') for a in m.iter() if a.name == 'Attribute'}
            if 'pit_lane_entry_zone' in t or 'pit_ent_osd' in t:
                a, b = float(m.get('Start')) * L, float(m.get('End')) * L
                zone = (a, b) if zone is None else (min(zone[0], a), max(zone[1], b))
doc = bxml.parse(next(r for n, r in by.items() if n.endswith('.trackspacedata')).fragments[0].data())
pitq, mainsec = [], []
for vl in doc.root.elements('VolumeList'):
    for v in vl.elements():
        g = v.find('Gates').elements()
        pt = lambda a, k: np.array([float(c) for c in g[a].get(f'point{k}').split(',')])[[0, 2]]   # noqa: E731
        if vl.get('type') == 'pit':
            pitq.append(np.array([pt(0, 1), pt(0, 4), pt(1, 4), pt(1, 1)]))
        else:
            mainsec.append((pt(0, 2), pt(0, 3), pt(1, 2), pt(1, 3)))
# road samples: each main volume's road quad (its track limits), 1 m grid
pts = []
for a2, a3, b2, b3 in mainsec:
    q = np.array([a2, a3, b3, b2])
    lo, hi = q.min(0), q.max(0)
    if np.min(np.linalg.norm(pit - (lo + hi) / 2, axis=1)) > 80:
        continue
    gx, gy = np.meshgrid(np.arange(lo[0], hi[0], 1.0), np.arange(lo[1], hi[1], 1.0))
    G = np.c_[gx.ravel(), gy.ravel()]
    pts.append(G[MP(q).contains_points(G)])
P = np.unique(np.round(np.concatenate(pts), 1), axis=0)
inpit = np.zeros(len(P), bool)
for q in pitq:
    inpit |= MP(q).contains_points(P)
_, i = F.tree.query(P)
s = F.ss[i]
lat = ((P - F.P[i]) * F.N[i]).sum(1)
trig = inpit & (s >= zone[0]) & (s <= zone[1])
print(f"pit_1 {L:.0f} m; entry zone / banner {zone[0]:.1f}-{zone[1]:.1f} ({zone[1]-zone[0]:.0f} m)")
print(f"race-track road near the pit lane: {len(P)} m2; in a pit volume {int(inpit.sum())} m2; "
      f"in a pit volume inside the entry zone: {int(trig.sum())} m2")
if trig.any():
    for a in range(int(zone[0] // 20 * 20), int(zone[1]) + 1, 20):
        k = trig & (s >= a) & (s < a + 20)
        if k.any():
            print(f"   pit s {a}-{a+20}: {int(k.sum())} m2 of road, {np.abs(lat[k]).min():.1f}-{np.abs(lat[k]).max():.1f} m from pit_1")
