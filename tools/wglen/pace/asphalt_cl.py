"""Aragón: the line solver's centreline and edges from the asphalt (Sochi's asphalt_cl.py, adapted).

Input: trackgen's gamedata (centerline.csv every 1 m with the white-line widths, racing_line.csv: trackgen's
minimum-curvature line as the solver's first guess) and the package's collision (lint.Ctx).
Each edge ends at the first surface that isn't asphalt (SDT+; painted markings MKNG count as asphalt, lesson 5)
or 0.15 m past the white line, whichever comes first; then the narrowest of each sample and its neighbours.

Aragón differs from Sochi in one place: Sochi's re-centring (step 1) measured the raw asphalt out to 30 m.  On
Aragón's start-finish straight the asphalt runs on into the pit lane and paved run-off (SDT+ to 12 m and more),
which would pull the centre off the road; so step 1 is bounded by the white lines too.  (The collision was built
from this centreline, so the centre barely moves; the step is kept for the edges' sake.)
Writes $PACE_WORK/gamedata_asph/ (centerline.csv, racing_line.csv, pit_lane.csv, corners.csv) and asph_raw.npy."""
import csv, shutil, sys
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d, minimum_filter1d
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ar_common as C
import kuwaitpkg.lint as L

ASPHALT = ("SDT+", "MKNG")
OUT = C.WORK / "gamedata_asph"; OUT.mkdir(parents=True, exist_ok=True)
GW = C.GAMEDATA
cx = L.Ctx(C.PKG, GW)
cl = list(csv.DictReader(open(GW / "centerline.csv")))
S = np.array([float(r["s_m"]) for r in cl]); XY = np.array([[float(r["x"]), float(r["y"])] for r in cl])
Zg = np.array([float(r["z"]) for r in cl]); NG = np.array([[float(r["nx"]), float(r["ny"])] for r in cl])
WL = np.array([float(r["width_left_m"]) for r in cl]); WR = np.array([float(r["width_right_m"]) for r in cl])
Lap = float(S[-1] + np.linalg.norm(XY[0] - XY[-1]))


def surf(p, z):
    return cx.top(p[0], -p[1], z, window=3.0)


def extent(Cp, n, z, side, lim):
    last, y = 0.0, z
    for d in np.arange(0, lim, 0.25):
        h, sid = surf(Cp + n * side * d, y)
        if sid not in ASPHALT:
            break
        last, y = d, h
    return last


def frame(xy):
    t = np.roll(xy, -1, 0) - np.roll(xy, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]
    return t, np.stack([-t[:, 1], t[:, 0]], 1)


WLP, WRP = XY + NG * WL[:, None], XY - NG * WR[:, None]


