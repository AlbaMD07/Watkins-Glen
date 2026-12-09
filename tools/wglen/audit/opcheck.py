"""opcheck (constitution Phase 8 / Part III check 9): every db.set of a Swofty addon against the user's database.
A select `{hex}[_metadata_=<code>]` (a table known by its path-hash state) or `<file>.<Table>[_metadata_=<code>]`
resolves when a row with that _metadata_ exists and the field is on it; a row that only exists after Swofty's
activation (the code's TrackData clones) can't be checked here and is listed as such.
A new code (watkins_glen; Road America R7's copy-slot check, copied WG 37) has no rows before activation, where Swofty clones the copy slot's (Bahrain's) in every
data set: a select on the new code that finds no row is checked on the copy slot's row instead and counted as
"resolves on the copy slot" (KMT H97-H99 shipped such steps on kuwaitm and they loaded); `<file>.<Table>[track=<code>]`
(the trivia rows, KMT's form) is checked the same way.
    python opcheck.py <addon.swoftyaddon | joined zip> <gamedatabases.2025.bin> [copy slot, default bahrain]"""
import json
import re
import sys
import zipfile

from egoformats.gamedb import GameDb, fnv1a64


def rows_hex(db, hx):
    h0 = int(hx, 16)
    for n in db._probe_hash_rows(h0):
        yield fnv1a64(str(n), h0)


def main(addon, dbp, slot="bahrain"):
    db = GameDb.read(dbp)
    sw = json.loads(zipfile.ZipFile(addon).read("track/manifest.json"))
    new = sw["track_code"]
    cloned = 0
    ops = json.loads(zipfile.ZipFile(addon).read("assets/track.json"))["ops"]
    ok, bad, later = 0, [], []
    for o in ops:
        if o["op"] != "db.set":
            continue
        sel, field = o.get("select", ""), o["field"]
        m = re.match(r"\{([0-9a-f]{16})\}\[_metadata_=([^\]]+)\]$", sel)
        if m:
            hit = [h for h in rows_hex(db, m.group(1)) if db._get_h(fnv1a64("._metadata_", h)) == m.group(2)]
            if not hit and m.group(2) == new:
                hit = [h for h in rows_hex(db, m.group(1)) if db._get_h(fnv1a64("._metadata_", h)) == slot]
                cloned += bool(hit)
            if not hit:
                later.append(f"{sel}: no row for {m.group(2)} (made at activation?)")
            elif all(db._has_h(fnv1a64("." + field, h)) for h in hit):
                ok += 1
            else:
                bad.append(f"{sel}.{field}: row found, field missing")
            continue
        m2 = re.match(r"([a-z_]+)\.([A-Za-z]+)\[_metadata_=([^\]]+)\]\.([A-Za-z]+)\[_metadata_=([^\]]+)\]$", sel)
        if m2:                                   # <file>.<Table>[_metadata_=a].<Sub>[_metadata_=b] (trivia, Kyalami's form)
            f_, tb, a, sub, b = m2.groups()
            rows = [f"{f_}.{tb}_{i}" for i in range(db.count(f_, tb)) if db.get(f"{f_}.{tb}_{i}._metadata_") == a]
            hits = [f"{r}.{sub}_{j}" for r in rows for j in range(db.count(r, sub)) if db.get(f"{r}.{sub}_{j}._metadata_") == b]
            if hits and all(db.has(f"{h}.{field}") for h in hits):
                ok += 1
            else:
                bad.append(f"{sel}.{field}: {'row found, field missing' if hits else 'no such row'}")
            continue
        m3 = re.match(r"([a-z_]+)\.([A-Za-z]+)\[_metadata_=([^\]]+)\]$", sel)
        if m3:                                   # <file>.<Table>[_metadata_=a] (0.28: the manifest's values mirrored, lesson 75)
            f_, tb, a = m3.groups()
            rows = [f"{f_}.{tb}_{i}" for i in range(db.count(f_, tb)) if db.get(f"{f_}.{tb}_{i}._metadata_") == a]
            if not rows and a == new:
                rows = [f"{f_}.{tb}_{i}" for i in range(db.count(f_, tb)) if db.get(f"{f_}.{tb}_{i}._metadata_") == slot]
                cloned += bool(rows)
            if rows and all(db.has(f"{r}.{field}") for r in rows):
                ok += 1
            else:
                bad.append(f"{sel}.{field}: {'row found, field missing' if rows else 'no such row'}")
            continue
        m4 = re.match(r"([a-z_]+)\.([A-Za-z]+)\[track=([^\]]+)\]$", sel)
        if m4:                                   # <file>.<Table>[track=a] (the trivia rows, KMT H98's form)
            f_, tb, a = m4.groups()
            rows = [f"{f_}.{tb}_{i}" for i in range(db.count(f_, tb)) if db.get(f"{f_}.{tb}_{i}.track") == a]
            if not rows and a == new:
                rows = [f"{f_}.{tb}_{i}" for i in range(db.count(f_, tb)) if db.get(f"{f_}.{tb}_{i}.track") == slot]
                cloned += bool(rows)
            if rows and all(db.has(f"{r}.{field}") for r in rows):
                ok += 1
            else:
                bad.append(f"{sel}.{field}: {'row found, field missing' if rows else 'no such row'}")
            continue
        bad.append(f"{sel}.{field}: selector form not checked here")
    print(json.dumps({"db_set": ok + len(bad) + len(later), "resolve": ok, "on_copy_slot": cloned, "problems": bad[:20],
                      "rows_not_in_database": later[:20]}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
