"""One ground in shape (0.39): our apron meets Fenryr's ground at his height, with no step.

0.38 gave the apron his ground's colour (tg_run ONE_GROUND), but along the 77 km where his ground and ours meet within
150 m of the track, 45 % of the join had a step of 0.3 m or more (21 % over 1 m): our apron's triangles (edges up to
183 m) cannot follow his hills, so his edges stand over it or sink under it, and from a low view each step is a black
seam (docs/reviews/KYALAMI_LOOK_COMPARE.md).  Kyalami is one continuous ground: no joins.

Here, inside the terrain stage (tg_run wraps terraingen.build.assemble, where every surface is final: his lifted by
the drape field, ours as drawn), every apron triangle that is the top surface and lies within BLEND_M of his ground is
cut by one global GRID_M grid (neighbours get the same cut points on a shared edge: no T-junction cracks), every
attribute interpolated from the original triangle; each new vertex's height then blends from the apron's own towards
his nearest ground height:
    y = y0 + (Hhis - y0) * s(1 - Dhis / BLEND_M) * s(min(1, Dours / max(Dhis, 1)))     (s = smoothstep)
(his top surface at a real join, where his ground and our apron are each the top surface side by side; a gap
over STEP_MAX_M fades out; a point on an edge shared with an apron triangle not re-cut keeps its height: no cracks) so at his edge it
is his height, BLEND_M away it is the apron's own, and where the apron meets our road / run-off /
gravel it keeps its own height (those were drawn to meet it).  Triangles under another surface (the backstop 1.5 m
down, the filler 0.35 m down) keep theirs.  Render only: the collision is not changed.
"""
from __future__ import annotations

import numpy as np

APRON = "kwt_outfield_sand_01"
# Watkins Glen 1.0.6 (lesson 39): LilSki's ground (tg_run HIS_GROUND, imported as ac_land_*).  Aragón's names stood
# here through 1.0.5: nothing matched ("skipped": "no join"), so his edges stood 6-28 cm over our apron (black seams)
HIS = ("ac_land_grass", "ac_land_land1", "ac_land_land2", "ac_land_asphaltlight")
OURS_PREFIX = ("kwt_gravel", "kwt_offtrack", "kwt_track", "kwt_kerb", "kwt_pit", "kwt_paddock", "kwt_infield")
BLEND_M = 30.0
GRID_M = 4.0
CELL = 0.5
UNDER_M = 0.10
SMOOTH_ITERS = 60
STEP_MAX_M = 10.0        # a gap over this (fading out by twice it) is a cliff or a wall, not a step
# Watkins Glen 1.0.6 (lesson 43): pit_height.py moves the pit lane and the paddock tarmac beside it (up to 1.1 m) and the
# apron drawn to meet them does not move, so the paddock's edge stood up to 1.1 m over a 1-2 m apron gully before his
# land (pit s 780-880).  The apron now meets OUR surfaces at their edge height as it meets his: within MOVED_M of these
# moved surfaces every apron triangle is re-cut, and every re-cut point blends towards whichever edge is nearer.
MOVED = ("kwt_pit", "kwt_paddock")
MOVED_M = 8.0


def _smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _short(s) -> str:
    return str(getattr(s, "material", "")).split("/")[-1].replace(".material", "")


def _clip_poly(poly, x0, x1, z0, z1):
    """Sutherland-Hodgman: a convex polygon (list of (x, z, u, v)) clipped to a box; u, v = barycentrics, carried."""
    def clip(pts, k, lim, keep_ge):
        out = []
        n = len(pts)
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            ina = a[k] >= lim if keep_ge else a[k] <= lim
            inb = b[k] >= lim if keep_ge else b[k] <= lim
            if ina:
                out.append(a)
            if ina != inb:
                t = (lim - a[k]) / (b[k] - a[k])
                out.append(tuple(a[j] + t * (b[j] - a[j]) for j in range(4)))
        return out
    for k, lim, ge in ((0, x0, True), (0, x1, False), (1, z0, True), (1, z1, False)):
        poly = clip(poly, k, lim, ge)
        if len(poly) < 3:
            return []
    return poly


