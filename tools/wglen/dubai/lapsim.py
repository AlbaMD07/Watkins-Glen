"""A lap simulation of a 2026 car on our line (the user, 12 Nov: "simulate an average 2026 car, work out the best braking
point and gears for every corner"): EA's own car model for the AI (the game's AICornering / AIBraking / AIAcceleration
tables: lateral grip, braking and acceleration by speed; reline.car_envelope, hotlap ERS), the AI line's curvature metre
by metre, quasi-steady (each point's speed limit from the cornering table; forward at the acceleration table, backward
at the braking table, trail braking by the friction circle: reline.qs_batch). Gears from the user's own recordings (the
speed band each gear is used in, full throttle). A HUMAN variant brakes at 85% of the table (the user's recordings:
2.9-3.1 g over the first 60 m where the table gives ~3.8).

Per official turn: where braking starts (lap m), how far before the apex, entry and minimum speed, gear at the apex and
100 m after; against where red appears for the user (their recordings, braking at the start of red).

    python lapsim.py <package dir> <gamedata> <recording.kmtrec> [<recording> ...]"""
import csv, json, sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

HUMAN_BRAKE = 0.85


LAST = {}          # the last simulate()'s speed traces on its lap-distance axis (km/h)


def simulate(pkg, gd, *recs, quiet=False, gear_from_recordings=True):
    from egoformats.erp import Erp
    from egoformats import bxml
    from egoformats.track import CODE
    from kuwaitpkg import aigen as A, reline as RL, corneratlas as CA, aerozones as AZ
    res = Erp.read(Path(pkg) / f"{CODE}.erp").resources
    sp = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data()))
    car, _ = RL.car_envelope([r for r in res if RL.REF_TEAM in r.name])
    ln = CA.line_of(sp); s = ln["s"]; k = 1 / np.maximum(ln["R"], 1.0)
    cl = list(csv.DictReader(open(Path(gd) / "centerline.csv")))
    C = np.array([[float(r["x"]), -float(r["y"])] for r in cl]); S = np.array([float(r["s_m"]) for r in cl])
    P = np.array([AZ.route_point(sp, x) for x in s[::4]])[:, [0, 2]]
    lap = np.interp(s, s[::4], np.unwrap(S[cKDTree(C).query(P)[1]] / S[-1] * 2 * np.pi) * S[-1] / (2 * np.pi)) % S[-1]
    out = {}
    for tag, bscale in (("table", 1.0), ("human", HUMAN_BRAKE)):
        g = RL.GGV(car.v, car.lat, car.acc, car.brk * bscale, car.v_max)
        v = RL.qs_batch(k, np.full(len(s), s[1] - s[0]), g, np.array([1.0]), np.array([car.v_max]))[0]
        out[tag] = v
    LAST.update(lap=lap.copy(), human=out["human"] * 3.6, table=out["table"] * 3.6)      # for line_audit / time maps
    # gears from the recordings: the speed band each gear is used in at full throttle
    from kmttelemetry import recording as R
    bands = {}
    for p in recs:
        for ss in R.load(Path(p)):
            c = ss.cars[ss.player]
            m = (c["gear"] > 0) & (c["speed"] > 30)                   # every gear in use (low ones are rarely at full throttle)
            for gear in range(1, 9):
                sv = c["speed"][m & (c["gear"] == gear)]
                if len(sv) > 20:
                    bands.setdefault(gear, []).extend(sv.tolist())
    up = {gg: float(np.percentile(vv, 90)) for gg, vv in bands.items()}       # where each gear runs out (your shifts)
    if not gear_from_recordings:
        up = {}
    def gear_at(kmh):
        if not up:
            return 0                                     # no gears: the game's own suggestion is the answer (lesson 53)
        for gg in sorted(up):
            if kmh <= up[gg]:
                return gg
        return max(up)
    # where red appears for the user (braking at the start of red): first brake > 0.2 per corner, median over laps
    reds = {}
    turns = list(csv.DictReader(open(Path(__file__).resolve().parents[2] / "data/dubai_gp_turns.csv")))
    for p in recs:
        ss = R.load(Path(p))[0]; c = ss.cars[ss.player]
        for t in turns:
            a = float(t["apex_s_m"])
            for L_ in np.unique(c["lap"]):
                m = (c["lap"] == L_) & (c["lap_dist"] > a - 260) & (c["lap_dist"] < a) & (c["brake"] > 0.2)
                if m.sum() > 2:
                    reds.setdefault(t["turn"], []).append(float(c["lap_dist"][m].min()))
    rows = []
    vh, vt = out["human"] * 3.6, out["table"] * 3.6
    ds = s[1] - s[0]
    def zones(v):
        """(slowest index, braking-start index) of each drop of 15 km/h or more: back from the slowest point while the
        car still decelerates at 0.3 g or more."""
        vm = v / 3.6
        dec = -(np.roll(vm, -1) ** 2 - vm ** 2) / (2 * ds) / 9.81         # decel at each metre (g), + = slowing
        out_, n = [], len(v)
        from scipy.ndimage import minimum_filter
        mins = np.flatnonzero(v <= minimum_filter(v, 121, mode="wrap"))
        for m in mins:
            j = m
            while v[(j - 1) % n] > v[j % n] + 1e-4 and (m - j) < 800:   # back while the speed keeps rising (the sim's
                j -= 1                                                  # straights are flat: no derate to walk into)
            if v[j % n] - v[m] >= 15:
                out_.append((m, j % n))
        return out_
    zh, zt = zones(vh), zones(vt)
    apex = {t["turn"]: float(t["apex_s_m"]) for t in turns}
    used = set()
    for m, j in zh:
        tn = min(apex, key=lambda t: min(abs(apex[t] - lap[m]), lap[-1] - abs(apex[t] - lap[m])))
        if abs(apex[tn] - lap[m]) > 120 or tn in used:
            continue
        used.add(tn)
        mt, jt = min(zt, key=lambda z: abs(lap[z[0]] - lap[m]))
        after = np.flatnonzero((lap > lap[m] + 95) & (lap < lap[m] + 105))
        vex = vh[after[0]] if len(after) else vh[m]
        rd = float(np.median(reds[tn])) if tn in reds else None
        rows.append(dict(turn=tn, brake_at=round(float(lap[j])), before_apex=round(float(apex[tn] - lap[j])),
                         brake_at_table=round(float(lap[jt])), entry=round(float(vh[j])), min=round(float(vh[m])),
                         min_at=round(float(lap[m])), gear_in=int(gear_at(vh[j])), gear_min=int(gear_at(vh[m])),
                         gear_exit=int(gear_at(vex)), red=None if rd is None else round(rd),
                         red_minus_brake=None if rd is None else round(rd - float(lap[j]))))
    rows.sort(key=lambda r: r["brake_at"])
    for t in turns:
        if t["turn"] not in used:
            a = apex[t["turn"]]; q = int(np.argmin(np.abs(lap - a)))
            rows.append(dict(turn=t["turn"], flat=True, speed=round(float(vh[q])), gear=int(gear_at(vh[q]))))
    lt = float(np.sum((s[1] - s[0]) / np.maximum(out["human"], 1)))
    info = {"gear_top_speeds_kmh": {g: round(v) for g, v in sorted(up.items())}, "lap_human_s": round(lt, 2)}
    if quiet:
        return rows, info
    print(json.dumps(info))
    print("turn | brake at (lap m) [EA table brakes at] | m before apex | entry -> slowest km/h (at m) | gear in / slowest / +100 m | red for you | red minus sim brake point")
    for r in rows:
        if r.get("flat"):
            print(f"{r['turn']:4s} | no braking: {r['speed']} km/h, gear {r['gear']}"); continue
        print(f"{r['turn']:4s} | {r['brake_at']:5d} [{r['brake_at_table']:5d}] | {r['before_apex']:4d} | {r['entry']:3d} -> {r['min']:3d} (@{r['min_at']:5d}) | "
              f"{r['gear_in']} / {r['gear_min']} / {r['gear_exit']} | {'-' if r['red'] is None else r['red']} | {'' if r['red_minus_brake'] is None else r['red_minus_brake']}")
    return rows, info


def main(pkg, gd, *recs):
    simulate(pkg, gd, *recs)


if __name__ == "__main__":
    main(*sys.argv[1:])
