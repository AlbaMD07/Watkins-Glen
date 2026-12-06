"""Put Aragón's activation values (tracks/watkins_glen/manifest_aragon.json) into a package's manifest.json.

    . tools/wglen/env.sh && $PY tools/wglen/career/apply_manifest.py <pkg dir> [<values json>] [--db <gamedatabases copy>] [--check]

The packages the build makes carry KMT's manifest (assemble -> routes): Kuwait's name, 5,609 m, 20 corners,
Kuwait's coordinates, 55 laps, KMT's fuel, Kuwait's weather and session times.  This replaces every path the
values file manages (the Track-row paths it lists; per dataset: laps, fuel burn, fuel loads, session start times)
and keeps the rest (names from kuwaitpkg.naming / make_swofty.py, the pit speed limit, ers).  Old entries on a
managed path are dropped whatever their `datasets`, so no KMT value survives on a dataset Aragón's file skips.

Then it checks the result: kuwaitpkg.manifest.validate_manifest (Swofty's schema) and, with --db,
kuwaitpkg.dbcheck.check_manifest (every path exists on Bahrain's rows with a value of the stock type).
--check only reports (nothing written).  Exit 1 on any problem; the manifest is written only when clean.
Run it on the build package (code watkins) before tools/wglen/shipcode.py, or on the shipped one: it does not
touch track_code / erp.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "vendor/kuwait-f1-mod/tools/egoformats"), str(ROOT / "vendor/kuwait-f1-mod/tools/package")]

MANAGED_DATASET_PREFIXES = ("TrackGeneralData_0.number_of_laps", "TrackGeneralData_0.fuel_burn_per_lap",
                            "TrackGeneralData_*.number_of_laps", "TrackGeneralData_*.fuel_burn_per_lap",
                            "TrackFuelSettings_0.", "Session Start Times_0.")


def apply(man: dict, vals: dict) -> dict:
    m = json.loads(json.dumps(man))
    a = m.setdefault("activation", {})
    tpaths = {o["path"] for o in vals["track_overrides"]}
    a["track_overrides"] = [o for o in a.get("track_overrides", []) if o["path"] not in tpaths] + vals["track_overrides"]
    a["overrides"] = [o for o in a.get("overrides", []) if not o["path"].startswith(MANAGED_DATASET_PREFIXES)] \
        + vals["overrides"]
    for k in ("track_name", "author_name"):
        if vals.get(k):
            m[k] = vals[k]
    return m


def main(argv) -> int:
    check_only = "--check" in argv
    db = argv[argv.index("--db") + 1] if "--db" in argv else None
    args = [x for x in argv if not x.startswith("--") and x != db]
    pkg = Path(args[0])
    vals = json.loads(Path(args[1] if len(args) > 1 else ROOT / "tracks/watkins_glen/manifest_aragon.json").read_text())
    man = json.loads((pkg / "manifest.json").read_text())
    new = apply(man, vals)
    from kuwaitpkg.manifest import validate_manifest
    errs = validate_manifest(new)
    if db:
        from egoformats.gamedb import GameDb
        from kuwaitpkg.dbcheck import check_manifest
        errs += check_manifest(new, GameDb.read(db))
    left = [s for s in ("Kuwait", "5609", "28.93080", "48.14100") if s in json.dumps(new)]
    if left:
        errs.append(f"KMT values left in the manifest: {left}")
    for e in errs:
        print("FAIL", e)
    a = new["activation"]
    print(f"{len(a['track_overrides'])} track overrides, {len(a['overrides'])} overrides; "
          f"{'checked against ' + db if db else 'no database check'}: {'PASS' if not errs else 'FAIL'}")
    if not errs and not check_only:
        (pkg / "manifest.json").write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n")
        print("written", pkg / "manifest.json")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
