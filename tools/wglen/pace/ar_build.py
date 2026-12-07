"""Aragón's AI pace, the KMT method (Sochi's full_build.py + fb_kmt.py, adapted).

    ROUND=r0    BRK_FILE=none python ar_build.py      # r0: no braking scale, no team balance (for brkcurve / similar)
    ROUND=build               python ar_build.py      # with brkcurve_r0.json and neighbours.json from $PACE_WORK

1. AI car model: EA's (car_model.py checks all seven types byte for byte; the package's per-team AI is Bahrain's).
2. Line: Aragón's own minimum-time line (reline: SHRINK_M 1.5 m inside the asphalt edges of
   $PACE_WORK/gamedata_asph from asphalt_cl.py); every main-route AI gate moved onto it; brake lines seated on its
   apexes.  Cached: $PACE_WORK/line_cache.npz and relined.erp (delete both to solve again, e.g. after apex_margin).
3. Corner zones: Aragón's zones are NOT KMT's generated one-corner-per-brake-line layout.  route9 merged
   Aragón's corner complexes and regate re-spaced the gates: 10 track zones hold 12 brake lines (T4-T5 and
   T9-T10 share a zone, as stock Bahrain's 10 zones / 11 lines do).  route12.fix_corners (one zone per line)
   asserts there; so, as for Sochi, Istanbul and Sepang, the zones are kept and the brake lines are seated on the
   new line's apexes, then keep_zones checks route12's topology (every brake line inside a zone, every zone with a
   brake line, no overlap) and stretches a zone to take a line that left it.
4. Grade: Aragón climbs ~50 m (the corkscrew and the back straight): each record's re-time includes the grade
   (acceleration less g sin, braking plus it), as Sochi's.
5. Team balance (neighbours.json from similar.py) before the levelling; level to the stock median (aicalib);
   top speeds to the stock median by ERS mode; every record re-timed from the TIMING LINE (vporigin), with EA's
   braking by difficulty (brkcurve_r0.json: EA median / Aragón r0, by step, ERS mode and mass).
Writes $PACE_WORK/$ROUND/package/watkins.erp (+ the base package's manifest and ui) and $PACE_WORK/$ROUND/fix_info.json."""
import copy, dataclasses, json, os, shutil, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ar_common as C
from egoformats.erp import Erp
from egoformats import bxml
from kuwaitpkg import aigen as A, aicalib as AC, corneratlas as CA, reline as RL
from kuwaitpkg.assemble import pkg_bytes_fresh
from kuwaitpkg.pkgfmt import Pkg
import kuwaitpkg.route12 as R12

W = C.WORK
ROUND = os.environ.get("ROUND", "build")
OUT = W / ROUND
# the car model brakes ~15% harder than EA's own AI records (hardest 50 m from >250 km/h: 33.3 vs 28.9 m/s2 on six
# stock tracks); 0.85 matches them (KMT / Istanbul / Sochi)
BRAKE_FACTOR = 0.85
_env = RL.car_envelope


def car_envelope(res):
    line_car, pace_car = _env(res)
    return line_car, dataclasses.replace(pace_car, brk=np.asarray(pace_car.brk) * BRAKE_FACTOR)
RL.car_envelope = car_envelope


