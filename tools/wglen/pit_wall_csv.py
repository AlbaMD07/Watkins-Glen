"""The pit wall's lane-side face, as racescenes reads it: s_pit_m,face_m,run (KMT's pit_wall_follow.py format).

    python tools/wglen/pit_wall_csv.py "<trackgen collision .obj>" <gamedata> <out.csv>

KMT measured the imported AC pit wall; Aragón's A1 has trackgen's own (object COL_PitWall), so its vertices are
projected onto the pit-lane centreline (frame: OBJ is the game frame x, y up, z = -north) and, every BIN_M, the
nearest face on the track side is taken.  Contiguous bins form a run.
"""
import csv
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

BIN_M = 2.0


def obj_vertices(path: Path, name: str) -> np.ndarray:
    V, used, cur = [], set(), None
    with open(path) as f:
        for line in f:
            if line.startswith("v "):
                V.append([float(t) for t in line.split()[1:4]])
            elif line.startswith("o "):
                cur = line.split(None, 1)[1].strip()
            elif line.startswith("f ") and cur == name:
                for t in line.split()[1:]:
                    used.add(int(t.split("/")[0]) - 1)
    V = np.array(V)
    return V[sorted(used)]


def main(argv):
    obj, gd, out = Path(argv[1]), Path(argv[2]), Path(argv[3])
    pl = list(csv.DictReader(open(gd / "pit_lane.csv", newline="")))
    S = np.array([float(r["s_pit_m"]) for r in pl])
    P = np.array([[float(r["x"]), float(r["y"])] for r in pl])
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    n = np.column_stack([-t[:, 1], t[:, 0]])                    # left of the lane's direction
    W = obj_vertices(obj, "COL_PitWall")
    W2 = np.column_stack([W[:, 0], -W[:, 2]])                   # game (x, z) -> local (x, north)
    tr = cKDTree(P)
    _, j = tr.query(W2)
    lat = ((W2 - P[j]) * n[j]).sum(1)
    side = np.sign(np.median(lat))                              # the wall's side of the lane
    s, face = S[j], np.abs(lat)
    keep = (np.sign(lat) == side) & (face < 25)
    bins = {}
    for sv, fv in zip(s[keep], face[keep]):
        b = int(sv // BIN_M)
        bins[b] = min(bins.get(b, 1e9), fv)
    rows, run, last = [], 0, None
    for b in sorted(bins):
        if last is not None and b != last + 1:
            run += 1
        rows.append(((b + 0.5) * BIN_M, bins[b], run))
        last = b
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["s_pit_m", "face_m", "run"])
        for sv, fv, k in rows:
            w.writerow([f"{sv:.2f}", f"{fv:.3f}", k])
    print(f"{len(rows)} bins, {run + 1} runs, face median {np.median([r[1] for r in rows]):.2f} m, side "
          f"{'left' if side > 0 else 'right'} of the lane")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
