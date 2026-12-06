"""Watkins Glen: the pit lane measured against the race road (inputs of trackgen's pit block; no value by eye).

    python tools/wglen/pit_measure.py <inputs dir>

Per pit AI point: pit s, the track s it sits beside, and its clearance from the race road's asphalt edge (lateral
distance from the centreline minus that side's asphalt half-width).  Leaves = first point after which the lane stays
over HALF_CAR_M clear of the road; rejoins (the merge) = the first point after the boxes back within HALF_CAR_M of
the edge (Road America lesson 20).  Also the pit s of LilSki's 43 boxes and of the finish line.
"""
import csv, json, sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

HALF_CAR_M = 1.0


def main(d):
    d = Path(d)
    C = np.array([[float(r["x"]), float(r["y"])] for r in csv.DictReader((d / "centerline.csv").open())])
    sC = np.arange(len(C), dtype=float)
    W = np.array([[float(r["x"]), float(r["y"]), float(r["half_left_m"]), float(r["half_right_m"])] for r in csv.DictReader((d / "width_asph.csv").open())])
    rows = list(csv.DictReader((d / "pit_lane.csv").open()))
    P = np.array([[float(r["x"]), float(r["y"])] for r in rows])
    sp = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    t = np.roll(C, -1, 0) - np.roll(C, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]
    n = np.column_stack([-t[:, 1], t[:, 0]])
    _, j = cKDTree(C).query(P)
    lat = ((P - C[j]) * n[j]).sum(1)
    _, wi = cKDTree(W[:, :2]).query(C[j])
    half = np.where(lat > 0, W[wi, 2], W[wi, 3])
    clear = np.abs(lat) - half
    mk = json.loads((d / "markers.json").read_text())
    _, bi = cKDTree(P).query(np.array([b["xyz"][:2] for b in mk["pit_boxes"]]))
    box_s = np.sort(sp[bi])
    away = clear > HALF_CAR_M
    first_box = int(np.searchsorted(sp, box_s[0]))
    leave = int(np.flatnonzero(~away[:first_box])[-1]) + 1 if (~away[:first_box]).any() else 0
    last_box = int(np.searchsorted(sp, box_s[-1]))
    back = np.flatnonzero(~away[last_box:])
    merge = last_box + int(back[0]) if len(back) else len(P) - 1
    _, fi = cKDTree(P).query(mk["finish_line"]["center"][:2])
    rep = dict(pit_length_m=round(float(sp[-1]), 1), leaves_race_road=dict(pit_s=round(float(sp[leave]), 1), track_s=int(sC[j[leave]]), xy=P[leave].round(3).tolist()),
               merge=dict(pit_s=round(float(sp[merge]), 1), track_s=int(sC[j[merge]]), xy=P[merge].round(3).tolist()),
               boxes=dict(n=len(box_s), first_pit_s=round(float(box_s[0]), 1), last_pit_s=round(float(box_s[-1]), 1),
                          pitch_m=round(float(np.median(np.diff(box_s))), 2), middle_pit_s=round(float((box_s[0] + box_s[-1]) / 2), 1)),
               finish_line_pit_s=round(float(sp[fi]), 1), side="left of lane = track" if np.median(lat) < 0 else "right")
    def at(s):
        k = int(np.searchsorted(sp, s)); return P[min(k, len(P) - 1)].round(3).tolist()
    rep["xy_at"] = {str(s): at(s) for s in (rep["merge"]["pit_s"] - 20,)}
    print(json.dumps(rep, indent=1))
    (d / "pit_measure.json").write_text(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
