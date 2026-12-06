"""Our off-road ground onto Fenryr's: trackgen's terrain, run-off, barriers and signs moved by a smooth field
(his ground - ours), in the visual and the collision OBJ alike, before anything is built on them (0.24).

    python tools/wglen/visual/ground_ac.py <trackgen out dir> <LilSki's track dir> [report.json]

trackgen draws the ground beyond the road as its own model (a run-off drop and slope).  Fenryr's is the real
landform: inside the circuit ours was a median 0.4 m lower (5 %: > 1.3 m), and in the cuttings and embankments
up to 15 m (work/scenery/REPORT.md); the scenery stage then lowered his buildings, walls and rocks onto ours
(drape lift down to -14.5 m).  Here:

  * D = (his ground - ours) on a 2 m lattice: his = the top non-wall surface of physics.kn5 (ASPH, CURBS,
    GREEN, GRASS, SAND, OUT, KERBS, PITS, GRILLES) and of his visible ground (aragon.kn5 grass_ext, grass_mult,
    sand, sandbrd: the hills beyond the run-off, 0.25), ours = the top non-wall surface of trackgen's collision OBJ;
    Gaussian-smoothed over SIGMA m (normalised over where both exist), fading to 0 where his ground thins out;
  * every vertex of a movable object (terrain, run-off, trackgen's barriers and fences, signs) moves up by
    D x ramp, ramp = 0 within RAMP0 m of the road / kerbs / pit lane (those stay: they are the driven surface,
    already on his heights) rising smoothly to 1 at RAMP1 m;
  * layered strips move together (one field), so their order and the sunk-coplanar offsets are kept.
The scenery stage's drape then finds the two grounds nearly equal and stands his props at his heights.
The originals are kept as <name>.tg.obj.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

STEP, SIGMA = 2.0, 4.0
RAMP0, RAMP1 = 1.0, 8.0
NEAR_M, FAR_M = 25.0, 40.0          # 0.25: his visible ground blends in past NEAR_M (lint's 25 m band)
# Road America (LilSki): physics keys of phy.kn5 (ROAD, GRASS, SAND, OUT, PITS, KERB) and land.kn5 (CURB); his
# visible ground is land.kn5's ground materials (lesson 8)
# Watkins Glen (lessons 2-3): every ground physics key of phy.kn5, read case-insensitively (his road is 01road); his
# visible ground is land.kn5's GRASS, LAND1, LAND2, asphaltlight (paved run-off), concrete and SANDTRAP (VLARGE, his far
# plane, is not ground here)
AC_GROUND = re.compile(r"^\d+(ROAD|OAD|CURB|GRASS|SAND|OUT|PITS|CLASSIC|PADDOCK)", re.I)
AC_PHYSICS_FILES = ("phy.kn5",)
AC_VISUAL_FILE = "land.kn5"
AC_VISUAL_GROUND = {"GRASS", "LAND1", "LAND2", "asphaltlight", "concrete", "SANDTRAP"}
FIXED = {"Road_Surface", "Road_Lines", "Kerbs", "Pit_Surface", "Pit_Lines", "Pit_Wall", "Pit_Paddock", "Pit_BoxMarks",
         "Marking_Grid", "Marking_OvertakeLines", "Marking_StartFinish",
         "COL_Road", "COL_Kerb", "COL_Pit", "COL_PitWall"}
WALLS = {"COL_Wall", "COL_PitWall"}


def read_obj(path):
    lines = Path(path).read_text().splitlines(keepends=True)
    V, vline, obj_of_face = [], [], []
    faces = {}
    cur = None
    for i, ln in enumerate(lines):
        if ln.startswith("v "):
            V.append([float(x) for x in ln.split()[1:4]])
            vline.append(i)
        elif ln.startswith("o "):
            cur = ln.split()[1]
        elif ln.startswith("f "):
            faces.setdefault(cur, []).append([int(x.split("/")[0]) - 1 for x in ln.split()[1:4]])
    return lines, np.array(V), np.array(vline), {k: np.array(v) for k, v in faces.items()}


def top_raster(tris, x0, z0, nx, nz):
    """Top height of triangles on the lattice (point-sampled densely enough for STEP)."""
    H = np.full(nx * nz, -np.inf)
    e = np.linalg.norm(tris - np.roll(tris, 1, axis=1), axis=2).max(1)
    n = np.clip(np.ceil(e / (STEP * 0.5)), 1, 400).astype(int)
    for k in np.unique(n):
        sel = tris[n == k]
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
        m = (i + j) <= k
        W = np.stack([1 - i[m] / k - j[m] / k, i[m] / k, j[m] / k], 1)
        for c in range(0, len(sel), max(1, 2_000_000 // len(W))):
            Q = np.einsum("sk,tkd->tsd", W, sel[c:c + max(1, 2_000_000 // len(W))]).reshape(-1, 3)
            ix = np.round((Q[:, 0] - x0) / STEP).astype(int)
            iz = np.round((Q[:, 2] - z0) / STEP).astype(int)
            ok = (ix >= 0) & (ix < nx) & (iz >= 0) & (iz < nz)
            np.maximum.at(H, ix[ok] * nz + iz[ok], Q[ok, 1])
    return H.reshape(nx, nz)


def main(argv):
    tg, fn = Path(argv[1]), Path(argv[2])
    vis, col = tg / "Watkins Glen_visual.obj", tg / "Watkins Glen_collision.obj"
    for p in (vis, col):
        bak = p.with_suffix(".tg.obj")
        if not bak.exists():
            shutil.copy2(p, bak)
    from acformats import kn5
    his = []
    for pf in AC_PHYSICS_FILES:
        k = kn5.read(str(fn / pf), load_textures=False)
        for node, M in k.world_meshes():
            if node.verts is not None and len(node.indices) and AC_GROUND.match(node.name):
                v = np.c_[np.asarray(node.verts["pos"], float), np.ones(len(node.verts))] @ M   # AC frame == game frame
                his.append(v[np.asarray(node.indices).reshape(-1, 3)][:, :, :3])
    # his visible ground as well (0.25): the physics ground covers the run-off only; his hills, embankments and
    # cuttings beyond it (grass_ext, his soil) are visual only, so the fit stopped there and 2,318 of his trees
    # stood 4.5 m (median; up to 17.9) over our ground (the user's 0.24 photos)
    # His visible ground counts only where his physics ground is absent: over the run-off it lies up to metres
    # above the physics there (a first 0.25 build took the higher of the two and lint found steps of 0.5 m and a
    # hole on our asphalt run-off 15-25 m out), and inside the physics area 0.24's fit is the proven one.
    kv = kn5.read(str(fn / AC_VISUAL_FILE), load_textures=False)
    vis_g = []
    for node, M in kv.world_meshes():
        if node.verts is not None and len(node.indices) and kv.materials[node.material].name in AC_VISUAL_GROUND:
            v = np.c_[np.asarray(node.verts["pos"], float), np.ones(len(node.verts))] @ M
            vis_g.append(v[np.asarray(node.indices).reshape(-1, 3)][:, :, :3])
    his = np.concatenate(his)
    vis_g = np.concatenate(vis_g)
    _, CV, _, CF = read_obj(col.with_suffix(".tg.obj"))
    ours = np.concatenate([CV[f] for o, f in CF.items() if o not in WALLS])
    allg = np.concatenate([his, vis_g]).reshape(-1, 3)
    lo = his.reshape(-1, 3).min(0) - 40                  # 0.24's lattice origin, extended by whole steps: the
    ext = np.ceil(np.maximum(lo - (allg.min(0) - 40), 0) / STEP) * STEP     # physics field samples as before
    lo = lo - ext
    hi = np.maximum(his.reshape(-1, 3).max(0), allg.max(0)) + 40
    x0, z0 = lo[0], lo[2]
    nx, nz = int((hi[0] - lo[0]) / STEP) + 1, int((hi[2] - lo[2]) / STEP) + 1
    Hp = top_raster(his, x0, z0, nx, nz)
    Hv = top_raster(vis_g, x0, z0, nx, nz)
    Ho = top_raster(ours, x0, z0, nx, nz)

    def smooth_d(Hh):
        both = np.isfinite(Hh) & np.isfinite(Ho)
        d = np.where(both, Hh - Ho, 0.0)
        sg = SIGMA / STEP
        num, den = gaussian_filter(d * both, sg), gaussian_filter(both.astype(float), sg)
        return np.where(den > 1e-6, num / np.maximum(den, 1e-6), 0.0) * np.clip(den / 0.5, 0, 1), both

    D_phys, both = smooth_d(Hp)                                   # 0.24's field: his physics ground only
    D_all, _ = smooth_d(np.where(np.isfinite(Hp), Hp, Hv))        # + his visible ground where no physics

    def lattice(D, x, z):
        ix = np.clip((x - x0) / STEP, 0, nx - 1.001)
        iz = np.clip((z - z0) / STEP, 0, nz - 1.001)
        i, j = ix.astype(int), iz.astype(int)
        fx, fz = ix - i, iz - j
        out = (D[i, j] * (1 - fx) * (1 - fz) + D[i + 1, j] * fx * (1 - fz) + D[i, j + 1] * (1 - fx) * fz
               + D[i + 1, j + 1] * fx * fz)
        inside = (x >= x0) & (x <= x0 + STEP * (nx - 1)) & (z >= z0) & (z <= z0 + STEP * (nz - 1))
        return np.where(inside, out, 0.0)

    def field(x, z, dist):
        """0.24's fit within NEAR_M of the road (everything lint and the cars see), his whole landform past FAR_M."""
        w = np.clip((dist - NEAR_M) / (FAR_M - NEAR_M), 0, 1)
        w = w * w * (3 - 2 * w)
        return lattice(D_phys, x, z) * (1 - w) + lattice(D_all, x, z) * w

    rep = {"field": {"cells_both": int(both.sum()), "pct_1_5_50_95_99": np.percentile(D_phys[both], [1, 5, 50, 95, 99]).round(2).tolist()}}
    for p in (vis, col):
        lines, V, vline, F = read_obj(p.with_suffix(".tg.obj"))
        fixed_v = np.unique(np.concatenate([f.ravel() for o, f in F.items() if o in FIXED]))
        move_v = np.unique(np.concatenate([f.ravel() for o, f in F.items() if o not in FIXED]))
        move_v = np.setdiff1d(move_v, fixed_v)
        dist, _ = cKDTree(V[fixed_v][:, [0, 2]]).query(V[move_v][:, [0, 2]])
        t = np.clip((dist - RAMP0) / (RAMP1 - RAMP0), 0, 1)
        ramp = t * t * (3 - 2 * t)
        # the blend by each triangle, not each vertex: a run-off or apron triangle (edges up to 31 m) with a corner
        # in the 25 m band and one on his hill tilted the surface inside the band (a 0.25 build: ground > 4 m off
        # the track's height 17.5 m out, lint's "hole").  A vertex counts as near as its nearest triangle-mate.
        # Per position, not per vertex: objects keep their own copies of a shared border, and two copies moved
        # apart would crack the ground.
        _, pos = np.unique(np.round(V * 1000).astype(np.int64), axis=0, return_inverse=True)
        pos = pos.ravel()
        reach = np.full(pos.max() + 1, np.inf)
        np.minimum.at(reach, pos[move_v], dist)
        reach[pos[fixed_v]] = 0.0
        for o, f in F.items():
            for a, b in ((0, 1), (1, 2), (2, 0)):
                np.minimum.at(reach, pos[f[:, a]], reach[pos[f[:, b]]])
        dy = field(V[move_v, 0], V[move_v, 2], reach[pos[move_v]]) * ramp
        for vi, y in zip(move_v, V[move_v, 1] + dy):
            x, _, z = V[vi]
            lines[vline[vi]] = f"v {x:.4f} {y:.4f} {z:.4f}\n"
        p.write_text("".join(lines))
        rep[p.name] = {"moved_vertices": int(len(move_v)), "dy_pct_1_50_99": np.percentile(dy, [1, 50, 99]).round(2).tolist(),
                       "dy_abs_max": round(float(np.abs(dy).max()), 2)}
    print(json.dumps(rep, indent=1))
    if len(argv) > 3:
        Path(argv[3]).write_text(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
