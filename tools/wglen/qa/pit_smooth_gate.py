"""Gate: the pit lane's driven surface is smooth (Watkins Glen 1.0.6, lesson 37: 1.0.5's exit was "like driving down
stairs", a 1.9 m drop in 6 m and a +-0.13 m saw, which lint never judged: collision.steps leaves the pit lane out).

Along the game's pit line (gamedata pit_lane.csv), every 0.25 m at five offsets (-2.5 .. +2.5 m), the top collision
surface; each point against a parabola fitted over the 10 m round it.  Fails over MAX_BUMP_M anywhere, or when fewer
than 90 % of the points find ground (not measured).

    python pit_smooth_gate.py <package dir> <gamedata dir>          (kmt_run: CODE)
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

MAX_BUMP_M = 0.06            # 1.0.5: 0.44 at the exit; the garages' straight 0.009; 1.0.6's exit 0.04 (16 m cells)
OFFSETS = (-2.5, -1.25, 0.0, 1.25, 2.5)
HALF = 20                    # samples each side (5 m)


def main(pkg, gd):
    from kuwaitpkg.lint import Ctx
    cx = Ctx(Path(pkg), Path(gd))
    rows = list(csv.DictReader(open(Path(gd) / "pit_lane.csv", newline="")))
    G = np.array([[float(r["x"]), -float(r["y"])] for r in rows])
    Z = np.array([float(r["z"]) for r in rows])
    S = np.array([float(r["s_pit_m"]) for r in rows])
    T = np.gradient(G, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    N = np.c_[-T[:, 1], T[:, 0]]
    ss = np.arange(S[0] + 1, S[-1] - 1, 0.25)
    P = np.column_stack([np.interp(ss, S, G[:, k]) for k in range(2)])
    Nn = np.column_stack([np.interp(ss, S, N[:, k]) for k in range(2)])
    Zr = np.interp(ss, S, Z)
    x = np.arange(-HALF, HALF + 1) * 0.25
    worst, n_pts, n_hit = [], 0, 0
    for off in OFFSETS:
        h = np.full(len(ss), np.nan)
        for i, (p, n, z) in enumerate(zip(P, Nn, Zr)):
            y, _ = cx.top(*(p + n * off), z, window=3.0)
            h[i] = np.nan if y is None else y
        n_pts += len(h)
        n_hit += int(np.isfinite(h).sum())
        for i in range(HALF, len(h) - HALF):
            seg = h[i - HALF:i + HALF + 1]
            ok = np.isfinite(seg)
            if ok.sum() < 2 * HALF or not np.isfinite(h[i]):
                continue
            d = h[i] - np.polyval(np.polyfit(x[ok], seg[ok], 2), 0.0)
            if abs(d) > MAX_BUMP_M * 0.5:
                worst.append((round(float(abs(d)), 3), round(float(ss[i]), 1), off))
    worst.sort(reverse=True)
    top = max((w[0] for w in worst), default=0.0)
    measured = n_hit >= 0.9 * n_pts
    ok = measured and top <= MAX_BUMP_M
    print(json.dumps({"gate": "pit_smooth", "pass": ok, "measured_points": n_hit, "of": n_pts, "max_bump_m": top,
                      "limit_m": MAX_BUMP_M, "worst": worst[:10]}))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main(*sys.argv[1:3])
