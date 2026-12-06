"""dbcheck (kuwaitpkg.dbcheck.check_files) on a shipped manifest against the user's database, and whether the track code
is one of the game's codes that no other content uses (constitution Part III check 1).
    python dbcheck_ship.py <manifest.json> <gamedatabases.2025.bin>"""
import json
import sys

from kuwaitpkg.dbcheck import check_files


def main(man, db):
    errs = check_files(man, db)
    m = json.load(open(man))
    print(json.dumps({"code": m.get("track") or m.get("activation", {}).get("track"), "problems": len(errs),
                      "first": errs[:10]}, indent=1))
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
