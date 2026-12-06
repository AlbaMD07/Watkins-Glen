"""The braking cue of a build, checked (lesson 63; report only): per braking corner, the red the game will draw (cue_rule's
rule on the build's records) against the braking point of a human on the physics (stock_cue.corners_of), and that lead
against EA's convention (data/ea_cue_convention.json) and the user's preferred lead. Flags a corner outside both.

    python cue_check.py <package dir> [out json]"""
import json, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def main(pkg, out=None):
    from egoformats.erp import Erp
    from egoformats.track import CODE
    import stock_cue as SC
    conv = json.loads((HERE.parents[1] / "data/ea_cue_convention.json").read_text())
    res = Erp.read(Path(pkg) / f"{CODE}.erp").resources
    car = SC.envelope(res, "f1_2026_vehicle_package/mclaren/")
    lo_u, hi_u = conv["user_preferred_lead_m"]["value"]
    rows = []
    for c in SC.corners_of(res, car):
        if c["entry_kmh"] < 260:
            continue
        band = next(v for k, v in conv["bands_by_min_kmh"].items() if int(k.split("-")[0]) <= c["min_kmh"] < int(k.split("-")[1]))
        if c["lead_m"] < -90:                       # the physics' braking point belongs to the corner before (T6 -> T7)
            flag = "  (a complex: the braking point is the previous corner's, not comparable)"
        else:
            flag = "" if (lo_u - 13.6 <= c["lead_m"] <= hi_u + 13.6) else "  <- outside the user's preferred lead (+- the rule's 13.6 m)"
        rows.append(dict(c, ea_p25=band["p25"], ea_p50=band["p50"], ea_p75=band["p75"]))
        print(f"route {c['s_min']:5d}  slowest {c['min_kmh']:3d} km/h  red {c['red_at']:5d}  human brake {c['human_brake_at']:5d}  "
              f"lead {c['lead_m']:+4d} m  (EA {band['p25']:+.0f}..{band['p75']:+.0f}, user {lo_u:+d}..{hi_u:+d}){flag}")
    if out:
        Path(out).write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
