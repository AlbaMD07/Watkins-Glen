"""The AI slower in the corners (the user, 9 Dec 2026, on 1.0.5's race: "Slow down the ai"; RACE_1.0.5.md: fastest AI
best / the user's best 1.014 at 60, against 1.026-1.027 on stock Bahrain and MotorLand, ~1.2 % nearer the user).

Dubai's lever (Dubai lessons 122, 127: the race AI follows its pace records' corner speeds; the slider, lb_min_time and
the difficulty table do not move it), `../Dubai-Autodrome/tools/dubai/ai_corner_slow.py`, copied and adapted:
every AI pace record has its speed lowered where it is slow, nowhere else: at each sample v becomes
v x (1 - (1 - C) g(v)), g = 1 below V_LO, 0 above V_HI, linear between; then braking no harder than the record's own
hardest (a backward pass: it brakes a little earlier) and acceleration no harder than the record's own at that speed
(a forward pass).  C is solved so the records' median lap grows by GAIN_PCT.  Straights and the fast start of every
braking zone are untouched, so where the records begin to slow (the braking cue) stays put.

Adapted: the lap length is the package's own AI line (Dubai passed the game's track length by hand); no KEEP_M
(Dubai's last corner); fom_car is slowed with the teams (Road America lesson 23: the generic car keeps its ratio to
McLaren, which fom_gate checks).

    python ai_corner_slow.py <erp in> <erp out> <gain %> [report json]"""
import json, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
V_LO, V_HI = 150 / 3.6, 250 / 3.6
# The gain is solved on the records the user races against: difficulty 60 reads the records between the 0.78 and 0.625
# steps (head[2]; Dubai lesson 109: ~0.6 at 60; KMT AI_BENCH 0.46-0.72 by database row).  Solved on all records, as
# Dubai did, the slowdown lands mostly on the low steps (they spend longer under V_HI): 1.2 % on the median record was
# +0.6-1.1 % on these two steps and +1.5-1.9 % at the bottom (W10's first try).
AT_60 = (0.62, 0.79)
DRY = lambda h: abs(h[6] - 1) < 1e-3 and h[3] == 0 and h[4] == 1   # the dry records (pace_gate's selection)


def slow(t, L, c):
    t = np.asarray(t, float); ds = L / (len(t) - 1)          # samples every L/(n-1) m (aigen._speeds)
    dt = np.diff(t); v = ds / np.maximum(dt, 1e-6)
    g = np.clip((V_HI - v) / (V_HI - V_LO), 0, 1)
    v2 = v * (1 - (1 - c) * g)
    e = v * v; e2 = v2 * v2
    brake = max(float(np.max((e[:-1] - e[1:]) / ds)), 1e-6)
    bins = np.linspace(0, v.max() + 1, 41); acc = np.zeros(len(bins))
    de = (e[1:] - e[:-1]) / ds; bi = np.clip(np.searchsorted(bins, v[:-1]) - 1, 0, len(bins) - 1)
    np.maximum.at(acc, bi, de)
    acc = np.maximum.accumulate(acc[::-1])[::-1]          # never less at a lower speed than at a higher one
    for i in range(len(e2) - 2, -1, -1):
        e2[i] = min(e2[i], e2[i + 1] + brake * ds)
    for i in range(len(e2) - 1):
        j = min(int(np.searchsorted(bins, np.sqrt(e2[i])) - 1), len(bins) - 1)
        e2[i + 1] = min(e2[i + 1], e2[i] + max(acc[max(j, 0)], 0.0) * ds)
    v2 = np.sqrt(e2)
    return np.r_[t[0], t[0] + np.cumsum(ds / v2)]


def main(src, dst, gain_pct, rep_f=None):
    from egoformats.erp import Erp
    from kuwaitpkg import aigen as A
    import ar_common as C
    gain = float(gain_pct) / 100
    e = Erp.read(src); res = list(e.resources)
    L = float(C.ai_res(res).main.L)
    recs = [(i, r, A.vpt_parse(r.fragments[0].data())) for i, r in enumerate(res) if r.type == "VPTimes"]
    teams = [np.asarray(rec["t"], float) for _, r, B in recs if "/fom_car/" not in r.name for rec in B[0]["recs"]
             if AT_60[0] <= rec["head"][2] <= AT_60[1] and DRY(rec["head"])]
    sub = teams[::max(1, len(teams) // 400)]               # solved on the teams' records at 60 (a sample)
    lap0 = np.median([t[-1] - t[0] for t in sub])
    lo, hi = 0.70, 1.0
    for _ in range(18):                                    # bisection on C for the median lap's gain
        c = (lo + hi) / 2
        lap = np.median([slow(t, L, c)[-1] - t[0] for t in sub])
        if lap / lap0 - 1 > gain:
            lo = c
        else:
            hi = c
    c = (lo + hi) / 2
    n = 0
    for i, r, B in recs:
        for rec in B[0]["recs"]:
            rec["t"] = slow(rec["t"], L, c); n += 1
        res[i] = A.replace_data(r, [A.vpt_build(B)] + [x.data() for x in r.fragments[1:]])
    o = Erp(e.version); o.resources = res; o.write(dst)
    lap1 = np.median([slow(t, L, c)[-1] - t[0] for t in sub])
    rep = {"corner_speed_factor": round(c, 4), "records": n, "solved_on": f"dry team records, difficulty {AT_60}",
           "median_lap_s": [round(lap0, 3), round(lap1, 3)],
           "gain_pct": round((lap1 / lap0 - 1) * 100, 3), "v_lo_kmh": V_LO * 3.6, "v_hi_kmh": V_HI * 3.6, "lap_m": L}
    print(json.dumps(rep))
    if rep_f:
        json.dump(rep, open(rep_f, "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:])
