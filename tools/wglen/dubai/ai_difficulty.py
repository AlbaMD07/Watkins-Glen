"""The AI's difficulty curve against EA's tracks (lesson 65; the user, 14 Nov: "on every other track I smoke the AI at
60; compare the difficulty curve with the stock tracks").

Per track (KMT's AI library: 28 EA tracks, the 2026 McLaren's records and AI line; and Dubai's package): the AI's planned
lap at each difficulty step (records: dry, grip 1, the McLaren's 773 kg, ERS mode ERS_MODE) divided by the physics lap
of the same car (EA's 2026 McLaren tables, straight mode on; stock_cue.envelope) on that track's own AI line. The ratio is
how far the AI drives under (> 1) or over (< 1) the car's physics at that difficulty: comparable across tracks.

    python ai_difficulty.py <ai library dir> <car package dir> <out json> [name=<package dir> ...]"""
import json, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ERS_MODE = 1
STEPS = (0.0, 0.28, 0.37, 0.48, 0.625, 0.78, 0.87, 1.0)


def curve(res, car):
    from egoformats import bxml
    from kuwaitpkg import aigen as A, reline as RL, corneratlas as CA
    sp = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data()))
    ln = CA.line_of(sp); s = ln["s"]; k = 1 / np.maximum(ln["R"], 1.0); ds = s[1] - s[0]
    vt = RL.qs_batch(k, np.full(len(s), ds), car, np.array([1.0]), np.array([car.v_max]))[0]
    t_phys = float(np.sum(ds / np.maximum(vt, 1.0)))
    r = next(r for r in res if r.type == "VPTimes" and "2026_vehicle_package/mclaren/" in r.name)
    lt = {}
    for rec in A.vpt_parse(r.fragments[0].data())[0]["recs"]:
        z, eff, diff, w, ers, mass, grip = rec["head"]
        if w == 0 and ers == ERS_MODE and abs(grip - 1) < 1e-3 and round(mass) == 773:
            lt.setdefault(round(diff, 3), []).append(float(rec["t"][-1]))
    return t_phys, {d: float(np.median(v)) for d, v in sorted(lt.items())}


def main(lib, car_pkg, out, *extra):
    from egoformats.erp import Erp
    from egoformats.track import CODE
    import stock_cue as SC
    car = SC.envelope(Erp.read(Path(car_pkg) / f"{CODE}.erp").resources, "f1_2026_vehicle_package/mclaren/")
    rep = {}
    for d in sorted(Path(lib).iterdir()):
        if d.is_dir():
            try:
                res = Erp.read(d / f"{d.name}_ai_common.erp").resources + Erp.read(d / f"{d.name}_mclaren_2026.erp").resources
                tp, lt = curve(res, car)
                rep[d.name] = {"phys_s": round(tp, 2), "lap_s": lt, "ratio": {k: round(v / tp, 4) for k, v in lt.items()}}
            except Exception as ex:
                rep[d.name] = {"error": str(ex)[:100]}
    for spec in extra:
        name, pkg = spec.split("=")
        tp, lt = curve(Erp.read(Path(pkg) / f"{CODE}.erp").resources, car)
        rep[name] = {"phys_s": round(tp, 2), "lap_s": lt, "ratio": {k: round(v / tp, 4) for k, v in lt.items()}}
    Path(out).write_text(json.dumps(rep, indent=1))
    names = [n for n in rep if "ratio" in rep[n]]
    ea = [n for n in names if not any(n == e.split("=")[0] for e in extra)]
    print("difficulty step  " + " ".join(f"{d:6.3f}" for d in STEPS))
    for q in (10, 50, 90):
        print(f"EA p{q:<2d} ({len(ea)} tracks) " + " ".join(f"{np.percentile([rep[n]['ratio'].get(d, np.nan) for n in ea], q):6.3f}" for d in STEPS))
    for n in names:
        if n not in ea:
            print(f"{n:22s} " + " ".join(f"{rep[n]['ratio'].get(d, float('nan')):6.3f}" for d in STEPS))
    for n in ("bahrain", "abu_dhabi", "jeddah", "losail"):
        if n in rep and "ratio" in rep[n]:
            print(f"{n:22s} " + " ".join(f"{rep[n]['ratio'].get(d, float('nan')):6.3f}" for d in STEPS))


if __name__ == "__main__":
    main(*sys.argv[1:])
