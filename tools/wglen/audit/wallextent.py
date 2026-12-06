"""The real extent of what stands by the pit wall: every instance's mesh (LOD 0) in pit_1's frame along the boxes.

    python wallextent.py <erp with trackspace> [<more erps: layers, models>]

Per name pattern: lateral from pit_1 of the mesh's nearest and farthest points (+ = towards the track), and its
height over pit_1; placements with no mesh (animated crew) give their point.  Also the collision wall's face."""
import re
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import kmt_run; kmt_run.install()
sys.path.insert(0, str(pathlib.Path(kmt_run.__file__).resolve().parents[2] / "vendor/kuwait-f1-mod/tools/render"))
from collections import defaultdict
import numpy as np
from egoformats.erp import Erp
from egoformats import bxml
from egoformats.trn import TrackCollision, WALL_MATERIALS
from scipy.spatial import cKDTree
from kuwaitpkg.aigen import ts_knots
from kuwaitpkg.pkgfmt import Pkg, get_path
from kuwaitpkg import dressing as D
from kmtrender.scene import Models
import pit_space as PS

ers = [Erp.read(p) for p in sys.argv[1:]]
res = [r for e in ers for r in e.resources]


class Merged:
    resources = res


M = Models(Merged)
K = ts_knots(bxml.parse(next(r for r in res if r.name.endswith('_ai_track.trackspacespline')).fragments[0].data()))
pit3 = np.array(K['pit_1'])
F = PS.PitFrame(pit3[:, [0, 2]])
seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pit3[:, [0, 2]], axis=0), axis=1))]
yy = np.interp(F.ss, seg, pit3[:, 1])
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
        if Mx is None:
            continue
        items.append((r.name.split('/')[-1].split('-', 1)[-1], get_path(it, 'name').text().split('$')[-1], it, Mx))
side = -np.sign(np.mean([F.at(Mx[3, [0, 2]])[2] for l, n, it, Mx in items if re.match(r'PitGarage\d', n)]))
box = [F.at(Mx[3, [0, 2]])[1] for l, n, it, Mx in items if re.match(r'PitBox\d', n)]
s0, s1 = min(box) - 10, max(box) + 10


def lat_of(P):
    _, i = F.tree.query(P[:, [0, 2]])
    return ((P[:, [0, 2]] - F.P[i]) * F.N[i]).sum(1) * side, i


g = defaultdict(list)
for l, n, it, Mx in items:
    i0, s, lat, d = F.at(Mx[3, [0, 2]])
    if not (s0 <= s <= s1 and -1 < lat * side < 9):
        continue
    key = (l[:30], re.sub(r'\d+', '#', n)[:44])
    mv = get_path(it, 'overrides.Model.model')
    parts = M.parts(D.item_model(it)) if mv is not None else None
    if parts:
        T = np.concatenate([p[0].reshape(-1, 3) for p in parts])
        Pw = (np.c_[T, np.ones(len(T))] @ Mx)[:, :3]
        la, ii = lat_of(Pw)
        h = Pw[:, 1] - yy[ii]
        g[key].append((la.min(), la.max(), h.min(), h.max(), lat * side))
    else:
        g[key].append((lat * side, lat * side, Mx[3, 1] - yy[i0], Mx[3, 1] - yy[i0], lat * side))
for (l, n), v in sorted(g.items(), key=lambda kv: np.median([a[0] for a in kv[1]])):
    a = np.array(v)
    print(f"{l:30s} {n:44s} n{len(a):3d}  lat {np.median(a[:,0]):5.2f} .. {np.median(a[:,1]):5.2f}  "
          f"(origin {np.median(a[:,4]):5.2f})  h {np.median(a[:,2]):5.2f} .. {np.median(a[:,3]):5.2f}")
# the collision wall's lane face along the boxes
tr = next((r for r in res if r.name.endswith('terrain.idf?context=physics_terrain')), None)
if tr is not None:
    tc = TrackCollision.parse(tr.fragments[0].data())
    P, ids, _ = tc.all_triangles()
    Wt = P[np.isin(ids, list(WALL_MATERIALS))].reshape(-1, 3)
    la, ii = lat_of(Wt)
    sel = (F.ss[ii] >= s0) & (F.ss[ii] <= s1) & (la > 0) & (la < 9)
    print(f"collision wall vertices on the track side along the boxes: lat p5 {np.percentile(la[sel],5):.2f} "
          f"median {np.median(la[sel]):.2f} p95 {np.percentile(la[sel],95):.2f}")
