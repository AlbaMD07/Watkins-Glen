"""How a package's road collision is built (reverse engineering what drives smoothly): for the road surface (SDT+ and
the run-off asphalt DDT+), per track: triangle sizes (longest xz edge), the edge flags (1 = shared with a neighbour, 0 =
open / sharp: a physics engine can treat an open edge inside a road as a real edge), whether vertices are shared within
a cell (welded) or every triangle has its own (soup), the vertex colour values, and how much the normals of neighbouring
road triangles differ (the kink angle the wheel rolls over).
    python tools/wglen/qa/trn_road_anatomy.py <erp> [<erp> ...]"""
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kmt_run  # noqa: E402

kmt_run.install()
from egoformats.erp import Erp  # noqa: E402
from egoformats.trn import TrackCollision  # noqa: E402

ROAD = ("SDT+",)


def one(path):
    path, _, trn_file = str(path).partition('@')
    e = Erp.read(path)
    trn = next(r for r in e.resources if r.name.endswith("_terrain.idf?context=physics_terrain"))
    tc = TrackCollision.parse(open(trn_file, 'rb').read() if trn_file else trn.fragments[0].data())
    edge, flags, cols, kinks = [], Counter(), Counter(), []
    nv_used, nt = 0, 0
    for c in tc.cells.values():
        sid = c.surface_ids
        m = np.isin(sid, ROAD)
        if not m.any():
            continue
        T = c.triangles[m]
        P = c.vertices[T].astype(float)
        e3 = np.linalg.norm((P - np.roll(P, 1, axis=1))[:, :, [0, 2]], axis=2)
        edge += e3.max(1).tolist()
        for f in c.tri_edges[m]:
            for b in range(3):
                flags[(int(f) >> b) & 1] += 1
        u = np.unique(T)
        nv_used += len(u); nt += len(T)
        cols.update((c.colours[u] & 0xFF).tolist())
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        # neighbours by shared vertex pairs (welded meshes only)
        ed = {}
        for i, t in enumerate(T):
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                ed.setdefault((min(a, b), max(a, b)), []).append(i)
        for v in ed.values():
            if len(v) == 2:
                kinks.append(float(np.degrees(np.arccos(np.clip(abs(n[v[0]] @ n[v[1]]), -1, 1)))))
    edge, kinks = np.array(edge), np.array(kinks)
    sh = flags[1] / max(1, flags[0] + flags[1])
    print(f"{Path(path).name}: road triangles {nt}, vertices per triangle {nv_used / max(nt, 1):.2f} (welded ~0.5-0.6, soup 3)")
    print(f"   longest edge median {np.median(edge):.2f} m, p10 {np.percentile(edge, 10):.2f}, p90 {np.percentile(edge, 90):.2f}")
    print(f"   edges flagged shared {100 * sh:.1f}%  (open {flags[0]}, shared {flags[1]})")
    print(f"   kink between neighbours (deg): median {np.median(kinks) if len(kinks) else float('nan'):.3f}, p99 "
          f"{np.percentile(kinks, 99) if len(kinks) else float('nan'):.3f}, p99.9 {np.percentile(kinks, 99.9) if len(kinks) else float('nan'):.3f}  (pairs {len(kinks)})")
    print(f"   vertex colour (low byte) most common: {cols.most_common(5)}")


for p in sys.argv[1:]:
    one(p)
