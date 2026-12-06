"""Facing of the pit-wall perches and crew in pit_1's frame: the angle of each local axis from 'towards the track'
(0 = towards the track, 180 = towards the lane).  python wallfacing.py <erps...>"""
import re
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import kmt_run; kmt_run.install()
from collections import defaultdict
import numpy as np
from egoformats.erp import Erp
from egoformats import bxml
from kuwaitpkg.aigen import ts_knots
from kuwaitpkg.pkgfmt import Pkg, get_path
from kuwaitpkg import dressing as D
import pit_space as PS

res = [r for p in sys.argv[1:] for r in Erp.read(p).resources]
K = ts_knots(bxml.parse(next(r for r in res if r.name.endswith('_ai_track.trackspacespline')).fragments[0].data()))
F = PS.PitFrame(np.array(K['pit_1'])[:, [0, 2]])
items = []
for r in res:
    if r.type != 'WOInstances':
        continue
    try:
        its = get_path(Pkg.parse(r.fragments[0].data()).root, 'instances').items
    except Exception:
        continue
    for it in its:
        Mx = D.item_matrix(it)
        if Mx is not None:
            items.append((get_path(it, 'name').text().split('$')[-1], Mx))
side = -np.sign(np.mean([F.at(M[3, [0, 2]])[2] for n, M in items if re.match(r'PitGarage\d', n)]))
g = defaultdict(list)
for n, M in items:
    if not re.match(r'(pit_perch_|PitWallCharacter|TimingBoardPlacement)', n):
        continue
    i = F.at(M[3, [0, 2]])[0]
    track = F.N[i] * side
    ang = []
    for ax in (0, 2):
        v = M[ax, [0, 2]] / np.linalg.norm(M[ax, [0, 2]])
        ang.append(np.degrees(np.arctan2(v[0] * track[1] - v[1] * track[0], v @ track)))
    g[re.sub(r'(_\d+|\d+)$', '', re.sub(r'_(current|next|previous|invite|f\d_story)_.*', '', n))].append(ang)
for k, v in sorted(g.items()):
    a = np.array(v)
    print(f"{k:32s} n{len(a):3d}  x axis {np.median(a[:,0]):+7.1f}  z axis {np.median(a[:,1]):+7.1f}  (deg from towards-track)")
