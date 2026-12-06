"""Make a gamedatabases.2025.bin where EGO GameDatabases Editor has activated MotorLand Aragón (code texas_nat)
ready for career.  KMT's addons/kuwait-career/ego_career_patch.py, generalised: code, copy slot and values come
from the track's files, not from constants.

    python ego_career_patch.py <in .bin> <out .bin> [<Swofty track_tables.json>] --slot <venue> [--track <track.json>]
                               [--career <career.json>] [--no-calendar]
    python ego_career_patch.py --check <.bin> [--slot <venue> | --no-calendar]          (read only)

  --track    track.json (default: tracks/watkins_glen/track.json, or track.json beside this script in a kit):
             `code` is the code to patch, `donor.code` / package.json `copy_slot` the row it is cloned from
  --career   career.json (default: beside track.json, or beside this script): {table path hash: {field: value}},
             written by tools/wglen/career/aragon_values.py; the same file feeds the Swofty addon's db.set
  --slot     the career race weekend (schedule.activities.activity_race_weekend _metadata_, e.g. austria)
             that is pointed at the code.  Required unless --no-calendar.
(track_tables.json defaults to the vendor copy, or the copy beside this script in a kit.)

What it does, as KMT's: for each per-track table of Swofty's registry (track_tables.json) the code's row is
made a copy of the copy slot's (Bahrain's).  texas_nat is a stock code that holds EA's Paul Ricard rows in
almost every career table, and activation keeps them (LESSONS_COMMUNITY_TRACKS lesson 6), so, as KMT did with
imola24, the code's own rows are OVERWRITTEN with Bahrain's (REPLACE_OWN), and missing rows added.  Then
career.json's values are set (Aragón's specialist objectives and tyre-wear scales, already scaled: the patch
does not scale again), the chosen career weekend is pointed at the code, and every row a career weekend at
the code reads is checked; exit code 1 if anything is missing.

Not touched: the Track row and TrackData (EGO's activation writes those from the package manifest's
overrides, tools/wglen/career/apply_manifest.py), and the practice-programme tables beyond the clone
(multipliers on the track's own lap time, fuel and battery).  Trivia and replay hero shots become Bahrain's
(localisation keys and camera shots; Aragón's own lines would need new strings).

--check writes nothing: the same checks on a database as it is, plus the ones that keep the track safe in every
other mode (Track and resource rows, TrackData in every dataset Bahrain is in, both sort orders).  Run it after
any edit to the database or any game update (which replaces the database).

Database rule (CLAUDE.md): EGO first, this last; it writes to <out .bin> (never in place) and checks that the
written file reads back identically; replace the original only after a PASS.
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_REPO = HERE.parents[2]
sys.path[:0] = [str(HERE), str(_REPO / "vendor/kuwait-f1-mod/tools/egoformats")]     # the kit's copy, else the repo's
from egoformats.gamedb import GameDb, Record, fnv1a64  # noqa: E402


def _arg(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


def _first(*paths):
    return next((Path(p) for p in paths if p and Path(p).is_file()), None)


ARGV = sys.argv[1:]
TRACK_JSON = _first(_arg(ARGV, "--track"), HERE / "track.json", _REPO / "tracks/watkins_glen/track.json")
_T = json.loads(TRACK_JSON.read_text())
_P = json.loads(_first(TRACK_JSON.parent / "package.json", HERE / "package.json").read_text()) \
    if _first(TRACK_JSON.parent / "package.json", HERE / "package.json") else {}
CAREER_JSON = _first(_arg(ARGV, "--career"), TRACK_JSON.parent / "career.json", HERE / "career.json")
CODE = _T["code"]
FROM = _P.get("copy_slot") or _T["donor"]["code"]
SLOT = _arg(ARGV, "--slot")
CAREER_DATASETS = {"f1_2025", "sprint_f1_2025", "f1_2026", "sprint_f1_2026"}
# a reused stock code (texas_nat: EA's Paul Ricard rows) gets the copy slot's rows over its own; never a real track
REPLACE_OWN = {CODE}
KMT_VALUES: dict = {}    # table id -> field -> value, filled from career.json (by table hash) in main()
WEAR_TABLES = ()         # career.json's tyre-wear scales are already Aragón's: no scaling here
WEAR_FIELDS = ("Harder", "Intermediate", "Medium", "Softer", "Wet")
LAP_FROM_M, LAP_KMT_M = 1.0, 1.0


def at(h, s):
    return fnv1a64(s, h)


def field(r, name):
    return at(r, "." + name)


def row(t, i):
    return at(t, str(i))


def sub_table(r, name):
    return at(r, f".{name}_")


def sub_count(r, name):
    return at(r, f"._{name}_instancecount_")


class Db:
    def __init__(self, g: GameDb):
        self.g, self.added, self.changed = g, 0, 0

    def rec(self, k):
        i = self.g.index.get(k)
        return None if i is None else self.g.records[i]

    def text(self, k):
        r = self.rec(k)
        return None if r is None else r.value

    def has(self, k):
        return k in self.g.index

    def put(self, k, typ, value):
        r = self.rec(k)
        if r is None:
            self.g.records.append(Record(k, typ, value))
            self.g.index[k] = len(self.g.records) - 1
            self.added += 1
        elif r.value != value or r.type != typ:
            r.value, r.type = value, typ
            self.changed += 1

    def set_text(self, k, value):
        r = self.rec(k)
        if r is None:
            raise KeyError(f"{k:016x}: no such key")
        self.put(k, r.type, value)

    def copy(self, a, b):
        r = self.rec(a)
        if r is None:
            return False
        self.put(b, r.type, r.value)
        return True


class Table:
    def __init__(self, spec):
        self.base = int(spec["base"], 16) if spec.get("base") else fnv1a64(spec["path"] + "_")
        if spec.get("count"):
            self.count = int(spec["count"], 16)
        elif spec.get("path") and "." in spec["path"]:
            c, w = spec["path"].rsplit(".", 1)
            self.count = fnv1a64(f"{c}._{w}_instancecount_")
        else:
            self.count = None

    def __len__(self):
        v = DB.text(self.count) if self.count is not None else None
        if v not in (None, ""):
            return int(v)
        n = 0
        while DB.has(field(row(self.base, n), "_metadata_")):
            n += 1
        return n

    def row_of(self, label, lf="_metadata_"):
        return next((row(self.base, i) for i in range(len(self)) if DB.text(field(row(self.base, i), lf)) == label), None)

    def push(self):
        n = len(self)
        if self.count is None or not DB.has(self.count):
            raise KeyError(f"{self.base:016x}: table has no row count")
        DB.set_text(self.count, str(n + 1))
        return row(self.base, n)


def clone_row(schema, src, dst):
    for f in schema.get("fields", []):
        DB.copy(field(src, f), field(dst, f))
    for name, sub in schema.get("tables", {}).items():
        n = DB.text(sub_count(src, name))
        if n in (None, ""):
            continue
        DB.copy(sub_count(src, name), sub_count(dst, name))
        for i in range(int(n)):
            clone_row(sub, row(sub_table(src, name), i), row(sub_table(dst, name), i))


def add_row_from(spec, t, src):
    dst = t.push()
    clone_row(spec["schema"], src, dst)
    for lab in spec.get("labels") or ["_metadata_"]:
        if DB.has(field(dst, lab)):
            DB.set_text(field(dst, lab), CODE)
    return dst


def lbl(spec):
    return (spec.get("labels") or ["_metadata_"])[0]


DB: Db


def verify(reg, track_row, calendar, check):
    """Every row a career weekend at the code reads, and what keeps it safe in the other modes."""
    if "track_resources" in reg:        # a handful of shared resource types (2019, ai_test_track, ...)
        kind = DB.text(field(track_row, "track_resource"))
        check(Table(reg["track_resources"]).row_of(kind, lbl(reg["track_resources"])) is not None,
              f"tracks: {CODE} resource type '{kind}' exists")
    # what a career weekend at the code reads
    for k in ("Daylight_0.start", "Daylight_0.end", "CareerHubFirstVisit_0.timeofday", "CareerHubLastVisit_0.timeofday"):
        check(DB.has(field(track_row, k)), f"tracks: {CODE} {k}")
    for spec in reg["per_track"]:
        t = Table(spec)
        if len(t) and t.row_of(FROM, lbl(spec)) is not None:
            check(t.row_of(CODE, lbl(spec)) is not None, f"{spec['id']}: {CODE} row")
    ds = collections.defaultdict(set)
    for p in DB.g.expand("track_data.game_setup.TrackDataSet_N.TrackData_N.track"):
        ds[DB.g.get(p)].add(DB.g.get(p.split(".TrackData_")[0] + "._metadata_"))
    # the career's own datasets (the other modes' datasets, e.g. classic, don't affect a career weekend)
    need = ds[SLOT] & CAREER_DATASETS if CODE not in REPLACE_OWN else ds[SLOT]
    check(need <= ds[CODE], f"track data: {CODE} in every career dataset {SLOT} is in"
                            f"{'; missing ' + ', '.join(sorted(need - ds[CODE])) if need - ds[CODE] else ''}")
    for p in DB.g.expand("content_sets.content_set_N._metadata_"):
        for q in DB.g.expand(p.rsplit(".", 1)[0] + ".available_tracks_N.tracks"):
            ts = DB.g.get(q).split(",")
            check(CODE in ts or SLOT not in ts, f"content set {DB.g.get(p)}: {CODE} listed wherever {SLOT} is")
    for spec in reg["per_track"]:
        t = Table(spec)
        r = t.row_of(CODE, lbl(spec)) if len(t) else None
        for f, v in KMT_VALUES.get(spec["id"], {}).items():
            check(r is not None and DB.text(field(r, f)) == v, f"{spec['id']}: {CODE} {f} = {v}")
    for spec in reg["sorted_orders"]:
        check(Table(spec).row_of(CODE, lbl(spec)) is not None, f"{spec['id']}: {CODE}")
    if calendar:
        r = Table({"path": "schedule.activities.activity_race_weekend"}).row_of(SLOT)
        check(r is not None and DB.text(field(r, "track")) == CODE, f"career weekend '{SLOT}' races {CODE}")
    from_ds = {d for d, codes in _datasets().items() if FROM in codes}
    have = {d for d, codes in _datasets().items() if CODE in codes}
    if CODE in REPLACE_OWN:             # activated from the copy slot: everywhere it is
        check(from_ds <= have, f"track data: {CODE} in every dataset {FROM} is in ({len(have)} of {len(from_ds)}"
                               f"{'; missing ' + ', '.join(sorted(map(str, from_ds - have))) if from_ds - have else ''})")


def _datasets():
    out = collections.defaultdict(set)
    for p in DB.g.expand("track_data.game_setup.TrackDataSet_N.TrackData_N.track"):
        out[DB.g.get(p.split(".TrackData_")[0] + "._metadata_")].add(DB.g.get(p))
    return out


def main(argv):
    global DB
    calendar = "--no-calendar" not in argv
    only_check = "--check" in argv
    vals = {argv[i + 1] for i in range(len(argv) - 1) if argv[i] in ("--slot", "--track", "--career")}
    a = [x for x in argv if not x.startswith("--") and x not in vals]
    if calendar and not SLOT:
        print("FAIL give the career weekend to replace (--slot <venue>, e.g. austria), or --no-calendar")
        return 1
    src, out = Path(a[0]), (None if only_check else Path(a[1]))
    reg = json.loads(Path(a[1 if only_check else 2] if len(a) > (1 if only_check else 2)
                          else _first(HERE / "track_tables.json",
                                      _REPO / "vendor/kuwait-f1-mod/addons/kuwait-career/track_tables.json")).read_text())
    if CAREER_JSON is not None:
        by_hash = {s["base"]: s["id"] for s in reg["per_track"] if s.get("base")}
        for h, fields in json.loads(CAREER_JSON.read_text()).items():
            if not h.startswith("_"):
                KMT_VALUES[by_hash[h]] = {f: str(v) for f, v in fields.items()}
    print(f"track {CODE} from {FROM}; values {CAREER_JSON}; career weekend {SLOT if calendar else '(not changed)'}")
    DB = Db(GameDb.read(src))
    fails = []

    def check(ok, what):
        print("PASS" if ok else "FAIL", what)
        if not ok:
            fails.append(what)

    tr = Table(reg["track"])
    track_row = tr.row_of(CODE, lbl(reg["track"]))
    if track_row is None:
        print(f"FAIL {CODE} is not activated in this database: activate the track in EGO first")
        return 1

    if not _datasets() or not any(CODE in codes for codes in _datasets().values()):
        print(f"FAIL {CODE} is in no dataset: install this build in EGO and activate it first")
        return 1

    if only_check:
        verify(reg, track_row, calendar, check)
        print("RESULT", "FAIL: " + "; ".join(fails) if fails else "PASS")
        return 1 if fails else 0

    for spec in reg["per_track"]:
        t = Table(spec)
        if len(t) == 0:
            print("WARN", spec["id"], "table not found")
            continue
        s = t.row_of(FROM, lbl(spec))
        have = t.row_of(CODE, lbl(spec))
        if s is None:
            print("WARN", spec["id"], "has no", FROM, "row to copy")
            continue
        if have is not None and CODE not in REPLACE_OWN:
            print("ok  ", spec["id"], "already has", CODE)
            continue
        if have is not None:                # the reused stock code: EA's own row gets the copy slot's values
            before = DB.changed
            clone_row(spec["schema"], s, have)
            for lab in spec.get("labels") or ["_metadata_"]:
                if DB.has(field(have, lab)):
                    DB.set_text(field(have, lab), CODE)
            print("SET " if DB.changed > before else "ok  ", spec["id"], f"{CODE} = {FROM}'s values")
            continue
        add_row_from(spec, t, s)
        print("ADD ", spec["id"], f"{CODE} (copy of {FROM})")

    # the track's own values (career.json)
    for spec in reg["per_track"]:
        t = Table(spec)
        if not len(t):
            continue
        r = t.row_of(CODE, lbl(spec))
        if r is None:
            continue
        sets = dict(KMT_VALUES.get(spec["id"], {}))
        if spec["id"] in WEAR_TABLES:
            b = t.row_of(FROM, lbl(spec))
            for f in WEAR_FIELDS:
                v = DB.text(field(b, f)) if b is not None else None
                if v not in (None, ""):
                    sets[f] = str(max(1, round(float(v) * LAP_FROM_M / LAP_KMT_M)))
        for f, v in sets.items():
            if DB.has(field(r, f)) and DB.text(field(r, f)) != v:
                print(f"SET  {spec['id']} {f}: {DB.text(field(r, f))} -> {v}")
                DB.set_text(field(r, f), v)

    if calendar:
        acts = Table({"path": "schedule.activities.activity_race_weekend"})
        r = acts.row_of(SLOT)
        if r is None:
            fails.append(f"no career activity '{SLOT}'")
        elif DB.text(field(r, "track")) != CODE:
            print(f"SET  career weekend '{SLOT}': track {DB.text(field(r, 'track'))} -> {CODE}")
            DB.set_text(field(r, "track"), CODE)
        # the track is available wherever the round's own track is (e.g. the one-track content set)
        for p in DB.g.expand("content_sets.content_set_N._metadata_"):
            for q in DB.g.expand(p.rsplit(".", 1)[0] + ".available_tracks_N.tracks"):
                ts = DB.g.get(q).split(",")
                if SLOT in ts and CODE not in ts:
                    print(f"ADD  content set {DB.g.get(p)}: {CODE}")
                    DB.set_text(fnv1a64(q), ",".join(ts + [CODE]))

    verify(reg, track_row, calendar, check)

    data = DB.g.to_bytes()
    back = GameDb.parse(data)
    check(back.to_bytes() == data and len(back.records) == len(DB.g.records), "written database reads back identically")
    out.write_bytes(data)
    print(f"{DB.added} record(s) added, {DB.changed} changed -> {out}")
    print("RESULT", "FAIL: " + "; ".join(fails) if fails else "PASS")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
