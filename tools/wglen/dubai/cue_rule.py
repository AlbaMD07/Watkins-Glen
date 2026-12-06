"""How the game turns the AI pace records into the red braking cue (lesson 63; the user, 13 Nov: "a tool that checks
stock tracks, reproduces the braking points in their corners, finds the algorithm, then applies it to Dubai").

The game computes the red at run time, so no file holds it. The ground truth is the user's own drives braking at the
start of red on four Dubai builds whose records differ by known amounts (E2: unshifted; DIAG1: T1's corner speed -15%;
DIAG2: T1, T10, T12, T16 40 m earlier; G6: cue_auto's shifts). Each candidate rule predicts the red from the records (and,
for the rules that need it, the user's own approach speed on that lap); fitted on three builds, scored on the fourth.

    python cue_rule.py <out json> <name>=<package dir>@<recording>:<laps> ...

Rules (records: the 2026 Red Bull's, the user's car; median over its records; on the lap axis through the route):
  position   red = slowest point + c
  table      red = slowest point - braking distance on the car's own braking table (AIBraking) x k, + c
  decel      red = slowest point - (v_entry^2 - v_min^2) / (2 a) + c        (v_entry: the records' top speed before it)
  envelope   red = first point where the user's speed can just be braked at a to the records' speed ahead, + c
  lookahead  red = first point where the user's speed exceeds the records' speed T seconds ahead by m km/h"""
import csv, itertools, json, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
STEP = 2.0
CORNERS = ("T1", "T9", "T10", "T12", "T14", "T16")
TEAM = "f1_2026_vehicle_package/redbull/"


def rec_profile(pkg, grid, S, C, team=TEAM):
    from egoformats.erp import Erp
    from egoformats import bxml
    from egoformats.track import CODE
    from kuwaitpkg import aigen as A, aerozones as AZ
    from scipy.spatial import cKDTree
    import vporigin
    res = Erp.read(Path(pkg) / f"{CODE}.erp").resources
    sp = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data()))
    Lr = sp.main.L; O = vporigin.origin(res)
    xs = np.arange(0, Lr, 4.0)
    P = np.array([AZ.route_point(sp, (x + O) % Lr) for x in xs])[:, [0, 2]]
    lapd = np.unwrap(S[cKDTree(C).query(P)[1]] / S[-1] * 2 * np.pi) * S[-1] / (2 * np.pi)
    lapd -= np.floor(lapd[0] / S[-1]) * S[-1]
    allv = []
    r = next(r for r in res if r.type == "VPTimes" and team in r.name)
    for rec in A.vpt_parse(r.fragments[0].data())[0]["recs"]:
        t = rec["t"]; ds = Lr / (len(t) - 1); v = ds / np.maximum(np.diff(t), 1e-4) * 3.6
        x = (np.arange(len(v)) + .5) * ds
        allv.append(np.interp(grid, np.interp(x, xs, lapd), v))
    return np.median(allv, 0)


def user_laps(path, laps, grid):
    from kmttelemetry import recording as R
    s = R.load(Path(path))[0]; c = s.cars[s.player]; out = []
    for L in laps:
        m = c["lap"] == L
        d = c["lap_dist"][m]; o = np.argsort(d)
        out.append(dict(v=np.interp(grid, d[o], c["speed"][m][o]), brake=np.interp(grid, d[o], c["brake"][m][o])))
    return out


def dataset(specs, gd):
    import line_audit as LA
    S, C, N = LA.centreline(gd)
    grid = np.arange(0, 5362, STEP)
    ap = {t["turn"]: float(t["apex_s_m"]) for t in csv.DictReader(open(HERE.parents[1] / "data/dubai_gp_turns.csv"))}
    rows = []
    for spec in specs:
        name, rest = spec.split("=", 1)
        pkg, recspec = rest.split("@")
        path, laps = recspec.rsplit(":", 1)
        r = rec_profile(pkg, grid, S, C)
        for li, u in enumerate(user_laps(path, [int(x) for x in laps.split(",")], grid)):
            for cn in CORNERS:
                a = ap[cn]
                w = (grid > a - 330) & (grid < a + 60)
                k = np.where(w)[0]
                rm = k[np.argmin(r[k])]
                b = k[(u["brake"][k] > 0.2) & (grid[k] < grid[rm] + 40)]
                if not len(b):
                    continue
                pre = k[grid[k] <= grid[rm]]
                rows.append(dict(build=name, lap=li, corner=cn, red=float(grid[b[0]]), xmin=float(grid[rm]),
                                 vmin=float(r[rm]), vent=float(r[pre].max()), k0=int(k[0]), kmin=int(rm),
                                 u=u["v"], rec=r))
    return rows, grid


