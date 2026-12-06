"""Plan-view drawing of the prepared inputs (centreline, edges, pit lane, physics surfaces, markers).

    python tools/wglen/plan_view.py <inputs dir> <out.png> [x0 x1 y0 y1]
"""
import csv, json, sys
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection

d = Path(sys.argv[1]); out = sys.argv[2]
C = np.array([[float(r["x"]), float(r["y"])] for r in csv.DictReader((d / "centerline.csv").open())])
P = np.array([[float(r["x"]), float(r["y"])] for r in csv.DictReader((d / "pit_lane.csv").open())])
S = np.load(d / "surfaces.npz")
mk = json.loads((d / "markers.json").read_text())
fig, ax = plt.subplots(figsize=(16, 16))
col = dict(ROAD="#555555", PITS="#3366cc", KERB="#ff2222", GRASS="#55aa44", SAND="#e8c060", OUT="#aa66ff", WALL="#000000")
for k in ("GRASS", "SAND", "OUT", "ROAD", "PITS", "KERB", "WALL"):
    if k in S:
        ax.add_collection(PolyCollection(S[k][:, :, :2], facecolors=col[k], edgecolors="none", alpha=0.9 if k != "GRASS" else 0.3))
ax.plot(C[:, 0], C[:, 1], "w-", lw=0.6)
ax.plot(P[:, 0], P[:, 1], "c-", lw=0.8)
ax.plot(*np.array([g["xyz"][:2] for g in mk["grid"]]).T, "y.", ms=3)
ax.plot(*np.array([g["xyz"][:2] for g in mk["pit_boxes"]]).T, "m.", ms=3)
f = mk["finish_line"]["center"]; ax.plot(f[0], f[1], "r*", ms=14)
for s in mk["sector_lines"]: ax.plot(s["center"][0], s["center"][1], "b*", ms=10)
for k in range(0, len(C), 500):
    ax.annotate(f"{k}", C[k], color="k", fontsize=9)
if len(sys.argv) > 6:
    x0, x1, y0, y1 = map(float, sys.argv[3:7]); ax.set_xlim(x0, x1); ax.set_ylim(y0, y1)
else:
    ax.autoscale()
ax.set_aspect("equal"); fig.savefig(out, dpi=110, bbox_inches="tight")
