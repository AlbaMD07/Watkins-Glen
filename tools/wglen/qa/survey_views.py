"""Views for a whole-track visual survey (Watkins Glen 1.0.6, the user: "render ... as much renders as you want to make
there are no visual mistakes"): driver-height views both sides every SIDE_M (kmtrender's mirrors), elevated views
every HIGH_M from 18 m up and 25 m outside the line, and the pit lane at driver height every PIT_M (its exit).

    python survey_views.py <pkg dir with kuwaitc.erp> <gamedata dir> <out views.json>
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from kmtrender import views as V

SIDE_M, HIGH_M, PIT_M = 300.0, 300.0, 40.0


def main(pkg, gd, out):
    pkg, gd = Path(pkg), Path(gd)
    vs = [v for v in V.drive_views(pkg, SIDE_M, 150.0, True) if v["name"].endswith(("_L", "_R"))]
    for v in vs:
        v["radius"] = 260.0
    X = V.racing_line(pkg)
    P, s = V.resample(X, 1.0)
    L = len(P)
    for s0 in np.arange(0.0, s[-1], HIGH_M):
        i = int(s0) % L
        t = P[(i + 5) % L] - P[(i - 5) % L]
        t = t[[0, 2]] / np.linalg.norm(t[[0, 2]])
        n = np.array([-t[1], t[0]])
        # outside of the bend: the side the line curves away from
        c = P[(i + 30) % L][[0, 2]] + P[(i - 30) % L][[0, 2]] - 2 * P[i][[0, 2]]
        if c @ n > 0:
            n = -n
        eye = P[i] + np.array([n[0] * 25 - t[0] * 20, 18.0, n[1] * 25 - t[1] * 20])
        at = P[(i + 25) % L]
        vs.append({"name": f"high_{int(s0):05d}", "eye": eye.tolist(), "at": at.tolist(), "lens": 20.0, "radius": 260.0,
                   "s": float(s0)})
    rows = list(csv.DictReader(open(gd / "pit_lane.csv", newline="")))
    Q = np.array([[float(r["x"]), float(r["z"]), -float(r["y"])] for r in rows])
    S = np.array([float(r["s_pit_m"]) for r in rows])
    for s0 in np.arange(PIT_M, S[-1] - 20, PIT_M):
        i = int(np.searchsorted(S, s0))
        j = int(np.searchsorted(S, s0 + 20))
        eye = Q[i] + [0, 1.1, 0]
        at = Q[j] + [0, 0.7, 0]
        vs.append({"name": f"pit_{int(s0):04d}", "eye": eye.tolist(), "at": at.tolist(), "lens": 24.0, "radius": 200.0,
                   "s": float(s0)})
    Path(out).write_text(json.dumps(vs, indent=1))
    print(len(vs), "views")


if __name__ == "__main__":
    main(*sys.argv[1:4])
