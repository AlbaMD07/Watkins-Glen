"""Show the track rows that decide which code Aragón can ship under.

    python tools/db_codes.py <gamedatabases.2025.bin>

Prints, for paul_ricard and its neighbours, the files each code points at, its resource row and how many of
the 19 datasets hold TrackData for it, plus any weekend or content set using paul_ricard.  Read-only.  Uses the
career kit from vendor/kuwait-f1-mod.  After EGO activates the A0 control build, paul_ricard should show
19 datasets and track_resource = ai_test_track.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vendor/kuwait-f1-mod/addons/kuwait-career"))
import json  # noqa: E402
import ego_career_patch as P  # noqa: E402
import track_recode as T  # noqa: E402
reg = json.loads((P.HERE / "track_tables.json").read_text())
P.DB = P.Db(P.GameDb.read(sys.argv[1]))
rows, ds, ego, free = T.survey(reg)
for c in ("paul_ricard", "imola24", "melbourne24", "suzuka24", "hungaroring", "catalunya"):
    r = rows.get(c)
    if r is None: print(c, "NO ROW"); continue
    f = {k: P.DB.text(P.field(r, k)) for k in ("fileName", "track_resource", "statId") if P.DB.has(P.field(r, k))}
    print(f"{c:12s} datasets={len(ds[c])} {f}")
w = [P.DB.text(P.field(r, "_metadata_")) + "->" + P.DB.text(P.field(r, "track")) for r in T.weekends()]
print("weekends naming paul_ricard:", [x for x in w if "paul_ricard" in x])
print("content sets listing paul_ricard:", sum("paul_ricard" in P.DB.g.get(q).split(",") for q in T.content_lists()))
