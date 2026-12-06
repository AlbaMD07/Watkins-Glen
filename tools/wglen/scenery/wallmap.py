"""Which barriers bound the drivable area: Fenryr's AC walls, trackgen's walls, or both.

    $PY tools/wglen/scenery/wallmap.py --trackgen <collision OBJ> --ac <ac walls OBJ> --gamedata <dir>
                                        --trn <our TRN (ground)> --out <dir> [--hybrid <out OBJ>]

Top-down raster (CELL_M) of every wall face that stands across car height (it reaches from below
ground + LOW_M to above ground + HIGH_M on our collision ground: a wall floating over the ground or buried in
it does not stop a car), drawn as its edges (as kuwaitpkg.tsreach.Ground2D draws walls).  From seeds on the
centreline and the pit lane, a 4-connected flood over the cells no wall holds gives the area a car can reach:

  tg      trackgen's walls only (today's collision)
  ac      Fenryr's walls only: if it reaches the raster border, his barriers are not a closed boundary;
          the s ranges where it runs further than the trackgen flood are listed (his gaps)
  hybrid  both: the reachable area.  A wall face is NEEDED when its cells border this area; the others
          stand behind another barrier.  --hybrid writes the collision OBJ: trackgen's surfaces, every needed
          AC wall face, and trackgen's COL_Wall / COL_PitWall faces only where they are needed (AC gaps).

Writes <out>/wallmap.json and <out>/wallmap.png.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy import ndimage

CELL_M = 0.25
LOW_M, HIGH_M = 0.25, 0.6       # a wall stops a car when it spans ground + LOW_M .. ground + HIGH_M
PAD_M = 60.0
TG_WALLS = ("COL_Wall", "COL_PitWall")


def load_obj(path):
    """{object: (n,3,3) triangles} (fan-triangulated)."""
    V, objs, cur = [], {}, None
    for line in open(path):
        if line.startswith("v "):
            V.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("o "):
            cur = line.split(None, 1)[1].strip()
            objs.setdefault(cur, [])
        elif line.startswith("f "):
            ids = [int(x.split("/")[0]) - 1 for x in line.split()[1:]]
            for k in range(1, len(ids) - 1):
                objs[cur].append((ids[0], ids[k], ids[k + 1]))
    V = np.array(V)
    return {o: V[np.array(f, int).reshape(-1, 3)] if f else np.zeros((0, 3, 3)) for o, f in objs.items()}


def write_obj(path, parts):
    with open(path, "w") as fh:
        base = 1
        for o, T in parts:
            if not len(T):
                continue
            fh.write(f"o {o}\nusemtl {o}\n")
            for v in T.reshape(-1, 3):
                fh.write(f"v {v[0]:.4f} {v[1]:.4f} {v[2]:.4f}\n")
            for t in range(len(T)):
                a = base + 3 * t
                fh.write(f"f {a} {a + 1} {a + 2}\n")
            base += 3 * len(T)


class Grid:
    def __init__(self, lo, hi):
        self.lo = np.asarray(lo, float)
        self.n = tuple(((np.asarray(hi) - self.lo) / CELL_M).astype(int) + 1)

    def ij(self, xz):
        return np.floor((np.atleast_2d(xz) - self.lo) / CELL_M).astype(int)

    def ok(self, ij):
        return (ij >= 0).all(1) & (ij < np.array(self.n)).all(1)

    def edges(self, T):
        """cells of each triangle's edges: (cells (m,2), triangle index (m,))"""
        out, who = [], []
        idx = np.arange(len(T))
        for a, b in ((0, 1), (1, 2), (2, 0)):
            A, B = T[:, a, :][:, [0, 2]], T[:, b, :][:, [0, 2]]
            k = np.maximum(1, np.ceil(np.linalg.norm(B - A, axis=1) / (CELL_M / 2)).astype(int))
            for s in range(int(k.max()) + 1):
                m = s <= k
                q = A[m] + (B[m] - A[m]) * (s / k[m])[:, None]
                out.append(self.ij(q))
                who.append(idx[m])
        c, w = np.concatenate(out), np.concatenate(who)
        ok = self.ok(c)
        return c[ok], w[ok]


