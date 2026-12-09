"""The pit lane's heights past the garages, from LilSki's own pit lane (Watkins Glen 1.0.6, lesson 37).

The user (1.0.5): "coming out of the pitlane the tarmac's decline into the actual race tarmac is not smooth at all,
it's like driving down stairs".  trackgen gives the pit surface (drawn and collision), its lines, its wall and the
game's pit line the height of the race road's nearest point (`Builder.ground_z`).  Past the garages the lane leaves the
road and runs up to 37 m outside Turn 1 (pit s 760-870); there the nearest point of the road jumps across the corner
(track s 319 -> 359 between pit s 816 and 822) and flips back and forth along the lane's outer half: the lane fell
1.9 m in 6 m (a 20 % ramp between two 4.5 % grades, kinks at both ends) and its outer half had a +-0.13 m saw every
3-5 m (pit s 783-805).  LilSki's pit lane AI line, the lane he drew, falls evenly there (6-7 %).

Inside WINDOW the lane takes the shape of his line: his heights plus an offset that runs linearly from ours at one end
to ours at the other (his line sits 0.1-0.4 m above the road all round: his AI points, not the asphalt), smoothed over
SMOOTH_M and blended into ours over RAMP_M at both ends, so the garages, the boxes and the merge keep their heights.
Across the lane it is flat (as trackgen's own lane is, near enough: 0.5 % fall).  Points more than REACH_M from the
lane's centre are left alone.  `kmt_run.py` routes trackgen's pit call sites through `fix`.
"""
from __future__ import annotations

import csv

import numpy as np

WINDOW = (745.0, 878.0)      # pit s: from the end of the pit wall's straight run to the merge (pit s 882)
RAMP_M = 15.0                # blend into trackgen's own heights at both ends
SMOOTH_M = 6.0               # Gaussian sigma along the lane
REACH_M = 20.0               # full effect within this distance of the lane's centre ...
FADE_M = 10.0                # ... fading to none over the next FADE_M


def _smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _profile(b):
    """(tree, seg, zn, w) along the lane's centre, cached on the builder."""
    if getattr(b, "_wg_pit_z", None) is not None:
        return b._wg_pit_z
    from scipy.ndimage import gaussian_filter1d
    from scipy.spatial import cKDTree
    from trackgen.config import resolve_path
    c, seg = np.asarray(b.pit["center"], float), np.asarray(b.pit["seg"], float)
    rows = list(csv.DictReader(open(resolve_path(b.cfg, b.cfg["pit"]["centerline"]), newline="")))
    H = np.array([[float(r["x"]), float(r["y"]), float(r["z"])] for r in rows])
    hs = np.r_[0, np.cumsum(np.linalg.norm(np.diff(H[:, :2], axis=0), axis=1))]
    dense = np.arange(0.0, hs[-1], 0.25)
    D = np.column_stack([np.interp(dense, hs, H[:, k]) for k in range(3)])
    zh = D[cKDTree(D[:, :2]).query(c)[1], 2]                       # his height beside each of our lane's points
    zo = b.ground_z(c, drop=0.01, slope=0.005, cap=0.5)              # ours (trackgen's)
    a, e = WINDOW
    end = lambda s0: float(np.mean((zo - zh)[np.abs(seg - s0) <= 4.0]))
    oa, oe = end(a), end(e)
    off = oa + (oe - oa) * np.clip((seg - a) / (e - a), 0, 1)
    step = float(np.median(np.diff(seg)))
    zn = gaussian_filter1d(zh + off, SMOOTH_M / step, mode="nearest")
    w = _smoothstep((seg - a) / RAMP_M) * _smoothstep((e - seg) / RAMP_M)
    zn = zo + w * (zn - zo)                                          # outside the window: trackgen's own
    b._wg_pit_z = (cKDTree(c), seg, zn, w)
    b.info["wg_pit_height"] = {"window": list(WINDOW), "offset_ends_m": [round(oa, 3), round(oe, 3)],
                               "max_change_m": round(float(np.max(np.abs(zn - zo))), 3)}
    return b._wg_pit_z


def fix(b, xy, base):
    """`base` (trackgen's heights at xy, (n,)) with the lane's own height inside WINDOW."""
    if getattr(b, "pit", None) is None:
        return base
    tree, seg, zn, w = _profile(b)
    xy = np.asarray(xy, float).reshape(-1, 2)
    d, i = tree.query(xy)
    k = w[i] * (1.0 - _smoothstep((d - REACH_M) / FADE_M))
    base = np.asarray(base, float)
    return base + k * (zn[i] - base)


KEEP_M, KEEP_FADE_M = 2.0, 4.0   # lesson 43: ground this close to the race road's edge keeps its height


def fix_off(b, xy, base):
    """`fix` for the ground beside the lane (trackgen's run-off zones and terrain apron, lesson 43): the same heights,
    so the ground meets the moved lane and paddock, but none of it within KEEP_M of the race road's edge (fading in
    over KEEP_FADE_M), so the road, kerbs and their run-off keep the heights they were drawn to meet."""
    if getattr(b, "pit", None) is None:
        return base
    xy = np.asarray(xy, float).reshape(-1, 2)
    base = np.asarray(base, float)
    new = fix(b, xy, base)
    _, idx = b._tree.query(xy)
    f = b._fr1
    d = np.einsum("ij,ij->i", xy - f.p[idx, :2], f.n[idx])
    excess = np.maximum(np.where(d >= 0, d - b._hl1[idx], -d - b._hr1[idx]), 0)
    k = _smoothstep((excess - KEEP_M) / KEEP_FADE_M)
    return base + k * (new - base)