def pred(row, grid, rule, p):
    if rule == "position":
        return row["xmin"] + p[0]
    if rule == "table":                               # the car's own braking against speed (AIBraking), scaled by p[0]
        vs = np.linspace(row["vmin"] / 3.6, row["vent"] / 3.6, 200)
        dec = np.interp(vs, CAR.v, CAR.brk) * p[0]
        return row["xmin"] - float(np.trapezoid(vs / np.maximum(dec, 0.5), vs)) + p[1]
    if rule == "decel":
        a = p[0] * 9.81
        return row["xmin"] - ((row["vent"] / 3.6) ** 2 - (row["vmin"] / 3.6) ** 2) / (2 * a) + p[1]
    k = np.arange(row["k0"], row["kmin"] + 1)
    u = row["u"][k] / 3.6; r = row["rec"] / 3.6
    if rule == "envelope":
        a = p[0] * 9.81
        ks = np.arange(row["k0"], row["kmin"] + 15)
        for j in k:                                       # the user's speed against braking to every point ahead
            yy = ks[ks >= j]
            need = np.min(r[yy] ** 2 + 2 * a * (grid[yy] - grid[j]))
            if row["u"][j] / 3.6 > np.sqrt(need):
                return grid[j] + p[1]
        return grid[row["kmin"]] + p[1]
    if rule == "lookahead":
        T, m = p
        for j in k:
            x2 = grid[j] + row["u"][j] / 3.6 * T
            if row["u"][j] > np.interp(x2, grid, row["rec"]) + m:
                return grid[j]
        return grid[row["kmin"]]


CAR = None
GRIDS = {"table": [np.arange(0.5, 1.51, 0.02), np.arange(-80, 81, 2)],
         "position": [np.arange(-250, 1, 2)],
         "decel": [np.arange(2.0, 6.01, 0.1), np.arange(-80, 81, 2)],
         "envelope": [np.arange(2.0, 6.01, 0.1), np.arange(-80, 81, 2)],
         "lookahead": [np.arange(0.0, 4.01, 0.1), np.arange(-10, 31, 2)]}


def fit(rows, grid, rule):
    best = None
    for p in itertools.product(*GRIDS[rule]):
        e = np.array([pred(r, grid, rule, p) - r["red"] for r in rows])
        s = float(np.sqrt(np.mean(e ** 2)))
        if best is None or s < best[0]:
            best = (s, p)
    return best


RULES = ("table", "position", "decel")


def main(out, gd, *specs):
    global CAR
    import os, pickle
    cache = Path(out).with_suffix(".rows.pkl")
    if os.environ.get("CUE_RULE_CACHE") and cache.exists():
        rows, grid = pickle.loads(cache.read_bytes())
    else:
        rows, grid = dataset(specs, gd)
        cache.write_bytes(pickle.dumps((rows, grid)))
    # corners the user called too late in that build: they braked before the red there, so those laps don't measure it
    excl = {tuple(x.split(":")) for x in os.environ.get("CUE_RULE_EXCLUDE", "").split(",") if x}
    rows = [r for r in rows if (r["build"], r["corner"]) not in excl]
    from egoformats.erp import Erp
    from egoformats.track import CODE
    from kuwaitpkg import reline as RL
    pkg0 = specs[0].split("=", 1)[1].split("@")[0]
    CAR = RL.car_envelope([r for r in Erp.read(Path(pkg0) / f"{CODE}.erp").resources if RL.REF_TEAM in r.name])[0]
    builds = sorted({r["build"] for r in rows})
    rep = {"points": len(rows), "builds": builds, "rules": {}}
    for rule in [r for r in GRIDS if r in RULES]:
        s, p = fit(rows, grid, rule)
        lobo = []
        for b in builds:
            tr = [r for r in rows if r["build"] != b]; te = [r for r in rows if r["build"] == b]
            _, pb = fit(tr, grid, rule)
            lobo += [pred(r, grid, rule, pb) - r["red"] for r in te]
        lobo = np.array(lobo)
        per = {}
        for r in rows:
            per.setdefault(f"{r['build']} {r['corner']}", []).append(round(pred(r, grid, rule, p) - r["red"]))
        rep["rules"][rule] = dict(params=[round(float(x), 2) for x in p], rms_m=round(s, 1),
                                  held_out_rms_m=round(float(np.sqrt(np.mean(lobo ** 2))), 1),
                                  held_out_max_m=round(float(np.max(np.abs(lobo))), 1), errors=per)
        print(f"{rule:10s} params {rep['rules'][rule]['params']}  rms {s:5.1f} m  held-out rms {rep['rules'][rule]['held_out_rms_m']:5.1f} m  max {rep['rules'][rule]['held_out_max_m']:5.1f} m")
    Path(out).write_text(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
