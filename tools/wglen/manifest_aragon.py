"""Watkins Glen's own manifest (Road America's tool, from Aragón's): the KMT chain's route3 writes KMT's (name, length,
corners, coordinates, fuel, laps, daylight, weather, ERS points).  This rewrites every track-specific value.

    python tools/wglen/manifest_aragon.py <pkg dir> [gamedata]

Values and their sources:
  name, author, length 5,472 m (IMSA's 3.4 mi), 11 corners, 42.340 N 76.943 W   track.json, package.json (his geotags)
  pitMirrored False       the user's database: True exactly where the pit lane is on the driver's left; Watkins Glen's
                          is on the right (as Bahrain, Abu Dhabi, Mexico, Silverstone, Monza)
  laps                    F1 race: at most 305 km (the user, 6 Dec): 55 (301.0 km); F1 sprint fewest over 100 km (19);
                          F2 feature over 170 km (32), sprint over 120 km (22)
  fuel per lap            KMT's per-dataset values x 5,472 / 5,609 (fuel per km kept)
  overtake (ERS)          EA's rule: detection 3 m before the apex of the corner onto the main straight (official T11 =
                          trackgen T16; the main straight 771 m to T1, the longest: the back straight is 755 m), activation
                          107 m after; fractions of the geometry lap
  daylight, weather       Watkins Glen, New York, a summer race (late June, EDT): sunrise ~05:33, sunset ~20:52;
                          changeable, afternoon thunderstorms: clear 0.40, cloudy 0.32, overcast 0.14, light rain 0.10,
                          heavy 0.04, 13-27 C at ~484 m (stock references: Montreal 05,00-19,15 14-24 C)
  pressure                exp(-484 / 8,434) = 0.944 (EA's own fit of altitude; career/aragon_values.py)
  names                   EGO: the stock key lng_track_usa_country_title (the Swofty addon repoints them at its own strings)
  downforce / wear / type low / Medium / HighTopSpeed: downforce and type as EA's Montreal and Austria (two ~760 m
                          straights, heavy stops into slow corners, the fast Esses); the wear label stays Road America's
                          Medium: the wear itself is Bahrain's tables per km (career/aragon_values.py), not a measured
                          Watkins Glen value
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME_KEY = "lng_track_usa_country_title"   # EA's own key ("United States": Miami, Austin, Las Vegas rows)
NAME_FIELDS = ["title", "circuit", "country_name", "city_name", "city_name_short", "gp_long_name",
               "gp_long_name_multiline", "gp_long_name_multiline_previous", "gp_short_name", "acronym_name"]
OFFICIAL_M = 5472.0
KMT_M = 5609.0
OVERTAKE_CORNER = "T16"


def laps(km: float) -> int:
    return math.floor(km * 1000 / OFFICIAL_M) + 1


def race_laps(km: float = 305.0) -> int:
    """The F1 race at most 305 km (the user, 6 Dec): 55 laps, 301.0 km (EA's 'fewest over' gives 56, 306.4)."""
    return math.floor(km * 1000 / OFFICIAL_M)


def main(argv) -> int:
    pk = Path(argv[1])
    gd = Path(argv[2]) if len(argv) > 2 else ROOT / "work/wg_v1/gamedata"
    tj = json.loads((ROOT / "tracks/watkins_glen/track.json").read_text())
    m = json.loads((pk / "manifest.json").read_text())
    a = m["activation"]
    m["track_name"] = tj["name"].replace("ó", "o")
    m["author_name"] = "Watkins Glen F1 mod (private; scenery by LilSki, personal use)"
    T = {
        "length_metres": "5472", "numberOfCorners": "11", "latitude": "42.34000", "longitude": "-76.94300",
        "allow_night_start": "False", "has_radiance_bake": "False", "pitMirrored": "False",
        "barometricReferencePressure": f"{math.exp(-484 / 8434):.3f}", "downForceLevel": "low",
        "performance_type": "HighTopSpeed", "tyre_wear": "Medium",
        "Daylight_0.start": "05,30", "Daylight_0.end": "20,45",
        "Weather_0.clear": "0.40", "Weather_0.cloudy": "0.32", "Weather_0.overcast": "0.14",
        "Weather_0.light_rain": "0.10", "Weather_0.heavy_rain": "0.04",
        "Weather_0.temperature_min": "13", "Weather_0.temperature_max": "27",
    }
    k = OFFICIAL_M / KMT_M
    seen = set()
    for o in a["track_overrides"]:
        if o["path"] in T:
            o["value"] = T[o["path"]]
            seen.add(o["path"])
        elif o["path"] == "fuel_burn_per_lap":
            o["value"] = f"{float(o['value']) * k:.2f}"
        elif o["path"] in NAME_FIELDS:
            o["value"] = "" if o["path"] == "acronym_name" else NAME_KEY
            seen.add(o["path"])
    a["track_overrides"] += [{"path": p, "value": v} for p, v in T.items() if p not in seen]
    a["track_overrides"] += [{"path": f, "value": "" if f == "acronym_name" else NAME_KEY}
                             for f in NAME_FIELDS if f not in seen]
    f1, f1s, f2f, f2s = race_laps(305), laps(100), laps(170), laps(120)
    have_names = set()
    for o in a.get("overrides", []):
        p, ds = o["path"], o.get("datasets") or []
        if p.endswith("number_of_laps"):
            if any(d.startswith("f2") for d in ds):
                o["value"] = f"{f2f}, {f2s}, {f2s}" if ds == ["f2"] else f"{f2s}, {f2f}, 0"
            elif any(d.startswith("sprint") for d in ds):
                o["value"] = f"{f1s}, {f1}, {f1}"
            else:
                o["value"] = f"{f1}, {f1}, {f1}"
        elif p.endswith("fuel_burn_per_lap"):
            o["value"] = f"{float(o['value']) * k:.2f}"
        elif p.startswith("TrackNameData_0."):
            have_names.add(p)
    for f in NAME_FIELDS:
        p = f"TrackNameData_0.{f}"
        if p not in have_names:
            a.setdefault("overrides", []).append({"path": p, "value": "" if f == "acronym_name" else NAME_KEY})
    # overtake points by EA's rule
    rows = list(csv.DictReader(open(gd / "centerline.csv", newline="")))
    L = float(json.loads((gd / "track_data.json").read_text())["length_m"])
    corners = list(csv.DictReader(open(gd / "corners.csv", newline="")))
    ap = [float(c["apex_s"]) for c in corners]
    gaps = [((ap[(i + 1) % len(ap)] - ap[i]) % L, i) for i in range(len(ap))]
    _, i = max(gaps)                                   # the corner onto the longest straight
    # Watkins Glen: trackgen's corners include the pit-entry kinks (T17, T18), which split the main straight's gap: the
    # corner onto it is named instead (official T11 = trackgen T16; the main straight 771 m, the back straight 755 m)
    i = next(j for j, c in enumerate(corners) if c["label"] == OVERTAKE_CORNER)
    det = (ap[i] - 3.0) % L
    act = (det + 107.0) % L
    m["ers"] = {"OverrideDetectionLapProgress": round(det / L, 4), "OverrideActivationLapProgress": round(act / L, 4)}
    (pk / "manifest.json").write_text(json.dumps(m, indent=1) + "\n")
    print(json.dumps({"track_name": m["track_name"], "laps": {"f1": f1, "f1_sprint": f1s, "f2_feature": f2f,
                      "f2_sprint": f2s}, "overtake_corner": corners[i]["label"], "detection_s": round(det, 1),
                      "activation_s": round(act, 1), "ers": m["ers"], "fuel_scale": round(k, 4)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
