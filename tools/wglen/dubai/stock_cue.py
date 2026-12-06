"""Where EA's own tracks put the red, against the braking point a human needs (lesson 63).

cue_rule.py fitted the game's rule on the user's drives (red = the records' slowest point - the distance a car braking at
RULE_G needs from the records' approach speed to their slowest speed - RULE_LEAD_M). Applied here to every braking corner
of EA's tracks (KMT's AI library: each track's AI line and its 2026 McLaren records), it gives the red the game draws
there; the physics on the same line (EA's own car tables; braking at HUMAN_BRAKE of the table, a human's first 60 m) gives
where a human must start braking. Their difference, the lead (+ = red first), is EA's convention: Dubai's corners should
sit in its range.

    python stock_cue.py <ai library dir> <out json> [dubai=<package dir>]"""
import json, sys
from pathlib import Path
import numpy as np

RULE_G, RULE_LEAD_M = 3.8, 26.0          # cue_rule.py, held-out rms 13.6 m (cue_rule_excl.json)
HUMAN_BRAKE = 0.85                       # lapsim.py
MIN_DROP_KPH = 40.0
CLEAN_M = 15.0


def envelope(res, team):
    """kuwaitpkg.reline.car_envelope's pace car (straight mode on, overtake ERS: the 2026 car's 310+ km/h; the line car
    tops out at 288, which moved every braking point) for any team: KMT's reads the Ferrari's
    tables at its 783 kg; here the team's own mass (the one its tables carry)"""
    from kuwaitpkg import reline as RL
    def sets(typ):
        r = next(r for r in res if r.type == typ and team in r.name)
        return RL.to_jsonable(RL.Pkg.parse(r.fragments[0].data()).root)["sampleSetList"]   # reline._sets' body
    def pick(ss, **kw):
        return next(x for x in ss if all(x.get(k) == v for k, v in kw.items()))
    cs = sets("AICornering"); mass = next(x["mass"] for x in cs if x.get("grip") == "fp32 1")
    c = pick(cs, weather_tyre="stri Dry", grip="fp32 1", mass=mass)
    R, vc = RL._f(c["distanceList"]), RL._f(c["speedList"])
    keep = vc < vc.max() - 0.5
    vg = np.linspace(5.0, 100.0, 96)
    lat = np.interp(vg, vc[keep], vc[keep] ** 2 / R[keep])
    b = pick(sets("AIBraking"), weather_tyre="stri Dry", grip="fp32 1", mass=mass, radius="fp32 0", brakelimit="fp32 1")
    vb, tb = RL._f(b["speedList"]), RL._f(b["timeList"])
    brk = np.interp(vg, ((vb[1:] + vb[:-1]) / 2)[::-1], (-np.diff(vb) / np.diff(tb))[::-1])
    a = pick(sets("AIAcceleration"), weather_tyre="stri Dry", x_mode="stri active", ers_mode="stri overtake", grip="fp32 1",
             mass=mass, fuel_map="stri standard", engine_efficiency="fp32 1")
    va, ta = RL._f(a["speedList"]), RL._f(a["timeList"])
    acc = np.maximum(np.interp(vg, (va[1:] + va[:-1]) / 2, np.diff(va) / np.diff(ta), right=0.0), 0.0)
    return RL.GGV(vg, lat, acc, brk, float(va.max()))