def meet(table, rasterise_max, vertex_normals, tangents) -> dict:
    from scipy import ndimage
    surf = {_short(s): s for _, s, _ in table if s is not None}
    if APRON not in surf:
        return {"skipped": "no apron"}
    A = surf[APRON]
    his = [surf[k] for k in HIS if k in surf]
    ours = [s for k, s in surf.items() if k.startswith(OURS_PREFIX) and k != APRON]
    allg = his + ours + [A]
    P = np.concatenate([s.pos[s.tri] for s in allg])
    lo = P.reshape(-1, 3)[:, [0, 2]].min(0) - 2
    hi = P.reshape(-1, 3)[:, [0, 2]].max(0) + 2
    shape = tuple((np.ceil((hi - lo) / CELL) + 1).astype(int))

    def raster(ss):
        H = np.full(shape, -np.inf, np.float32)
        for s in ss:
            rasterise_max(s.pos[s.tri], lo, shape, CELL, H)
        return H
    Ho, Ht, Hht, Hat = raster(ours), raster(allg), raster(his), raster([A])
    Hmv = raster([s for k, s in surf.items() if k.startswith(MOVED)])
    # 0.39b: the target is his TOP surface at a real join: a cell where his ground is the top surface next to a cell
    # where our apron is.  (0.39's first build used his lowest surface anywhere: where his ground has two levels, a
    # walled paddock by the footbridge, the apron was pulled down into pits.)
    his_top = np.isfinite(Hht) & (Hht >= Ht - 0.05)
    apron_top = np.isfinite(Hat) & (Hat >= Ht - 0.05)
    join = his_top & ndimage.binary_dilation(apron_top, iterations=2)
    mo = np.isfinite(Ho)
    if not join.any():
        return {"skipped": "no join"}
    Dh, (ii, jj) = ndimage.distance_transform_edt(~join, return_indices=True)
    Do = ndimage.distance_transform_edt(~mo)
    Hn = Hht[ii, jj].astype(np.float64)
    Hn = ndimage.gaussian_filter(Hn, 1.0 / CELL)                # nearest-join height, smoothed along the join
    _, (oi, oj) = ndimage.distance_transform_edt(~mo, return_indices=True)
    Hon = ndimage.gaussian_filter(Ho[oi, oj].astype(np.float64), 1.0 / CELL)   # our nearest edge's height (lesson 43)
    Dm = ndimage.distance_transform_edt(~np.isfinite(Hmv)) * CELL
    Dh, Do = Dh * CELL, Do * CELL

    def at(G, xz, order=1):
        ij = ((xz - lo) / CELL).T
        return ndimage.map_coordinates(G, ij, order=order, mode="nearest")

    V, F = A.pos.astype(np.float64), A.tri
    T = V[F]
    cen = T.mean(1)
    top_c = at(np.where(np.isfinite(Ht), Ht, -1e9).astype(np.float64), cen[:, [0, 2]], order=0)
    under = cen[:, 1] < top_c - UNDER_M
    dmin = np.min(np.stack([at(Dh, T[:, k, [0, 2]]) for k in range(3)]), axis=0)
    dmv = np.min(np.stack([at(Dm, T[:, k, [0, 2]]) for k in range(3)]), axis=0)
    sel = (~under) & ((dmin < BLEND_M + GRID_M) | (dmv < MOVED_M))
    rep = {"apron_triangles": int(len(F)), "under_another_surface": int(under.sum()), "remeshed": int(sel.sum())}
    if not sel.any():
        return rep

    # cut the selected triangles by the global grid
    new_pos, new_bary, new_src, new_tri = [], [], [], []
    for t in np.where(sel)[0]:
        a, b, c = T[t]
        poly0 = [(a[0], a[2], 0.0, 0.0), (b[0], b[2], 1.0, 0.0), (c[0], c[2], 0.0, 1.0)]
        xs, zs = T[t, :, 0], T[t, :, 2]
        for gx in range(int(np.floor(xs.min() / GRID_M)), int(np.floor(xs.max() / GRID_M)) + 1):
            for gz in range(int(np.floor(zs.min() / GRID_M)), int(np.floor(zs.max() / GRID_M)) + 1):
                pc = _clip_poly(poly0, gx * GRID_M, (gx + 1) * GRID_M, gz * GRID_M, (gz + 1) * GRID_M)
                if len(pc) < 3:
                    continue
                base = len(new_pos)
                for x, z, u, v in pc:
                    new_pos.append((x, z)); new_bary.append((1 - u - v, u, v)); new_src.append(t)
                for k in range(1, len(pc) - 1):
                    new_tri.append((base, base + k, base + k + 1))
    NP, B, S = np.array(new_pos), np.array(new_bary), np.array(new_src)
    NT = np.array(new_tri, np.int64)
    # drop slivers
    e1 = NP[NT[:, 1]] - NP[NT[:, 0]]
    e2 = NP[NT[:, 2]] - NP[NT[:, 0]]
    area = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    NT = NT[area > 1e-6]

    def interp(arr):
        if arr is None:
            return None
        src = arr[F[S]].astype(np.float64)                         # (n, 3, k)
        return (src * B[:, :, None]).sum(1)
    pos = interp(A.pos)
    y0 = pos[:, 1].copy()
    xz = pos[:, [0, 2]]
    dh, do, hn, hon = at(Dh, xz), at(Do, xz), at(Hn, xz), at(Hon, xz)
    w = _smooth(1 - dh / BLEND_M) * _smooth(np.minimum(1.0, do / np.maximum(dh, 1.0)))
    big = np.abs(hn - y0)
    w = w * _smooth(1 - (big - STEP_MAX_M) / STEP_MAX_M)       # over STEP_MAX_M it is a cliff or a wall: left alone
    # lesson 43: towards our nearest edge as towards his (where they meet, as drawn, hon = y0 and nothing moves)
    wo = _smooth(1 - do / BLEND_M) * _smooth(np.minimum(1.0, dh / np.maximum(do, 1.0)))
    wo = wo * _smooth(1 - (np.abs(hon - y0) - STEP_MAX_M) / STEP_MAX_M)
    wo = wo * _smooth(1 - (at(Dm, xz) - MOVED_M) / MOVED_M)   # only by what pit_height moved (W10's first try: 6.8 m elsewhere)
    tot = np.maximum(w + wo, 1.0)
    w, wo = w / tot, wo / tot
    # no cracks: a point on an edge (or at a corner) shared with an apron triangle that is not re-cut keeps its height
    def edge_key(p, q):
        a, b = tuple(np.round(p, 3)), tuple(np.round(q, 3))
        return (a, b) if a <= b else (b, a)
    frozen_e, frozen_v = set(), set()
    for t in np.where(~sel)[0]:
        for i in range(3):
            frozen_e.add(edge_key(T[t, i], T[t, (i + 1) % 3]))
            frozen_v.add(tuple(np.round(T[t, i], 3)))
    fz = np.zeros(len(pos), bool)
    for n_, (bw, t) in enumerate(zip(B, S)):
        on = [i for i in range(3) if bw[i] < 1e-6]              # zero barycentric: on the edge opposite corner i
        if len(on) == 2:                                        # a corner of the source triangle
            c = 3 - sum(on)
            fz[n_] = tuple(np.round(T[t, c], 3)) in frozen_v
        elif len(on) == 1:
            i = on[0]
            fz[n_] = edge_key(T[t, (i + 1) % 3], T[t, (i + 2) % 3]) in frozen_e
    w[fz] = 0.0
    wo[fz] = 0.0
    rep["frozen_points"] = int(fz.sum())
    disp = (hn - y0) * w + (hon - y0) * wo
    rep["to_our_edges_m"] = {"p99": round(float(np.percentile(np.abs((hon - y0) * wo), 99)), 3),
                             "max": round(float(np.abs((hon - y0) * wo).max()), 3)}
    # 0.39c: the lift as a smooth surface, not point by point (0.39b's test: 2-3 m pyramids where one point at a join
    # rose and its neighbours did not).  Fixed: points at a join (his height) and points with no lift (frozen edges,
    # BLEND_M out); every other point relaxes to the mean of its neighbours (Jacobi, SMOOTH_ITERS): ramps, not spikes.
    key = np.round(xz * 1000).astype(np.int64)
    _, wid = np.unique(key, axis=0, return_inverse=True)
    wid = wid.ravel()
    nw = wid.max() + 1
    dw = np.zeros(nw); cnt = np.zeros(nw)
    np.add.at(dw, wid, disp); np.add.at(cnt, wid, 1)
    dw /= np.maximum(cnt, 1)
    fixed = np.zeros(nw, bool)
    fixed[wid[(dh < 1.0) | (do < 0.5) | (w + wo < 0.01)]] = True
    zero = np.zeros(nw, bool); zero[wid[fz]] = True
    dw[zero] = 0.0; fixed |= zero
    E = np.vstack([np.c_[wid[NT[:, a]], wid[NT[:, b]]] for a, b in ((0, 1), (1, 2), (2, 0))])
    E = np.vstack([E, E[:, ::-1]])
    deg = np.bincount(E[:, 0], minlength=nw).astype(float)
    for _ in range(SMOOTH_ITERS):
        acc = np.bincount(E[:, 0], weights=dw[E[:, 1]], minlength=nw)
        nd = np.where(deg > 0, acc / np.maximum(deg, 1), dw)
        dw = np.where(fixed, dw, nd)
    disp = dw[wid]
    pos[:, 1] = y0 + disp
    import os
    if os.environ.get("ARAGON_APRON_MEET_DEBUG"):
        np.savez(os.environ["ARAGON_APRON_MEET_DEBUG"], xz=xz, y0=y0, hn=hn, dh=dh, do=do, w=w)
    rep["height_change_m"] = {"p50": round(float(np.median(np.abs(pos[:, 1] - y0))), 3),
                              "p99": round(float(np.percentile(np.abs(pos[:, 1] - y0), 99)), 3),
                              "max": round(float(np.abs(pos[:, 1] - y0).max()), 3)}

    keep = ~sel
    old_used = np.unique(F[keep])
    remap = -np.ones(len(V), np.int64)
    remap[old_used] = np.arange(len(old_used))
    n_old = len(old_used)
    out_tri = np.vstack([remap[F[keep]], NT + n_old])

    def cat(old, new):
        if old is None:
            return None
        return np.vstack([old[old_used].astype(np.float64), new]).astype(old.dtype)
    newcols = {k: interp(getattr(A, k)) for k in ("normal", "tangent", "colour", "uv0", "uv1", "uvh")}
    A.pos = np.vstack([A.pos[old_used].astype(np.float64), pos]).astype(A.pos.dtype)
    for k, v in newcols.items():
        setattr(A, k, cat(getattr(A, k), v))
    A.tri = out_tri.astype(A.tri.dtype)
    # normals / tangents of the whole apron from its new shape (w kept from the original column)
    # normals on the welded shape: every cut piece has its own copies of its corners, and normals from those alone
    # differ across each original edge (0.39's first build: dark lines along the old triangles, stars at their fans)
    key = np.round(A.pos.astype(np.float64) * 1000).astype(np.int64)
    _, weld = np.unique(key, axis=0, return_inverse=True)
    weld = weld.ravel()
    first = np.zeros(weld.max() + 1, np.int64)
    first[weld[::-1]] = np.arange(len(weld))[::-1]
    n3 = vertex_normals(A.pos[first].astype(np.float64), weld[A.tri])[weld]
    if A.normal is not None:
        A.normal = np.column_stack([n3, A.normal[:, 3]]).astype(A.normal.dtype)
    if A.tangent is not None and A.uv0 is not None:
        A.tangent = tangents(A.pos.astype(np.float64), A.tri, A.uv0[:, :2].astype(np.float64), n3).astype(A.tangent.dtype)
    rep["triangles_after"] = int(len(A.tri))
    return rep
