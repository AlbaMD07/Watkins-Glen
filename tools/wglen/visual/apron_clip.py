"""One ground (step 2, 0.29c): trackgen's drawn apron clipped out wherever Fenryr has ground.

Over our Terrain_Apron his ground was kept but sunk 0.2 m (0.25-0.29) or raised 0.15 m (0.29b).  The apron's
triangles (up to 31 m) cut straight across his hills: in a hollow they stand over his ground, on a crest under it,
so the two showed through each other in blobs whatever the offset (the ragged pale / brown patchwork, the user's
"OCD" photos).  Here the apron is cut along the footprint of his visible ground (aragon.kn5 grass_ext, grass_mult,
sand, sandbrd: the ground the terrain stage keeps), so his ground shows with its own edges and ours fills only
where he has none.  The drawn OBJ only (work/wg_v1_drawn, visual): the collision keeps its apron.

    python apron_clip.py <drawn visual OBJ (in place)> <LilSki's track dir> [report.json]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Polygon

from acformats import kn5

HIS = {"GRASS", "LAND1", "LAND2", "asphaltlight", "concrete", "SANDTRAP"}   # Watkins Glen: LilSki's land.kn5 ground
SEAL_M = 0.0           # 0.42: was 0.3 (closed the hairlines between his triangles): it also clipped our ground under real gaps in his mesh, holes to the backstop; ours shows there now (his colour since 0.38)
MIN_PIECE_M2 = 0.5     # apron slivers smaller than this go
BACKSTOP_M = 0.25      # Watkins Glen 1.0.2 (lesson 29): was 1.5.  Where the top ground has a gap (his verge's saw-tooth by
                       # the kerbs: 15 m2 per 100 m at s 2,260-2,360) the eye fell 1.5 m to the backstop in shadow: the black
                       # wedges of the 1.0.1 drive.  Now the filler is his green (ground_tint.py), 0.25 m down reads as ground.
                       # This build already ships 0.05 m layer separations (ARAGON_HIS_OVER_APRON_SINK_M).
                       # 0.34: what the clip removes stays, this far down (the user's 0.32 / 0.33 photos: see-through
                       # ground by the kerbs and on a bank, from 0.29c on: until then an opaque apron lay under all of
                       # his ground; every plan-view check found ground over every point, so the game fails to draw
                       # something there: whatever it is, the backstop shows ground behind it, not the fences)


def his_footprint(fn: Path, gd: Path | None = None, obj: Path | None = None):
    """His visible ground's footprint.  0.42: without the triangles the terrain stage's keep-out drops (a corner over
    our road: 36 triangles, 309 m2, right beside the edge): the game never draws them, and clipping our ground under
    them left holes to the backstop (the last see-through spots by the kerbs, the user's 0.40 drive).  And without
    the triangles the terrain stage cuts because their centre lies over our drawn ground (tg_run._cut_his_ground, the
    same test on the same OBJ): his triangles are large (median 10 m), so one with its centre over our run-off took
    the ground beyond our run-off with it, where ours was clipped: the holes to the backstop."""
    k = kn5.read(fn / "land.kn5", load_textures=False)
    ko = None
    if gd is not None and (gd / "centerline.csv").exists():
        sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "vendor/kuwait-f1-mod/tools/terraingen"))
        from terraingen.keepout import Keepout
        ko = Keepout(gd)
    cut = None
    if obj is not None:
        import os
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scenery"))
        os.environ["ARAGON_OBJ"] = str(obj)
        import tg_run
        m, _apron, lo = tg_run._our_footprint()
        cut = lambda xz: tg_run._over(m, lo, xz)          # noqa: E731
    tris = []
    for n, M in k.world_meshes():
        if n.verts is None or k.materials[n.material].name not in HIS:
            continue
        P = np.c_[n.verts["pos"].astype(float), np.ones(len(n.verts))] @ M
        T3 = P[n.indices.reshape(-1, 3)][:, :, :3]
        if ko is not None:
            T3 = T3[ko.keep_triangles(T3)]
        if cut is not None:
            T3 = T3[~cut(T3.mean(1)[:, [0, 2]])]
        T = T3[:, :, [0, 2]]
        d1, d2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
        a = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) * 0.5
        tris.append(T[a > 1e-4])
    g = shapely.union_all(shapely.polygons(np.concatenate(tris)))
    return g.buffer(SEAL_M, quad_segs=2).buffer(-SEAL_M, quad_segs=2)


def main(obj, fn, rep_path=None, name="Terrain_Apron", backstops=True):
    obj, fn = Path(obj), Path(fn)
    lines = obj.read_text().splitlines(keepends=True)
    V, VT, cur, start, end = [], [], None, None, None
    for i, ln in enumerate(lines):
        if ln.startswith("v "):
            V.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith("vt "):
            VT.append([float(x) for x in ln.split()[1:3]])
        elif ln.startswith("o "):
            if cur == name and end is None:
                end = i
            cur = ln.split()[1]
            if cur == name:
                start = i
    if start is None:
        if name != "Terrain_Apron":
            print(json.dumps({name: "not in the drawn OBJ"}))
            return
        raise SystemExit("no Terrain_Apron in the drawn OBJ")
    end = end or len(lines)
    V, VT = np.array(V), np.array(VT)
    if len(VT) != len(V):
        raise SystemExit(f"expected one vt per v (trackgen's OBJ): {len(V)} v, {len(VT)} vt")
    faces = [ln for ln in lines[start:end] if ln.startswith("f ")]
    F = np.array([[int(t.split("/")[0]) - 1 for t in ln.split()[1:4]] for ln in faces])
    if any(t.split("/")[0] != t.split("/")[1] for ln in faces[:50] for t in ln.split()[1:4]):
        raise SystemExit("expected f v/vt with vt == v")
    foot = his_footprint(fn, obj.parent / "gamedata", obj)
    shapely.prepare(foot)
    T = V[F]
    polys = shapely.polygons(T[:, :, [0, 2]])
    inside = shapely.contains(foot, polys)
    touch = shapely.intersects(foot, polys) & ~inside
    keep_faces = F[~inside & ~touch]
    new_v, new_f = [], []
    base = len(V)
    for t in np.where(touch)[0]:
        rest = polys[t].difference(foot)
        if rest.is_empty or rest.area < MIN_PIECE_M2:
            continue
        a, b, c = T[t]
        M = np.array([[b[0] - a[0], c[0] - a[0]], [b[2] - a[2], c[2] - a[2]]])
        if abs(np.linalg.det(M)) < 1e-9:
            continue
        Mi = np.linalg.inv(M)
        for tri in shapely.constrained_delaunay_triangles(rest).geoms:
            if tri.area < 1e-4:
                continue
            ids = []
            for x, z in list(tri.exterior.coords)[:3]:
                u, v = Mi @ np.array([x - a[0], z - a[2]])
                y = a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1])          # on the apron's own plane
                ta, tb, tc = VT[F[t]]
                uv = ta + u * (tb - ta) + v * (tc - ta)
                ids.append(base + len(new_v))
                new_v.append((x, y, z, uv[0], uv[1]))
            new_f.append(ids)
    # 0.35: also under our own run-off (the traced asphalt, gravel and paint up to the kerbs: the user's 0.34 drive,
    # "much less and small" see-through spots left, by the kerbs): a copy of every Runoff_* face, BACKSTOP_M down
    cur2, run_faces = None, []
    for ln in lines:
        if ln.startswith("o "):
            cur2 = ln.split()[1]
        elif ln.startswith("f ") and cur2 and cur2.startswith("Runoff_"):
            run_faces.append([int(t.split("/")[0]) - 1 for t in ln.split()[1:4]])
    RF = np.array(run_faces if backstops else [], int).reshape(-1, 3)
    for f in RF:
        ids = []
        for j in range(3):
            x, y, z = V[f[j]]
            tu, tv = VT[f[j]]
            ids.append(base + len(new_v))
            new_v.append((x, y - BACKSTOP_M, z, tu, tv))
        new_f.append(ids)
    # the backstop: every apron face the clip removed or cut, whole, BACKSTOP_M down (its own vertices)
    back = np.where(inside | touch)[0] if backstops else np.zeros(0, int)
    for t in back:
        ids = []
        for j in range(3):
            x, y, z = T[t, j]
            tu, tv = VT[F[t, j]]
            ids.append(base + len(new_v))
            new_v.append((x, y - BACKSTOP_M, z, tu, tv))
        new_f.append(ids)
    vlines = [f"v {x:.4f} {y:.4f} {z:.4f}\nvt {tu:.5f} {tv:.5f}\n" for x, y, z, tu, tv in new_v]
    fl = lambda f: f"f {f[0] + 1}/{f[0] + 1} {f[1] + 1}/{f[1] + 1} {f[2] + 1}/{f[2] + 1}\n"   # noqa: E731
    flines = [fl(f) for f in keep_faces] + [fl(f) for f in new_f]
    head = [ln for ln in lines[start:end] if not ln.startswith("f ")]
    # new vertices go at the end of the vertex list (indices are global): append them after everything
    out = lines[:start] + head + flines + lines[end:] + vlines
    obj.write_text("".join(out))
    rep = {"object": name, "apron_faces": int(len(F)), "under_his_ground": int(inside.sum()), "clipped": int(touch.sum()),
           "kept_whole": int(len(keep_faces)), "clip_triangles": len(new_f) - len(back) - len(RF),
           "runoff_backstop_triangles": int(len(RF)),
           "backstop_triangles": int(len(back)), "backstop_m": BACKSTOP_M,
           "his_footprint_m2": round(foot.area)}
    print(json.dumps(rep))
    if rep_path:
        Path(rep_path).write_text(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
    # 0.42: the grass band beside the road (runoff_drawn.yaml) is clipped under his ground too (no fight with his grass);
    # its backstop is already in (every Runoff_* face is copied down above)
    main(sys.argv[1], sys.argv[2], (sys.argv[3].replace(".json", "_grass.json") if len(sys.argv) > 3 else None),
         "Runoff_Grass", False)
