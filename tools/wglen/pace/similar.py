"""Stock tracks most like Aragón (Sochi's similar.py): the McLaren 2026 pace profile (top difficulty, ERS mode 1, dry,
grip 1), median-filtered; features: speed mix, corner mix per km, longest flat-out run, top speed, standardised over
the library's stock tracks; distance = Euclidean.  Run on the r0 build (EA's car model, Aragón's own line).

    python similar.py <r0 watkins.erp> <similar.json>        and writes $PACE_WORK/neighbours.json: the two nearest
                                                               {track: distance}, ar_build's team balance (teambalance.build)
With fewer than 3 stock tracks the features can't be standardised: no neighbours are written."""
import json, sys
from pathlib import Path
import numpy as np
from scipy.ndimage import median_filter
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ar_common as C
from egoformats.erp import Erp
from kuwaitpkg import aigen as A, corneratlas as CA


def profile(m, L):
    rr = [r for r in A.vpt_parse(next(r for r in m.resources if r.type == "VPTimes").fragments[0].data())[0]["recs"]
          if abs(r["head"][6] - 1) < 1e-3 and r["head"][3] == 0 and r["head"][4] == 1]
    d = max({round(r["head"][2], 3) for r in rr})
    r = [r for r in rr if round(r["head"][2], 3) == d][0]
    v = A._speeds(np.asarray(r["t"])[None], L)[0] * 3.6
    return median_filter(v, 9, mode="wrap"), L / len(v)


def feats(v, ds):
    t = ds / (v / 3.6); T = t.sum(); L = ds * len(v) / 1000; N = len(v); w = max(3, int(40 / ds))
    mins = [i for i in range(N) if v[i] == min(v[(i + j) % N] for j in range(-w, w + 1)) and v[i] < 0.92 * v.max()]
    mv = v[mins]
    acc = np.r_[v[1:] - v[:-1], v[0] - v[-1]] >= -0.3
    best = run = 0
    for a in np.r_[acc, acc]:
        run = run + 1 if a else 0; best = max(best, run)
    return {"mean_kph": float(ds * N / T * 3.6), "time_over_280": float(t[v > 280].sum() / T),
            "time_under_150": float(t[v < 150].sum() / T), "time_150_220": float(t[(v >= 150) & (v <= 220)].sum() / T),
            "slow_corners_per_km": float((mv < 130).sum() / L), "medium_per_km": float(((mv >= 130) & (mv < 210)).sum() / L),
            "fast_per_km": float((mv >= 210).sum() / L), "longest_flat_m": float(min(best, N) * ds), "top_kph": float(v.max())}


F = {}
for d in C.stock_tracks():
    sp, m = CA.load_track(d, d.name); F[d.name] = feats(*profile(m, sp.main.L))
e = Erp.read(sys.argv[1]); sp = C.ai_res(e.resources)
m = Erp(); m.resources = [r for r in e.resources if "/f1_2026_vehicle_package/mclaren/" in r.name]
F["aragon"] = feats(*profile(m, sp.main.L))
keys = list(F["aragon"]); stock = [k for k in F if k != "aragon"]
print("aragon", {f: round(F["aragon"][f], 3) for f in keys})
dist = []
if len(stock) >= 3:
    X = np.array([[F[k][f] for f in keys] for k in stock]); mu, sd = X.mean(0), np.where(X.std(0) > 0, X.std(0), 1)
    z = lambda k: (np.array([F[k][f] for f in keys]) - mu) / sd     # noqa: E731
    dist = sorted((float(np.linalg.norm(z(k) - z("aragon"))), k) for k in stock)
    for dd, k in dist:
        print(f"{dd:5.2f} {k:18s}", {f: round(F[k][f], 2) for f in keys})
    (C.WORK / "neighbours.json").write_text(json.dumps({k: round(dd, 2) for dd, k in dist[:2]}, indent=1))
    print("neighbours:", dist[:2])
else:
    for k in stock:
        print("      ", k, {f: round(F[k][f], 2) for f in keys})
    print(f"{len(stock)} stock track(s): too few to standardise; no neighbours.json")
json.dump({"features": F, "distance": dist}, open(Path(sys.argv[2]), "w"), indent=1)
