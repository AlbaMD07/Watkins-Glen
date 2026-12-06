"""Collision road for trackgen (build 0.23): KMT's coarse sweep, refined only where its quads fold.

trackgen sweeps the collision road over every `station_stride`-th road station (2: rows 4 m apart) and half the
drawn road's lateral segments (4 strips, ~3 m).  Where Aragón falls steeply through a corner a quad's corners are
not coplanar (the station rows fan out on a curve, so the inner and outer edges climb the same height over
different lengths): its two triangles slope up to ~2 % apart along the racing line, a fold every 2 m (0.22:
1.6 degrees at 1,980-2,015 m, the sharpest jolts of the lap; tools/wglen/qa/bumps_any.py, qa/folds.py).
The fold scales with both the row and the strip length, so a fold is halved only by the drawn road's full density
(every station, every lateral segment), and that everywhere costs 1,035 cells (the game reads ~1,024).  So:

  * every coarse quad whose corners leave their best-fit plane by more than `fold_tol_m` is flagged, plus one
    quad either side;
  * flagged runs are swept at full density, the rest as KMT does; the runs meet on a shared station row, where
    the fine row's extra vertices lie on the coarse row's straight edges (the crown is linear between columns,
    and an even segment count keeps the crown vertex), so the T-junctions leave no gap.

road(fr, hl, hr, road_h, nseg, stride, tol_m, sweep, period, fine_stride, fine_lateral, strips) -> (vertices, faces, uv, report)

0.27: EA's road is one plane across (ea_road.py), so `strips` (collision.lateral_strips) sets the strips across
independently of the drawn road; the rows must stay ~2 m (a 4 m row's chord sags kappa*h^2/8 = 2 mm on Aragon's
~1 km vertical radii, a kink at every row: the jolts).
"""
from __future__ import annotations

import numpy as np


def nonplanar(Q):
    """Q (..., 4, 3) -> max distance (m) of the 4 corners from their least-squares plane."""
    c = Q - Q.mean(-2, keepdims=True)
    _, _, vt = np.linalg.svd(c)
    return np.abs((c * vt[..., -1:, :]).sum(-1)).max(-1)


ROW_M = 2.0          # the collision's row spacing (station_stride 1)


def edge_overlap(k, hw):
    """0.27: how far the collision road runs past its edge, per station.  Its edge is a chord every ROW_M; the kerb's
    inner edge follows the curve every ~0.2 m, so on a curve the chord falls inside the kerb's line by up to
    ROW_M^2 * k_edge / 8 (2.5 cm on a 20 m radius), a sliver with only the corridor floor under it (lint
    collision.steps, s 3310 L).  The road runs that far plus 5 mm under the kerb (whose top is higher), so the two
    overlap instead; no triangles added (skirts there cost 9 cells over 1,000)."""
    ke = np.abs(k) / np.maximum(1.0 - np.abs(k) * hw, 0.2)
    return np.clip(ROW_M ** 2 * ke / 8.0 + 0.005, 0.005, 0.06)


def _verts(fr, hl, hr, road_h, idx, u):
    ov = edge_overlap(fr.k[idx], np.maximum(hl[idx], hr[idx]))
    hl, hr = hl[idx] + ov, hr[idx] + ov
    d = hl[:, None] - (hl + hr)[:, None] * u[None, :]
    X = fr.p[idx, None, :2] + fr.n[idx, None, :] * d[..., None]
    Z = fr.p[idx, None, 2] + road_h(0.0, fr.xf[idx, None], d)
    return np.concatenate([X, Z[..., None]], -1), d


def road(fr, hl, hr, road_h, nseg, stride, tol_m, sweep, period, fine_stride=1, fine_lateral=True, strips=0, sag_m=0.0):
    n = len(fr)
    uc = np.linspace(0.0, 1.0, (strips or max(2, nseg // 2)) + 1)   # strips: 0.27's one-plane section needs few
    uf = np.linspace(0.0, 1.0, nseg + 1)
    base = np.arange(0, n, stride)
    nq = len(base)
    A, _ = _verts(fr, hl, hr, road_h, base, uc)
    B = np.roll(A, -1, axis=0)                                  # quad q: base[q] -> base[q+1] (last -> station 0)
    Q = np.stack([A[:, :-1], A[:, 1:], B[:, :-1], B[:, 1:]], axis=2)
    dev = nonplanar(Q).max(1)
    flag = dev > tol_m if tol_m > 0 else np.zeros(nq, bool)
    if sag_m > 0 and stride > 1:                    # 0.27: the coarse row's chord sags kappa*h^2/8 on a vertical curve
        M, _ = _verts(fr, hl, hr, road_h, (base + stride // 2) % n, uc)
        sag = np.abs(M[..., 2] - 0.5 * (A[..., 2] + B[..., 2])).max(1)
        flag |= sag > sag_m
    flag = flag | np.roll(flag, 1) | np.roll(flag, -1)
    rep = {"quads": int(nq), "refined": int(flag.sum()), "max_dev_mm": round(float(dev.max()) * 1e3, 1)}   # refined: fine rows

    def run_sweep(stations, s, u):
        prof = np.empty((len(stations), len(u), 2))
        _, d = _verts(fr, hl, hr, road_h, stations % n, u)
        prof[..., 0] = d
        prof[..., 1] = road_h(0.0, fr.xf[stations % n, None], d)
        return sweep(fr.p[stations % n], fr.n[stations % n], prof, s, closed_path=False, u_coords=u)

    if not flag.any() or flag.all():
        idx = np.arange(n) if flag.all() else base
        u = uf if flag.all() and fine_lateral else uc
        prof = np.empty((len(idx), len(u), 2))
        _, d = _verts(fr, hl, hr, road_h, idx, u)
        prof[..., 0] = d
        prof[..., 1] = road_h(0.0, fr.xf[idx, None], d)
        v, f, uv = sweep(fr.p[idx], fr.n[idx], prof, fr.s[idx], closed_path=True, period=period, u_coords=u)
        return v, f, uv, rep
    start = int(np.nonzero(flag != np.roll(flag, 1))[0][0])    # a run boundary: no run wraps past it
    order = (np.arange(nq) + start) % nq
    runs, cur = [], [order[0]]
    for q in order[1:]:
        if flag[q] == flag[cur[-1]]:
            cur.append(q)
        else:
            runs.append(cur)
            cur = [q]
    runs.append(cur)
    V, F, UV, off = [], [], [], 0
    for r in runs:
        q0, q1 = r[0], r[-1]
        a = base[q0]
        b = base[q1 + 1] if q1 + 1 < nq else n                  # end station, n = station 0 one lap on
        b = b + n if b <= a else b
        st = np.r_[np.arange(a, b, fine_stride), b] if flag[q0] else np.r_[base[(np.arange(q0, q0 + len(r))) % nq] + n * ((np.arange(q0, q0 + len(r))) >= nq), b]
        s = fr.s[st % n] + period * (st >= n)
        v, f, uv = run_sweep(st, s, uf if flag[q0] and fine_lateral else uc)
        V.append(v)
        F.append(f + off)
        UV.append(uv)
        off += len(v)
    return np.vstack(V), np.vstack(F), np.vstack(UV), rep
