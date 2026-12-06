#!/bin/sh
# Watkins Glen, Phase 1-2 (no EA package needed): LilSki's AC layout -> trackgen inputs -> trackgen (through Aragón's
# hooks: EA crossfall, collision rows, the pit wall's window) -> the ground collision the scenery stands on.
#   sh tools/wglen/geometry.sh            (from the repo root; writes work/, private)
set -e
R="$PWD"
. tools/wglen/env.sh
mkdir -p work
[ -f third_party_private/wg_ac/SHIFT.txt ] || $PY -I tools/wglen/shift_source.py third_party_private/wg_ac_orig third_party_private/wg_ac > work/shift_source.log   # the grid fit (lesson 11)
export PYTHONPATH="$PYTHONPATH:$R/vendor/kuwait-f1-mod/tools/trackgen"
IN="$R/work/inputs_v1"
$PY -I tools/wglen/prepare_inputs.py third_party_private/wg_ac "$IN" > work/prepare.log
$PY -I tools/wglen/kerbs_ac.py "$IN" > work/kerbs_ac.log                   # LilSki's 24 kerb runs
$PY -I tools/wglen/pit_wall_follow_ac.py third_party_private/wg_ac "$IN/pit_lane.csv" "$IN/pit_wall_follow.csv" > work/pitwall.log
$PY -I tools/wglen/pit_measure.py "$IN" > work/pit_measure.log           # the pit block's values (watkinsglen.yaml)
cp tracks/watkins_glen/trackgen/watkinsglen.yaml "$IN/"
rm -rf "${R:?}/work/wg_v1"
( cd vendor/kuwait-f1-mod/tools/package && $PY "$R/tools/wglen/kmt_run.py" trackgen.cli build --centerline "$IN/centerline.csv" \
    --config "$IN/watkinsglen.yaml" --out "$R/work/wg_v1" > "$R/work/trackgen.log" 2>&1 )
mkdir -p work/a1
$PY - <<PY > work/a1/collision.log 2>&1
from pathlib import Path
import sys; sys.path.insert(0, "$R/tools/wglen"); import kmt_run; kmt_run.install()
from kuwaitpkg import aispline, collision
collision.MAX_CELLS = 1100      # the ground the scenery and walls stand on (not shipped); the shipped TRN keeps 1,000
gd, out = Path("$R/work/wg_v1/gamedata"), Path("$R/work/a1/track")
out.mkdir(parents=True, exist_ok=True)
aispline.write_aispline(gd, out, "watkins")
collision.run(Path("$R/work/wg_v1/Watkins Glen_collision.obj"), Path("$R/work/a1/collision_tg"), gamedata=gd,
              aispline_xml=out / "watkins_ai_track.aispline.xml", code="watkins")
PY
grep -E '"(cells|track_holes|height_steps_over_25cm|pit_lane_holes)"' work/a1/collision_tg/build_report.json work/a1/collision_tg/check.json