def seg_hit(P, d, poly):
    """distance along ray P + t d (t >= 0) to the first crossing of closed polyline poly, else inf"""
    a, b = poly, np.roll(poly, -1, 0); e = b - a
    den = d[0] * e[:, 1] - d[1] * e[:, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = ((a[:, 0] - P[0]) * e[:, 1] - (a[:, 1] - P[1]) * e[:, 0]) / den
        u = ((a[:, 0] - P[0]) * d[1] - (a[:, 1] - P[1]) * d[0]) / den
    ok = (t >= 0) & (u >= 0) & (u <= 1) & np.isfinite(t)
    return t[ok].min() if ok.any() else np.inf


def main():
    # 1) gate frame: asphalt bounded by the white lines (+0.15 m) -> asphalt-centred points
    el = np.array([extent(XY[i], NG[i], Zg[i], 1, WL[i] + 0.4) for i in range(len(cl))])
    er = np.array([extent(XY[i], NG[i], Zg[i], -1, WR[i] + 0.4) for i in range(len(cl))])
    el, er = np.minimum(el, WL + 0.15), np.minimum(er, WR + 0.15)
    mid = XY + NG * ((el - er) / 2)[:, None]
    # 2) resample every 2.5 m, smooth lightly, new normals
    seg = np.linalg.norm(np.diff(np.r_[mid, mid[:1]], axis=0), axis=1); sm = np.r_[0, np.cumsum(seg)]
    Lm = sm[-1]; n = int(round(Lm / 2.5)); s = np.arange(n) * Lm / n
    P = np.stack([np.interp(s, sm, np.r_[mid[:, i], mid[0, i]]) for i in range(2)], 1)
    P = gaussian_filter1d(P, 2.0, axis=0, mode="wrap")
    T, N = frame(P)
    near = np.argmin(((P[:, None, :] - XY[None]) ** 2).sum(2), 1); Z = Zg[near]
    # 3) edges along the new normals
    eL = np.zeros(n); eR = np.zeros(n)
    for i in range(n):
        for side, arr, poly, wref in ((1, eL, WLP, WL), (-1, eR, WRP, WR)):
            w = seg_hit(P[i], N[i] * side, poly) + 0.15
            a = extent(P[i], N[i], Z[i], side, min(30.0, (w if np.isfinite(w) else wref[near[i]]) + 0.5))
            arr[i] = min(a, w)
    eL2 = minimum_filter1d(eL, 3, mode="wrap"); eR2 = minimum_filter1d(eR, 3, mode="wrap")
    seg = np.linalg.norm(np.roll(P, -1, 0) - P, axis=1); s = np.r_[0, np.cumsum(seg)[:-1]]
    with open(OUT / "centerline.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["s_m", "x", "y", "z", "nx", "ny", "tx", "ty", "width_left_m", "width_right_m"])
        for i in range(n):
            w.writerow([f"{s[i]:.3f}", f"{P[i,0]:.4f}", f"{P[i,1]:.4f}", f"{Z[i]:.4f}", f"{N[i,0]:.6f}", f"{N[i,1]:.6f}",
                        f"{T[i,0]:.6f}", f"{T[i,1]:.6f}", f"{eL2[i]:.3f}", f"{eR2[i]:.3f}"])
    # 4) trackgen's line in the new frame (the solver's first guess)
    rl = list(csv.DictReader(open(GW / "racing_line.csv")))
    rs = np.array([float(r["s_centerline_m"]) for r in rl]); ro = np.array([float(r["lateral_offset_m"]) for r in rl])
    Ap = np.stack([np.interp(rs, np.r_[S, Lap], np.r_[XY[:, i], XY[0, i]]) + np.interp(rs, np.r_[S, Lap], np.r_[NG[:, i], NG[0, i]]) * ro for i in range(2)], 1)
    off = []
    for i in range(n):
        t = seg_hit(P[i] - N[i] * 40, N[i], Ap)
        off.append(t - 40 if np.isfinite(t) else 0.0)
    off = np.clip(off, -eR2 + 1.5, eL2 - 1.5)
    with open(OUT / "racing_line.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["s_centerline_m", "lateral_offset_m", "z"])
        for i in range(n):
            w.writerow([f"{s[i]:.3f}", f"{off[i]:.3f}", f"{Z[i]:.4f}"])
    for x in ("pit_lane.csv", "corners.csv"):
        if (GW / x).exists():
            shutil.copy(GW / x, OUT / x)
    tw = eL2 + eR2
    print(f"{n} samples, lap {s[-1]+seg[-1]:.1f} m (white-line centreline {Lap:.1f}); centre moved max "
          f"{np.abs((el - er) / 2).max():.2f} m; width min {tw.min():.1f} med {np.median(tw):.1f} max {tw.max():.1f}")
    for i in np.argsort(tw)[:15]:
        print(f"  s {s[i]:.0f}: L {eL2[i]:.1f} R {eR2[i]:.1f} (raw L {eL[i]:.1f} R {eR[i]:.1f})")
    np.save(C.WORK / "asph_raw.npy", np.c_[s, eL, eR, eL2, eR2])


if __name__ == "__main__":
    main()
