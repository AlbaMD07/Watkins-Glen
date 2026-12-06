"""How a community track's AI is built, against EA's own files (lesson 66: the user, 14 Nov: "audit Ryan's Kyalami and
learn how he did the racing line, AI difficulty, braking indicators"). Reads files only; copies nothing.

    python method_audit.py <out json> <name>=<track.erp>[@<slider times, comma-separated>] ...

Per track:
  records   the AI pace records (2026 McLaren): how far each record's speed shape differs from the median shape
            (EA ~4.5%: every condition is its own lap); the largest one-sample speed step (a spike the car can't make);
            corner / straight speed at grip 0.5..0.9 against grip 1 (EA Bahrain: corners 0.66, straights 0.92 at 0.5)
  slider    each ai_track_difficulties time against the record lap at that difficulty (ERS 0, efficiency 1.294,
            773 kg: EA's definition, Bahrain / Melbourne / Miami within -0.5..+0.8%)
  brakes    brake lines per corner and per km, gates per km, the range of the per-line braking and curvature
            modifiers (EA, 28 tracks: braking always 1.0, curvature 0.81-1.50)"""
import glob, json, os, sys
from collections import Counter
from pathlib import Path
import numpy as np

EA_LIB = os.environ.get("EA_LIB", str(Path(__file__).resolve().parents[3] / "third_party_private/ai/KMT_ai_library"))   # Watkins Glen: this repo's library
TEAM = "/f1_2026_vehicle_package/mclaren/"


def spline(res):
    from egoformats import bxml
    from kuwaitpkg import aigen as A
    doc = bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data())
    return doc, A.load_spline(doc)


def brakes(doc, sp, res):
    from egoformats import bxml
    mg = sp.main.gates; ix = {g: i for i, g in enumerate(mg)}
    cs = {x.get("id"): int(x.get("gate_id")) for x in doc.root.find("corner_start_lines").elements()}
    ce = {x.get("id"): int(x.get("gate_id")) for x in doc.root.find("corner_end_lines").elements()}
    C = [(ix[cs[k]], ix[ce[k]]) for k in cs if cs[k] in ix and ce.get(k) in ix]
    B = [ix[int(x.get("gate_id"))] for x in doc.root.find("brake_lines").elements("brake_line") if int(x.get("gate_id")) in ix]
    per = Counter(sum(1 for b in B if (s <= b <= e if s <= e else (b >= s or b <= e))) for s, e in C)
    mods = {"braking_modifiers": [], "curvature_modifiers": []}
    r = next((r for r in res if r.type == "AIBrakeSettings" and TEAM in r.name), None)
    if r is not None:
        for ts in bxml.parse(r.fragments[0].data()).root.elements():
            for bl in ts.elements("brake_line"):
                if int(bl.get("id")) >= 900:
                    continue
                for g in bl.elements():
                    mods.setdefault(g.name, []).extend(float(d.get("modifier")) for d in g.elements())
    L = sp.main.L
    return {"route_m": round(L), "gates_per_km": round(len(mg) / L * 1000, 1), "brake_lines": len(B),
            "brake_lines_per_km": round(len(B) / L * 1000, 2), "lines_per_corner": dict(sorted(per.items())),
            **{k: [round(min(v), 3), round(max(v), 3)] for k, v in mods.items() if v}}


def records(res, L):
    from kuwaitpkg import aigen as A
    r = next(r for r in res if r.type == "VPTimes" and TEAM in r.name)
    recs = A.vpt_parse(r.fragments[0].data())[0]["recs"]
    V = np.array([L / (len(q["t"]) - 1) / np.diff(q["t"]) * 3.6 for q in recs])
    R = V / np.median(V, 0); cv = np.std(R, 1) / np.mean(R, 1)
    step = np.abs(np.diff(V, axis=1)); step[:, :3] = 0; step[:, -3:] = 0      # lap ends excluded
    top = {}
    for q, v in zip(recs, V):
        h = q["head"]
        if h[4] == 1 and h[3] == 0 and round(h[2], 3) == 1.0 and abs(h[1] - 1) < 1e-3:
            top.setdefault(round(h[6], 2), v)
    g = {}
    if 1.0 in top:
        g1 = top[1.0]; slow = g1 < np.percentile(g1, 15); fast = g1 > np.percentile(g1, 85)
        g = {str(k): [round(float(np.mean(v[slow] / g1[slow])), 3), round(float(np.mean(v[fast] / g1[fast])), 3)]
             for k, v in sorted(top.items())}
    i, j = np.unravel_index(np.argmax(step), step.shape)
    return {"records": len(recs), "shape_cv_p50": round(float(np.median(cv)), 4),
            "max_step_kmh": round(float(step.max()), 1), "max_step_at_sample": int(j),
            "max_step_records": int((step.max(1) > 40).sum()), "grip_corner_straight": g}, recs


def slider(recs, times):
    lt = {}
    for q in recs:
        h = q["head"]
        if h[3] == 0 and abs(h[6] - 1) < 1e-3 and h[4] == 0 and round(h[5]) == 773 and abs(h[1] - 1.294) < 0.01:
            lt.setdefault(round(h[2], 3), []).append(float(q["t"][-1]))
    d = sorted(lt)
    steps = [x for x in d if x > 0][: len(times)]
    return [{"difficulty": s, "slider_s": t, "record_s": round(float(np.median(lt[s])), 2),
             "slider_over_record": round(t / float(np.median(lt[s])), 4)} for s, t in zip(steps, times)]


def main(out, *specs):
    from egoformats.erp import Erp
    rep = {"ea": {}, "tracks": {}}
    ea_lpc = Counter(); ea_mods = []
    for d in sorted(glob.glob(f"{EA_LIB}/*/")):
        n = Path(d).name
        try:
            res = Erp.read(f"{d}{n}_ai_common.erp").resources + Erp.read(f"{d}{n}_mclaren_2026.erp").resources
        except Exception:
            continue
        doc, sp = spline(res); b = brakes(doc, sp, res)
        ea_lpc.update({int(k): v for k, v in b["lines_per_corner"].items()}); ea_mods.append(b)
    rep["ea"] = {"tracks": len(ea_mods), "lines_per_corner": dict(sorted(ea_lpc.items())),
                 "gates_per_km": np.percentile([b["gates_per_km"] for b in ea_mods], [0, 50, 100]).round(1).tolist(),
                 "braking_modifiers": [min(b["braking_modifiers"][0] for b in ea_mods), max(b["braking_modifiers"][1] for b in ea_mods)],
                 "curvature_modifiers": [min(b["curvature_modifiers"][0] for b in ea_mods), max(b["curvature_modifiers"][1] for b in ea_mods)]}
    for spec in specs:
        name, rest = spec.split("=", 1)
        path, _, tm = rest.partition("@")
        res = Erp.read(path).resources
        doc, sp = spline(res)
        rr, recs = records(res, sp.main.L)
        t = {"brakes": brakes(doc, sp, res), "records": rr}
        if tm:
            t["slider"] = slider(recs, [float(x) for x in tm.split(",")])
        rep["tracks"][name] = t
    Path(out).write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
