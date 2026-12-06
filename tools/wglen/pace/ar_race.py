"""Aragón: make it race like a stock track (Sochi's race_build.py, adapted), on $PACE_WORK/build/package/watkins.erp.

  Road America: the overtake point at official T14 (trackgen T15, 5,757 m) onto the main straight.  Aragón's text:
  1 markup (Sochi's soc_markup.rebuild): straight-mode and DRS zones end in their braking zone (aerozones.zone_ends:
    a real drop of >= 25 km/h); Partial twins; the 2026 overtake points by EA's rule: detection at the apex of the
    slow corner onto the longest straight - 3 m, activation + 107 m.  Aragón (the user's decision, 7 Nov): the apex
    of trackgen T12 = official T15 (3,392 m), the 90-degree left onto the 1.2 km back straight; the AI's slowest point
    there is taken (as Sochi's T15).
  2 the pit limiter covers every pit box (+30 m)
  3 sound: a pass-by zone per corner, fence whooshes where the collision's walls run within 10 m of the asphalt edge
  4 pit lane (pitpace): every pit block driven along the pit route, 80 km/h through the limiter; KMT's "no speeding
    up before the 910 line" only when a pit-entry gate turns more than 25 degrees (the kink rule)
  5 tyre wear: per km against the neighbours (wearblend) and all stock tracks; the wet scaled only when it is off the
    neighbours' blend by more than 10% (as Sochi)
  6 car packages and the difficulty slider (Sochi's pkgpace.build): pkgratio.json and stockdb.json from $PACE_WORK
    (sepang/dbdump.py and pkgratio.py on the user's database)
Records are read as EA lays them out (vporigin.install: from the timing line).
Writes $PACE_WORK/race/package/watkins.erp and $PACE_WORK/race_build.json."""
import json, shutil, struct, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ar_common as C
SOCHI = C.KMT / "tools/audit/community/sochi"
sys.path.insert(0, str(SOCHI))
from egoformats.erp import Erp
from egoformats import bxml
from kuwaitpkg import aigen as A, route6 as R6, pitpace as PP, tyrewear as TW, reline as RL, aicalib as AC
from kuwaitpkg.pkgfmt import Pkg
from kuwaitpkg.assemble import pkg_bytes_fresh

# Aragón's track-space splines are named maintrack / pit_1, as Sochi's: the aliases race_build's helpers expect
_tk = A.ts_knots


def _ts_knots(doc):
    k = _tk(doc)
    if "maintrack" in k:
        k.setdefault("main", k["maintrack"]); k.setdefault("main_1", k["maintrack"])
    if "pit_1" in k:
        k.setdefault("pit", k["pit_1"])
    return k
A.ts_knots = _ts_knots

import race_build as RB            # Sochi's: pit_limiter, sound, wet_wear, corners (generic; W replaced below)
import soc_markup as SM
import pkgpace as PKP
RB.W = C.WORK                      # sound(): trn_orig.bin and gamedata_asph/centerline.csv from Aragón's work folder
W = C.WORK
OVT_CENTRE_S = 5756.83             # Road America: official T14 = trackgen T15 apex (corners_official.csv), the slow
                                   # right onto the main straight (1,224 m to T1: the longest; the back straight 1,084 m)


def route_s_of_centreline(sp, s_c):
    """Route s (from gate 0) of the centreline point at s_c (trackgen's centreline, gamedata)."""
    import csv
    cl = list(csv.DictReader(open(C.GAMEDATA / "centerline.csv")))
    S = np.array([float(r["s_m"]) for r in cl])
    i = int(np.argmin(abs(S - s_c)))
    p = np.array([float(cl[i]["x"]), float(cl[i]["y"])])                      # plan (x, -z)
    P = np.array([sp.pos[g][[0, 2]] * [1, -1] for g in sp.main.gates])
    cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1))][:-1]
    return RL._project(P, cum, p)[0]