# ---- 3. corner zones kept, checked against route12's topology
def keep_zones(doc, before=4):
    doc = copy.deepcopy(doc)
    sp = A.load_spline(doc); main = sp.main.gates; N = len(main)
    r = doc.root
    cs_n, ce_n = r.find("corner_start_lines"), r.find("corner_end_lines")
    ends = {e.get("id"): e for e in ce_n.elements()}
    zones = sorted([[main.index(int(e.get("gate_id"))), main.index(int(ends[e.get("id")].get("gate_id"))), e, ends[e.get("id")]]
                    for e in cs_n.elements() if int(e.get("gate_id")) in main], key=lambda z: z[0])
    bl = sorted(main.index(g) for b, g in sp.brake if b < 900)
    moved = []
    own = len(bl) == len(zones)      # Watkins Glen (lesson 26): one line per zone, in lap order: line k is zone k's
    for n_, j in enumerate(bl):
        if own and zones[n_][0] <= j <= zones[n_][1]:
            continue
        if not own and any(a <= j <= b for a, b, *_ in zones):
            continue
        if own:                       # its own zone reaches it; a neighbour gives way up to (never past) its own line
            k = n_
        else:
            k = min(range(len(zones)), key=lambda k: min(abs(j - zones[k][0]), abs(j - zones[k][1])))
        z = zones[k]
        if j < z[0]:
            if own and k > 0 and zones[k - 1][1] >= j - before:
                zones[k - 1][1] = max(bl[k - 1], j - before - 1)
                zones[k - 1][3].set("gate_id", str(main[zones[k - 1][1]]))
            lo = zones[k - 1][1] + 1 if k > 0 else 0
            z[0] = max(lo, j - before)
        else:
            if own and k + 1 < len(zones) and zones[k + 1][0] <= j + 1:
                zones[k + 1][0] = min(bl[k + 1], j + 2)
                zones[k + 1][2].set("gate_id", str(main[zones[k + 1][0]]))
            hi = zones[k + 1][0] - 1 if k + 1 < len(zones) else N - 1
            z[1] = min(hi, j + 1)
        assert z[0] <= j <= z[1], ("brake line can't join a zone", j, z[:2])
        z[2].set("gate_id", str(main[z[0]])); z[3].set("gate_id", str(main[z[1]]))
        moved.append({"brake_gate": main[j], "zone": [main[z[0]], main[z[1]]]})
    for p, q in zip(zones, zones[1:]):
        assert p[0] <= p[1] < q[0] <= q[1], (p[:2], q[:2])
    empty = [(main[a], main[b]) for a, b, *_ in zones if not any(a <= j <= b for j in bl)]
    assert not own or all(a <= j <= b for (a, b, *_), j in zip(zones, bl)), "a zone without its own line"
    return doc, {"kept": "Aragón's corner zones (route9 complexes, regate)", "zones": [(main[a], main[b]) for a, b, *_ in zones],
                 "zones_stretched": moved, "zones_without_brake_line": empty}
R12.fix_corners = keep_zones


# ---- brake lines onto the apexes, order kept, least total move
def _assign(lines, apexes, N):
    """Order-preserving assignment apex -> line (both sorted by gate index), least total gate move (DP).
    KMT's seat_brakes takes, apex by apex, the nearest line still free: with one line per corner (KMT) that is the
    corner's own; on Aragón (12 lines, 8 braking apexes: the r0 dry run) it dragged two lines 58 and 66 gates (~800 m)
    into other corners and left T15's zone without one."""
    d = lambda a, b: min((a - b) % N, (b - a) % N)                    # noqa: E731
    k, m = len(apexes), len(lines)
    INF = float("inf")
    best = [[INF] * (m + 1) for _ in range(k + 1)]
    best[0] = [0.0] * (m + 1)
    for i in range(1, k + 1):
        for j in range(i, m + 1):
            best[i][j] = min(best[i][j - 1], best[i - 1][j - 1] + d(apexes[i - 1], lines[j - 1]))
    out, i, j = {}, k, m
    while i > 0:
        if best[i][j] == best[i][j - 1] and j > i:
            j -= 1
        else:
            out[j - 1] = apexes[i - 1]; i -= 1; j -= 1
    return out                                                          # line index -> apex gate index


