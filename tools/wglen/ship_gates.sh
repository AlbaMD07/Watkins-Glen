#!/bin/sh
# The shipping gates (docs/CONSTITUTION.md section 10), after deliver.py: dbcheck on the shipped manifest and Swofty's
# opcheck on the addon, both against the user's database.  A failure deletes the deliverables (no zip ships).
#   sh tools/wglen/ship_gates.sh <ship package dir> <deliver dir> <version>
set -e
R="$(cd "$(dirname "$0")/../.." && pwd)"; S="$(cd "$1" && pwd)"; D="$(cd "$2" && pwd)"; V="$3";  # absolute: run.sh changes directory (0.27: relative paths made both checks find nothing)
 DB="$R/third_party_private/db/gamedatabases.2025.bin"
A="$D/Watkins Glen - ${V}_PRIVATE.swoftyaddon"   # lesson 45: Aragón's name stood here through 1.0.5, so these gates never ran
if [ -f "$A.part0" ]; then cat "$A".part* > "$D/.addon_joined.zip"; else cp "$A" "$D/.addon_joined.zip"; fi
ok=0
sh "$R/tools/wglen/audit/run.sh" dbcheck_ship "$S/manifest.json" "$DB" > "$D/.gate_db.log" 2>&1 || ok=1
sh "$R/tools/wglen/audit/run.sh" opcheck "$D/.addon_joined.zip" "$DB" > "$D/.gate_op.log" 2>&1 || ok=1
# the addon's shape as Kyalami 0.55's, which Swofty loads (Dubai G18): basic fields, a numeric x.y.z version, track.<id>
"$(cd "$R" && . tools/wglen/env.sh && echo "$PY")" -I - "$D/.addon_joined.zip" > "$D/.gate_shape.log" 2>&1 <<'PY' || ok=1
import json, re, sys, zipfile
sw = json.loads(zipfile.ZipFile(sys.argv[1]).read("swofty.json"))
extra = set(sw) - {"schema_version", "id", "name", "version", "author", "compat", "operations"}
bad = [x for x, c in (("extra fields %s" % sorted(extra), extra), ("version %r" % sw.get("version"),
       not re.fullmatch(r"\d+\.\d+\.\d+", str(sw.get("version")))), ("id %r" % sw.get("id"),
       not str(sw.get("id", "")).startswith("track."))) if c]
print("swofty.json shape:", "PASS" if not bad else "FAIL " + "; ".join(bad))
sys.exit(1 if bad else 0)
PY
cat "$D/.gate_shape.log"
rm -f "$D/.addon_joined.zip"
cat "$D/.gate_db.log"; grep -h '"resolve"\|"db_set"' "$D/.gate_op.log"
grep -q '"db_set": 0' "$D/.gate_op.log" && echo "opcheck: NOT MEASURED (the addon has no db.set: every value rides in the manifest; lesson 45)"
if [ "$ok" != 0 ]; then echo "SHIP GATES FAILED: deliverables removed"; rm -f "$D"/Watkins*; exit 1; fi
echo "ship gates PASS"