def wear(res, rep):
    """Tyre wear per km by compound (McLaren 2026, first mass and difficulty, 0.1 of wear): Aragón against the
    neighbours' blend (1/d) and the spread of all stock tracks."""
    f = lambda v: struct.unpack("<f", v.value)[0]                              # noqa: E731

    def per_km(tw, L):
        p = Pkg.parse(tw.fragments[0].data()); out = {}
        for t in p.root.get("tyre_list").items:
            c = t.get("compound").value; c = c.decode() if isinstance(c, (bytes, bytearray)) else str(c)
            e = t.get("mass_list").items[0].get("difficulty_list_").items[0].get("startingWears_list").items
            out[c] = 0.1 / f(e[1].get("startingProgress")) / (L / 1000)
        return out
    rows = {}
    for d in C.stock_tracks():
        com = Erp.read(d / f"{d.name}_ai_common.erp"); mc = Erp.read(d / f"{d.name}_mclaren_2026.erp")
        L = C.ai_res(com.resources).main.L
        rows[d.name] = per_km(next(r for r in mc.resources if r.type == "TyreWearData"), L)
    ours = per_km(next(r for r in res if r.type == "TyreWearData" and "/f1_2026_vehicle_package/mclaren/" in r.name), C.ai_res(res).main.L)
    nb = json.loads((W / "neighbours.json").read_text())
    w = {t: 1 / d for t, d in nb.items()}
    out = {"per_km": {"aragon": ours}, "blend": {}, "ratio_to_blend": {}, "stock_range": {}, "inside_stock_range": {}}
    for c, v in ours.items():
        have = [(rows[t][c], w[t]) for t in nb if c in rows.get(t, {})]
        allv = [rows[t][c] for t in rows if c in rows[t]]
        if not have:
            continue
        b = sum(x * k for x, k in have) / sum(k for _, k in have)
        out["blend"][c] = round(b, 5); out["ratio_to_blend"][c] = round(v / b, 3)
        out["stock_range"][c] = [round(min(allv), 5), round(float(np.median(allv)), 5), round(max(allv), 5)]
        out["inside_stock_range"][c] = bool(min(allv) <= v <= max(allv))
        out["per_km"]["aragon"][c] = round(v, 5)
    r = out["ratio_to_blend"].get("Wet")
    out["wet_scale"] = round(1 / r, 3) if r and abs(r - 1) > 0.10 else None
    (W / "wear_blend.json").write_text(json.dumps(out, indent=1))
    rep["tyre_wear"] = {k: out[k] for k in ("ratio_to_blend", "inside_stock_range", "wet_scale")}
    if out["wet_scale"]:
        RB.WET_SCALE = out["wet_scale"]
        res = RB.wet_wear(res, rep)
    return res


def main():
    src = W / "build/package/watkins.erp"
    e = Erp.read(src)
    res = list(e.resources)
    rep = {}
    import vporigin
    rep["vp_origin_m"] = round(vporigin.install(res), 1)
    cs, L = RB.corners(res)
    rep["corners"] = [(round(s), k) for s, k in cs]
    sp = C.ai_res(res)
    r15 = route_s_of_centreline(sp, OVT_CENTRE_S)
    apex = min(cs, key=lambda c: min(abs(c[0] - r15), L - abs(c[0] - r15)))[0]
    rep["overtake_corner"] = {"official": "T15", "trackgen": "T12", "route_s_centreline_apex": round(r15, 1),
                              "route_s_ai_slowest": round(apex, 1)}
    res, rep["markup"], (det, act) = SM.rebuild(res, ovt_apex_s=apex)
    res = RB.pit_limiter(res, rep)
    res = RB.sound(res, cs, rep)
    _sc = A.sample_counts
    n_pit = len(A.vpt_parse(next(r for r in res if r.type == "VPTimes" and r.name.startswith(R6.AI_PREF)).fragments[0].data())[1]["recs"][0]["t"])
    A.sample_counts = lambda sp_, kn: (_sc(sp_, kn)[0], n_pit)
    base = list(res)
    res, prep = PP.rebuild(base)
    if not prep["910"]["kinks_deg"]:          # no pit-entry kink (> 25 deg a gate): the AI may speed up on the entry road
        _drive = PP.drive
        PP.drive = lambda k, ds, car, cap, v0, v1, entry: _drive(k, ds, car, cap, v0, v1, 0)
        res, prep = PP.rebuild(base)
        PP.drive = _drive
        prep["kink_rule"] = "no kink: no speed-up limit"
    else:
        prep["kink_rule"] = f"kink {prep['910']['kinks_deg']}: no speeding up before the 910 line"
    A.sample_counts = _sc
    t = prep.pop("teams")
    prep["pit_s_old_new_median"] = [float(np.median([v["pit_s_old_new"][0] for v in t.values()])), float(np.median([v["pit_s_old_new"][1] for v in t.values()]))]
    prep["entry_peak_kph_old_new_max"] = [max(v["entry_peak_kph_old_new"][0] for v in t.values()), max(v["entry_peak_kph_old_new"][1] for v in t.values())]
    prep["limiter_zone_kph"] = [min(v["limiter_zone_kph"][0] for v in t.values()), max(v["limiter_zone_kph"][1] for v in t.values())]
    rep["pitpace"] = prep
    if (W / "teambalance.json").exists():
        tb = json.loads((W / "teambalance.json").read_text())
        rep["teambalance"] = {"weights": tb.get("weights"), "gap_after_pct": {k: v["gap_after_pct"] for k, v in tb.get("teams", {}).items()}}
    res = wear(res, rep)
    res = PKP.build(res, json.loads((W / "pkgratio.json").read_text()), W / "stockdb.json", rep)
    out = W / "race/package"
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(W / "build/package", out, ignore=shutil.ignore_patterns("*.erp"))
    o = Erp(e.version); o.resources = res; o.write(out / f"{C.CODE}.erp")
    rep["ers_override"] = {"OverrideDetectionLapProgress": round(det, 4), "OverrideActivationLapProgress": round(act, 4)}
    (W / "race_build.json").write_text(json.dumps(rep, indent=1, default=float))
    print(json.dumps({k: v for k, v in rep.items() if k not in ("teambalance", "package_pace")}, indent=1, default=float)[:8000])


if __name__ == "__main__":
    main()
