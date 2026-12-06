"""What the wheels ride on: jolt (the road height's second difference over 1 m, mm per m^2: slope-free) along the AI line and
0.8 m either side of it (where the wheels run), per 100 m and for a named stretch; and the kink angle between
neighbouring road triangles (welded edges) in that stretch.  The same for every package.
    python tools/wglen/qa/wheel_jolts.py <erp> [--at 4300-4650] [--smooth-line 20]

--smooth-line M (0.27): the AI line's gates wobble sideways by centimetres; on a 2.5 % crossfall each 5 cm is 1 mm of
height, read as several mm/m2 of "jolt" the car never feels (it doesn't follow the wobble).  M smooths the line's
plan (Gaussian, metres) before sampling, so the jolt is the road's, on every track alike.  0 = as before."""
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kmt_run  # noqa: E402

kmt_run.install()
from egoformats import bxml  # noqa: E402
from egoformats.erp import Erp  # noqa: E402
from egoformats.trn import TrackCollision, WALL_MATERIALS  # noqa: E402
from egoformats.trnquery import Ground  # noqa: E402
from kuwaitpkg import aigen as A  # noqa: E402

STEP, OFF = 0.25, (-0.8, 0.0, 0.8)


def main(argv):
    path = argv[0]
    at = [float(x) for x in argv[argv.index("--at") + 1].split("-")] if "--at" in argv else None
    path, _, trn_file = str(path).partition('@')
    e = Erp.read(path)
    tc = TrackCollision.parse(open(trn_file, 'rb').read() if trn_file else next(r for r in e.resources if r.name.endswith("physics_terrain")).fragments[0].data())
    P, ids, _ = tc.all_triangles()
    ids = np.asarray(ids).astype(str)
    keep = ~np.isin(ids, list(WALL_MATERIALS))
    g = Ground(P[keep], ids[keep], min_ny=0.3)
    sp = A.load_spline(bxml.parse(next(r for r in e.resources if r.name.endswith("_ai_track.aispline")).fragments[0].data()))
    G = np.array([sp.pos[k] for k in sp.main.gates]); G = np.vstack([G, G[:1]])
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G[:, [0, 2]], axis=0), axis=1))])
    cs = CubicSpline(t, G, bc_type="periodic")
    s = np.arange(0, t[-1], STEP)
    Q, D = cs(s), cs(s, 1)
    sm = float(argv[argv.index("--smooth-line") + 1]) if "--smooth-line" in argv else 0.0
    if sm > 0:
        from scipy.ndimage import gaussian_filter1d
        Q = Q.copy()
        for c in (0, 2):
            Q[:, c] = gaussian_filter1d(Q[:, c], sm / STEP, mode="wrap")
        D = np.gradient(Q, STEP, axis=0)
    nrm = np.c_[-D[:, 2], D[:, 0]]; nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    J = []
    for o in OFF:
        h = np.full(len(s), np.nan)
        for k, q in enumerate(Q):
            x, z = q[0] + nrm[k, 0] * o, q[2] + nrm[k, 1] * o
            hh = np.asarray(g.hits(float(x), float(z))[0], float)
            hh = hh[np.abs(hh - q[1]) < 3]
            if len(hh):
                h[k] = hh.max()
        ok = ~np.isnan(h)
        h = np.interp(np.arange(len(h)), np.nonzero(ok)[0], h[ok])
        n = int(1 / STEP)
        J.append(np.abs(np.roll(h, -n) - 2 * h + np.roll(h, n)) * 1e3)
    J = np.max(J, axis=0)                                   # the worst of the three wheel tracks
    print(Path(path).name, f"lap jolt (worst wheel track) RMS {np.sqrt((J ** 2).mean()):.2f}, p99 {np.percentile(J, 99):.1f}, "
          f"p99.9 {np.percentile(J, 99.9):.1f} mm/m2; share of the lap over 3 mm/m2: {100 * (J > 3).mean():.2f}%")
    W = int(100 / STEP)
    win = sorted(((s[i], float(np.percentile(J[i:i + W], 99)), float((J[i:i + W] > 3).mean() * 100))
                  for i in range(0, len(s) - W + 1, W)), key=lambda r: -r[1])
    print("   worst 100 m (p99 jolt, % over 3):", [(int(a), round(b, 1), round(c, 1)) for a, b, c in win[:8]])
    if at:
        k = (s >= at[0]) & (s < at[1])
        print(f"   stretch {int(at[0])}-{int(at[1])}: p99 {np.percentile(J[k], 99):.1f}, max {J[k].max():.1f}, over 3 mm/m2 {100 * (J[k] > 3).mean():.1f}%")
        for a in np.arange(at[0], at[1], 25):
            kk = (s >= a) & (s < a + 25)
            print(f"     {int(a)}: max {J[kk].max():5.1f}  over 3: {100 * (J[kk] > 3).mean():4.1f}%")


if __name__ == "__main__":
    main(sys.argv[1:])