def seat_brakes(doc, line):
    """reline.seat_brakes with the apex -> line assignment of _assign; everything else as KMT's (the other lines to
    the tightest gate within NEAR_GATES that keeps MIN_GAP_GATES from the others; then fix_corners: keep_zones)."""
    from kuwaitpkg import apexbrake as AB
    doc = copy.deepcopy(doc)
    sp = A.load_spline(doc)
    gates = sp.main.gates; N = len(gates)
    P = np.array([sp.pos[g][[0, 2]] for g in gates])
    R = np.array([AB.radius(P, j) for j in range(N)])
    Q = line["xy"] + line["nrm"] * line["n"][:, None]
    vq = line["v"] * 3.6
    vg = np.array([vq[int(np.argmin(((Q - [p[0], -p[1]]) ** 2).sum(1)))] for p in P])
    ring = lambda j, d: (j + d) % N                                   # noqa: E731
    apex = [j for j in range(N) if vg[j] == min(vg[ring(j, d)] for d in range(-3, 4))
            and max(vg[ring(j, -d)] for d in range(1, 15)) - vg[j] > RL.BRAKE_DROP_KPH]
    track = sorted(((gates.index(g), b) for b, g in sp.brake if b < 900))
    if len(apex) > len(track):
        raise ValueError(f"{len(apex)} braking corners, {len(track)} track brake lines")
    pos = {b: j for j, b in track}
    taken = {track[li][1]: a for li, a in _assign([j for j, _ in track], sorted(apex), N).items()}
    gap = lambda c, o: min((c - o) % N, (o - c) % N)                  # noqa: E731
    for b in pos:
        if b not in taken:
            others = [taken[o] for o in taken] + [pos[o] for o in pos if o != b and o not in taken]
            cand = [ring(pos[b], d) for d in range(-RL.NEAR_GATES, RL.NEAR_GATES + 1)]
            ok = [c for c in cand if all(gap(c, o) >= RL.MIN_GAP_GATES for o in others)]
            taken[b] = min(ok, key=lambda c: R[c]) if ok else pos[b]
    forced = {}
    for b, f in FORCE_SEAT.items():                                    # lesson 35: a fast corner with no braking apex
        others = [taken[o] for o in taken if o != b]
        cand = [ring(pos[b], d) for d in range(-RL.NEAR_GATES, int(f["ahead_gates"]) + 1)]
        ok = [c for c in cand if all(gap(c, o) >= RL.MIN_GAP_GATES for o in others)]
        forced[b] = {"from_gate": gates[taken[b]], "from_radius_m": round(float(R[taken[b]]), 1)}
        taken[b] = min(ok, key=lambda c: R[c])
    order = [taken[b] for b in sorted(taken)]
    k0 = int(np.argmin(order))
    rot = order[k0:] + order[:k0]
    if rot != sorted(rot) or len(set(order)) != len(order):
        raise ValueError(f"brake lines out of order: {order}")
    for e in doc.root.find("brake_lines").elements("brake_line"):
        b = int(e.get("id"))
        if b in taken:
            e.set("gate_id", str(gates[taken[b]]))
    doc, crep = keep_zones(doc)
    return doc, {"braking_corners": len(apex), "assignment": "order-preserving, least total move (ar_build._assign)",
                 "lines": {b: {"gate": gates[taken[b]], "radius_m": round(float(R[taken[b]]), 1),
                               "line_kph": int(vg[taken[b]]), "apex": taken[b] in apex,
                               "moved_gates": int(gap(taken[b], pos[b])), **({"forced": forced[b]} if b in forced else {})}
                     for b in sorted(taken)}, "corners": crep}
RL.seat_brakes = seat_brakes
_FS = C.ROOT / "tracks/watkins_glen/brake_seat.json"
FORCE_SEAT = {int(b): v for b, v in json.loads(_FS.read_text())["lines"].items()} if _FS.exists() else {}


# ---- 4. the grade (KMT's Istanbul round 2, Sochi)
G = 9.81
SLOPE = {}
_qs = RL.qs_batch


