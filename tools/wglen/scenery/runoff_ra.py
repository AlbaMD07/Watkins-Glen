"""Watkins Glen's run-off in LilSki's own shapes (Road America's tool, from Aragón's runoff_fenryr.py, step 2; Dubai
lessons 71-72), from his physics surfaces (prepare_inputs.py classes):

    paved   02OUT (his paved run-off), his road beyond the track's asphalt edge (the short course's connectors, the
            old straight's ends) and 01classic (the Classic layout's straight beside the Inner Loop)
    gravel  01SAND
    grass   01GRASS

Flat triangles within MAX_M of the centreline are unioned per class in trackgen's map frame, painted in priority order
(paved over gravel over grass), closed and opened by SMOOTH_M (seals hairlines, never reshapes an outline), simplified
by SIMPLIFY_M, and written as trackgen's traced run-off.  Derived from his model: private, written under work/ only.

    python runoff_ra.py <inputs dir (surfaces.npz, centerline.csv, width_asph.csv)> <out.geojson>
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

MAX_M = 70.0
FLAT = 0.9
SMOOTH_M = 0.6
SIMPLIFY_M = 0.4
MIN_PIECE_M2 = 12.0
BAND_M = 60.0                 # trackgen's runoff.traced.max_distance_m
PIT_CLEAR_M = 2.0
CLASSES = {"paved": ("OUT", "ROAD", "CLASSIC"), "gravel": ("SAND",), "grass": ("GRASS",)}


def main(d, out):
    d = Path(d)
    S = np.load(d / "surfaces.npz")
    C = np.array([[float(r["x"]), float(r["y"])] for r in csv.DictReader((d / "centerline.csv").open())])
    kd = cKDTree(C)
    W = np.array([[float(r["x"]), float(r["y"]), float(r["half_left_m"]), float(r["half_right_m"])]
                  for r in csv.DictReader((d / "width_asph.csv").open())])
    # the track's own asphalt (centre +- half-widths) as a polygon: ROAD inside it is the track, not run-off
    t = np.roll(C, -1, 0) - np.roll(C, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]
    n = np.column_stack([-t[:, 1], t[:, 0]])
    _, wi = cKDTree(W[:, :2]).query(C)
    L, R = C + n * (W[wi, 2] + 0.3)[:, None], C - n * (W[wi, 3] + 0.3)[:, None]
    # pieces of 12 points every 10, wrapping round the lap (Watkins Glen lesson 10: with 5,471 points the last slice
    # was one point, not a polygon; Road America's 6,439 happened to leave 9)
    ix = [np.arange(i, i + 12) % len(C) for i in range(0, len(C), 10)]
    track = shapely.union_all([Polygon(np.r_[L[k], R[k][::-1]]).buffer(0) for k in ix])
    # a smooth outer limit (whole fan triangles reached 70 m in spikes) and the pit lane kept out (trackgen draws it)
    band = shapely.LineString(np.r_[C, C[:1]]).buffer(BAND_M, quad_segs=8)
    pit = [[float(r["x"]), float(r["y"]), float(r["half_left_m"]), float(r["half_right_m"])]
           for r in csv.DictReader((d / "pit_lane.csv").open())]
    pit = shapely.LineString([q[:2] for q in pit]).buffer(max(max(q[2], q[3]) for q in pit) + PIT_CLEAR_M)
    taken, feats, rep = pit, [], {}
    for c, keys in CLASSES.items():
        T = np.concatenate([S[k] for k in keys if k in S])
        e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
        nz = np.cross(e1, e2)
        ln = np.linalg.norm(nz, axis=1)
        dd, _ = kd.query(T[:, :, :2].mean(1))
        T = T[(np.abs(nz[:, 2]) > FLAT * ln) & (ln > 1e-9) & (dd < MAX_M)]
        g = shapely.union_all(shapely.polygons(T[:, :, :2]))
        if c == "paved":
            g = g.difference(track)
        g = g.buffer(SMOOTH_M, quad_segs=2).buffer(-2 * SMOOTH_M, quad_segs=2).buffer(SMOOTH_M, quad_segs=2)
        g = shapely.make_valid(g.simplify(SIMPLIFY_M, preserve_topology=True).intersection(band).difference(taken))
        polys = [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area >= MIN_PIECE_M2]
        for p in polys:
            feats.append({"type": "Feature", "properties": {"surface": c, "confidence": "high"}, "geometry": mapping(p)})
        taken = shapely.union_all([taken] + polys)

        rep[c] = {"triangles": int(len(T)), "pieces": len(polys), "area_m2": round(sum(p.area for p in polys))}
    Path(out).write_text(json.dumps({"type": "FeatureCollection", "features": feats}) + "\n")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
