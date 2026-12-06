"""Aragón's pit-lane time loss (a drive-through), estimated from the geometry, with Bahrain's for scale.

    . tools/wglen/env.sh && cd vendor/kuwait-f1-mod/tools/package && $PY <repo>/tools/wglen/career/pitloss_estimate.py <out json>

Aragón (trackgen gamedata; its AI pit block is not rebuilt yet, so the package's records can't be used):
  track   the trackgen racing line's time from the pit entry's track s to the pit exit's (the finish line between)
  pit     entry: constant deceleration from the line's speed at the entry to the limit at the limiter's start;
          limiter: its length at the limit; exit: constant acceleration from the limit to the line's speed at
          the rejoin (average speed of each ramp = the mean of its two ends)
Bahrain: the median McLaren 2026 record of the stock AI library (pit block time - main block time between the
branch and the rejoin), as tools/audit/community/*/pitloss.py.  The stock spread of that loss is 12-29 s.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
GD = ROOT / "work/wg_v1/gamedata"
LIB = ROOT / "work/kmt_out/ai_library/KMT_ai_library/bahrain"


def aragon() -> dict:
    td = json.loads((GD / "track_data.json").read_text())
    p, L = td["pit"], td["length_m"]
    rl = np.array([[float(r["s_centerline_m"]), float(r["speed_kph"]) / 3.6] for r in csv.DictReader(open(GD / "racing_line.csv"))])
    s, v = rl[:, 0], rl[:, 1]
    a, b = p["entry_s_m"], p["exit_s_m"]
    ds = np.diff(np.r_[s, L])
    m = (s >= a) | (s < b) if a > b else (s >= a) & (s < b)
    t_track = float((ds[m] / v[m]).sum())
    lim = p["speed_limit_kph"] / 3.6
    v_in, v_out = float(np.interp(a, s, v)), float(np.interp(b, s, v))
    # Road America (lesson 18): LilSki's pit line rides the race road for 330 m before the lane leaves it and ~480 m
    # after it rejoins; those stretches are driven at race speed, so the ramps run from where the lane leaves the race
    # road (the pit point nearest entry_s on the track) to the limiter, and from the limiter to where it rejoins
    pl = list(csv.DictReader(open(GD / "pit_lane.csv")))
    ps = np.array([float(r["s_pit_m"]) for r in pl]); st = np.array([float(r["s_track_m"]) for r in pl])
    d_in = np.abs(((st - a) + L / 2) % L - L / 2); d_out = np.abs(((st - b) + L / 2) % L - L / 2)
    pin, pout = float(ps[np.argmin(d_in)]), float(ps[np.argmin(d_out)])
    e_len = p["speed_limit_start_pit_s_m"] - pin
    l_len = p["speed_limit_end_pit_s_m"] - p["speed_limit_start_pit_s_m"]
    x_len = pout - p["speed_limit_end_pit_s_m"]
    t_pit = e_len / ((v_in + lim) / 2) + l_len / lim + x_len / ((lim + v_out) / 2)
    return {"pit_length_m": p["length_m"], "limiter_m": round(l_len, 1), "track_m": round((b - a) % L, 1),
            "entry_kph": round(v_in * 3.6), "rejoin_kph": round(v_out * 3.6),
            "pit_s": round(t_pit, 1), "track_s": round(t_track, 1), "loss_s": round(t_pit - t_track, 1)}


def bahrain() -> dict:
    sys.path.insert(0, str(ROOT / "tools/wglen"))
    import kmt_run
    kmt_run.install()
    from egoformats import bxml
    from egoformats.erp import Erp
    from kuwaitpkg import aigen as A
    c = Erp.read(LIB / "bahrain_ai_common.erp")
    sp = A.load_spline(bxml.parse(next(r for r in c.resources if r.type == "AISplineData").fragments[0].data()))
    m = Erp.read(LIB / "bahrain_mclaren_2026.erp")
    r = next(x for x in m.resources if x.type == "VPTimes")
    blk = A.vpt_parse(r.fragments[0].data())
    T = np.stack([x["t"] for x in blk[0]["recs"]])
    k = np.argsort(T[:, -1])[len(T) // 2]
    tm, tp = T[k], blk[1]["recs"][k]["t"]
    L, n = sp.main.L, len(tm)
    s_b = float(sp.main.s[sp.main.gates.index(sp.pit.gates[0])])
    s_r = float(sp.main.s[sp.main.gates.index(sp.pit.gates[-1])])
    S = np.arange(n) * L / (n - 1)
    main = (np.interp(s_r, S, tm) - np.interp(s_b, S, tm)) % tm[-1]
    return {"pit_s": round(float(tp[-1]), 1), "track_s": round(float(main), 1), "loss_s": round(float(tp[-1] - main), 1)}


if __name__ == "__main__":
    out = {"aragon_geometry": aragon(), "bahrain_ai": bahrain()}
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