def qs_batch(k, ds, g, lam, vmax):
    sl = SLOPE.get("on") and SLOPE.get("sin")
    if sl is None or len(sl) != len(k):
        return _qs(k, ds, g, lam, vmax)
    R, N = len(lam), len(k)
    lam = lam[:, None]
    ak = np.maximum(np.abs(k), 1e-6)[None, :]
    lat = lambda v: np.interp(v, g.v, g.lat) * lam                          # noqa: E731
    vl = np.repeat(vmax[:, None], N, 1)
    for _ in range(30):
        vl = np.minimum(vmax[:, None], np.sqrt(lat(vl) / ak))
    v = vl.copy(); lam1 = lam[:, 0]
    bm = SLOPE.get("brk_mult")
    bm = bm if bm is not None and len(bm) == R else 1.0
    for _ in range(2):
        for i in range(N):
            j = (i + 1) % N; vi = v[:, i]
            la = np.interp(vi, g.v, g.lat) * lam1
            left = np.clip(1 - (vi ** 2 * abs(k[i]) / np.maximum(la, 1e-6)) ** 2, 0, 1)
            a = np.minimum(np.interp(vi, g.v, g.acc) * lam1 - G * sl[i], np.interp(vi, g.v, g.brk) * lam1 * np.sqrt(left))
            v[:, j] = np.minimum(v[:, j], np.sqrt(np.maximum(vi ** 2 + 2 * np.maximum(a, 0) * ds[i], 0)))
        for i in range(N - 1, -1, -1):
            j = (i + 1) % N; vj = v[:, j]
            la = np.interp(vj, g.v, g.lat) * lam1
            left = np.clip(1 - (vj ** 2 * abs(k[j]) / np.maximum(la, 1e-6)) ** 2, 0, 1)
            b = np.interp(vj, g.v, g.brk) * lam1 * bm * np.sqrt(left) + G * sl[i]
            v[:, i] = np.minimum(v[:, i], np.sqrt(vj ** 2 + 2 * np.maximum(b, 0.05) * ds[i]))
    return v
RL.qs_batch = qs_batch

_BF = os.environ.get("BRK_FILE", "brkcurve_r0.json")
BRK = {} if _BF == "none" or not (W / _BF).exists() else json.loads((W / _BF).read_text())


def brake_mult(recs):
    """Each record's braking scaled by EA's hardest-50-m braking for its difficulty step, ERS mode and fuel load
    (median over the stock tracks' McLaren 2026 records) over Aragón's r0 build's."""
    diffs = sorted({round(r["head"][2], 3) for r in recs})
    out = []
    for r in recs:
        h = r["head"]
        st = min(diffs.index(round(h[2], 3)), 7)
        key = f"{st},{int(h[4])},{'heavy' if h[1] > 1.05 else 'light'}"
        if key not in BRK:
            key = f"{st},1,{'heavy' if h[1] > 1.05 else 'light'}"
        ea, ours = BRK.get(key, [1.0, 1.0])
        out.append(ea / ours if ours else 1.0)
    return np.array(out)


_rt = AC._retime


def _retime(job):
    SLOPE["on"] = True
    SLOPE["brk_mult"] = brake_mult(A.vpt_parse(job[0])[0]["recs"])
    try:
        return _rt(job)
    finally:
        SLOPE["on"] = False
AC._retime = _retime


def set_slope(sp, rep):
    """sin(grade) at the re-time's nodes, from the AI gates' heights, smoothed over ~25 m."""
    from scipy.ndimage import gaussian_filter1d
    ln = CA.line_of(sp); L = ln["L"]; n = int(round(L / AC.NODE_M)); s_n = np.arange(n) * L / n
    y = np.array([sp.pos[g][1] for g in sp.main.gates]); rs = np.asarray(sp.main.s)
    h = np.interp(s_n, np.r_[rs, L], np.r_[y, y[0]])
    h = gaussian_filter1d(h, 25 / AC.NODE_M, mode="wrap")
    SLOPE["sin"] = np.gradient(h, L / n)
    rep["grade"] = {"height_range_m": round(float(h.max() - h.min()), 1), "min_pct": round(100 * float(SLOPE["sin"].min()), 1),
                    "max_pct": round(100 * float(SLOPE["sin"].max()), 1)}
    print("grade:", rep["grade"])


