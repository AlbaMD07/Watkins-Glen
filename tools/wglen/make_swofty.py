"""Watkins Glen as a Swofty Launcher addon (Aragón's tool, adapted), under its own code `watkins_glen`.

    python tools/wglen/make_swofty.py <package dir (manifest.json, <code>.erp, ui/)> <out dir> <version> [--db-sets]

The shape is the one Dubai lesson 70 found loads (Kyalami's): x.y.z version, id `track.<name>`, minimal swofty.json,
ops in assets/track.json, the package under track/.  "Watkins Glen - <v>_PRIVATE.swoftyaddon" holds:
  track.add   the package; watkins_glen has no row in the database, so Swofty builds its rows at activation from
              the copy slot (Bahrain) and the manifest (track_overrides / overrides: every Watkins Glen value,
              tools/wglen/career/aragon_values.py), as Delhi's `delhi` (D1-D3)
  lang.set    the track's own names and stats (Swofty can add text)

`--db-sets` adds every Track-row value, the stats and the career tables (tracks/watkins_glen/career.json) as db.sets
(Dubai lessons 75 / 104 / 114: Swofty may not apply track_overrides on a code that already has a row).  On a new code
a db.set that matches no row fails Swofty's build, and the row exists only after activation: off until opcheck
confirms them on the user's database with the row made (Delhi's rule).  No trivia: a new code has no trivia row
(Dubai lesson 70).  Names, stats and code come from track.json ($TRACK_JSON).
"""
from __future__ import annotations

import json
import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TJ = Path(os.environ.get("TRACK_JSON") or ROOT / "tracks/watkins_glen/track.json")
CFG = json.loads(TJ.read_text())
CODE = CFG["code"]
KEY = "lng_track_watkins_glen_"
S, ST = CFG["menu"]["strings"], CFG["menu"]["stats"]
km = float(ST["circuit_length"].split()[0])
TEXT = {
    "title": S["title"], "country": S["country_name"], "circuit": S["circuit"], "city": S["city_name"],
    "gp": S["gp_long_name"], "gp_short": S["gp_short_name"], "tla": S["acronym_name"],
    "stat_difficulty": CFG["menu"].get("difficulty", "Medium"), "stat_laps": ST["num_laps"],
    "stat_corners": ST["corners"], "stat_length": f"{km:.3f} km / {km / 1.609344:.3f} miles",
    "stat_record": ST["lap_record"], "stat_record_holder": ST["lap_record_holder"],
    "aero_bias": CFG["menu"].get("aero_bias", "Medium"),
}
NAME_FIELDS = {"title": "title", "country_name": "country", "circuit": "circuit", "city_name": "city",
               "city_name_short": "city", "gp_long_name": "gp", "gp_long_name_multiline": "gp",
               "gp_long_name_multiline_previous": "gp", "gp_short_name": "gp_short", "acronym_name": "tla"}
STATS = {"TrackStats_0.SingleTrackStat_0.value": "stat_difficulty", "TrackStats_0.SingleTrackStat_1.value": "stat_laps",
         "TrackStats_0.SingleTrackStat_2.value": "stat_corners", "TrackStats_0.SingleTrackStat_3.value": "stat_length",
         "TrackStats_0.SingleTrackStat_4.value": "stat_record",
         "TrackStats_0.SingleTrackStat_5.value": "stat_record_holder", "aero_bias": "aero_bias"}


def career_ops() -> list[dict]:
    """tracks/<code>/career.json: {"<table path hash>": {"field": "value", ...}, ...} (filled once measured)."""
    p = TJ.parent / "career.json"
    if not p.exists():
        return []
    ops = []
    for h, fields in json.loads(p.read_text()).items():
        if h.startswith("_"):
            continue
        ops += [{"op": "db.set", "select": f"{{{h}}}[_metadata_={CODE}]", "field": f, "value": str(v)}
                for f, v in fields.items()]
    return ops


# Dubai lesson 75 (0.28): the same AI records ran 0.5-0.8 s a lap faster under Swofty than under EGO: the values a track
# sets in the database ride in the manifest's track_overrides, which Swofty may not apply as EGO does (leaving
# texas_nat's own: Paul Ricard's difficulty table, lb_min_time, ERS, crowd colours...).  Rule: every value goes in both
# editions' own mechanism.  So each track override whose field texas_nat's row already has is also a db.set (the row
# exists before activation; opcheck resolves every one).  Names and stats keep their own path above.
STOCKDB = ROOT / "work/pace/stockdb.json"


def mirror_ops(src: dict) -> list[dict]:
    skip = set(NAME_FIELDS) | set(STATS)
    return [{"op": "db.set", "select": f"tracks.Track[_metadata_={CODE}]", "field": o["path"], "value": str(o["value"])}
            for o in src["activation"].get("track_overrides", []) if o["path"] not in skip]