def standing_cells(grid, T, ground, need_ground=False):
    """Edge cells of T (cells, face index) and, per cell entry, whether the faces in that cell together span
    car height over our ground (lowest corner <= ground + LOW_M, highest >= ground + HIGH_M).  A cell with no
    ground under it counts as wall.  Returns (cells, faces, standing mask, report)."""
    c, w = grid.edges(T)
    key = c[:, 0].astype(np.int64) * grid.n[1] + c[:, 1]
    uk, inv = np.unique(key, return_inverse=True)
    lo = np.full(len(uk), np.inf)
    hi = np.full(len(uk), -np.inf)
    np.minimum.at(lo, inv, T[w, :, 1].min(1))
    np.maximum.at(hi, inv, T[w, :, 1].max(1))
    xz = (np.column_stack([uk // grid.n[1], uk % grid.n[1]]) + 0.5) * CELL_M + grid.lo
    g = np.full(len(uk), np.nan)
    for i, (x, z) in enumerate(xz):
        h, _ = ground.hits(float(x), float(z))
        h = np.asarray(h, float)
        h = h[h < hi[i] + 0.5]
        if len(h):
            g[i] = h.max()
    ok = np.isfinite(g)
    st = np.ones(len(uk), bool)
    st[ok] = (lo[ok] <= g[ok] + LOW_M) & (hi[ok] >= g[ok] + HIGH_M)
    if need_ground:                        # a wall beyond our collision ground stops nothing: no car gets there
        st[~ok] = False
    rep = {"cells": int(len(uk)), "standing": int(st.sum()), "no_ground": int((~ok).sum()),
           "floating": int((ok & (lo > g + LOW_M)).sum()), "buried_or_low": int((ok & (hi < g + HIGH_M)).sum())}
    return c, w, st[inv], rep


def standing(T, ground):
    """Mask of wall faces that span car height over our ground (top surface under the face's centre)."""
    c = T.mean(1)
    lo, hi = T[:, :, 1].min(1), T[:, :, 1].max(1)
    out = np.zeros(len(T), bool)
    gh = np.full(len(T), np.nan)
    for i, (x, _, z) in enumerate(c):
        h, _ = ground.hits(float(x), float(z))
        h = np.asarray(h, float)
        h = h[h < hi[i] + 0.5]
        if len(h):
            gh[i] = h.max()
    ok = np.isfinite(gh)
    out[ok] = (lo[ok] <= gh[ok] + LOW_M) & (hi[ok] >= gh[ok] + HIGH_M)
    out[~ok] = True                       # no ground under it: off our collision, leave it as a wall
    return out, gh


def seeds(gd: Path):
    cl = list(csv.DictReader(open(gd / "centerline.csv")))
    pit = list(csv.DictReader(open(gd / "pit_lane.csv")))
    C = np.array([[float(r["x"]), -float(r["y"])] for r in cl])
    N = np.array([[float(r["nx"]), -float(r["ny"])] for r in cl])
    S = np.array([float(r["s_m"]) for r in cl])
    WL = np.array([float(r["width_left_m"]) for r in cl])
    WR = np.array([float(r["width_right_m"]) for r in cl])
    P = np.array([[float(r["x"]), -float(r["y"])] for r in pit])
    return C, N, S, WL, WR, P


def ground_mask(grid, T):
    """Raster of our collision ground (non-wall triangles, top view), filled with PIL."""
    from PIL import Image, ImageDraw
    im = Image.new("1", (grid.n[0], grid.n[1]), 0)
    dr = ImageDraw.Draw(im)
    Q = (T[:, :, [0, 2]] - grid.lo) / CELL_M
    for t in Q:
        dr.polygon([tuple(p) for p in t], fill=1, outline=1)
    return np.asarray(im, bool).T.copy()


def ground_mask_strict(grid, T, sub=4):
    """As ground_mask, but a cell is ground only when all sub x sub of its sub-cells are (polygon interiors, no
    outline): a crack narrower than a cell (0.25 m) between two ground pieces shows as a gap (0.25)."""
    from PIL import Image, ImageDraw
    im = Image.new("1", (grid.n[0] * sub, grid.n[1] * sub), 0)
    dr = ImageDraw.Draw(im)
    Q = (T[:, :, [0, 2]] - grid.lo) / (CELL_M / sub)
    for t in Q:
        dr.polygon([tuple(p) for p in t], fill=1)
    a = np.asarray(im, bool).T
    return a.reshape(grid.n[0], sub, grid.n[1], sub).all(axis=(1, 3))


def exposure(R, W, G):
    """Cells of R next to (4-neighbour) a cell that is neither ground nor wall: where a car drives off our
    collision instead of meeting a barrier."""
    off = ~G & ~W
    return R & ndimage.binary_dilation(off, structure=ndimage.generate_binary_structure(2, 1))


def flood(grid, walls_ij, seed_xz, G=None):
    W = np.zeros(grid.n, bool)
    W[walls_ij[:, 0], walls_ij[:, 1]] = True
    free = ~W if G is None else (~W & G)
    lab, _ = ndimage.label(free)                              # 4-connected
    s = grid.ij(seed_xz)
    s = s[grid.ok(s)]
    keep = np.unique(lab[s[:, 0], s[:, 1]])
    keep = keep[keep > 0]
    R = np.isin(lab, keep)
    if G is not None:
        return R, W, exposure(R, W, G)
    border = bool(R[0].any() or R[-1].any() or R[:, 0].any() or R[:, -1].any())
    return R, W, border


def lateral_extent(grid, R, C, N, S, WL, WR, step=4, far=150.0):
    """per (s every `step` centreline rows, side): the distance from the track edge the region R runs
    out to along the normal (first non-R cell), capped at `far`."""
    out = []
    for j in range(0, len(C), step):
        for side, sg, w in (("L", 1.0, WL[j]), ("R", -1.0, WR[j])):
            d = np.arange(0.0, far, CELL_M)
            q = C[j] + N[j] * sg * (w + d)[:, None]
            ij = grid.ij(q)
            ok = grid.ok(ij)
            inside = np.zeros(len(d), bool)
            inside[ok] = R[ij[ok, 0], ij[ok, 1]]
            first_out = np.argmin(inside) if not inside.all() else len(d)
            out.append((float(S[j]), side, float(d[min(first_out, len(d) - 1)]) if first_out < len(d) else far))
    return out


def main(argv=None):
    from egoformats.trn import TrackCollision, WALL_MATERIALS
    from egoformats.trnquery import Ground
    ap = argparse.ArgumentParser()
    ap.add_argument("--trackgen", required=True)
    ap.add_argument("--ac", required=True)
    ap.add_argument("--gamedata", required=True)
    ap.add_argument("--trn", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--hybrid")
    ap.add_argument("--keep-all-ac", action="store_true", help="hybrid: every AC wall face, not only the needed ones")
    ap.add_argument("--tg-near", type=float, default=None,
                    help="drop trackgen wall faces within this many metres of a standing AC wall (else: the "
                         "'needed' rule, trackgen kept wherever it bounds the reachable area)")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tg = load_obj(a.trackgen)
    acw = np.concatenate([T for o, T in load_obj(a.ac).items() if o == "COL_Wall"])
    tgw = {o: tg.get(o, np.zeros((0, 3, 3))) for o in TG_WALLS}
    tc = TrackCollision.parse(Path(a.trn).read_bytes())
    P, ids, _ = tc.all_triangles()
    ground = Ground(P[~np.isin(ids, list(WALL_MATERIALS))])
    C, N, S, WL, WR, PIT = seeds(Path(a.gamedata))
    allxz = np.concatenate([acw.reshape(-1, 3)[:, [0, 2]], C] + [T.reshape(-1, 3)[:, [0, 2]] for T in tgw.values()])
    grid = Grid(allxz.min(0) - PAD_M, allxz.max(0) + PAD_M)
    rep = {"cell_m": CELL_M, "grid": list(grid.n), "ac_wall_faces": int(len(acw)),
           "tg_wall_faces": {o: int(len(T)) for o, T in tgw.items()}}

    tg_all = np.concatenate(list(tgw.values()))
    tg_owner = np.concatenate([np.full(len(T), o, object) for o, T in tgw.items()])
    ac_c, ac_w, ac_st, rep["ac_cells"] = standing_cells(grid, acw, ground)
    tg_c, tg_w, tg_st, rep["tg_cells"] = standing_cells(grid, tg_all, ground)
    seed = np.concatenate([C, PIT])

    R_tg, _, b_tg = flood(grid, tg_c[tg_st], seed)
    R_ac, _, b_ac = flood(grid, ac_c[ac_st], seed)
    R_hy, W_hy, b_hy = flood(grid, np.concatenate([ac_c[ac_st], tg_c[tg_st]]), seed)
    a2 = CELL_M ** 2
    rep["reachable_m2"] = {"tg": round(R_tg.sum() * a2), "ac": round(R_ac.sum() * a2), "hybrid": round(R_hy.sum() * a2)}
    rep["reaches_raster_border"] = {"tg": b_tg, "ac": b_ac, "hybrid": b_hy}

    # gaps: where the AC-only region runs further out than the trackgen-only region
    ext_ac = lateral_extent(grid, R_ac, C, N, S, WL, WR)
    ext_tg = lateral_extent(grid, R_tg, C, N, S, WL, WR)
    ext_hy = lateral_extent(grid, R_hy, C, N, S, WL, WR)
    gaps = [(s, sd, round(da, 1), round(dt, 1)) for (s, sd, da), (_, _, dt) in zip(ext_ac, ext_tg) if da > dt + 2.0]
    rep["ac_runs_past_trackgen"] = {"rays": len(gaps), "of": len(ext_ac)}
    rep["ac_gap_ranges"] = _ranges(gaps)
    d_ac = np.array([e[2] for e in ext_ac])
    d_tg = np.array([e[2] for e in ext_tg])
    d_hy = np.array([e[2] for e in ext_hy])
    rep["first_wall_from_edge_m"] = {k: {"p10": round(float(np.percentile(v, 10)), 1), "p50": round(float(np.median(v)), 1),
                                         "p90": round(float(np.percentile(v, 90)), 1), "no_wall_150m": int((v >= 150).sum())}
                                     for k, v in (("tg", d_tg), ("ac", d_ac), ("hybrid", d_hy))}
    rep["hybrid_closer_than_tg"] = {"rays": int((d_hy < d_tg - 1.0).sum()), "median_gain_m": round(float(np.median((d_tg - d_hy)[d_hy < d_tg - 1.0])), 1) if (d_hy < d_tg - 1.0).any() else 0}

    if a.tg_near is not None:
        Wac = np.zeros(grid.n, bool)
        Wac[ac_c[ac_st, 0], ac_c[ac_st, 1]] = True
        dist = ndimage.distance_transform_edt(~Wac) * CELL_M
        near = np.zeros(len(tg_all), bool)
        cd = dist[tg_c[:, 0], tg_c[:, 1]]
        mx = np.full(len(tg_all), -1.0)
        np.maximum.at(mx, tg_w, cd)               # a face is near when ALL its cells are within tg_near
        near = (mx >= 0) & (mx <= a.tg_near)
        keep_tg = ~near
        sel = keep_tg[tg_w] & tg_st
        R_hy, W_hy, b_hy = flood(grid, np.concatenate([ac_c[ac_st], tg_c[sel]]), seed)
        rep["tg_near_m"] = a.tg_near
        rep["tg_dropped_near_ac"] = {o: int((near & (tg_owner == o)).sum()) for o in TG_WALLS}
        rep["reachable_m2"]["hybrid"] = round(R_hy.sum() * a2)
        rep["reaches_raster_border"]["hybrid"] = b_hy
        ext_hy = lateral_extent(grid, R_hy, C, N, S, WL, WR)
        d_hy = np.array([e[2] for e in ext_hy])
        rep["first_wall_from_edge_m"]["hybrid"] = {"p10": round(float(np.percentile(d_hy, 10)), 1),
                                                   "p50": round(float(np.median(d_hy)), 1),
                                                   "p90": round(float(np.percentile(d_hy, 90)), 1),
                                                   "no_wall_150m": int((d_hy >= 150).sum())}
        tg_c, tg_w, tg_st = tg_c[keep_tg[tg_w]], tg_w[keep_tg[tg_w]], tg_st[keep_tg[tg_w]]
    # invisible-in-front: rays whose first wall is a trackgen face with a standing AC wall further out
    rep["tg_in_front_of_ac"] = _in_front(grid, R_hy, C, N, S, WL, WR, ac_c[ac_st])
    # needed faces: their cells border the hybrid region
    Rd = ndimage.binary_dilation(R_hy, np.ones((3, 3), bool))
    need_ac = np.zeros(len(acw), bool)
    need_ac[np.unique(ac_w[ac_st & Rd[ac_c[:, 0], ac_c[:, 1]]])] = True
    need_tg = np.zeros(len(tg_all), bool)
    need_tg[np.unique(tg_w[tg_st & Rd[tg_c[:, 0], tg_c[:, 1]]])] = True
    rep["needed_faces"] = {"ac": int(need_ac.sum()),
                           **{o: int(need_tg[tg_owner == o].sum()) for o in TG_WALLS}}
    # trackgen walls kept: where they bound the area (AC gaps); grown along the wall by NEED_GROW_M so a kept
    # stretch has no holes from faces whose own edges just miss the region
    rep["tg_kept_where"] = _ranges([(s, sd, 0, 0) for (s, sd) in _sides(tg_all[need_tg].mean(1)[:, [0, 2]], C, N, S)])

    np.savez_compressed(out / "wallmap.npz", R_hy=R_hy, lo=grid.lo, cell=CELL_M)
    _png(out / "wallmap.png", grid, R_tg, R_ac, R_hy, ac_c[ac_st], tg_c[tg_st])
    if a.hybrid:
        parts = [(o, T) for o, T in tg.items() if o not in TG_WALLS]
        ac_keep = acw if a.keep_all_ac else acw[need_ac]
        parts.append(("COL_Wall", np.concatenate([ac_keep, tg_all[need_tg & (tg_owner == "COL_Wall")]])))
        parts.append(("COL_PitWall", tg_all[need_tg & (tg_owner == "COL_PitWall")]))
        write_obj(a.hybrid, parts)
        rep["hybrid_obj"] = {o: int(len(T)) for o, T in parts}
    (out / "wallmap.json").write_text(json.dumps(rep, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)) + "\n")
    print(json.dumps({k: v for k, v in rep.items() if k not in ("ac_gap_ranges", "tg_kept_where")}, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    print("AC gaps (s ranges where Fenryr's walls leave more room than trackgen's):", rep["ac_gap_ranges"][:30])


def _in_front(grid, R, C, N, S, WL, WR, ac_cells, step=4, far=40.0):
    """rays (every `step` rows, both sides) that leave the reachable region R at a cell with no AC wall within
    1 m, while an AC wall stands further out within `far` m: a trackgen (invisible) wall in front of his."""
    A = np.zeros(grid.n, bool)
    A[ac_cells[:, 0], ac_cells[:, 1]] = True
    A1 = ndimage.binary_dilation(A, iterations=4)
    hits = []
    for j in range(0, len(C), step):
        for sd, sg, w in (("L", 1.0, WL[j]), ("R", -1.0, WR[j])):
            d = np.arange(0.0, 150.0, CELL_M)
            q = C[j] + N[j] * sg * (w + d)[:, None]
            ij = grid.ij(q)
            ok = grid.ok(ij)
            if not ok.all():
                continue
            ins = R[ij[:, 0], ij[:, 1]]
            if ins.all():
                continue
            k = int(np.argmin(ins))
            if A1[ij[k, 0], ij[k, 1]]:
                continue
            ahead = A[ij[k:k + int(far / CELL_M), 0], ij[k:k + int(far / CELL_M), 1]]
            if ahead.any():
                hits.append((float(S[j]), sd, 0, 0))
    return {"rays": len(hits), "ranges": _ranges(hits)[:40]}


def _sides(xz, C, N, S):
    from scipy.spatial import cKDTree
    _, j = cKDTree(C).query(xz)
    lat = ((xz - C[j]) * N[j]).sum(1)
    return [(float(S[k]), "L" if l > 0 else "R") for k, l in zip(j, lat)]


def _ranges(items, join_m=12.0):
    """[(s, side, ...)] -> ["s a-b side (n)"] merged along s per side."""
    out = []
    for sd in ("L", "R"):
        ss = sorted(i[0] for i in items if i[1] == sd)
        if not ss:
            continue
        a = b = ss[0]
        n = 1
        for s in ss[1:]:
            if s - b <= join_m:
                b, n = s, n + 1
            else:
                out.append((a, f"s {a:.0f}-{b:.0f} {sd} ({n})"))
                a = b = s
                n = 1
        out.append((a, f"s {a:.0f}-{b:.0f} {sd} ({n})"))
    return [x for _, x in sorted(out)]


def _png(path, grid, R_tg, R_ac, R_hy, ac_c, tg_c, scale=4):
    from PIL import Image
    sl = (slice(None, None, scale), slice(None, None, scale))
    img = np.full(R_hy[sl].shape + (3,), 245, np.uint8)
    img[R_ac[sl] & ~R_hy[sl]] = (255, 200, 120)      # only Fenryr's walls: reachable past trackgen's (gap)
    img[R_tg[sl] & ~R_hy[sl]] = (170, 210, 255)      # only trackgen's: reachable past Fenryr's
    img[R_hy[sl]] = (205, 235, 200)                  # reachable with both
    W = np.zeros(grid.n, bool)
    W[tg_c[:, 0], tg_c[:, 1]] = True
    img[ndimage.binary_dilation(W, iterations=2)[sl]] = (30, 80, 220)
    W[:] = False
    W[ac_c[:, 0], ac_c[:, 1]] = True
    img[ndimage.binary_dilation(W, iterations=2)[sl]] = (220, 40, 40)
    Image.fromarray(np.transpose(img, (1, 0, 2))[::-1]).save(path)


if __name__ == "__main__":
    main()
