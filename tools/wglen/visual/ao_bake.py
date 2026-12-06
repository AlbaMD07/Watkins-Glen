"""Ambient occlusion for the terrain bake (slice 0: planar, x/z in [-1024, 1024], 0.5 m a texel), from the final
terrain mesh (trackgen's ground and Fenryr's scenery).

    python tools/wglen/visual/ao_bake.py <terrain.erp> <out.npz> [png]

KMT's bakes_gen writes a constant 255 (no occlusion anywhere): the scenery stood on the ground with no contact
shading, which reads flat in daylight.  EA's Bahrain (bahrain_ao.bake.erp, slice 0, decoded): 255 almost everywhere
(median 255, p25 253), soft dark blobs under trees, dark ground under and around buildings, thin soft lines along
barriers; p5 150, p1 35.  This bakes the same kind of map from our geometry:

  * rasters at 0.5 m: the ground L (the top of trackgen's own surfaces, kwt_*: Fenryr's scenery stands on them;
    the lowest surface would be the outer base plane under everything) and the highest surface O, and whether
    a tree material (cut-out canopy) is the highest;
  * at each ground texel, the horizon over 16 directions out to 10 m against O (fading to nothing at 12 m),
    seen from 0.3 m above L:
    open fraction = mean over directions of (1 - sin(horizon angle));
  * under a tree canopy (O - L > 1.5 m, a tree material on top) x CANOPY; on a solid object's top (a roof,
    a barrier's top: the texel the top samples, as the ground under it is hidden) 1;
  * open (255) more than 20 m beyond our ground (the outer terrain); blurred 1.5 texels, then the darkening is scaled so the map's 5th percentile over the circuit matches
    Bahrain's 150 (EA's strength), never darker than 30.
Writes npz {ao: uint8 4096x4096, rows = z, columns = x}, the stats, and a png preview.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import terrain_tris  # noqa: E402

N, HALF = 4096, 1024.0
CELL = 2 * HALF / N
CANOPY = 0.55
EYE = 0.3
RADII = (0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.5, 8.0, 10.0)
REACH = 12.0           # m: occluders fade out linearly to here (Bahrain's halos are a few metres)
DIRS = 16
TREES = ("tree", "leaf", "leaves", "bush", "pine", "foliage", "plant", "olive", "cypress")
BAHRAIN_P5 = 150


def raster(P, mats):
    lo = np.full(N * N, -np.inf)                                # ground: highest trackgen surface
    hi = np.full(N * N, -np.inf)
    tree_hi = np.full(N * N, -np.inf)
    is_tree = np.array([any(w in m.lower() for w in TREES) for m in mats])
    is_ground = np.array([m.startswith("kwt_") for m in mats])
    keep = (np.abs(P[:, :, [0, 2]]).min(1) < HALF + 5).all(1)
    P, is_tree, is_ground = P[keep], is_tree[keep], is_ground[keep]
    e = np.linalg.norm(P - np.roll(P, 1, axis=1), axis=2).max(1)
    n = np.clip(np.ceil(e / (CELL * 0.6)), 1, 4000).astype(int)
    for k in np.unique(n):
        sel = np.nonzero(n == k)[0]
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
        m = (i + j) <= k
        a, b = (i[m] / k), (j[m] / k)
        W = np.stack([1 - a - b, a, b], 1)                      # (s, 3)
        for c in range(0, len(sel), max(1, 4_000_000 // len(W))):
            ss = sel[c:c + max(1, 4_000_000 // len(W))]
            Q = np.einsum("sk,tkd->tsd", W, P[ss]).reshape(-1, 3)
            tt = np.repeat(is_tree[ss], len(W))
            gg = np.repeat(is_ground[ss], len(W))
            cx = ((Q[:, 0] + HALF) / CELL).astype(int)
            cz = ((Q[:, 2] + HALF) / CELL).astype(int)
            ok = (cx >= 0) & (cx < N) & (cz >= 0) & (cz < N)
            idx = cz[ok] * N + cx[ok]
            y = Q[ok, 1]
            np.maximum.at(lo, idx[gg[ok]], y[gg[ok]])
            np.maximum.at(hi, idx, y)
            tidx, ty = idx[tt[ok]], y[tt[ok]]
            if len(tidx):
                np.maximum.at(tree_hi, tidx, ty)
    top_tree = np.isfinite(tree_hi) & (tree_hi >= hi - 0.5)    # a tree is (within 0.5 m of) the highest surface
    lo, hi = lo.reshape(N, N), hi.reshape(N, N)
    empty = ~np.isfinite(lo)                                    # no trackgen ground: nearest ground cell's height
    if empty.any():
        dist, (ri, ci) = distance_transform_edt(empty, return_indices=True)
        lo = lo[ri, ci]
    far = (dist * CELL > 20) if empty.any() else np.zeros((N, N), bool)
    hi = np.where(np.isfinite(hi), np.maximum(hi, lo), lo)
    return lo, hi, top_tree.reshape(N, N), far


def shifted(A, dr, dc, fill):
    out = np.full_like(A, fill)
    r0, r1 = max(dr, 0), N + min(dr, 0)
    c0, c1 = max(dc, 0), N + min(dc, 0)
    out[r0 - dr:r1 - dr, c0 - dc:c1 - dc] = A[r0:r1, c0:c1]
    return out


def occlusion(L, O):
    eye = L + EYE
    acc = np.zeros((N, N))
    for k in range(DIRS):
        th = 2 * np.pi * k / DIRS
        best = np.zeros((N, N))
        for r in RADII:
            dc, dr = int(round(np.cos(th) * r / CELL)), int(round(np.sin(th) * r / CELL))
            if dr == 0 and dc == 0:
                continue
            d = np.hypot(dr, dc) * CELL
            best = np.maximum(best, (shifted(O, dr, dc, -np.inf) - eye) / d * (1 - d / REACH))
        acc += 1 - np.sin(np.arctan(best))
    return acc / DIRS


def main(argv):
    src, out = Path(argv[1]), Path(argv[2])
    P, mats = terrain_tris.load(src)
    L, O, tree, far = raster(P, mats)
    vis = occlusion(L, O)
    raised = (O - L) > 1.5
    vis = np.where(raised & tree, vis * CANOPY, vis)
    vis = np.where(raised & ~tree, 1.0, vis)
    vis = gaussian_filter(vis, 1.5)
    vis = np.where(far, 1.0, vis)                               # beyond our ground: the outer terrain, open
    dark = 1 - vis
    site = (np.abs(np.arange(N) * CELL - HALF + CELL / 2) < 900)
    region = np.outer(site, site)
    p95 = float(np.percentile(dark[region], 95))
    k = (1 - BAHRAIN_P5 / 255) / max(p95, 1e-6)
    ao = np.clip(255 * (1 - dark * k), 30, 255).round().astype(np.uint8)
    stats = {"triangles": int(len(P)), "dark_p95_raw": round(p95, 4), "scale": round(k, 3),
             "pct_1_5_25_50": np.percentile(ao[region], [1, 5, 25, 50]).round(0).tolist(),
             "canopy_texels": int((raised & tree).sum()), "roof_texels": int((raised & ~tree).sum())}
    np.savez_compressed(out, ao=ao, stats=json.dumps(stats))
    if len(argv) > 3:
        from PIL import Image
        Image.fromarray(ao).save(argv[3])
    print(json.dumps(stats, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
