"""dbcheck (kuwaitpkg.dbcheck.check_files) on a shipped manifest against the user's database, and whether the track code
is one of the game's codes that no other content uses (constitution Part III check 1).
    python dbcheck_ship.py <manifest.json> <gamedatabases.2025.bin>"""
import json
import sys

from kuwaitpkg.dbcheck import check_files


def main(man, db):
    errs = check_files(man, db)
    m = json.load(open(man))
    a = m.get("activation", {})                  # lesson 45: the code is the manifest's track_code; say what was measured
    print(json.dumps({"code": m.get("track_code"), "track_overrides": len(a.get("track_overrides", [])),
                      "overrides": len(a.get("overrides", [])), "problems": len(errs), "first": errs[:10]}, indent=1))
    return 1 if errs or not m.get("track_code") or not (a.get("track_overrides") or a.get("overrides")) else 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
