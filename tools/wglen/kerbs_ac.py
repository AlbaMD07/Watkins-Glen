"""LilSki's kerb runs, from his physics kerbs (phy.kn5 01KERB), as trackgen's traced kerbs (Dubai's method:
tools/dubai/ac_surfaces.py + prepare_inputs.py kerbs_local.geojson; one width, 1.5 m: constitution Phase 1).

    python tools/wglen/kerbs_ac.py <inputs dir>      (reads centerline.csv, width_asph.csv, surfaces.npz)

Per 1 m of lap and side, a station holds kerb when a KERB triangle's sample point lies between 1 m inside and 4 m
outside that side's asphalt edge.  Runs: gaps up to GAP_M bridged, runs shorter than MIN_M dropped.  Each run is
drawn along the asphalt edge (trackgen lays the kerb outward from there).  Writes kerbs_local.geojson and
kerbs_ac.csv (side, s_from, s_to, length_m, edge_in_m, edge_out_m: the AC kerb's own lateral extent past the edge).
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

GAP_M, MIN_M, WIDTH_M = 3, 5, 1.5


def main(d):
    d = Path(d)
    C = np.array([[float(r["s_m"]), float(r["x"]), float(r["y"])] for r in csv.DictReader((d / "centerline.csv").open())])
    s, P = C[:, 0], C[:, 1:]
    n_ = len(P)
    t = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    nrm = np.column_stack([-t[:, 1], t[:, 0]])                       # left of travel
    W = np.array([[float(r["x"]), float(r["y"]), float(r["half_left_m"]), float(r["half_right_m"])]
                  for r in csv.DictReader((d / "width_asph.csv").open())])
    _, wi = cKDTree(W[:, :2]).query(P)
    hl, hr = W[wi, 2], W[wi, 3]
    K = np.load(d / "surfaces.npz")["KERB"][:, :, :2]
    # sample points: vertices and centroids
    pts = np.concatenate([K.reshape(-1, 2), K.mean(1)])
    _, j = cKDTree(P).query(pts)
    lat = ((pts - P[j]) * nrm[j]).sum(1)
    rows, feats = [], []
    for side, sg, h in (("left", 1.0, hl), ("right", -1.0, hr)):
        past = sg * lat - h[j]                                       # metres past this side's asphalt edge
        ok = (past > -1.0) & (past < 4.0) & (sg * lat > 0)
        has = np.zeros(n_, bool)
        has[j[ok]] = True
        ext_in = np.full(n_, np.inf); ext_out = np.full(n_, -np.inf)
        np.minimum.at(ext_in, j[ok], past[ok]); np.maximum.at(ext_out, j[ok], past[ok])
        # bridge gaps (circular)
        idx = np.flatnonzero(has)
        if not len(idx):
            continue
        runs, a, b = [], idx[0], idx[0]
        for k in idx[1:]:
            if k - b <= GAP_M + 1:
                b = k
            else:
                runs.append([a, b]); a = b = k
        runs.append([a, b])
        if len(runs) > 1 and runs[0][0] + n_ - runs[-1][1] <= GAP_M + 1:   # across the line
            runs[0][0] = runs[-1][0] - n_; runs.pop()
        for a, b in runs:
            L = b - a + 1
            if L < MIN_M:
                continue
            ii = np.arange(a, b + 1) % n_
            e_in = float(np.median(ext_in[ii][np.isfinite(ext_in[ii])]))
            e_out = float(np.median(ext_out[ii][np.isfinite(ext_out[ii])]))
            edge = P[ii] + nrm[ii] * (sg * h[ii])[:, None]
            rows.append(dict(side=side, s_from=round(float(s[a % n_]), 1), s_to=round(float(s[b % n_]), 1), length_m=int(L),
                             edge_in_m=round(e_in, 2), edge_out_m=round(e_out, 2)))
            feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": edge.round(3).tolist()},
                          "properties": dict(side=side, s_from=int(a % n_), s_to=int(b % n_), length_m=int(L), kind="ac kerb",
                                             approx_width_m=WIDTH_M, confidence="high",
                                             ac_width_m=round(e_out - max(e_in, 0.0), 2))})
    (d / "kerbs_local.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
    with (d / "kerbs_ac.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(sorted(rows, key=lambda r: r["s_from"]))
    print(f"{len(rows)} kerb runs, {sum(r['length_m'] for r in rows)} m; AC widths median "
          f"{np.median([r['edge_out_m'] - max(r['edge_in_m'], 0) for r in rows]):.2f} m")
    for r in sorted(rows, key=lambda r: r["s_from"]):
        print(r)


if __name__ == "__main__":
    main(sys.argv[1])
