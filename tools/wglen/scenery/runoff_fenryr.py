"""Aragón's run-off in the circuit's own shapes (step 2, "is the ground neat?"; Dubai lessons 71-72, the OCD rule).

0.27 drew trackgen's procedural run-off: a constant-width asphalt band round every corner, gravel and grass bands behind
it, and Fenryr's ground cut against those bands in ragged polygons.  His model has the real layout: asphalt run-off
(asph_ext, asphalt_ext, asphalt_mid), green-painted concrete (greenconc), red (redconc), gravel traps (sand, sandbrd) and
grass.  Here his flat ground triangles within MAX_M of the track are unioned per class into polygons, in trackgen's map
frame (x, y = game x, -z), painted in priority order (paint over asphalt over gravel over grass), lightly closed and
opened (SMOOTH_M: closes the gaps between his triangles, never reshapes an outline) and written as trackgen's traced
run-off (runoff.traced: surface classes -> bands).  The procedural bands only fill what he has no surface for.

Derived from his model: private, written under work/ only (never committed).

    python runoff_fenryr.py <fn_aragon dir> <gamedata or inputs centerline.csv> <out.geojson>
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, mapping

from acformats import kn5

MAX_M = 70.0                  # his run-off reaches ~60 m at the hairpins; trackgen clips at runoff.traced.max_distance_m
FLAT = 0.9                    # |normal.y|: ground, not walls
SMOOTH_M = 0.6                # close then open: seals the hairlines between his triangles
MIN_PIECE_M2 = 12.0
WIDE_GREEN_M = 1.5           # his greenconc is ~2 m strips along every edge (an opening of 1.5 m keeps 18 %): the edge band
                             # we already draw (track.json edge_band).  Strips join the asphalt run-off (one surface, no
                             # seams: they were 34 k collision triangles + 12 k seam plugs, 1,578 cells); wide green keeps its paint
SIMPLIFY_M = 0.4             # Douglas-Peucker: his triangle unions carry thousands of tiny steps the collision would mesh around
CLASSES = {                   # trackgen surface class: his kn5 materials (priority: first wins)
    "paint_green": ("greenconc",),
    "paint_red": ("redconc",),
    "paved": ("asph_ext", "asphalt_ext", "asphalt_mid", "concrete_ext"),
    "gravel": ("sand", "sandbrd"),
    "grass": ("grass_mult", "grass_ext"),
}


def centreline(path: Path) -> np.ndarray:
    rows = list(csv.DictReader(open(path)))
    return np.array([[float(r["x"]), float(r["y"])] for r in rows])


def triangles(fn: Path, cl: np.ndarray) -> dict[str, list[np.ndarray]]:
    kd = cKDTree(cl)
    mat_cls = {m: c for c, ms in CLASSES.items() for m in ms}
    out: dict[str, list[np.ndarray]] = {c: [] for c in CLASSES}
    for f in ("aragon.kn5", "gp.kn5"):
        k = kn5.read(fn / f, load_textures=False)
        for node, M in k.world_meshes():
            c = mat_cls.get(k.materials[node.material].name)
            if c is None:
                continue
            P = np.c_[node.verts["pos"].astype(float), np.ones(len(node.verts))] @ M
            T = P[node.indices.reshape(-1, 3), :3]
            n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            ln = np.linalg.norm(n, axis=1)
            T2 = np.stack([T[..., 0], -T[..., 2]], -1)                 # game -> map (x, y north)
            d, _ = kd.query(T2.mean(1))
            keep = (np.abs(n[:, 1]) > FLAT * ln) & (ln > 1e-9) & (d < MAX_M)
            out[c].append(T2[keep])
    return {c: np.concatenate(v) if v else np.zeros((0, 3, 2)) for c, v in out.items()}


def main(fn, cl_csv, out):
    fn, out = Path(fn), Path(out)
    tri = triangles(fn, centreline(Path(cl_csv)))
    green = shapely.union_all(shapely.polygons(tri["paint_green"])) if len(tri["paint_green"]) else Polygon()
    green = green.buffer(SMOOTH_M).buffer(-SMOOTH_M)
    wide = green.buffer(-WIDE_GREEN_M).buffer(WIDE_GREEN_M).intersection(green)
    strips = green.difference(wide)
    taken = Polygon()
    feats, rep = [], {}
    for c in CLASSES:
        T = tri[c]
        if not len(T):
            continue
        g = wide if c == "paint_green" else shapely.union_all(shapely.polygons(T))
        if c == "paved":
            g = shapely.union_all([g, strips])
        g = g.buffer(SMOOTH_M, quad_segs=2).buffer(-2 * SMOOTH_M, quad_segs=2).buffer(SMOOTH_M, quad_segs=2)
        g = shapely.make_valid(g.simplify(SIMPLIFY_M, preserve_topology=True).difference(taken))
        polys = [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area >= MIN_PIECE_M2]
        for p in polys:
            feats.append({"type": "Feature", "properties": {"surface": c, "confidence": "high"},
                          "geometry": mapping(p)})
        taken = shapely.union_all([taken] + polys)
        rep[c] = {"triangles": int(len(T)), "pieces": len(polys), "area_m2": round(sum(p.area for p in polys))}
    out.write_text(json.dumps({"type": "FeatureCollection", "features": feats}) + "\n")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