def team_balance(res, rep):
    tb = W / "neighbours.json"
    if ROUND == "r0" or not tb.exists():
        rep["team_balance"] = "none (r0, or no neighbours.json yet)"
        return res
    from kuwaitpkg import teambalance as TB
    r = {}
    res = TB.build(list(res), C.TEAM_LAPS, r, json.loads(tb.read_text()))
    (W / "teambalance.json").write_text(json.dumps(r, indent=1, default=float))
    rep["team_balance"] = r.get("weights")
    return res


# ---- reline's per-team re-time on every core (0.25: it ran one folder at a time, 11 of r0's 17 min).  The same
# calls with the same inputs: retime / granular_warp are pure functions of a folder's bytes and the line, so the
# package is byte-identical to reline.build's (proved on 0.24, docs/LESSONS_ARAGON.md §23).  A copy of reline.build
# with only the folder loop changed; the source check stops it if the pinned KMT changes.
import hashlib, inspect                                                           # noqa: E402
RL_BUILD_SHA = "c3359772841a971296b158631de3ed8d74c5dd3e5a220eb6d0366819fe1e1fa1"
_PJ = {}


def _rl_folder(job):
    idx_vpt, grans = job
    res = _PJ["res"]
    r = res[idx_vpt]
    old = r.fragments[0].data()
    new, info = RL.retime(old, _PJ["line"], _PJ["r_nodes"], _PJ["L"], _PJ["n_main"], _PJ["car"])
    out = {idx_vpt: A.replace_data(r, [new])}
    tauO, tauN = A.ref_progress_time(old), A.ref_progress_time(new)
    for typ, lk, sk, i in grans:
        p = Pkg.parse(res[i].fragments[0].data())
        A.granular_warp(p, lk, sk, tauO, tauN)
        out[i] = A.replace_data(res[i], [pkg_bytes_fresh(p)])
    return out, info


def rl_build_parallel(res, gamedata, trn, cache):
    src = inspect.getsource(_rl_build_orig)
    if hashlib.sha256(src.encode()).hexdigest() != RL_BUILD_SHA:
        raise RuntimeError("kuwaitpkg.reline.build changed: review rl_build_parallel in ar_build.py")
    from egoformats.trn import TrackCollision, WALL_MATERIALS
    from egoformats.trnquery import Ground
    import kuwaitpkg.route6 as R6
    line_car, pace_car = RL.car_envelope(res)
    line = RL.best_line(gamedata, line_car, cache)
    rep = {"line": {"lap_s_line_car": round(float(line["lap"]), 2), "solver": str(line["status"]),
                    "curvature_total_variation": round(float(np.abs(np.diff(line["k"])).sum()), 3)}}
    tc = TrackCollision.parse(Path(trn).read_bytes())
    P, ids, _ = tc.all_triangles()
    G = Ground(P[~np.isin(ids, list(WALL_MATERIALS))], ids[~np.isin(ids, list(WALL_MATERIALS))])

    def ground(x, z, y):
        h, _t = G.hits(x, z)
        return None if not len(h) else float(h[np.argmin(np.abs(h - y))])

    res = list(res)
    i_ai = next(i for i, r in enumerate(res) if r.name == R6.N_AI)
    old_doc = bxml.parse(res[i_ai].fragments[0].data())
    sp_old = A.load_spline(old_doc)
    doc, rep["gates"] = RL.move_gates(old_doc, line, ground)
    doc, rep["brakes"] = RL.seat_brakes(doc, line)
    res[i_ai] = A.replace_data(res[i_ai], [bxml.encode_stream(doc), bxml.string_stats(doc)])
    sp = A.load_spline(bxml.parse(res[i_ai].fragments[0].data()))
    knots = A.ts_knots(bxml.parse(next(r for r in res if r.name == R6.N_TS).fragments[0].data()))
    n_main, n_pit = A.sample_counts(sp, knots)
    assert n_pit == A.sample_counts(sp_old, knots)[1]
    ids = [b for b, _ in sp.brake]
    assert all(A.bls_ids(r.fragments[0].data()) == ids for r in res if r.type == "AIBrakeSettings")
    line["L_route_old"] = sp_old.main.L
    r_nodes = RL.route_positions(sp, line)
    rep["route"] = {"L_old": round(sp_old.main.L, 1), "L_new": round(sp.main.L, 1), "n_main": n_main}
    rep["pace"] = {}
    folders = {}
    for i, r in enumerate(res):
        if r.name.startswith(R6.AI_PREF):
            folders.setdefault(r.name.rsplit("/", 1)[0], {})[r.type] = i
    jobs = [(f, (idx["VPTimes"], [(typ, lk, sk, idx[typ]) for typ, lk, sk in
                                  (("ERSUseGran", "ers_mode_list", "ers_use_samples"),
                                   ("FuelBurnGran", "fuel_mix_list", "fuel_burn_samples")) if typ in idx]))
            for f, idx in folders.items() if "VPTimes" in idx]
    _PJ.update(res=res, line=line, r_nodes=r_nodes, L=sp.main.L, n_main=n_main, car=pace_car)
    import multiprocessing as mp
    with ProcessPoolExecutor(int(os.environ.get("WORKERS", str(os.cpu_count() or 4))),
                             mp_context=mp.get_context("fork")) as ex:
        done = list(ex.map(_rl_folder, [j for _, j in jobs]))
    _PJ.clear()
    for (f, _), (out, info) in zip(jobs, done):
        for i, r in out.items():
            res[i] = r
        rep["pace"][f.split("/ai/")[1]] = info
    return res, rep