def track_ops(src: dict | None = None, db_sets: bool = False) -> list[dict]:
    ops = [{"op": "track.add", "source": "track"}]
    ops += [{"op": "lang.set", "language": "*", "key": KEY + k, "value": str(v)} for k, v in TEXT.items()]
    if db_sets:
        ops += [{"op": "db.set", "select": f"tracks.Track[_metadata_={CODE}]", "field": f, "value": KEY + k}
                for f, k in STATS.items()]
        ops += career_ops() + (mirror_ops(src) if src else [])
    return ops


def manifest(src: dict, version: str) -> dict:
    m = json.loads(json.dumps(src))
    m["version"] = swofty_version(version)
    act = m["activation"]
    act.setdefault("track_overrides", [])
    for o in act["track_overrides"]:
        if o["path"] in NAME_FIELDS:
            o["value"] = KEY + NAME_FIELDS[o["path"]]
    have = {o["path"] for o in act["track_overrides"]}
    act["track_overrides"] += [{"path": p, "value": KEY + k} for p, k in STATS.items() if p not in have]
    for o in act.get("overrides", []):
        f = o["path"].removeprefix("TrackNameData_0.")
        if o["path"].startswith("TrackNameData_0.") and f in NAME_FIELDS:
            o["value"] = KEY + NAME_FIELDS[f]
    m["track_name"] = CFG["name"]
    bad = [o for lst in ("overrides", "track_overrides") for o in act.get(lst, []) if not isinstance(o["value"], str)]
    if bad:
        raise SystemExit(f"non-string values (Swofty refuses them, Dubai lesson 114): {bad[:3]}")
    return m


def swofty_version(v: str) -> str:
    """'0.26' -> '0.26.0': three numbers, as Kyalami's 0.55.0 (anything else is refused)."""
    parts = v.split(".")
    if not all(p.isdigit() for p in parts) or not 1 <= len(parts) <= 3:
        raise SystemExit(f"version {v!r}: Swofty needs numbers only (x.y.z)")
    return ".".join(parts + ["0"] * (3 - len(parts)))


def readme() -> str:
    """tracks/<code>/README_addon.md + a changelog: each build's question (builds/<v>/NOTES.md, its first paragraph)."""
    text = (TJ.parent / "README_addon.md").read_text()
    rows = []
    for d in sorted((ROOT / "builds").glob("w*"), key=lambda p: int(p.name[1:]) if p.name[1:].isdigit() else 0):   # WG 37: was RA's r*
        n = d / "NOTES.md"
        if n.exists():
            para = n.read_text().split("\n\n")[1].replace("\n", " ").strip() if "\n\n" in n.read_text() else ""
            rows.append(f"- **{d.name}:** {para}")
    return text + "\n## Changelog\n\n" + "\n".join(reversed(rows)) + "\n"


def write_addon(path: Path, sw: dict, ops: list[dict], pkg: Path | None = None, man: dict | None = None) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED, allowZip64=True) as z:
        z.writestr("swofty.json", json.dumps(sw, indent=2) + "\n")
        z.writestr("assets/track.json", json.dumps({"schema_version": 1, "ops": ops}, indent=2, ensure_ascii=False) + "\n")
        if pkg is not None:                        # 0.26: a README travels inside (Dubai lesson 67; the audit, check 1)
            z.writestr("README.md", readme())
        if pkg is not None:
            z.writestr("track/manifest.json", json.dumps(man, indent=1, ensure_ascii=False) + "\n")
            for f in sorted(pkg.rglob("*")):
                if f.is_file() and f.name != "manifest.json":
                    z.write(f, "track/" + f.relative_to(pkg).as_posix())
    with zipfile.ZipFile(path) as t:
        bad = t.testzip()
    if bad:
        raise SystemExit(f"{path.name} fails its test at {bad}")


def main(argv) -> int:
    args = [a for a in argv if not a.startswith("--")]
    pkg, out, version = Path(args[0]), Path(args[1]), args[2]
    src = json.loads((pkg / "manifest.json").read_text())
    if src["track_code"] != CODE:
        raise SystemExit(f"the package is {src['track_code']}, expected {CODE}")
    out.mkdir(parents=True, exist_ok=True)
    # Kyalami 0.55's shape (Dubai's G18 finding, 15 Nov: Dubai's G15-G17 addons errored in Swofty, Kyalami's works;
    # file by file the layout was the same, swofty.json and the steps were not): a numeric x.y.z version (launchers
    # read it strictly as numbers: "0.g17" and "0.26" are not), an id of the form track.<name>, the basic fields
    # only, every step on a row that exists (opcheck).  The private notice lives in the README.
    sv = swofty_version(version)
    common = {"schema_version": 1, "version": sv, "author": "Watkins Glen F1 mod (private; scenery by LilSki)",
              "compat": {"game": "f1_25"}}
    sw = dict(common, id="track.watkins_glen", name="Watkins Glen", operations={"assets": ["assets/track.json"]})
    made = [out / f"Watkins Glen - {sv}_PRIVATE.swoftyaddon"]
    write_addon(made[0], sw, track_ops(src, "--db-sets" in argv), pkg, manifest(src, version))
    for p in made:
        print(f"{p.name}: {p.stat().st_size / 2**20:.1f} MiB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
