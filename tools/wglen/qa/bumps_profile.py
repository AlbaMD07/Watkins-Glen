"""Where along the lap the road is rough, in three wavelength bands, for any package (the same method for every track):
the collision's top road height every 0.25 m along a periodic spline through the AI route's gates, then
  short   residual after a 2 m running mean        (facets, steps: a buzz / jolt)
  mid     2 m mean minus the 10 m mean             (bumps a car feels as hits)
  long    10 m mean minus the 50 m mean            (swells: the car floats and lands, worst at speed)
RMS per 100 m window (mm), the worst windows listed, and a lap summary; `--at a-b` prints that stretch (lap m from the
route's start) in 25 m steps.  Also the road triangles' size (median longest edge) and which surface ids carry the line.
    python tools/wglen/qa/bumps_profile.py <erp> [--at 4300-4650]"""
import sys
from collections import Counter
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


def profile(path):
    e = Erp.read(path)
    trn = next(r for r in e.resources if r.name.endswith("_terrain.idf?context=physics_terrain"))
    ai = next(r for r in e.resources if r.name.endswith("_ai_track.aispline"))
    P, ids, _ = TrackCollision.parse(trn.fragments[0].data()).all_triangles()
    ids = np.asarray(ids).astype(str)
    keep = ~np.isin(ids, list(WALL_MATERIALS))
    Pk, ik = P[keep], ids[keep]
    g = Ground(Pk, ik, min_ny=0.3)
    sp = A.load_spline(bxml.parse(ai.fragments[0].data()))
    G = np.array([sp.pos[k] for k in sp.main.gates])
    G = np.vstack([G, G[:1]])
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G[:, [0, 2]], axis=0), axis=1))])
    cs = CubicSpline(t, G, bc_type="periodic")
    s = np.arange(0, t[-1], STEP)
    Q = cs(s)
    h = np.full(len(s), np.nan)
    surf = []
    tri_edge = []
    for k, q in enumerate(Q):
        hh, tt = g.hits(float(q[0]), float(q[2]))
        hh = np.asarray(hh, float)
        sel = np.abs(hh - q[1]) < 3
        if sel.any():
            j = int(np.argmax(np.where(sel, hh, -1e9)))
            h[k] = hh[j]
            ti = np.asarray(tt)[j]
            surf.append(str(ik[ti]))
            T = Pk[ti]
            tri_edge.append(float(max(np.linalg.norm((T[a] - T[b])[[0, 2]]) for a, b in ((0, 1), (1, 2), (2, 0)))))
    ok = ~np.isnan(h)
    h = np.interp(np.arange(len(h)), np.nonzero(ok)[0], h[ok])
    odd = lambda m: int(m / STEP) | 1          # noqa: E731  an even window shifts the mean half a sample: on a 2%
    m2 = uniform_filter1d(h, odd(2), mode="wrap")              # grade that read as 2.5 mm of "roughness" (0.26 check)
    m10 = uniform_filter1d(h, odd(10), mode="wrap")
    m50 = uniform_filter1d(h, odd(50), mode="wrap")
    bands = {"short": h - m2, "mid": m2 - m10, "long": m10 - m50}
    return s, h, bands, Counter(surf), np.array(tri_edge)


def main(argv):
    path = [a for a in argv if not a.startswith("--") and "-" not in a.split("/")[-1][:1]][0]
    at = argv[argv.index("--at") + 1] if "--at" in argv else None
    s, h, b, surf, te = profile(path)
    W = int(100 / STEP)
    win = []
    for i in range(0, len(s) - W + 1, W):
        win.append((s[i], *[float(np.sqrt((b[k][i:i + W] ** 2).mean()) * 1e3) for k in ("short", "mid", "long")]))
    win = np.array(win)
    print(Path(path).name, "lap", round(float(s[-1])), "m")
    print("  lap RMS mm  short %.2f  mid %.2f  long %.2f" % tuple(float(np.sqrt((b[k] ** 2).mean()) * 1e3) for k in ("short", "mid", "long")))
    print("  worst 100 m windows (mid+long):")
    for r in sorted(win, key=lambda r: -(r[2] + r[3]))[:6]:
        print("    s %5.0f  short %.2f  mid %.2f  long %.2f" % tuple(r))
    print("  road triangles under the line: median longest edge %.2f m (p90 %.2f); surfaces %s" %
          (np.median(te), np.percentile(te, 90), dict(surf.most_common(4))))
    if at:
        a0, a1 = (float(x) for x in at.split("-"))
        print(f"  stretch {at} m, every 25 m: s | height m | short / mid / long RMS mm")
        for x in np.arange(a0, a1, 25):
            k = (s >= x) & (s < x + 25)
            print("    %5.0f  %7.2f  %5.2f %5.2f %5.2f" % (x, h[k].mean(), *[float(np.sqrt((b[q][k] ** 2).mean()) * 1e3) for q in ("short", "mid", "long")]))


if __name__ == "__main__":
    main(sys.argv[1:])
