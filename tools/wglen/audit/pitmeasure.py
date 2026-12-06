"""Along a package's pit route (track-space pit_1): drivable asphalt width around the route, the free space to the
nearest wall each side, and the surface under the route, every 2 m.  python pitmeasure.py <erp> <tag>"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import kmt_run; kmt_run.install()
import sys, json, numpy as np
from scipy.spatial import cKDTree
from egoformats.erp import Erp
from egoformats.trn import TrackCollision, WALL_MATERIALS
from egoformats.trnquery import Ground
from egoformats import bxml
from kuwaitpkg.aigen import ts_knots
ASPH = {"SDT+", "DDT+", "PDT+", "CON+"}
e = Erp.read(sys.argv[1]); by = {r.name: r for r in e.resources}
K = ts_knots(bxml.parse(next(r for n, r in by.items() if n.endswith("_ai_track.trackspacespline")).fragments[0].data()))
pit = np.array(K["pit_1"]); main = np.array(K["maintrack"])
tc = TrackCollision.parse(next(r for n, r in by.items() if n.endswith("terrain.idf?context=physics_terrain")).fragments[0].data())
P, ids, _ = tc.all_triangles(); wall = np.isin(ids, list(WALL_MATERIALS))
G = Ground(P[~wall]); gid = ids[~wall]
W = P[wall]; wpts = np.concatenate([W[:, k, [0, 2]] for k in range(3)] + [W[:, [0, 1], :][:, :, [0, 2]].mean(1), W[:, [1, 2], :][:, :, [0, 2]].mean(1), W[:, [0, 2], :][:, :, [0, 2]].mean(1)])
wt = cKDTree(wpts)
# resample the pit route every 2 m
seg = np.linalg.norm(np.diff(pit[:, [0, 2]], axis=0), axis=1); s = np.r_[0, np.cumsum(seg)]
ss = np.arange(0, s[-1], 2.0); X = np.interp(ss, s, pit[:, 0]); Y = np.interp(ss, s, pit[:, 1]); Z = np.interp(ss, s, pit[:, 2])
Q = np.c_[X, Z]; t = np.gradient(Q, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); n = np.c_[-t[:, 1], t[:, 0]]
mt = cKDTree(main[:, [0, 2]]); dmain = mt.query(Q)[0]
rows = []
for i in range(len(ss)):
    def surf(off):
        p = Q[i] + n[i] * off; h, tri = G.hits(p[0], p[1])
        if not len(h): return None
        j = int(np.argmin(np.abs(h - Y[i]))); return gid[tri[j]] if abs(h[j] - Y[i]) < 1.5 else None
    def run(sign):
        d = 0.0
        while d < 25:
            sfc = surf(sign * (d + 0.1))
            if sfc not in ASPH and sfc != "RMBL": break
            if wt.query(Q[i] + n[i] * sign * (d + 0.1))[0] < 0.35: break
            d += 0.1
        return d
    def wall_d(sign):
        for d in np.arange(0, 30, 0.1):
            if wt.query(Q[i] + n[i] * sign * d)[0] < 0.35: return d
        return 30.0
    rows.append({"s": float(ss[i]), "under": surf(0.0), "asph_l": run(1), "asph_r": run(-1), "wall_l": wall_d(1), "wall_r": wall_d(-1), "d_main": float(dmain[i])})
json.dump(rows, open(sys.argv[2] + ".json", "w"))
R = rows; L = ss[-1]
aw = np.array([r["asph_l"] + r["asph_r"] for r in R]); mn = np.array([min(r["asph_l"], r["asph_r"]) for r in R]); ww = np.array([min(r["wall_l"], r["wall_r"]) for r in R])
und = [r["under"] for r in R]
print(f"{sys.argv[2]}: pit route {L:.0f} m; asphalt width p10 {np.percentile(aw,10):.1f} median {np.median(aw):.1f} m; narrowest {aw.min():.1f} m at s {ss[int(aw.argmin())]:.0f}")
print(f"   free asphalt on the tighter side of the route: p10 {np.percentile(mn,10):.2f} m, min {mn.min():.2f} m;  wall on the tighter side: p10 {np.percentile(ww,10):.2f} m, min {ww.min():.2f} m")
print(f"   route over non-asphalt: {sum(1 for u in und if u not in ASPH and u != 'RMBL') * 2} m {sorted(set(u for u in und if u not in ASPH))}")
# entry: first 300 m in 20 m steps
for k in range(0, min(len(R), 160), 10):
    r = R[k]; print(f"   s {r['s']:5.0f}  under {r['under']}  asphalt L {r['asph_l']:5.1f} R {r['asph_r']:5.1f}  wall L {r['wall_l']:5.1f} R {r['wall_r']:5.1f}  from main line {r['d_main']:5.1f}")
