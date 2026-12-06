"""Road bumpiness of any package's collision, along its own AI line (same method for every track).

    python tools/wglen/qa/bumps_any.py <erp> [<erp> ...]

Top road height every 0.25 m along a periodic spline through the AI route's gates; residual after a 10 m running
mean: RMS (mm), 95th / 99.9th percentile |residual|, and the RMS of the height's second difference over 1 m
(mm per m^2: facet kinks and short bumps, what jolts the car).
"""
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import uniform_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kmt_run  # noqa: E402

kmt_run.install()
from egoformats import bxml  # noqa: E402
from egoformats.erp import Erp  # noqa: E402
from egoformats.trn import TrackCollision, WALL_MATERIALS  # noqa: E402
from egoformats.trnquery import Ground  # noqa: E402
from kuwaitpkg import aigen as A  # noqa: E402

STEP = 0.25


def one(path):
    path, _, trn_file = str(path).partition("@")             # <erp>@<trn>: that package's AI line on another TRN
    e = Erp.read(path)
    trn = next(r for r in e.resources if r.name.endswith("_terrain.idf?context=physics_terrain"))
    ai = next(r for r in e.resources if r.name.endswith("_ai_track.aispline"))
    data = Path(trn_file).read_bytes() if trn_file else trn.fragments[0].data()
    P, ids, _ = TrackCollision.parse(data).all_triangles()
    ids = np.asarray(ids).astype(str)
    g = Ground(P[~np.isin(ids, list(WALL_MATERIALS))], min_ny=0.3)
    sp = A.load_spline(bxml.parse(ai.fragments[0].data()))
    G = np.array([sp.pos[k] for k in sp.main.gates])
    G = np.vstack([G, G[:1]])
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G[:, [0, 2]], axis=0), axis=1))])
    cs = CubicSpline(t, G, bc_type="periodic")
    s = np.arange(0, t[-1], STEP)
    Q = cs(s)
    h = np.full(len(s), np.nan)
    for k, q in enumerate(Q):
        hh, _ = g.hits(float(q[0]), float(q[2]))
        hh = np.asarray(hh, float)
        hh = hh[np.abs(hh - q[1]) < 3]
        if len(hh):
            h[k] = hh.max()
    ok = ~np.isnan(h)
    h = np.interp(np.arange(len(h)), np.nonzero(ok)[0], h[ok])
    r = h - uniform_filter1d(h, int(10 / STEP), mode="wrap")
    n = int(1 / STEP)
    d2 = (np.roll(h, -n) - 2 * h + np.roll(h, n)) / 1.0
    a = np.abs(r)
    if len(sys.argv) and "--spots" in sys.argv:
        k = np.abs(d2) > 0.006
        idx = np.nonzero(k)[0]
        cl = []
        for i in idx:
            if cl and s[i] - cl[-1][1] < 15:
                cl[-1][1] = s[i]; cl[-1][2] = max(cl[-1][2], abs(d2[i])); cl[-1][3] += 1
            else:
                cl.append([s[i], s[i], abs(d2[i]), 1, Q[i]])
        cl.sort(key=lambda c: -c[2])
        for c in cl[:25]:
            print(f"  s {c[0]:7.1f}-{c[1]:7.1f}  peak {c[2]*1e3:5.1f}  n {c[3]:3d}  at x {c[4][0]:.1f} z {c[4][2]:.1f}")
    return {"lap_m": round(float(t[-1])), "missing": int((~ok).sum()), "rms_mm": round(float(np.sqrt((r ** 2).mean()) * 1e3), 2),
            "p95_mm": round(float(np.percentile(a, 95) * 1e3), 1), "p999_mm": round(float(np.percentile(a, 99.9) * 1e3), 1),
            "curv_rms_mm_m2": round(float(np.sqrt((d2 ** 2).mean()) * 1e3), 2),
            "curv_p999": round(float(np.percentile(np.abs(d2), 99.9) * 1e3), 1)}


for p in [a for a in sys.argv[1:] if not a.startswith("--")]:
    print(Path(p).name, one(p), flush=True)
