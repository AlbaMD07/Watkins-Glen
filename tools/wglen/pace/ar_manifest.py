"""The AI pace chain's manifest values, written into a package's manifest.json (in place, as manifest_aragon.py):
  ers                   $PACE_WORK/ers.json (ar_ers.py): deploy / derate / harvest torque by EA's net-zero rule, the
                        race cap 9.14 MJ (1.42 MJ/km x 6.439 km), qualifying at the rule's cap, the overtake points (ar_race.py)
  track_overrides       ai_track_difficulties.<package>.{difficulty_ratio,time,mass_ratio}: Aragón's own difficulty
                        slider from the built records (pkgpace in ar_race.py; race_build.json package_pace.table);
                        lb_min_time = 0.933 x the slider's difficulty-100 time (EA's 2026 calendar, 0.26)
Run it after build_all.sh's manifest step (apply_manifest.py would otherwise put manifest_aragon.json's slider back).

    python ar_manifest.py <package dir> [<pace work dir>]"""
import json, sys
from pathlib import Path
pk = Path(sys.argv[1]); W = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parents[3] / "work/pace"
man_p = pk / "manifest.json"; man = json.loads(man_p.read_text())
ers = json.loads((W / "ers.json").read_text())["ers"]
man.setdefault("ers", {}).update(ers)
table = json.loads((W / "race_build.json").read_text())["package_pace"]["table"]
ov = man.setdefault("activation", {}).setdefault("track_overrides", []) if "activation" in man else man.setdefault("track_overrides", [])
by = {o["path"]: o for o in ov}
n = 0
for pkg, t in table.items():
    for f in ("difficulty_ratio", "time", "mass_ratio"):
        path = f"ai_track_difficulties.{pkg}.{f}"
        if path in by:
            by[path]["value"] = t[f]
        else:
            ov.append({"path": path, "value": t[f]})
        n += 1
# lb_min_time (0.26; the constitution's audit, check 9: Paul Ricard's 84.828 s stood, EA's dormant row): EA's own,
# the leaderboard's lowest valid lap, is a fixed share of the slider's difficulty-100 time on every track of the 2026
# calendar (the user's database: median 0.933, p10-p90 0.928-0.948, Bahrain 0.956).  Aragon's from its own slider.
LB_RATIO = 0.933
t100 = float(str(table["f1_2026_vehicle_package"]["time"]).split(",")[6])
lb = f"{LB_RATIO * t100:.3f}"
if "lb_min_time" in by:
    by["lb_min_time"]["value"] = lb
else:
    ov.append({"path": "lb_min_time", "value": lb})
print("lb_min_time", lb, "(", LB_RATIO, "x the slider's 100:", t100, ")")
man_p.write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n")
print(f"ers: {ers}; slider: {n} track overrides ({len(table)} packages)")
