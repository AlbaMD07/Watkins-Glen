"""Watkins Glen's database and career values, judged against EA's data, as data files for both install routes.

    . tools/wglen/env.sh && $PY tools/wglen/career/aragon_values.py <db copy> <out dir> \
        [--fuel work/data/fuel_ratio.json] [--specialist work/data/specialist.json] [--pitloss work/data/pitloss.json]

(Aragón's tool, adapted: the file name is kept so build_all.sh and apply_manifest.py read it unchanged.)  Reads (never
writes) a copy of the user's gamedatabases.2025.bin, tracks/watkins_glen/track.json, tracks/watkins_glen/package.json
and trackgen's gamedata, and writes into <out dir>:

  manifest_aragon.json   the package manifest's activation values (Swofty's track.add clones the copy slot's rows,
                         then these set Watkins Glen's own); applied by tools/wglen/career/apply_manifest.py
  career.json            the career tables' values (Swofty db.set via tools/wglen/make_swofty.py)
  values.json            every value with its source (for the report)

The ship code watkins_glen is new (the user, 6 Dec 2026): it has no row in the database, so every row is cloned from
the copy slot (Bahrain) and every inherited value is either set here from Watkins Glen's own data or kept with a reason:

  laps          each Bahrain lap count is a race distance class (F1 305 km, sprint 100 km, F2 feature 170 km, F2 sprint
                120 km).  EA's rule is the smallest count over the class; the F1 race is capped at 305 km instead (the
                user, 6 Dec: "max race distance is 305 km as in real life"), so 55 laps (301.0 km), the others the
                smallest count over: 19 / 32 / 22
  fuel burn     Bahrain's per dataset x kuwaitpkg.fuel's ratio on Watkins Glen's AI spline, at most EA's highest burn
                per km in that dataset (Aragón lesson 8); F1 race loads at most 110 kg
  fuel loads    TrackFuelSettings: Bahrain's x ratio x (our laps / Bahrain's for the race share)
  sessions      Bahrain's are evening/night; Watkins Glen has no floodlights (allow_night_start False).  Montreal's
                (EA's North American summer daytime) per dataset, else its parent's
  Track row     length 5,472 (official), 11 corners, clockwise, Watkins Glen's coordinates, United States, no night
                start, fuel burn, own daylight (late June, 42.3 N, Eastern time), Montreal's career-hub times, own
                weather (Finger Lakes summer), barometric pressure from the altitude (~484 m)
  specialist    work/data/specialist.json (tools/wglen/career/specialist_estimate.py)
  tyre wear     the three scale tables: Bahrain's x 5,412 / lap (tyre life as a distance); lap = trackgen's geometry
  pit loss      pitStopTime_Dry/Wet: Bahrain's + (Watkins Glen's drive-through loss - Bahrain's), work/data/pitloss.json;
                LilSki's pit lane is long (641 m from leaving the race road to the merge, 599 m at the limiter)
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "vendor/kuwait-f1-mod/tools/egoformats"))
from egoformats.gamedb import GameDb, fnv1a64  # noqa: E402

FROM = "bahrain"
NA_SESSIONS = "montreal"         # EA's North American summer daytime weekend
TRACK = json.loads((ROOT / "tracks/watkins_glen/track.json").read_text())
PKG = json.loads((ROOT / "tracks/watkins_glen/package.json").read_text())
GD = ROOT / "work/wg_v1/gamedata"
L_OFFICIAL = float(PKG["official_length_m"])                      # 5,472 (IMSA's 3.4 mi)
L_GEOM = float(json.loads((GD / "track_data.json").read_text())["length_m"])   # Watkins Glen: 5,470.1 (lesson 4)
L_FROM = 5412.0
DIST_CLASSES_KM = (305.0, 100.0, 170.0, 120.0)
RACE_CAP_KM = 305.0
ALTITUDE_M = float(PKG["altitude_m"])   # Watkins Glen ~484 m: exp(-h / 8,434 m), EA's own fit
# community or dormant rows in the user's database: not EA's own data, left out of every stock spread
NOT_EA = {"melbourne24", "imola_prototype", "imola24", "bahrain24", "portimao", "sochi", "delhi", "hockenheim", "road_america",
          "autopolis", "nurburgring", "kuwaitc", "sokol", "hanoi", "bahrain_pad", "texas_nat", "watkins_glen"}
F1_FUEL_CAP_KG = 110.0        # FIA's race fuel limit (2025 rules); EA's own F1 loads stop at 110.0 (9 tracks)
WEAR_TABLES = {"tyre_wear_scale_e1ca72": "e1ca7240ea1ade8e", "tyre_wear_scale_070c09": "070c098aeb9a8c43",
               "tyre_wear_scale_2d566a": "2d566ae4329c1cb5"}
WEAR_FIELDS = ("Harder", "Intermediate", "Medium", "Softer", "Wet")
SESSION_FIELDS = ("p1_start_time", "p2_start_time", "p3_start_time", "q_start_time", "race_start_time",
                  "race2_start_time", "race3_start_time", "ss_start_time")
FUEL_FIELDS = (["Qualifying.full", "Qualifying.one_shot", "Qualifying.short"]
               + [f"RaceFuelSettings_0.laps_{n}" for n in (2, 3, 5, 9, 10, 15, 20)]
               + [f"RaceFuelSettings_0.percent_{p}" for p in (25, 35, 50, 100)])


def laps_for(n_from: int) -> int:
    if n_from == 0:
        return 0
    d = n_from * L_FROM / 1000
    km = min(DIST_CLASSES_KM, key=lambda c: abs(c - d))
    assert math.floor(km * 1000 / L_FROM) + 1 == n_from, (n_from, km)      # Bahrain's own count obeys the rule
    if km == RACE_CAP_KM:
        return math.floor(km * 1000 / L_OFFICIAL)          # the user's cap: at most 305 km (55 x 5.472 = 301.0)
    return math.floor(km * 1000 / L_OFFICIAL) + 1


def laps_str(v: str) -> str:
    """'57, 57, 57' -> '58, 58, 58', keeping EA's own spacing."""
    out, i = [], 0
    for part in v.split(","):
        lead = part[: len(part) - len(part.lstrip())]
        out.append(lead + str(laps_for(int(part.strip()))))
    return ",".join(out)


