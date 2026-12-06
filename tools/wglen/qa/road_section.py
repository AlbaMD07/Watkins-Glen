"""The cross-section of any package's road collision (the asphalt, SDT+), sampled across the road along its AI line:
per metre of lap, a straight-line fit across +-W m (the crossfall, %) and a quadratic's curvature (a crown shows as a
ridge: the middle higher than the line through the sides, mm), the fit's residual, and how fast the crossfall turns
(twist, % per metre).  The same method for every track, to read how EA builds its road.
    python tools/wglen/qa/road_section.py <erp> [<erp> ...]"""
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kmt_run  # noqa: E402

kmt_run.install()
from egoformats import bxml  # noqa: E402
from egoformats.erp import Erp  # noqa: E402
from egoformats.trn import TrackCollision  # noqa: E402
from egoformats.trnquery import Ground  # noqa: E402
from kuwaitpkg import aigen as A  # noqa: E402

W = 4.5


def one(path):
    path, _, trn_file = str(path).partition('@')
    e = Erp.read(path)
    P, ids, _ = TrackCollision.parse(open(trn_file, 'rb').read() if trn_file else next(r for r in e.resources if r.name.endswith("physics_terrain")).fragments[0].data()).all_triangles()
    ids = np.asarray(ids).astype(str)
    g = Ground(P[ids == "SDT+"], min_ny=0.3)
    sp = A.load_spline(bxml.parse(next(r for r in e.resources if r.name.endswith("_ai_track.aispline")).fragments[0].data()))
    G = np.array([sp.pos[k] for k in sp.main.gates]); G = np.vstack([G, G[:1]])
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G[:, [0, 2]], axis=0), axis=1))]
    cs = CubicSpline(t, G, bc_type="periodic")
    s = np.arange(0, t[-1], 1.0)
    Q, D = cs(s), cs(s, 1)
    nrm = np.c_[-D[:, 2], D[:, 0]]; nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    d = np.linspace(-W, W, 13)
    slope, crown, res = [], [], []
    for i, q in enumerate(Q):
        hs = []
        for x in d:
            hh = np.asarray(g.hits(float(q[0] + nrm[i, 0] * x), float(q[2] + nrm[i, 1] * x))[0], float)
            hh = hh[np.abs(hh - q[1]) < 2]
            hs.append(hh.max() if len(hh) else np.nan)
        hs = np.array(hs); ok = np.isfinite(hs)
        if ok.all():
            a2, a1, a0 = np.polyfit(d, hs, 2)
            slope.append(a1 * 100); crown.append(-a2 * W * W * 1000)       # mm the middle stands above the chord
            res.append(float(np.std(hs - np.polyval([a2, a1, a0], d)) * 1000))
        else:
            slope.append(np.nan); crown.append(np.nan); res.append(np.nan)
    slope, crown, res = np.array(slope), np.array(crown), np.array(res)
    ok = np.isfinite(slope)
    tw = np.abs(np.diff(slope[ok]))
    print(f"{Path(path).name}: sections {ok.sum()} of {len(s)}")
    print(f"   crossfall % : |median| {np.median(np.abs(slope[ok])):.2f}, p10..p90 {np.percentile(slope[ok], 10):.2f}..{np.percentile(slope[ok], 90):.2f}")
    print(f"   crown (middle above the chord, mm): median {np.median(crown[ok]):.1f}, p10..p90 {np.percentile(crown[ok], 10):.1f}..{np.percentile(crown[ok], 90):.1f}")
    print(f"   residual after a quadratic (mm): median {np.median(res[ok]):.2f}, p99 {np.percentile(res[ok], 99):.2f}")
    print(f"   twist (% per m): median {np.median(tw):.3f}, p99 {np.percentile(tw, 99):.3f}, max {tw.max():.3f}")


for p in sys.argv[1:]:
    one(p)
