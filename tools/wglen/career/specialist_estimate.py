"""Aragón's specialist objectives (max speed, average corner speed, mph), estimated against Bahrain (the copy slot).

    . tools/wglen/env.sh && cd vendor/kuwait-f1-mod/tools/package && \
        $PY <repo>/tools/wglen/career/specialist_estimate.py <pkg dir> <out json>

KMT's way (vendor/.../tools/audit/community/specialist.py) fits each objective over ~28 stock tracks against each
track's own AI pace (McLaren 2026 vp_times, difficulty 0.6).  That needs the stock AI library, and only
Bahrain's is here (work/kmt_out/ai_library), and Aragón's own AI pace is not built yet (its records are
Bahrain's reshaped, route6).  So, until both exist, the objective is Bahrain's own plus Aragón's difference
from Bahrain in the same features, with the difference measured by one car model on both tracks:

  feature(track)  = top (99.5th percentile of speed) and the mean of the corner minima (local minima of
                    speed, +-40 m, below 0.92 of the top), as specialist.feats
  model           = EA's car (the package's AI tables, Bahrain's own until the pace chain: line car, hotlap ERS) driven quasi-steady
                    round each track's AI spline (kuwaitpkg.reline), the model kuwaitpkg.fuel uses
  Bahrain AI      = the same features from Bahrain's real vp_times (difficulty 0.6), for scale
  objective       = Bahrain's objective + (Aragón model - Bahrain model), mph, slope 1 (no fit possible)

trackgen's racing_line.csv (its own point-mass solver) features are recorded for Aragón as "aragon_trackgen_line",
for information only: another solver and another car, so not comparable with Bahrain's numbers.  Top speed: both
tracks reach the model car's top speed (Aragón's 1.19 km back straight, Bahrain's 1.09 km main straight), so the
max-speed objective stays Bahrain's.  Replace with specialist.py once the AI library and Aragón's AI pace exist.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/wglen"))
import kmt_run  # noqa: E402
kmt_run.install()
from egoformats import bxml  # noqa: E402
from egoformats.erp import Erp  # noqa: E402
from kuwaitpkg import aigen as A  # noqa: E402
from kuwaitpkg import reline as RL  # noqa: E402
from kuwaitpkg import vpbrake as VB  # noqa: E402

MPH = 2.23694
LIB = ROOT / "work/kmt_out/ai_library/KMT_ai_library/bahrain"
GD = ROOT / "work/wg_v1/gamedata"


def feats(v_mph: np.ndarray, step_m: float) -> tuple[float, float, int]:
    top = float(np.percentile(v_mph, 99.5))
    N, w = len(v_mph), max(1, int(round(40 / step_m)))
    # a local minimum over +-40 m; on a plateau of equal speeds only its first sample counts
    mins = [v_mph[i] for i in range(N) if v_mph[i] == min(v_mph[(i + j) % N] for j in range(-w, w + 1))
            and v_mph[i] < min(v_mph[(i - j) % N] for j in range(1, w + 1)) and v_mph[i] < 0.92 * top]
    return top, float(np.mean(mins)), len(mins)


def model_speed(doc, car, step=5.0):
    sp = A.load_spline(doc)
    P = np.array([sp.pos[g][[0, 2]] for g in sp.main.gates])
    Pc = np.vstack([P, P[:1]])
    cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Pc, axis=0), axis=1))]
    s = np.arange(0, cum[-1], step)
    xy = gaussian_filter1d(np.stack([np.interp(s, cum, Pc[:, 0]), np.interp(s, cum, Pc[:, 1])], 1), 2, axis=0,
                           mode="wrap")
    k, ds = RL.path_curvature(xy)
    return RL.quasi_steady(k, ds, car) * MPH


def bahrain_ai():
    c = Erp.read(LIB / "bahrain_ai_common.erp")
    sp = A.load_spline(bxml.parse(next(r for r in c.resources if r.type == "AISplineData").fragments[0].data()))
    m = Erp.read(LIB / "bahrain_mclaren_2026.erp")
    rr = [r for r in A.vpt_parse(next(r for r in m.resources if r.type == "VPTimes").fragments[0].data())[0]["recs"]
          if abs(r["head"][6] - 1) < 1e-3 and r["head"][3] == 0 and r["head"][4] == 1]
    d = min({round(r["head"][2], 3) for r in rr}, key=lambda x: abs(x - 0.6))
    r = [r for r in rr if round(r["head"][2], 3) == d][0]
    v = A._speeds(np.asarray(r["t"])[None], sp.main.L)[0] * MPH
    return feats(v, sp.main.L / len(v)), m.resources


def main(argv):
    pkg, out = Path(argv[0]), Path(argv[1])
    man = json.loads((pkg / "manifest.json").read_text())
    e = Erp.read(pkg / man["erp"])
    (b_ai, bres) = bahrain_ai()
    car = RL.car_envelope(e.resources)[0]    # line car, hotlap ERS: the package's AI tables are EA's (Bahrain's)
    doc_a = bxml.parse(next(r for r in e.resources if r.type == "AISplineData").fragments[0].data())
    doc_b = bxml.parse(VB.BAH_SPLINE.read_bytes())
    a_m, b_m = feats(model_speed(doc_a, car), 5.0), feats(model_speed(doc_b, car), 5.0)
    rl = [(float(r["s_centerline_m"]), float(r["speed_kph"])) for r in csv.DictReader(open(GD / "racing_line.csv"))]
    a_tg = feats(np.array([v for _, v in rl]) / 1.609344, 1.0)
    sys.path.insert(0, str(ROOT / "vendor/kuwait-f1-mod/tools/egoformats"))
    from egoformats.gamedb import GameDb
    db = GameDb.read(ROOT / "work/data/gamedatabases.2025.copy.bin")
    res = {"bahrain_ai_vp": b_ai, "bahrain_model": b_m, "aragon_model": a_m, "aragon_trackgen_line": a_tg,
           "tables": {}}
    for tid in ("91e0d11666ba4f15", "ed5bc1972af1f076"):
        from egoformats.gamedb import fnv1a64
        base = int(tid, 16)
        n, row = 0, None
        while n < 500:
            rk = fnv1a64(str(n), base)
            if db.index.get(fnv1a64("._metadata_", rk)) is not None and \
                    db.records[db.index[fnv1a64("._metadata_", rk)]].value == "bahrain":
                row = rk
                break
            n += 1
        get = lambda f: float(db.records[db.index[fnv1a64("." + f, row)]].value)
        bt, bc = get("specialistObjectiveMaxSpeed"), get("specialistObjectiveAverageCornerSpeed")
        res["tables"][tid] = {
            "bahrain": [bt, bc],
            "aragon": [int(round(bt + a_m[0] - b_m[0])), int(round(bc + a_m[1] - b_m[1]))],
        }
    a_s, b_s = A.load_spline(doc_a).main.L, A.load_spline(doc_b).main.L
    res["ai_spline_length_m"] = {"aragon": round(a_s, 1), "bahrain": round(b_s, 1)}
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
