"""The pit lane's driving line moved towards the garages along the pit wall, so the teams' stands fit in front of the
wall, clear of the fast lane, as at Bahrain (0.50).

    python tools/wglen/pit_shift.py <pit_lane.csv in> <pit_wall_follow.csv (his wall's lane face, from the input line)>
        <pit_lane.csv out> <trackgen config.yaml> [<more yaml: overrides>]

The user (24 Nov): the teams' perches belong in the pit lane, as in F1 and at EA's Bahrain (stands 4.0 m from the
fast lane's centre, on the lane side of the pit wall).  Fenryr's pit lane AI line runs 2.8-3.7 m from his pit wall,
so a stand (~1.6 m deep, KMT f1garages: 1.1 m in front of the wall's face) reached 0.6-1.5 m from the line, over the
wall-side white line.  His pit wall carries his start booth and steel (pit s 304-682), so the wall stays; the line moves.

Along the pit wall (pit s A1..B0, smoothstep ramps A0..A1, B0..B1) every point of the line moves SHIFT_M towards the
garages, along the line's normal; the garage-side half width shrinks by as much (the garage-side edge, the boxes and
the garages stay where they are: build_all's GAR_LAT drops by SHIFT_M too); the wall-side half width grows so the
wall-side white line's centre stands LINE_FROM_FACE_M from his wall's face (in front of the stands' fronts, ~2.17 m from
it), or, where no wall stands, by as much as the line moved (that edge stays).  The paving still runs to his wall
(trackgen: pave_h follows pit_wall_follow.csv, measured again from this line).
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
import yaml

# Watkins Glen (lesson 9): LilSki's pit wall face is 4.46 m (median) from his line along the garages (pit s 263-861),
# so a stand's front (face - 2.17) would stand 2.29 m from the line; Bahrain's stands are 4.0 m from the fast lane's
# centre: the line moves 1.7 m (stands 3.99 m), over his 43 boxes (pit s 299-696) with 40 m ramps: in from 250 (the
# lane is clear of the race road from 241) and out by 740 (the lane narrows into Turn 1 after 720: garage-side paving
# 9.2 m at 720, 4.9 m at 760).  His lane is paved 21 m wide on the garage side along the boxes.
SHIFT_M = 1.7
A0, A1, B0, B1 = 250.0, 290.0, 700.0, 740.0     # pit s: ramp in, full shift, ramp out
LINE_FROM_FACE_M = 2.5
E0, E1, E2, E3 = 740.0, 770.0, 870.0, 905.0        # Aragón 0.53's exit centring: off (no evidence; as Road America)
EXIT_MAX_M = 0.0
EXIT_SMOOTH_M = 21.0
INSET_M = 0.15                                   # trackgen pit.line_inset_m default


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def main(argv):
    src, wall_csv, out = Path(argv[1]), Path(argv[2]), Path(argv[3])
    cfg = {}
    for y in argv[4:]:
        d = yaml.safe_load(open(y)) or {}
        for k, v in d.items():
            cfg[k] = {**cfg.get(k, {}), **v} if isinstance(v, dict) else v
    lw = float(cfg["lines"]["width_m"])
    ins = float(cfg.get("pit", {}).get("line_inset_m", INSET_M))
    rows = list(csv.DictReader(open(src)))
    P = np.array([[float(r["x"]), float(r["y"])] for r in rows])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    hl = np.array([float(r["half_left_m"]) for r in rows])
    hr = np.array([float(r["half_right_m"]) for r in rows])
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    left = np.column_stack([-t[:, 1], t[:, 0]])                  # input frame (x, y north): left of travel
    # which side the garages are: the wide half (Aragón: left, 13 m to the garage doors; the wall side 1.9-2.2 m)
    gl = np.median(hl[(s > A1) & (s < B0)]) > np.median(hr[(s > A1) & (s < B0)])
    g = left if gl else -left
    d = SHIFT_M * np.minimum(smooth((s - A0) / (A1 - A0)), smooth((B1 - s) / (B1 - B0)))
    f = list(csv.DictReader(open(wall_csv)))
    fs = np.array([float(r["s_pit_m"]) for r in f])
    ff = np.array([float(r["face_m"]) for r in f])
    face = np.where((s >= fs.min()) & (s <= fs.max()), np.interp(s, fs, ff), np.nan)
    hg, hw = (hl, hr) if gl else (hr, hl)
    hg_new = np.maximum(hg - d, 1.5)
    keep_edge = hw + d
    by_wall = d + face - LINE_FROM_FACE_M + ins + lw / 2
    w = d / SHIFT_M                                              # the line rule takes over with the shift
    hw_new = np.where(np.isnan(face), keep_edge, (1 - w) * keep_edge + w * np.where(np.isnan(by_wall), keep_edge, by_wall))
    # 0.53 (the user, 25 Nov: "the car still crosses the pitlane line into the track when turning left leaving the
    # pitlane", an FIA warning): from pit s ~755 his line keeps to the track side of the exit lane (track-side half
    # 2.5 -> 1.2 m, the other 3.0-6.8 m), so the route ran 0.7-1.0 m from the exit line and a car's side was over it
    # for ~50 m.  Over the exit (E0..E3, smoothstep ramps) the line moves into the middle of the lane, at most
    # EXIT_MAX_M; the lane's edges (and so the painted lines) stay.
    wide = (hg - hw) / 2.0                                      # towards the garage / outer side to the middle
    e = np.clip(wide, 0.0, EXIT_MAX_M) * np.minimum(smooth((s - E0) / (E1 - E0)), smooth((E3 - s) / (E3 - E2)))
    k = int(EXIT_SMOOTH_M / max(np.median(np.diff(s)), 1e-6)) | 1
    e = np.convolve(np.pad(e, k // 2, mode="edge"), np.ones(k) / k, mode="valid")
    e[(s < E0) | (s > E3)] = 0.0
    d = d + e
    hg_new = np.maximum(hg_new - e, 1.5)
    hw_new = hw_new + e
    P2 = P + g * d[:, None]
    hl2, hr2 = (hg_new, hw_new) if gl else (hw_new, hg_new)
    with open(out, "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["x", "y", "z", "half_left_m", "half_right_m"])
        for r, p, a, b in zip(rows, P2, hl2, hr2):
            wr.writerow([f"{p[0]:.3f}", f"{p[1]:.3f}", r["z"], f"{a:.2f}", f"{b:.2f}"])
    k = (s > A1) & (s < B0)
    fr = face[k] - LINE_FROM_FACE_M
    ke = (s > E1) & (s < E2)
    print(f"exit: line moved up to {e.max():.2f} m into the lane's middle over pit s {E0:g}-{E3:g}; track-side half "
          f"{hw_new[ke].min():.2f}-{hw_new[ke].max():.2f} (was {hw[ke].min():.2f}-{hw[ke].max():.2f})")
    print(f"shift {SHIFT_M} m towards the {'left' if gl else 'right'} (garages) over pit s {A1:g}-{B0:g} (ramps {A0:g}/{B1:g}); "
          f"wall-side half {np.nanmin(hw_new[k]):.2f}-{np.nanmax(hw_new[k]):.2f} m (was {hw[k].min():.2f}-{hw[k].max():.2f}); "
          f"garage-side half {hg_new[k].min():.2f}-{hg_new[k].max():.2f} (was {hg[k].min():.2f}-{hg[k].max():.2f}); "
          f"wall-side line {np.nanmin(fr):.2f}-{np.nanmax(fr):.2f} m from the old line, stands' fronts ~{np.nanmin(face[k]) - 2.17:.2f}-"
          f"{np.nanmax(face[k]) - 2.17:.2f}; stands' fronts from the new line {np.nanmin(face[k]) - 2.17 + SHIFT_M:.2f}-"
          f"{np.nanmax(face[k]) - 2.17 + SHIFT_M:.2f} m")


if __name__ == "__main__":
    main(sys.argv)
