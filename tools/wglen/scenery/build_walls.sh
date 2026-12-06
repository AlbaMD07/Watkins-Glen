#!/bin/sh
# Road America: the collision with LilSki's barriers (private build: his wall positions come from his files).
#   sh tools/wglen/scenery/build_walls.sh <out dir> <trackgen collision OBJ> <visual OBJ> <gamedata> <TRN (trackgen's)>
#        <aispline xml> <drape.npz (the terrain stage's, build_scenery.sh: <terrain>/align/drape.npz)>
# From the repo root.  Writes <out>/walls (AC walls OBJ, hybrid OBJ, report) and <out>/watkins_terrain.trn,
# check.json, build_report.json (kuwaitpkg.collision.run, code watkins).
set -e
R="$PWD"
mkdir -p "$1/walls"
OUT="$(cd "$1" && pwd)"
COBJ="$2"; VOBJ="$3"; GD="$4"; TRN0="$5"; XML="$6"; DRAPE="$7"
FN="$R/third_party_private/wg_ac"
. tools/wglen/env.sh
export ARAGON_OBJ="$VOBJ" ARAGON_TRN="$TRN0"
$PY tools/wglen/scenery/identity_alignment.py "$OUT/walls/alignment.json"
# 1. his WALL physics (LilSki: phy.kn5 01WALL*, his only physics walls; his tyres, armco and fences are visual), stood on our ground
#    with the terrain's drape; none on our road or pit lane (Aragón keepout, tg_run.py)
( cd vendor/kuwait-f1-mod/tools/terraingen && $PY "$R/tools/wglen/scenery/tg_run.py" terraingen.acexport physics \
    --kn5 "$FN/phy.kn5" --alignment "$OUT/walls/alignment.json" --field "$DRAPE" \
    --keys WALL --keepout "$GD" --out "$OUT/walls/ac_walls.obj" > "$OUT/walls/export.log" 2>&1 )
# 2. the barriers: trackgen's first-barrier walls go where his stand within 8 m behind them (0.24; was 3: 292 -> 185 rays of ours in front of his; 12-20 m let cars through openings in his barrier line, trackspace.reach FAIL) (and wherever they stand
#    behind his, within 20 m); kept where his leave a way off our ground; all of them as ribbons on the reachable
#    area's edge; trackgen's pit wall stays as it is
# Road America: ribbon pieces of 8 m, not 6 (RA lesson 14: 6 m built 1,000 cells, then 1,018 once refill.py's crack fill was
# added; 8 m 995, 10 m 992; the wall's line is the same, only its foot follows the ground every 8 m)
RA_WALL_SEG_M="${RA_WALL_SEG_M:-8}" $PY tools/wglen/scenery/hybrid_walls.py --trackgen "$COBJ" --ac "$OUT/walls/ac_walls.obj" --gamedata "$GD" --trn "$TRN0" \
    --out "$OUT/walls/hybrid_collision.obj" --report "$OUT/walls/hybrid.json" --near 20 --behind 8 --ribbons-all \
    --png "$OUT/walls/hybrid.png" > "$OUT/walls/hybrid.log" 2>&1
# 2b. 0.53: a 5 m doorway in the wall across every EA garage's mouth (his building front; the user's front wing damage)
$PY tools/wglen/scenery/garage_mouths.py "$OUT/walls/hybrid_collision.obj" "$OUT/../garage_boxes.json" \
    > "$OUT/walls/garage_mouths.log" || { cat "$OUT/walls/garage_mouths.log"; exit 1; }
# 3. the TRN (cells must stay <= 1000)
( cd vendor/kuwait-f1-mod/tools/package && $PY "$R/tools/wglen/scenery/build_collision.py" "$OUT/walls/hybrid_collision.obj" \
    "$OUT" "$GD" "$XML" > "$OUT/walls/collision.log" 2>&1 )
# 4. the cracks the builder opens (its terrain decimation moves free borders; 0.25): filled, built once more
if $PY tools/wglen/scenery/refill.py "$OUT/watkins_terrain.trn" "$OUT/walls/hybrid_collision.obj" "$OUT/walls/refill.json" \
        > "$OUT/walls/refill.log" 2>&1; then
    ( cd vendor/kuwait-f1-mod/tools/package && $PY "$R/tools/wglen/scenery/build_collision.py" "$OUT/walls/hybrid_collision.obj" \
        "$OUT" "$GD" "$XML" > "$OUT/walls/collision.log" 2>&1 )
fi
grep -E '"cells"' "$OUT/walls/collision.log"
