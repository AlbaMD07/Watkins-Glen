"""List every placed model (WOInstances with a Model) within NEAR_M of the track's edge, by layer and model:
the visual audit's survey of "stuff on the track" (lesson 28).  Run inside kmt_run.

    python kmt_run.py near_track <track .erp> <gamedata dir> <out json> [near_m]
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from egoformats.erp import Erp
from kuwaitpkg import dressing as D
from kuwaitpkg.pkgfmt import Pkg, get_path

SKIP = ("cameras", "artcameras", "lightprobes", "deferred_lights", "lights", "trackmarkup", "true_passby", "cutscene",
        "vfx", "post_process", "fog", "timeofday", "env_skydome", "track_data", "trackspace", "safety_car", "ai",
        "route_overrides", "dynamic_racing_line", "terrain", "barriers_static", "objects_garages")


def main(argv) -> int:
    erp, gd, out = Path(argv[1]), Path(argv[2]), Path(argv[3])
    near = float(argv[4]) if len(argv) > 4 else 6.0
    cl = list(csv.DictReader(open(gd / "centerline.csv")))
    P = np.array([[float(r["x"]), -float(r["y"])] for r in cl])
    S = np.array([float(r["s_m"]) for r in cl])
    WL = np.array([float(r["width_left_m"]) for r in cl]); WR = np.array([float(r["width_right_m"]) for r in cl])
    NX = np.array([[float(r["nx"]), -float(r["ny"])] for r in cl])
    tree = cKDTree(P)
    rows = []
    for r in Erp.read(erp).resources:
        if r.type != "WOInstances":
            continue
        ln = r.name.rsplit("/", 1)[-1].removesuffix(".layer").split("-", 1)[-1]
        if ln.startswith(SKIP):
            continue
        try:
            items = get_path(Pkg.parse(r.fragments[0].data()).root, "instances").items
        except Exception:                                   # noqa: BLE001
            continue
        for it in items:
            M = D.item_matrix(it)
            if M is None or get_path(it, "overrides.Model.model") is None:
                continue
            x, y, z = (float(v) for v in M[3, :3])
            d, k = tree.query([x, z])
            lat = float(np.dot([x - P[k, 0], z - P[k, 1]], NX[k]))      # + = left
            edge = lat - WL[k] if lat > 0 else -lat - WR[k]               # metres outside the edge (< 0: on track)
            if edge <= near:
                rows.append({"layer": ln, "model": D.item_model(it).rsplit("/", 1)[-1], "s": round(float(S[k]), 1),
                             "side": "L" if lat > 0 else "R", "out_of_edge_m": round(edge, 2), "y": round(y, 2)})
    # the barrier line on each side: EA's barrier pieces (barriers_static), their distance out of the edge by s
    bar = {"L": [], "R": []}
    for r in Erp.read(erp).resources:
        if r.type == "WOInstances" and r.name.endswith("barriers_static.layer"):
            for it in get_path(Pkg.parse(r.fragments[0].data()).root, "instances").items:
                M = D.item_matrix(it)
                if M is None:
                    continue
                x, z = float(M[3, 0]), float(M[3, 2])
                d, k = tree.query([x, z])
                lat = float(np.dot([x - P[k, 0], z - P[k, 1]], NX[k]))
                bar["L" if lat > 0 else "R"].append((float(S[k]), lat - WL[k] if lat > 0 else -lat - WR[k]))
    for sd in bar:
        bar[sd] = np.array(sorted(bar[sd])) if bar[sd] else np.zeros((0, 2))
    for q in rows:
        b = bar[q["side"]]
        m = b[np.abs(b[:, 0] - q["s"]) < 15] if len(b) else b
        m = m[m[:, 1] > -1] if len(m) else m
        q["barrier_out_m"] = round(float(m[:, 1].min()), 2) if len(m) else None
        q["inside_barrier"] = bool(q["barrier_out_m"] is not None and q["out_of_edge_m"] < q["barrier_out_m"] - 0.3)
    rows.sort(key=lambda q: q["s"])
    out.write_text(json.dumps(rows, indent=1) + "\n")
    print(json.dumps(Counter(f'{q["layer"]}: {q["model"]}' for q in rows).most_common(), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
