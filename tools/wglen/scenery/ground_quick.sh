#!/bin/sh
# A run-off / ground change tested in ~15 min, not a full build (~60): trackgen on a copy of the inputs (a variant yaml),
# its collision ground (TRN0), the barriers stage (Fenryr's walls, hybrid, refill) on the last terrain's drape, then the
# lint's ground and track-space checks with that TRN in the last package.  Passing here is not shipping: the change
# still goes through build_all.sh and every gate.  Leaves work/inputs_v1 alone (a build may be reading it).
#   sh tools/wglen/scenery/ground_quick.sh <out dir> <variant yaml> [<package dir>]
set -e
export ARAGON_TEST_MAX_CELLS=1100     # report the count instead of failing (never in a build)
R="$PWD"; mkdir -p "$1/in"; OUT="$(cd "$1" && pwd)"; Y="$2"; PKG="${3:-$R/work/a1/h/prune/package}"
. tools/wglen/env.sh
K="$PY $R/tools/wglen/kmt_run.py"
cp work/inputs_v1/* "$OUT/in/" 2>/dev/null || true
cp "$Y" "$OUT/in/watkinsglen.yaml"
$PY tools/wglen/scenery/runoff_fenryr.py third_party_private/wg_ac "$OUT/in/centerline.csv" "$OUT/in/runoff_fenryr.geojson" \
    > "$OUT/runoff.log"
( cd vendor/kuwait-f1-mod/tools/package && $K trackgen.cli build --centerline "$OUT/in/centerline.csv" \
    --config "$OUT/in/watkinsglen.yaml" --out "$OUT/tg" > "$OUT/trackgen.log" 2>&1 )
GD="$OUT/tg/gamedata"
$PY - <<PY > "$OUT/collision_tg.log"
from pathlib import Path
import sys; sys.path.insert(0, "$R/tools/wglen"); import kmt_run; kmt_run.install()
from kuwaitpkg import aispline, collision
collision.MAX_CELLS = 1100
gd, out = Path("$GD"), Path("$OUT/track")
out.mkdir(parents=True, exist_ok=True)
aispline.write_aispline(gd, out, "watkins")
collision.run(Path("$OUT/tg/Watkins Glen_collision.obj"), Path("$OUT/collision_tg"), gamedata=gd,
              aispline_xml=out / "watkins_ai_track.aispline.xml", code="watkins")
PY
sh tools/wglen/scenery/build_walls.sh "$OUT/collision" "$OUT/tg/Watkins Glen_collision.obj" \
    "$OUT/tg/Watkins Glen_visual.obj" "$GD" "$OUT/collision_tg/watkins_terrain.trn" \
    "$OUT/track/watkins_ai_track.aispline.xml" "$R/work/a1/terrain/align/drape.npz" || true
grep -E '"cells"|FAILED' "$OUT/collision/walls/collision.log" | tail -2
[ -f "$OUT/collision/watkins_terrain.trn" ] || exit 1
( cd vendor/kuwait-f1-mod/tools/package && $PY "$R/tools/wglen/scenery/lint_trn.py" "$PKG" "$GD" \
    "$OUT/collision/watkins_terrain.trn" )