_rl_build_orig = RL.build
RL.build = rl_build_parallel


def relined(rep):
    e = Erp.read(C.PKG / f"{C.CODE}.erp")
    trn = next(r for r in e.resources if r.type == "TRN~")
    (W / "trn_orig.bin").write_bytes(trn.fragments[0].data())
    mid = W / "relined.erp"
    if mid.exists():
        rep["reline"] = json.loads((W / "reline_info.json").read_text())
        return Erp.read(mid)
    res, r = RL.build(list(e.resources), W / "gamedata_asph", W / "trn_orig.bin", W / "line_cache.npz")
    (W / "reline_info.json").write_text(json.dumps(r, indent=1, default=float))
    rep["reline"] = r
    o = Erp(e.version); o.resources = res; o.write(mid)
    return Erp.read(mid)


def level_and_retime(e, rep):
    res = list(e.resources)
    sp = C.ai_res(res)
    lc, pc = RL.car_envelope([r for r in res if RL.REF_TEAM in r.name])
    stock = {0: [], 2: []}
    for d in C.stock_tracks():
        s2, m2 = CA.load_track(d, d.name)
        ml2, tl2 = AC.model_laps(s2, lc, pc), AC.target_laps(m2)
        for k in (0, 2):
            stock[k].append(tl2[k] / ml2[k])
    rep["stock_tracks"] = [d.name for d in C.stock_tracks()]
    stock = {k: float(np.median(v)) for k, v in stock.items()}
    mcl = lambda: [r for r in res if "/f1_2026_vehicle_package/mclaren/" in r.name]  # noqa: E731
    m = Erp(); m.resources = mcl()
    ml, tl = AC.model_laps(sp, lc, pc), AC.target_laps(m)
    ours = {k: tl[k] / ml[k] for k in (0, 2)}
    f = {k: stock[k] / ours[k] for k in (0, 2)}; f[1] = (f[0] + f[2]) / 2
    rep["level"] = {"stock_ratio": stock, "ratio_before": ours, "scale": f, "model_lap_s": ml}
    for j, r in enumerate(res):
        if r.type != "VPTimes":                     # fom_car too (Road America lesson 23: skipped, it kept a pace 11% off)
            continue
        blocks = A.vpt_parse(r.fragments[0].data())
        for rec in blocks[0]["recs"]:
            rec["t"] = np.asarray(rec["t"], float) * f.get(int(rec["head"][4]), f[1])
        res[j] = A.replace_data(r, [A.vpt_build(blocks)] + [x.data() for x in r.fragments[1:]])
    m.resources = mcl()
    pc = dataclasses.replace(pc, brk=np.asarray(pc.brk) * BRAKE_FACTOR)
    tops_stock = AC.stock_tops(C.LIBRARY); tops = AC.top_speeds(m, sp.main.L)
    g = {k: tops_stock[k] / tops[k] for k in (0, 1, 2)}
    rep["top_kph_stock"] = {k: round(v * 3.6, 1) for k, v in tops_stock.items()}
    rep["top_kph_before"] = {k: round(v * 3.6, 1) for k, v in tops.items()}
    ln = CA.line_of(sp); L = ln["L"]; n = int(round(L / AC.NODE_M)); s_n = np.arange(n) * L / n
    import vporigin                                  # EA's convention: samples from the timing line
    O_LINE = vporigin.origin(res); rep["vp_origin_m"] = round(O_LINE, 1)
    print(f"pace records from the timing line: {O_LINE:.1f} m past gate 0")
    R = np.interp(s_n, ln["s"], ln["R"], period=L)
    line = {"k": 1 / np.minimum(R, 1e5), "seg": np.full(n, L / n), "L_route_old": L}
    folders = {}
    for j, r in enumerate(res):
        folders.setdefault(r.name.rsplit("/", 1)[0], {})[r.type] = j
    # fom_car is re-timed as every team (its own lap time kept, EA's top speeds, from the timing line): Road America
    # lesson 23.  Aragón 0.55 left it out "to keep its own pace" and rotated it (fom_origin); at Road America the level
    # scale (0.90) it also skipped left it 11% slower than McLaren with a faster top speed than the field's
    jobs = {fo: idx for fo, idx in folders.items() if "VPTimes" in idx}
    with ProcessPoolExecutor(int(os.environ.get("WORKERS", str(os.cpu_count() or 3)))) as ex:
        done = dict(zip(jobs, ex.map(AC._retime, [(res[idx["VPTimes"]].fragments[0].data(), line, (s_n - O_LINE) % L, L, pc, g)
                                                  for idx in jobs.values()])))
    rep["retime"] = {}
    for fo, idx in jobs.items():
        old = res[idx["VPTimes"]].fragments[0].data(); newv, info = done[fo]
        r = res[idx["VPTimes"]]
        res[idx["VPTimes"]] = A.replace_data(r, [newv] + [x.data() for x in r.fragments[1:]])
        tauO, tauN = A.ref_progress_time(old), A.ref_progress_time(newv)
        for typ, lk, sk in (("ERSUseGran", "ers_mode_list", "ers_use_samples"), ("FuelBurnGran", "fuel_mix_list", "fuel_burn_samples")):
            if typ in idx:
                p = Pkg.parse(res[idx[typ]].fragments[0].data()); A.granular_warp(p, lk, sk, tauO, tauN)
                res[idx[typ]] = A.replace_data(res[idx[typ]], [pkg_bytes_fresh(p)])
        rep["retime"][fo.split("/ai/")[-1]] = info
    rep["fom_car_origin"] = "re-timed from the timing line with the teams (lesson 23); fom_origin not applied"
    m.resources = mcl()
    tl2 = AC.target_laps(m)
    rep["ratio_after"] = {k: round(tl2[k] / ml[k], 4) for k in (0, 2)}
    rep["top_kph_after"] = {k: round(v * 3.6, 1) for k, v in AC.top_speeds(m, sp.main.L).items()}
    rep["records_at_scale_limit"] = sum(v["records_at_scale_limit"] for v in rep["retime"].values())
    return res


