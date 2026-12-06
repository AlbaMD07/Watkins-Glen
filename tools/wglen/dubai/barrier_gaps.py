"""Drawn barriers with no collision behind them (lesson 60): cars drive through what they see.

Reads a kmtrender scene export of a package (the barriers as drawn, game coordinates) and the collision OBJ; every drawn
impact barrier / pit wall sample with no collision wall within NEAR_M is a gap; contiguous gaps (by lap s and side) of at
least MIN_RUN_M become wall lines: the barrier's front (track-side) face, every STEP_M.

    python barrier_gaps.py <scene dir> <collision obj> <gamedata> <out json>"""
import csv, json, sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

NEAR_M, MIN_RUN_M, STEP_M = 1.5, 6.0, 2.0
DRAWN = ("core_barr_impact", "core_barr_pitwall")


def main(scene, obj, gamedata, out):
    V, W, cur = [], [], None
    for ln in open(obj):
        if ln.startswith("v "):
            V.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith("o ") or ln.startswith("g "):
            cur = ln.split(None, 1)[1].strip()
        elif ln.startswith("f ") and cur in ("COL_Wall", "COL_PitWall", "COL_WallAdded"):
            W.append([int(t.split("/")[0]) - 1 for t in ln.split()[1:4]])
    V = np.array(V); T = V[np.array(W)]
    wp = np.concatenate([T[:, 0] + a * (T[:, 1] - T[:, 0]) + b * (T[:, 2] - T[:, 0])
                         for a, b in ((1 / 3, 1 / 3), (0.1, 0.1), (0.8, 0.1), (0.1, 0.8))])
    TW = cKDTree(wp[:, [0, 2]])
    cl = list(csv.DictReader(open(Path(gamedata) / "centerline.csv")))
    S = np.array([float(r["s_m"]) for r in cl]); C = np.array([[float(r["x"]), -float(r["y"])] for r in cl])
    Tn = np.roll(C, -1, 0) - C; Tn /= np.linalg.norm(Tn, axis=1)[:, None]; N = np.c_[Tn[:, 1], -Tn[:, 0]]
    TC = cKDTree(C)
    g = json.load(open(Path(scene) / "groups.json")); z = np.load(Path(scene) / "scene.npz")
    P = np.concatenate([z[x["id"] + "_P"].reshape(-1, 3, 3).mean(1) for x in g if x["material"].startswith(DRAWN)])
    d, _ = TW.query(P[:, [0, 2]])
    _, i = TC.query(P[:, [0, 2]]); s = S[i]; lat = np.einsum("ij,ij->i", P[:, [0, 2]] - C[i], N[i])
    gap = d > NEAR_M
    lines = []
    for side in (-1, 1):
        m = gap & (np.sign(lat) == side)
        bins = np.unique(np.floor(s[m] / STEP_M).astype(int))
        runs, cur_run = [], []
        for b in bins:
            if cur_run and b - cur_run[-1] > 2:
                runs.append(cur_run); cur_run = []
            cur_run.append(b)
        if cur_run:
            runs.append(cur_run)
        for r in runs:
            if (r[-1] - r[0] + 1) * STEP_M < MIN_RUN_M:
                continue
            pts = []
            for b in range(r[0], r[-1] + 1):
                k = m & (np.floor(s / STEP_M).astype(int) == b)
                if not k.any():
                    continue
                j = np.where(k)[0][np.argmin(np.abs(lat[k]))]          # the front face: nearest the track
                pts.append([float(P[j, 0]), float(P[j, 2])])
            if len(pts) >= 3:
                lines.append({"side": "L" if side > 0 else "R", "s_from": round(r[0] * STEP_M), "s_to": round((r[-1] + 1) * STEP_M),
                              "lat_median": round(float(np.median(np.abs(lat[m & (np.floor(s / STEP_M).astype(int) >= r[0]) & (np.floor(s / STEP_M).astype(int) <= r[-1])]))), 1),
                              "xz": pts})
    rep = {"near_m": NEAR_M, "samples": int(len(P)), "gap_samples": int(gap.sum()), "lines": lines}
    Path(out).write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k != "lines"}))
    for l in lines:
        print(l["side"], l["s_from"], l["s_to"], "lat", l["lat_median"], len(l["xz"]), "points")


if __name__ == "__main__":
    main(*sys.argv[1:])
