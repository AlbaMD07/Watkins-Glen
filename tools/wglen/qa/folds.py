"""Diagonal folds of a trackgen collision OBJ's COL_Road (degrees between the two triangles of a quad).

    python tools/wglen/qa/folds.py <collision.obj> <gamedata>
"""
import csv
import sys
from collections import defaultdict

import numpy as np
from scipy.spatial import cKDTree

V, F, cur = [], [], None
for line in open(sys.argv[1]):
    if line.startswith("v "):
        V.append([float(x) for x in line.split()[1:4]])
    elif line.startswith("o "):
        cur = line.split()[1]
    elif line.startswith("f ") and cur == "COL_Road":
        F.append([int(x.split("/")[0]) - 1 for x in line.split()[1:4]])
V, F = np.array(V), np.array(F)
T = V[F]
n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
n /= np.linalg.norm(n, axis=1)[:, None]
rows = list(csv.DictReader(open(f"{sys.argv[2]}/centerline.csv")))
C = np.array([[float(r["x"]), -float(r["y"])] for r in rows])
S = np.array([float(r["s_m"]) for r in rows])
Tg = np.array([[float(r["tx"]), -float(r["ty"])] for r in rows])
tree = cKDTree(C)
E = defaultdict(list)
for t, f in enumerate(F):
    for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
        E[(min(a, b), max(a, b))].append(t)
out = []
for (a, b), ts in E.items():
    if len(ts) != 2:
        continue
    d = (V[b] - V[a])[[0, 2]]
    _, j = tree.query(((V[a] + V[b]) / 2)[[0, 2]])
    c = abs(np.dot(d / np.linalg.norm(d), Tg[j]))
    if 0.2 < c < 0.95:
        out.append((S[j], np.degrees(np.arccos(np.clip((n[ts[0]] * n[ts[1]]).sum(), -1, 1)))))
o = np.array(out)
print(f"{len(F)} road triangles; diagonal folds (deg) p50/p90/p99/p99.9/max",
      np.percentile(o[:, 1], [50, 90, 99, 99.9]).round(3), round(float(o[:, 1].max()), 2))