def fom_origin(res, O, L):
    """0.55: the generic car's (fom_car) pace records laid out from the timing line, as every team's.

    The re-time above skips fom_car (it keeps its own pace), so its records stayed laid out from the AI route's gate 0
    (O = 17 m before the timing line): it reached every corner with the speed it should have had ~15 m earlier.  At EA's
    Bahrain fom_car's corner speeds are 0.98 of McLaren's (never above 1.00); here up to 1.17 (T8's entry: 96 km/h
    for 82; T13 72 for 63).  The user (27 Nov): the safety car runs off in the long left after T7.  Each record's lap
    is rotated by O (its own speeds, laid out from the line); its ERS and fuel samples follow the new time-over-lap."""
    out = {}
    folders = {}
    for j, r in enumerate(res):
        if "/fom_car/" in r.name:
            folders.setdefault(r.name.rsplit("/", 1)[0], {})[r.type] = j
    for fo, idx in folders.items():
        if "VPTimes" not in idx:
            continue
        r = res[idx["VPTimes"]]
        old = r.fragments[0].data()
        blocks = A.vpt_parse(old)
        for rec in blocks[0]["recs"]:                       # main route only; the pit-lane block keeps its own
            t = np.asarray(rec["t"], float)
            # EA's records carry an odd first and last interval at the seam (385 / 482 km/h in a 323 km/h run); rotated
            # they would land mid-lap (0.55's first try: a 66.6 km/h one-sample step, spike gate).  The two take their
            # neighbours' time, the lap time is kept (a 0.03 % scale)
            dt = np.diff(t)
            dt[0], dt[-1] = dt[1], dt[-2]
            t = np.concatenate([[0.0], np.cumsum(dt)]) * (t[-1] / dt.sum())
            n = len(t)
            x = np.arange(n) * L / (n - 1)
            T = t[-1]
            xe = np.concatenate([x[:-1] - L, x, x[1:] + L])
            te = np.concatenate([t[:-1] - T, t, t[1:] + T])
            rec["t"] = np.interp(x + O, xe, te) - np.interp(O, xe, te)
        new = A.vpt_build(blocks)
        res[idx["VPTimes"]] = A.replace_data(r, [new] + [f.data() for f in r.fragments[1:]])
        tauO, tauN = A.ref_progress_time(old), A.ref_progress_time(new)
        for typ, lk, sk in (("ERSUseGran", "ers_mode_list", "ers_use_samples"), ("FuelBurnGran", "fuel_mix_list", "fuel_burn_samples")):
            if typ in idx:
                p = Pkg.parse(res[idx[typ]].fragments[0].data()); A.granular_warp(p, lk, sk, tauO, tauN)
                res[idx[typ]] = A.replace_data(res[idx[typ]], [pkg_bytes_fresh(p)])
        out[fo.split("/ai/")[-1]] = {"shift_m": round(O, 1), "records": len(blocks[0]["recs"])}
    print(f"fom_car records laid out from the timing line ({O:.1f} m): {list(out)}")
    return out


def main():
    rep = {"round": ROUND, "package": str(C.PKG), "library": str(C.LIBRARY),
           "braking_scale": f"EA by difficulty ({_BF})" if BRK else "none (r0)"}
    e = relined(rep)
    set_slope(C.ai_res(e.resources), rep)
    e.resources = team_balance(e.resources, rep)
    res = level_and_retime(e, rep)
    pk = OUT / "package"
    if pk.exists():
        shutil.rmtree(pk)
    shutil.copytree(C.PKG, pk, ignore=shutil.ignore_patterns("*.erp"))
    o = Erp(e.version); o.resources = res; o.write(pk / f"{C.CODE}.erp")
    (OUT / "fix_info.json").write_text(json.dumps(rep, indent=1, default=float))
    print(json.dumps({k: v for k, v in rep.items() if k not in ("retime", "reline")}, indent=1, default=float))
    print(len(rep["retime"]), "folders re-timed")


if __name__ == "__main__":
    main()
