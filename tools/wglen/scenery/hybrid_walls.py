"""The collision OBJ with Fenryr's walls as the barriers, trackgen's kept only where his leave a way out.

    $PY tools/wglen/scenery/hybrid_walls.py --trackgen <trackgen collision OBJ> --ac <AC walls OBJ (acexport)>
        --gamedata <dir> --trn <our TRN: ground heights> --out <hybrid OBJ> --report <json> [--near 20]

1. Every trackgen wall face (COL_Wall, COL_PitWall) within NEAR m of a standing AC wall is dropped: there his
   barrier is the barrier (the visual and the physics agree; no invisible trackgen wall in front of his).
2. Both sets are closed only together (wallmap.py: trackgen's walls alone and his alone each let the flood
   from the track reach the raster border).  Repair, iterated: flood from the track; the components of (reachable
   now) - (reachable with every wall of both) that touch the raster border are escapes; every dropped trackgen
   face within RESTORE_M of where an escape meets the closed region comes back.  Until no escape is left.
3. Only faces that bound the final reachable area are written (the others stand behind another barrier):
   AC faces as COL_Wall, trackgen's under their own names.  Every trackgen ground object is copied unchanged.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wallmap as M          # noqa: E402

RESTORE_M = 12.0
# ribbons: the reachable area's outline where it meets his walls (contour at half a cell), simplified to
# RDP_M, cut into pieces of at most SEG_M; each piece a vertical quad from BELOW_M under our ground to his
# wall's own top there (at least MIN_TOP_M over the ground), facing the track.  collision.py adds its invisible
# DEFA wall above every top edge.
RDP_M, SEG_M, BELOW_M, MIN_TOP_M = 0.35, 6.0, 0.5, 1.0
# Road America: the piece length is the cell lever that leaves the wall's line alone (its outline is RDP_M's either
# way); only how closely a piece's foot follows the ground changes (BELOW_M under it covers the sag).  Swept against the
# 1,000-cell gate (docs/LESSONS_RA.md 14); build_walls.sh sets it
SEG_M = float(os.environ.get("RA_WALL_SEG_M", SEG_M))
MIN_PIECE_M = 0.5
MAX_ROUNDS = 30
AC_LOW_M = 1.3              # his wall's lowest point at most this far over our ground: it stands (ribboned down)


def _rdp(P, tol):
    if len(P) < 3:
        return P
    a, b = P[0], P[-1]
    ab = b - a
    L = np.linalg.norm(ab)
    if L < 1e-9:
        d = np.linalg.norm(P - a, axis=1)
    else:
        v = P - a
        d = np.abs(ab[0] * v[:, 1] - ab[1] * v[:, 0]) / L
    i = int(np.argmax(d))
    if d[i] <= tol:
        return np.array([a, b])
    return np.vstack([_rdp(P[:i + 1], tol)[:-1], _rdp(P[i:], tol)])


GAP_FILL_M = 1.0


def gap_fill(grid, Gm, ground):
    """(triangles, cells): flat quads over every gap of at most GAP_FILL_M inside our ground (a closing of the
    ground raster), one quad per run of cells along a raster row, at the mean height of the ground found
    0.75 m either side across the gap."""
    k = int(round(GAP_FILL_M / M.CELL_M)) | 1
    closed = ndimage.binary_closing(Gm, structure=np.ones((k, k), bool), border_value=0)
    cells = closed & ~Gm
    if not cells.any():
        return np.zeros((0, 3, 3)), cells

    def height(x, z):
        hs = []
        for dx, dz in ((0.75, 0), (-0.75, 0), (0, 0.75), (0, -0.75), (1.25, 0), (-1.25, 0), (0, 1.25), (0, -1.25)):
            h, _ = ground.hits(float(x + dx), float(z + dz))
            if len(h):
                hs.append(float(np.max(h)))
        if not hs:
            return np.nan
        hs = np.array(hs)
        return float(np.median(hs[hs > hs.max() - 1.0]))      # the top surfaces, not a floor far below

    tris = []
    lab, n = ndimage.label(cells, structure=np.array([[0, 0, 0], [1, 1, 1], [0, 0, 0]]))   # runs along axis 1
    for sl, idx in zip(ndimage.find_objects(lab), range(1, n + 1)):
        i = sl[0].start
        j0, j1 = sl[1].start, sl[1].stop
        x0 = grid.lo[0] + i * M.CELL_M
        x1 = x0 + M.CELL_M
        z0 = grid.lo[1] + j0 * M.CELL_M
        z1 = grid.lo[1] + j1 * M.CELL_M
        ha, hb = height((x0 + x1) / 2, z0 + M.CELL_M / 2), height((x0 + x1) / 2, z1 - M.CELL_M / 2)
        if np.isnan(ha) and np.isnan(hb):
            continue
        ha = hb if np.isnan(ha) else ha
        hb = ha if np.isnan(hb) else hb
        e = 0.05                                               # overlap the neighbouring ground a little
        A, B = (x0 - e, ha, z0 - e), (x1 + e, ha, z0 - e)
        Cc, D = (x1 + e, hb, z1 + e), (x0 - e, hb, z1 + e)
        tris += [(A, D, Cc), (A, Cc, B)]                       # facing up (game frame: y up)
    return np.array(tris, float).reshape(-1, 3, 3), cells


def ribbons(grid, R, acw, ac_c, ac_w, ac_st, ground):
    """Quads (n,3,3) along the boundary of R where it touches a standing AC wall cell."""
    import contourpy
    Wac = np.zeros(grid.n, bool)
    Wac[ac_c[ac_st, 0], ac_c[ac_st, 1]] = True
    Hi = np.full(grid.n, -np.inf, np.float32)
    np.maximum.at(Hi, (ac_c[:, 0], ac_c[:, 1]), acw[ac_w, :, 1].max(1).astype(np.float32))
    Hi = ndimage.maximum_filter(Hi, size=5)
    near = ndimage.binary_dilation(Wac, iterations=2)
    x = grid.lo[0] + (np.arange(grid.n[0]) + 0.5) * M.CELL_M
    z = grid.lo[1] + (np.arange(grid.n[1]) + 0.5) * M.CELL_M
    gen = contourpy.contour_generator(z, x, R.astype(np.float32), line_type="Separate")
    lines = gen.lines(0.5)                                # each (k, 2) as (z, x)
    out, length = [], 0.0
    for L in lines:
        xz = L[:, ::-1]
        ij = grid.ij(xz)
        ok = grid.ok(ij)
        on = np.zeros(len(xz), bool)
        on[ok] = near[ij[ok, 0], ij[ok, 1]]
        # runs of consecutive contour points along his walls
        idx = np.nonzero(on)[0]
        if not len(idx):
            continue
        runs = np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1)
        for r in runs:
            if len(r) < 3:
                continue
            Q = _rdp(xz[r], RDP_M)
            pts = [Q[0]]
            for p in Q[1:]:
                seg = p - pts[-1]
                n = max(1, int(np.ceil(np.linalg.norm(seg) / SEG_M)))
                pts += [pts[-1] + seg * (k / n) for k in range(1, n + 1)]
            Q = np.array(pts)
            if np.linalg.norm(np.diff(Q, axis=0), axis=1).sum() < MIN_PIECE_M:
                continue
            g = np.empty(len(Q))
            top = np.empty(len(Q))
            for k, (px, pz) in enumerate(Q):
                h, _ = ground.hits(float(px), float(pz))
                h = np.asarray(h, float)
                ii = grid.ij([px, pz])[0]
                t = float(Hi[ii[0], ii[1]]) if grid.ok(ii[None])[0] else -np.inf
                if len(h):
                    hh = h[h < t + 0.5] if np.isfinite(t) else h
                    g[k] = (hh.max() if len(hh) else h.min())
                else:
                    g[k] = t - MIN_TOP_M if np.isfinite(t) else np.nan
                top[k] = max(t, g[k] + MIN_TOP_M) if np.isfinite(t) else g[k] + MIN_TOP_M
            ok = np.isfinite(g)
            for k in range(len(Q) - 1):
                if not (ok[k] and ok[k + 1]):
                    continue
                a0 = np.array([Q[k][0], g[k] - BELOW_M, Q[k][1]])
                b0 = np.array([Q[k + 1][0], g[k + 1] - BELOW_M, Q[k + 1][1]])
                a1 = np.array([Q[k][0], top[k], Q[k][1]])
                b1 = np.array([Q[k + 1][0], top[k + 1], Q[k + 1][1]])
                # face the reachable side: probe 0.4 m along the normal
                d = Q[k + 1] - Q[k]
                nrm = np.array([-d[1], d[0]]) / max(np.linalg.norm(d), 1e-9)
                mid = (Q[k] + Q[k + 1]) / 2 + nrm * 0.4
                mi = grid.ij(mid)[0]
                inside = grid.ok(mi[None])[0] and R[mi[0], mi[1]]
                quad = [[a0, b0, b1], [a0, b1, a1]]
                fn = np.cross(b0 - a0, b1 - a0)
                facing = (fn[[0, 2]] @ nrm) > 0
                if facing != inside:
                    quad = [[a0, b1, b0], [a0, a1, b1]]
                out += quad
                length += float(np.linalg.norm(d))
    T = np.array(out, float).reshape(-1, 3, 3)
    return T, {"triangles": int(len(T)), "length_m": round(length), "pieces": int(len(T) // 2)}


def main(argv=None):
    from egoformats.trn import TrackCollision, WALL_MATERIALS
    from egoformats.trnquery import Ground
    ap = argparse.ArgumentParser()
    ap.add_argument("--trackgen", required=True)
    ap.add_argument("--ac", required=True)
    ap.add_argument("--gamedata", required=True)
    ap.add_argument("--trn", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--near", type=float, default=20.0)
    ap.add_argument("--png")
    ap.add_argument("--behind", type=float, default=None,
                    help="a trackgen face that is the first barrier goes only if his wall stands within this many m")
    ap.add_argument("--ribbons", action="store_true",
                    help="write Fenryr's walls as ribbons along their track-facing face (the reachable area's edge), "
                         "not his meshes: his boxes and tyre models cost 1,003-1,184 collision cells")
    ap.add_argument("--ribbons-all", action="store_true", help="trackgen's kept walls as ribbons too (its pit wall stays)")
    ap.add_argument("--drop-pitwall", action="store_true", help="treat trackgen's COL_PitWall like its other walls")
    a = ap.parse_args(argv)
    tg = M.load_obj(a.trackgen)
    acw = M.load_obj(a.ac)["COL_Wall"]
    tg_all = np.concatenate([tg.get(o, np.zeros((0, 3, 3))) for o in M.TG_WALLS])
    tg_owner = np.concatenate([np.full(len(tg.get(o, ())), o, object) for o in M.TG_WALLS])
    tc = TrackCollision.parse(Path(a.trn).read_bytes())
    P, ids, _ = tc.all_triangles()
    ground = Ground(P[~np.isin(ids, list(WALL_MATERIALS))])
    C, N, S, WL, WR, PIT = M.seeds(Path(a.gamedata))
    seed = np.concatenate([C, PIT])
    allxz = np.concatenate([acw.reshape(-1, 3)[:, [0, 2]], tg_all.reshape(-1, 3)[:, [0, 2]], C])
    grid = M.Grid(allxz.min(0) - M.PAD_M, allxz.max(0) + M.PAD_M)
    # his barriers are written as ribbons from under our ground up to their top, so a guardrail whose physics band
    # starts 0.8-1.0 m up (44 % of his wall faces) still closes to the ground: it stands (0.24; was LOW_M 0.25,
    # which left trackgen's walls in front of those rails as invisible walls)
    low0, M.LOW_M = M.LOW_M, AC_LOW_M
    ac_c, ac_w, ac_st, ac_rep = M.standing_cells(grid, acw, ground, need_ground=True)
    M.LOW_M = low0
    tg_c, tg_w, tg_st, tg_rep = M.standing_cells(grid, tg_all, ground)
    rep = {"near_m": a.near, "restore_m": RESTORE_M, "ac_faces": int(len(acw)),
           "tg_faces": {o: int((tg_owner == o).sum()) for o in M.TG_WALLS}, "ac_cells": ac_rep, "tg_cells": tg_rep}

    Gm = M.ground_mask(grid, P[~np.isin(ids, list(WALL_MATERIALS))])
    # trackgen's ground stops on both sides of its own walls (a 0.5 m strip under each): where his barrier now
    # bounds the area instead, that strip is a hole a car can reach (0.24 lint: 4 holes at s 1130-1138 L,
    # 17.5 m out).  Every gap of at most GAP_FILL_M between our ground is filled with flat strips at the
    # surrounding height, and the flood runs over them.
    fillT, fill_cells = gap_fill(grid, Gm, ground)
    Gm = Gm | fill_cells
    seed_ij = grid.ij(seed)
    seed = seed[Gm[seed_ij[:, 0], seed_ij[:, 1]]]
    a2 = M.CELL_M ** 2
    # today's collision: trackgen's walls only, flooded over our ground; where it meets no wall it runs off
    R_tg, _, X_tg = M.flood(grid, tg_c[tg_st], seed, Gm)
    rep["trackgen_only"] = {"reachable_m2": round(R_tg.sum() * a2), "runs_off_ground_cells": int(X_tg.sum()),
                            "where": M._ranges([(s_, sd, 0, 0) for s_, sd in M._sides((np.argwhere(X_tg) + 0.5) * M.CELL_M + grid.lo, C, N, S)])[:30]}

    Wac = np.zeros(grid.n, bool)
    Wac[ac_c[ac_st, 0], ac_c[ac_st, 1]] = True
    dist = ndimage.distance_transform_edt(~Wac) * M.CELL_M
    mx = np.full(len(tg_all), -1.0)
    np.maximum.at(mx, tg_w, dist[tg_c[:, 0], tg_c[:, 1]])
    keep = ~((mx >= 0) & (mx <= a.near))
    if a.behind is not None:
        # trackgen faces that are the first barrier today (they border the area reachable with every wall of both)
        # go only where his wall stands within BEHIND m of them: there the car meets his instead, at most that much
        # further out (the track space, tsreach, then needs no more room than it has)
        R_all, _, _ = M.flood(grid, np.concatenate([ac_c[ac_st], tg_c[tg_st]]), seed, Gm)
        Rd_all = ndimage.binary_dilation(R_all, np.ones((3, 3), bool))
        front = np.zeros(len(tg_all), bool)
        front[np.unique(tg_w[tg_st & Rd_all[tg_c[:, 0], tg_c[:, 1]]])] = True
        mn = np.full(len(tg_all), np.inf)
        np.minimum.at(mn, tg_w, dist[tg_c[:, 0], tg_c[:, 1]])
        keep |= front & ~(mn <= a.behind)
        rep["behind_m"] = a.behind
        rep["front_faces"] = int(front.sum())
    if not a.drop_pitwall:            # trackgen's pit wall (docs/PLAN.md §11) separates the pit lane from the track;
        keep |= tg_owner == "COL_PitWall"      # Fenryr's stands on our track edge there and is cut by the keepout
    rep["dropped_near_ac"] = {o: int((~keep & (tg_owner == o)).sum()) for o in M.TG_WALLS}

    # repair: a dropped trackgen face comes back where the area now runs off our ground (and did not before)
    rounds = []
    for r in range(MAX_ROUNDS):
        sel = keep[tg_w] & tg_st
        R, _, X = M.flood(grid, np.concatenate([ac_c[ac_st], tg_c[sel]]), seed, Gm)
        new = X & ~ndimage.binary_dilation(X_tg, iterations=8)
        if not new.any():
            break
        near = ndimage.distance_transform_edt(~new) * M.CELL_M <= RESTORE_M
        # and every dropped face along a newly reachable pocket (R - trackgen's area) that runs off our ground
        lab, _ = ndimage.label(R & ~R_tg)
        hit = np.unique(lab[new])
        pocket = np.isin(lab, hit[hit > 0])
        near |= ndimage.binary_dilation(pocket, iterations=4)
        back = np.zeros(len(tg_all), bool)
        back[np.unique(tg_w[near[tg_c[:, 0], tg_c[:, 1]]])] = True
        back &= ~keep
        xz = (np.argwhere(new) + 0.5) * M.CELL_M + grid.lo
        rounds.append({"new_run_off_cells": int(new.sum()), "restored": int(back.sum()),
                       "where": M._ranges([(s_, sd, 0, 0) for s_, sd in M._sides(xz, C, N, S)])[:20]})
        if not back.any():
            rep["unrepaired"] = True
            break
        keep |= back
    rep["rounds"] = rounds
    sel = keep[tg_w] & tg_st
    R, _, X = M.flood(grid, np.concatenate([ac_c[ac_st], tg_c[sel]]), seed, Gm)
    rep["hybrid"] = {"reachable_m2": round(R.sum() * a2), "runs_off_ground_cells": int(X.sum()),
                     "new_vs_trackgen_cells": int((X & ~ndimage.binary_dilation(X_tg, iterations=8)).sum())}
    R0 = R_tg
    Rd = ndimage.binary_dilation(R, np.ones((3, 3), bool))
    need_ac = np.zeros(len(acw), bool)
    need_ac[np.unique(ac_w[ac_st & Rd[ac_c[:, 0], ac_c[:, 1]]])] = True
    need_tg = np.zeros(len(tg_all), bool)
    m = keep[tg_w] & tg_st & Rd[tg_c[:, 0], tg_c[:, 1]]
    need_tg[np.unique(tg_w[m])] = True
    if not a.drop_pitwall:
        need_tg |= tg_owner == "COL_PitWall"
    rep["written"] = {"ac_COL_Wall": int(need_ac.sum()),
                      **{f"trackgen_{o}": int((need_tg & (tg_owner == o)).sum()) for o in M.TG_WALLS}}
    tg_kept_xz = tg_all[need_tg].mean(1)[:, [0, 2]]
    rep["trackgen_kept_where"] = M._ranges([(s, sd, 0, 0) for s, sd in M._sides(tg_kept_xz, C, N, S)]) if len(tg_kept_xz) else []
    ext = M.lateral_extent(grid, R, C, N, S, WL, WR)
    d = np.array([e[2] for e in ext])
    rep["first_wall_from_edge_m"] = {"p10": round(float(np.percentile(d, 10)), 1), "p50": round(float(np.median(d)), 1),
                                     "p90": round(float(np.percentile(d, 90)), 1), "no_wall_150m": int((d >= 150).sum())}
    ext_tg = M.lateral_extent(grid, R_tg, C, N, S, WL, WR)
    dt = np.array([e[2] for e in ext_tg])
    rep["first_wall_vs_trackgen"] = {"closer_rays": int((d < dt - 1).sum()), "further_rays": int((d > dt + 1).sum()),
                                     "of": len(d), "median_closer_m": round(float(np.median((dt - d)[d < dt - 1])), 1)}
    rep["tg_in_front_of_ac"] = M._in_front(grid, R, C, N, S, WL, WR, ac_c[ac_st])

    parts = [(o, T) for o, T in tg.items() if o not in M.TG_WALLS]
    if len(fillT):
        parts.append(("COL_Runoff_Grass", fillT))
    rep["gap_fill"] = {"cells": int(fill_cells.sum()), "triangles": int(len(fillT))}
    if a.ribbons_all:
        # every barrier as a ribbon on the reachable area's edge: his walls and trackgen's kept ones (not its pit wall)
        tsel = keep[tg_w] & (tg_owner[tg_w] == "COL_Wall")
        allw = np.concatenate([acw, tg_all])
        cc = np.concatenate([ac_c, tg_c[tsel]])
        ww = np.concatenate([ac_w, tg_w[tsel] + len(acw)])
        st = np.concatenate([ac_st, tg_st[tsel]])
        wallT, rrep = ribbons(grid, R, allw, cc, ww, st, ground)
        rep["ribbons"] = rrep
        parts.append(("COL_Wall", wallT))
    else:
        if a.ribbons:
            acT, rrep = ribbons(grid, R, acw, ac_c, ac_w, ac_st, ground)
            rep["ribbons"] = rrep
        else:
            acT = acw[need_ac]
        parts.append(("COL_Wall", np.concatenate([acT, tg_all[need_tg & (tg_owner == "COL_Wall")]])))
    parts.append(("COL_PitWall", tg_all[need_tg & (tg_owner == "COL_PitWall")]))
    M.write_obj(a.out, parts)
    rep["obj"] = {o: int(len(T)) for o, T in parts}
    if a.png:
        Wt = np.zeros(grid.n, bool)
        M._png(a.png, grid, R0, R0, R, ac_c[ac_st & need_ac[ac_w]], tg_c[sel & need_tg[tg_w]])
    Path(a.report).write_text(json.dumps(rep, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)) + "\n")
    print(json.dumps({k: v for k, v in rep.items() if k not in ("trackgen_kept_where",)}, indent=1,
                     default=lambda o: o.item() if hasattr(o, "item") else str(o)))


if __name__ == "__main__":
    main()
