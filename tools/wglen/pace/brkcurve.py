"""Hardest 50 m braking (m/s2) by difficulty step, ERS mode and mass: EA's stock McLaren 2026 records (median over
the library's tracks) against Aragón's (a build's package).  Records read from the timing line (vporigin.install:
it only rotates the profile, which doesn't change a 50 m maximum, but keeps every reader on one convention).

    python brkcurve.py <watkins.erp> <out.json>          r0 build -> brkcurve_r0.json (ar_build's braking scale)
                                                          the build -> brkcurve_build.json (pass mark: within 5%)"""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ar_common as C
from egoformats.erp import Erp
from kuwaitpkg import aigen as A, corneratlas as CA


def hard(m, L):
    rr = A.vpt_parse(next(r for r in m.resources if r.type == "VPTimes" and "/mclaren/" in r.name).fragments[0].data())[0]["recs"]
    diffs = sorted({round(x["head"][2], 3) for x in rr})
    out = {}
    for x in rr:
        h = x["head"]
        if h[3] != 0 or abs(h[6] - 1) > 1e-3:
            continue
        t = np.asarray(x["t"])[None]; V = A._speeds(t, L)[0][2:-3]; d = L / (t.shape[1] - 1)
        n = max(1, int(round(50 / d))); v0, v1 = V[:-n], V[n:]
        dec = (v0 ** 2 - v1 ** 2) / 100.0; ok = v0 > 250 / 3.6
        k = f"{diffs.index(round(h[2], 3))},{int(h[4])},{'heavy' if h[1] > 1.05 else 'light'}"
        if ok.any():
            out.setdefault(k, []).append(float(dec[ok].max()))
    return {k: float(np.median(v)) for k, v in out.items()}


ea = {}
for d in C.stock_tracks():
    sp, m = CA.load_track(d, d.name)
    for k, v in hard(m, sp.main.L).items():
        ea.setdefault(k, []).append(v)
e = Erp.read(sys.argv[1]); sp = C.ai_res(e.resources)
m = Erp(); m.resources = [r for r in e.resources if "/f1_2026_vehicle_package/mclaren/" in r.name]
ours = hard(m, sp.main.L)
out, worst = {}, 0.0
for k in sorted(ea, key=lambda s: tuple(s.split(","))):
    out[k] = [float(np.median(ea[k])), ours.get(k)]
    if ours.get(k):
        worst = max(worst, abs(ours[k] / np.median(ea[k]) - 1))
    print(f"step,ers,mass {k:14s} EA {np.median(ea[k]):5.1f} (n={len(ea[k])}) | Aragón {ours.get(k, float('nan')):5.1f}")
print(f"worst difference from EA's: {100 * worst:.1f}% (pass mark 5%)")
json.dump(out, open(sys.argv[2], "w"), indent=1)
