"""Aragón, action plan step 4: is every team's AI car model EA's?  Compares the seven table types (acceleration,
braking, cornering, cruising, throttle, VP chars, ERS boost) of every per-team AI folder in the package, byte for
byte (fragment data), with Bahrain's EA files (the user's tracks/bahrain, third_party_private/game).

    python car_model.py <package .erp> <out.json> [--fix <out .erp>]

--fix replaces any table that differs with EA's (the ea_acceleration step of Sochi/Sepang); none should differ:
route6 copies the vehicle tables from Bahrain unchanged (aigen: "Vehicle models, not track-dependent (copied)").
ERSBoost is EA's car data plus two track-bound lists (corner_id, coast_dist: Bahrain's corner ids), which KMT's
route7 empties (H7a, the Time Trial crash fix; stock-valid form).  It is compared with EA's after that same edit."""
import collections, json, sys
from pathlib import Path
from egoformats.erp import Erp
from kuwaitpkg import aigen as A

ROOT = Path(__file__).resolve().parents[3]
BAH = ROOT / "third_party_private/game/2025_asset_groups/environment_package/tracks/bahrain/ai"
EA_TYPES = ("AIAcceleration", "AIBraking", "AICornering", "AICruising", "AIThrottle", "AIVPChar", "ERSBoost")


def ea_tables():
    from kuwaitpkg import route7 as R7
    src = {}
    for f in sorted(BAH.rglob("*.erp")):
        for r in Erp.read(f).resources:
            if r.type in EA_TYPES and "/ai/" in r.name:
                if r.type == "ERSBoost":
                    r = R7.fix_ersboost(r)[0]
                src[r.type, r.name.split("/ai/")[1]] = [x.data() for x in r.fragments]
    return src


def main():
    pkg, out = Path(sys.argv[1]), Path(sys.argv[2])
    fix = Path(sys.argv[sys.argv.index("--fix") + 1]) if "--fix" in sys.argv else None
    src = ea_tables()
    e = Erp.read(pkg)
    rep = {"same": collections.Counter(), "differ": [], "no_ea_source": []}
    for i, r in enumerate(e.resources):
        if r.type not in EA_TYPES or "/ai/" not in r.name:
            continue
        k = (r.type, r.name.split("/ai/")[1])
        if k not in src:
            rep["no_ea_source"].append(k[1] + " " + k[0]); continue
        if [x.data() for x in r.fragments] == src[k]:
            rep["same"][r.type] += 1
        else:
            rep["differ"].append(k[1] + " " + k[0])
            if fix:
                e.resources[i] = A.replace_data(r, src[k])
    rep["verdict"] = "EA's car model, all seven types" if not rep["differ"] else f"{len(rep['differ'])} tables not EA's"
    out.write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: v for k, v in rep.items()}, indent=1)[:3000])
    if fix and rep["differ"]:
        e.write(fix)


if __name__ == "__main__":
    main()