def corners_of(res, car, team="mclaren"):
    from egoformats import bxml
    from kuwaitpkg import aigen as A, reline as RL, corneratlas as CA
    import vporigin
    sp = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data()))
    L = sp.main.L; O = vporigin.origin(res)
    ln = CA.line_of(sp); s = ln["s"]; k = 1 / np.maximum(ln["R"], 1.0); ds = s[1] - s[0]
    vh = RL.qs_batch(k, np.full(len(s), ds), RL.GGV(car.v, car.lat, car.acc, car.brk * HUMAN_BRAKE, car.v_max),
                     np.array([1.0]), np.array([car.v_max]))[0] * 3.6
    vt = RL.qs_batch(k, np.full(len(s), ds), car, np.array([1.0]), np.array([car.v_max]))[0] * 3.6
    rv = []
    r = next(r for r in res if r.type == "VPTimes" and f"2026_vehicle_package/{team}/" in r.name)
    for rec in A.vpt_parse(r.fragments[0].data())[0]["recs"]:
        t = rec["t"]; dsr = L / (len(t) - 1); v = dsr / np.maximum(np.diff(t), 1e-4) * 3.6
        x = (np.arange(len(v)) + .5) * dsr
        rv.append(np.interp(s, (x + O) % L, v, period=L))
    rec = np.median(rv, 0)
    out = []
    n = len(s)
    for i in range(1, n - 1):                            # braking corners: minima of the table physics
        if not (vt[i] <= vt[i - 1] and vt[i] < vt[i + 1]):
            continue
        j = i
        while vt[(j - 1) % n] >= vt[j % n] and (i - j) * ds < 800:
            j -= 1
        if vt[j % n] - vt[i] < MIN_DROP_KPH:
            continue
        ih = i                                           # the human trace's own minimum near it, and its braking point
        w = np.arange(i - int(60 / ds), i + int(60 / ds)) % n
        ih = w[np.argmin(vh[w])]
        jb = ih
        while vh[(jb - 1) % n] >= vh[jb % n] and (ih - jb) * ds < 800:
            jb -= 1
        wr = np.arange(i - int(120 / ds), i + int(60 / ds)) % n
        im = wr[np.argmin(rec[wr])]
        wp = np.arange(im - int(500 / ds), im + 1) % n
        vent, vmin = rec[wp].max() / 3.6, rec[im] / 3.6
        red = s[im] - (vent ** 2 - vmin ** 2) / (2 * RULE_G * 9.81) - RULE_LEAD_M
        lead = (s[jb % n] - red + L / 2) % L - L / 2
        out.append(dict(s_min=round(float(s[i])), entry_kmh=round(float(vh[jb % n])), min_kmh=round(float(vh[ih])),
                        rec_min_kmh=round(float(rec[im])), rec_min_minus_phys_m=round(float((s[im] - s[ih] + L / 2) % L - L / 2)),
                        human_brake_at=round(float(s[jb % n])), red_at=round(float(red) % L), lead_m=round(float(lead))))
    return out


def main(lib, out, *extra):
    from egoformats.erp import Erp
    rep = {"rule": {"g": RULE_G, "lead_m": RULE_LEAD_M}, "tracks": {}}
    # the car: the 2026 McLaren's tables (EA's, as Dubai's package carries them; the library keeps only each track's
    # line, cornering table and records): one car for every track
    from egoformats.track import CODE
    car_pkg = next(e.split("=")[1] for e in extra)
    car = envelope(Erp.read(Path(car_pkg) / f"{CODE}.erp").resources, "f1_2026_vehicle_package/mclaren/")
    for d in sorted(Path(lib).iterdir()):
        if not d.is_dir():
            continue
        try:
            res = Erp.read(d / f"{d.name}_ai_common.erp").resources + Erp.read(d / f"{d.name}_mclaren_2026.erp").resources
            rep["tracks"][d.name] = corners_of(res, car)
        except Exception as ex:
            rep["tracks"][d.name] = {"error": str(ex)[:120]}
    for spec in extra:
        name, pkg = spec.split("=")
        from egoformats.track import CODE
        rep["tracks"][name] = corners_of(Erp.read(Path(pkg) / f"{CODE}.erp").resources, car)
    # clean corners: EA's records bottom out within CLEAN_M of the physics (EA's own convention, origin_test): in a
    # complex the slowest record point can belong to the next corner
    ea = [c for t, cs in rep["tracks"].items() if isinstance(cs, list) and not any(t == e.split("=")[0] for e in extra)
          for c in cs if abs(c["rec_min_minus_phys_m"]) <= CLEAN_M]
    leads = np.array([c["lead_m"] for c in ea]); ent = np.array([c["entry_kmh"] for c in ea])
    rep["ea"] = {"corners": len(ea), "lead_p10_p50_p90": np.percentile(leads, [10, 50, 90]).round(1).tolist()}
    for lo, hi in ((0, 200), (200, 260), (260, 400)):
        m = (ent >= lo) & (ent < hi)
        if m.any():
            rep["ea"][f"entry_{lo}_{hi}"] = dict(n=int(m.sum()), lead_p10_p50_p90=np.percentile(leads[m], [10, 50, 90]).round(1).tolist())
    Path(out).write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep["ea"], indent=1))
    for spec in extra:
        name = spec.split("=")[0]
        for c in rep["tracks"][name]:
            print(name, c)


if __name__ == "__main__":
    main(*sys.argv[1:])