class Db:
    def __init__(self, path):
        self.g = GameDb.read(path)

    def datasets(self):
        g = self.g
        return {g.get(f"track_data.game_setup.TrackDataSet_{i}._metadata_"): f"track_data.game_setup.TrackDataSet_{i}"
                for i in range(g.count("track_data.game_setup", "TrackDataSet"))}

    def td_row(self, ds_path, code):
        for r in self.g.rows(ds_path, "TrackData"):
            if self.g.get(r + ".track") == code or self.g.get(r + "._metadata_") == code:
                return r
        return None

    def table_row(self, base_hex, code):
        base = int(base_hex, 16)
        for n in range(2000):
            rk = fnv1a64(str(n), base)
            i = self.g.index.get(fnv1a64("._metadata_", rk))
            if i is not None and self.g.records[i].value == code:
                return rk
        return None

    def field(self, rk, f):
        i = self.g.index.get(fnv1a64("." + f, rk))
        return None if i is None else self.g.records[i].value


def main(argv) -> int:
    args = [a for a in argv if not a.startswith("--")]
    opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith("--")}
    for a in opt.values():
        args.remove(a)
    db, out = Db(args[0]), Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    fuel = json.loads(Path(opt.get("fuel", ROOT / "work/data/fuel_ratio.json")).read_text())
    spec = json.loads(Path(opt.get("specialist", ROOT / "work/data/specialist.json")).read_text())
    pit = json.loads(Path(opt.get("pitloss", ROOT / "work/data/pitloss.json")).read_text())
    k = float(fuel["ratio"])
    src = {}
    g = db.g
    trow = g.find_row("tracks", "Track", FROM)
    crow = g.find_row("tracks", "Track", NA_SESSIONS)

    def T(f):
        return g.get(f"{trow}.{f}")

    # ---------------------------------------------------------------- Track row
    to = []

    def track(path, value, source):
        to.append({"path": path, "value": str(value)})
        src[f"Track.{path}"] = {"value": str(value), "bahrain": T(path), "source": source}

    track("length_metres", int(L_OFFICIAL), f"official length 5.472 km (3.4 mi, IMSA); trackgen geometry {L_GEOM:,.1f} m")
    track("numberOfCorners", int(PKG["corner_count"]), "official 11 turns (tracks/watkins_glen/corners_official.csv)")
    track("direction", "lng_direction_cw", "clockwise (trackgen; kuwaitpkg schema direction_values)")
    track("latitude", f"{PKG['latitude']:.5f}", "Watkins Glen International, New York: 42 20' 25\" N (LilSki's geotags)")
    track("longitude", f"{PKG['longitude']:.5f}", "76 56' 36\" W")
    track("nationality", PKG["nationality"], "entrants.nationality row 'usa' (EA's Austin, Miami)")
    track("allow_night_start", "False", "no floodlights (Bahrain True)")
    pole_lat = float(next(r for r in csv.DictReader(open(GD / "grid_slots.csv")) if r["slot"] == "1")["lateral_m"])
    track("PoleOnRight", str(pole_lat < 0),
          f"grid_slots.csv slot 1 lateral {pole_lat:+.1f} m (+ = left of travel), lap.py's rule")
    f1_from = float(T("fuel_burn_per_lap"))
    to.append(None)          # the Track row's burn = the f1 dataset's (set below, after the per-km check)
    src["Track.fuel_burn_per_lap"] = {"bahrain": str(f1_from), "source": "= dataset f1's value"}
    track("Daylight_0.start", "05,30", "sunrise at Watkins Glen in late June 05:33 EDT (Bahrain 06,15; Montreal 05,00)")
    track("Daylight_0.end", "20,45", "sunset 20:52 EDT (Montreal's 19,15 is EA's for 45.5 N)")
    for f in ("CareerHubFirstVisit_0.timeofday", "CareerHubLastVisit_0.timeofday"):
        track(f, g.get(f"{crow}.{f}"), "Montreal's (EA's North American summer weekend)")
    for f, v in (("clear", "0.40"), ("cloudy", "0.32"), ("overcast", "0.14"), ("light_rain", "0.10"), ("heavy_rain", "0.04")):
        track(f"Weather_0.{f}", v, "Finger Lakes summer: ~11 rain days a month June-August, mostly afternoon thunderstorms, "
                                   "about 60 % of possible sunshine; between "
                                   "EA's Montreal (0.30/0.29/0.27/0.08/0.06) and Austin (0.37/0.37/0.16/0.05/0.05), "
                                   "sunnier (Bahrain's 0.71 clear would be wrong)")
    track("Weather_0.temperature_min", "13", "Watkins Glen June-August mean minimum ~14-15 C in the valley, the track ~300 m higher (Bahrain 21)")
    track("Weather_0.temperature_max", "27", "mean maximum ~26-27 C, warm days to 30 (Bahrain 32; Montreal 24)")
    track("barometricReferencePressure", f"{math.exp(-ALTITUDE_M / 8434):.3f}",
          f"altitude ~{ALTITUDE_M:.0f} m; EA's values follow exp(-h/8,434 m): Mexico 0.775, Austria 0.926, "
          "Interlagos 0.915, Paul Ricard 0.953")
    # Activation keeps the code's existing Track row and only applies these overrides (lesson 6; the user's
    # imola24 row kept Imola's aero_bias and lb_min_time).  a stock fallback code keeps its own row, so every
    # field that drives the car, the AI or the strategy is set to the copy slot's (Bahrain's) value here.
    prow = g.find_row("tracks", "Track", TRACK["code"])
    reg = json.loads((ROOT / "vendor/kuwait-f1-mod/addons/kuwait-career/track_tables.json").read_text())
    base_fields = [f for f in reg["track"]["schema"]["fields"]
                   if f.startswith(("ai_track_difficulties.", "ai_track_config.", "track_strategy.",
                                    "weather_strategy.", "ERSSettings."))]
    base_fields += ["tyre_wear", "downForceLevel", "performance_type", "Tyres_0.tyre_grip_modifier"]
    for f in base_fields if prow is not None else ():       # watkins_glen: a new code, its row IS Bahrain's clone
        if T(f) is not None and g.get(f"{prow}.{f}") != T(f):
            to.append({"path": f, "value": T(f)})
            src[f"Track.{f}"] = {"value": T(f), "bahrain": T(f), "ship_code_row": g.get(f"{prow}.{f}"),
                                 "source": "Bahrain's (copy slot; the AI, ERS and strategy data are Bahrain's)"}
    for f in ("continent", "aero_bias", "lb_min_time", "trophyType", "TrackVideo_0.value",
              "TrackCrowds_0.defaultAssetGroup", "Weather_0.states", "statId", "track_resource"):
        src[f"Track.{f}"] = {"value": T(f) if prow is None else g.get(f"{prow}.{f}"), "bahrain": T(f),
                             "source": "Bahrain's, cloned (new code); see the report"}

    # ---------------------------------------------------------------- per dataset
    ov = []
    dsets = db.datasets()
    for ds, dp in dsets.items():
        r = db.td_row(dp, FROM)
        if r is None:
            continue
        v = g.get(f"{r}.TrackGeneralData_0.number_of_laps")
        if v not in (None, ""):
            ov.append({"datasets": [ds], "path": "TrackGeneralData_0.number_of_laps", "value": laps_str(v)})
            src[f"{ds}.number_of_laps"] = {"value": ov[-1]["value"], "bahrain": v,
                                           "source": f"race distance classes 305 (cap)/100/170/120 km over {L_OFFICIAL:,.0f} m"}
        fb = g.get(f"{r}.TrackGeneralData_0.fuel_burn_per_lap")
        k_ds = k
        if fb not in (None, ""):
            # lesson 8: judged per km against EA's own tracks; the model's 6% over Bahrain would make Aragón the
            # heaviest burner per km of every EA track, so the burn stops at EA's highest kg/km for this dataset
            per_km = [float(g.get(f"{q}.TrackGeneralData_0.fuel_burn_per_lap")) /
                      float(g.get(f"{g.find_row('tracks', 'Track', g.get(q + '.track'))}.length_metres")) * 1000
                      for q in g.rows(dp, "TrackData")
                      if g.get(q + ".track") not in NOT_EA and g.get(f"{q}.TrackGeneralData_0.fuel_burn_per_lap")
                      and g.find_row("tracks", "Track", g.get(q + ".track"))
                      and float(g.get(f"{g.find_row('tracks', 'Track', g.get(q + '.track'))}.length_metres") or 0) > 0]
            cap = max(per_km) * L_OFFICIAL / 1000 if per_km else None
            val = float(fb) * k if cap is None else min(float(fb) * k, cap)
            k_ds = val / float(fb)
            ov.append({"datasets": [ds], "path": "TrackGeneralData_0.fuel_burn_per_lap", "value": f"{val:.2f}"})
            src[f"{ds}.fuel_burn_per_lap"] = {
                "value": ov[-1]["value"], "bahrain": fb, "model": f"{float(fb) * k:.2f}",
                "ea_max_kg_per_km": round(max(per_km), 4) if per_km else None,
                "source": f"Bahrain's x {k:.4f} (kuwaitpkg.fuel), at most EA's highest kg/km x {L_OFFICIAL / 1000:.3f} km"}
        if v not in (None, ""):
            lb, la = int(v.split(",")[0]), laps_for(int(v.split(",")[0]))
            for f in FUEL_FIELDS:
                x = g.get(f"{r}.TrackFuelSettings_0.{f}")
                if x in (None, "") or float(x) == 0:
                    continue
                share = 1.0
                if ".percent_" in f:
                    p = int(f.rsplit("_", 1)[1]) / 100
                    share = math.ceil(la * p) / math.ceil(lb * p)
                y = float(x) * k_ds * share
                if ".percent_" in f and float(x) <= F1_FUEL_CAP_KG < y and not ds.startswith("f2"):
                    y = F1_FUEL_CAP_KG
                ov.append({"datasets": [ds], "path": f"TrackFuelSettings_0.{f}", "value": f"{y:.1f}"})
        # pit-stop time (the strategy's stop cost): Bahrain's + Watkins Glen's longer drive-through (lesson 18)
        d_loss = float(pit["aragon_geometry"]["loss_s"]) - float(pit["bahrain_ai"]["loss_s"])
        for f in ("pitStopTime_Dry", "pitStopTime_Wet"):
            x = g.get(f"{r}.TrackPitData_0.{f}")
            if x not in (None, ""):
                y = round((float(x) + d_loss) * 2) / 2
                ov.append({"datasets": [ds], "path": f"TrackPitData_0.{f}", "value": f"{y:g}"})
                src[f"{ds}.{f}"] = {"value": f"{y:g}", "bahrain": x,
                                    "source": f"Bahrain's + {d_loss:.1f} s (drive-through loss {pit['aragon_geometry']['loss_s']} s "
                                              f"against Bahrain's {pit['bahrain_ai']['loss_s']} s; EA's spread 19-36 s dry)"}
        # sessions: Montreal's own row in this dataset, else its parent dataset's (f1 / f2)
        if any(g.get(f"{r}.Session Start Times_0.{f}") not in (None, "") for f in SESSION_FIELDS):
            parent = "f2" if ds.startswith("f2") else "f1"
            for cand in (ds, parent):
                cr = db.td_row(dsets[cand], NA_SESSIONS)
                if cr is not None and any(g.get(f"{cr}.Session Start Times_0.{f}") not in (None, "") for f in SESSION_FIELDS):
                    break
            for f in SESSION_FIELDS:
                if g.get(f"{r}.Session Start Times_0.{f}") in (None, ""):
                    continue
                cv = g.get(f"{cr}.Session Start Times_0.{f}")
                if cv not in (None, ""):
                    ov.append({"datasets": [ds], "path": f"Session Start Times_0.{f}", "value": cv})
            src[f"{ds}.sessions"] = {"value": g.get(f"{cr}.Session Start Times_0.race_start_time"),
                                     "bahrain": g.get(f"{r}.Session Start Times_0.race_start_time"),
                                     "source": f"Montreal's {cand} row (race start shown)"}
    f1_val = next(o["value"] for o in ov if o["datasets"] == ["f1"] and o["path"].endswith("fuel_burn_per_lap"))
    to[to.index(None)] = {"path": "fuel_burn_per_lap", "value": f1_val}
    src["Track.fuel_burn_per_lap"]["value"] = f1_val
    man = {"_doc": "Watkins Glen's activation values for the package manifest (tools/wglen/career/aragon_values.py; "
                   "applied by tools/wglen/career/apply_manifest.py). Managed paths replace the build's (KMT's) "
                   "values; names (kuwaitpkg.naming / make_swofty.py) and the pit speed limit are left alone.",
           "track_name": TRACK["name"], "author_name": PKG["author_name"],
           "track_overrides": to, "overrides": ov}

    # ---------------------------------------------------------------- career tables
    career = {"_doc": "Career table values for watkins_glen: table path hash -> {field: value} "
                      "(tools/wglen/make_swofty.py db.set; tools/wglen/career/ego_career_patch.py). "
                      "From tools/wglen/career/aragon_values.py; sources in work/data/REPORT.md."}
    # a stock fallback code would keep its own rows in most career tables: every flat
    # field that differs from Bahrain's gets Bahrain's (the EGO patch clones whole rows instead).  Tables with
    # sub-tables (replay hero shots, trivia) can't be set field by field: see the report.
    career["_tables"] = {}
    for s in reg["per_track"]:
        if s["schema"].get("tables"):
            continue
        rb, rp = db.table_row(s["base"], FROM), db.table_row(s["base"], TRACK["code"])
        if rb is None:
            continue
        vals = {}
        for f in s["schema"]["fields"]:
            if f in ("_metadata_", "track"):
                continue
            vb = db.field(rb, f)
            if vb is not None and (rp is None or db.field(rp, f) != vb):
                vals[f] = vb
        career["_tables"][s["base"]] = s["id"]
        if vals:
            career[s["base"]] = vals
        src[f"table.{s['id']}"] = {"own_row": rp is not None, "fields_set_to_bahrain": len(vals)}
    for tid, (top, cor) in ((t, v["aragon"]) for t, v in spec["tables"].items()):
        career[tid] = {"specialistObjectiveMaxSpeed": str(top), "specialistObjectiveAverageCornerSpeed": str(cor)}
        src[f"specialist.{tid}"] = {"value": [top, cor], "bahrain": spec["tables"][tid]["bahrain"],
                                    "source": "specialist_estimate.py: Bahrain's + (Watkins Glen - Bahrain) on one car model"}
    for name, h in WEAR_TABLES.items():
        rk = db.table_row(h, FROM)
        vals = {}
        for f in WEAR_FIELDS:
            v = db.field(rk, f) if rk is not None else None
            if v not in (None, ""):
                vals[f] = str(max(1, round(float(v) * L_FROM / L_GEOM)))
        career[h] = vals
        src[f"wear.{name}"] = {"value": vals, "bahrain": {f: db.field(rk, f) for f in WEAR_FIELDS},
                               "source": f"Bahrain's x {L_FROM:.0f} / {L_GEOM:.1f}"}
    src["pit_loss"] = {"value": "per dataset: Bahrain's pitStopTime + the loss difference", "estimate": pit,
                       "source": "tools/wglen/career/pitloss_estimate.py"}
    (out / "manifest_aragon.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n")
    (out / "career.json").write_text(json.dumps(career, indent=1) + "\n")
    (out / "values.json").write_text(json.dumps(src, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(to)} track overrides, {len(ov)} dataset overrides, {len(career) - 1} career tables -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
