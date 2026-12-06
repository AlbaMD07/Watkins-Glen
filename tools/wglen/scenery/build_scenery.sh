#!/bin/sh
# Watkins Glen: the terrain render mesh with LilSki's AC scenery (private: personal use only).
#   sh tools/wglen/scenery/build_scenery.sh [out dir] [field: drape|zero]     (from the repo root)
# Inputs: trackgen visual OBJ, gamedata, collision TRN; by default the read-only snapshots in work/scenery/inputs,
# else SC_OBJ, SC_GD, SC_TRN (build_all.sh passes the live ones); SC_CUT: garage cut boxes (garage_boxes.py).  Writes <out>/watkins_terrain.erp (namespace
# moved to watkins by tools/wglen/terrain_ns.py) and <out>/terrain_report.json.  Everything it writes contains
# LilSki's art: personal use only, never committed or published.
set -e
R="$PWD"
OUT="$(mkdir -p "${1:-work/scenery/terrain}" && cd "${1:-work/scenery/terrain}" && pwd)"
FIELD="${2:-drape}"
S="$R/work/scenery"
IN="$S/inputs"
FN="$R/third_party_private/wg_ac"
. tools/wglen/env.sh
OBJ="${SC_OBJ:-$IN/Watkins Glen_visual.obj}"
GD="${SC_GD:-$IN/gamedata}"
TRN="${SC_TRN:-$IN/watkins_terrain.trn}"
export ARAGON_OBJ="$OBJ" ARAGON_TRN="$TRN"
T="$PY $R/tools/wglen/scenery/tg_run.py"
mkdir -p "$OUT/align" "$OUT"
$PY tools/wglen/scenery/identity_alignment.py "$OUT/align/alignment.json"
cd vendor/kuwait-f1-mod/tools/terraingen
# the lift field: AC heights -> our ground (identity in x/z).  zero: none at all
if [ "$FIELD" = zero ]; then
    $PY -c "import numpy as np; np.savez('$OUT/align/zero.npz', x0=-1100.0, z0=-1100.0, grid=np.zeros((551, 551)), kind='drape')"
    F="$OUT/align/zero.npz"
else
    $T terraingen.acexport field --kn5 "$FN/phy.kn5" --alignment "$OUT/align/alignment.json" \
        --collision "$TRN" --out "$OUT/align/lift.npz" > "$OUT/align/field.log" 2>&1
    $T terraingen.acexport drape --kn5 "$FN/phy.kn5" --alignment "$OUT/align/alignment.json" \
        --collision "$TRN" --field "$OUT/align/lift.npz" --out "$OUT/align/drape.npz" > "$OUT/align/drape.log" 2>&1
    F="$OUT/align/drape.npz"
fi
# Watkins Glen (LilSki's files, source/SOURCE.md): left out: what trackgen draws (his road `asphalt`, kerbs CURB and
# CURBEND, the edge and pit lines, the road blends, decals, wear, oil and burn-outs, the finish line, drains; the groove
# files are not imported at all), his gravel (SANDTRAP: trackgen's gravel), VLARGE (his 32 km far plane, beyond
# terraingen's 2,048 m grid, as Road America's OUTERLAND) and TREELINE (his tree-line cards round the edge, as Road
# America's TREEWALL).  AC-only files are not imported (pitobjects: AC's pit crew and its 43 transporters; people, cf:
# spectator cards; lights: night interiors; blimp, planes).  His ground (GRASS, LAND1, LAND2, asphaltlight: his paved
# run-off, concrete), buildings, bridges, towers, signs, vehicles, tents and light towers are kept.
EX="asphalt|CURB|CURBEND|lines|linespit|ROADBLEND|STRP_TRANSITIONS_2_|WEAR|oilstains|pitburnouts|SFLINE|drains|drainspit|T1Signs|SANDTRAP|VLARGE|TREELINE"
# EA_BARRIERS=1: his tyre walls, armco, SAFER, catch fences, chain fences, sand barriers, pit wall and the marshals'
# fenced flag stations leave the import; EA's pieces stand on every collision wall instead (tools/wglen/eabarriers.py)
# and EA's marshal kits at his flag stations (hut_posts.py).  Materials here; the pieces that share his texture atlases
# (TSO1, TSO2, TSO10, signs1) with buildings go by node name (tg_run.py DROP_NODES_BARRIERS).  His static marshals
# (MARSHAL) leave with them.  His bridges and buildings stay.
if [ "${EA_BARRIERS:-0}" = 1 ]; then EX="$EX|TIRES|TIREWALL|ARMCO|catchfence|CFENCE|safer1|safer2|pitwall|FENCES|MARSHAL"; export WG_DROP_BARRIER_NODES=1; fi
# EA_DRESS=1: his tree cards leave the import (EA's broadleaf stand at their places: tools/wglen/ea_trees.py)
if [ "${EA_DRESS:-0}" = 1 ]; then EX="$EX|TREE1|TREE2|TREE3|TREE4|TREE5|bushes"; fi
$T terraingen build --obj "$OBJ" --gamedata "$GD" --out "$OUT" \
    --cache "$S/cache" --ac-kn5 "$FN/land.kn5" "$FN/lilski_watkins_glen.kn5" "$FN/trees.kn5" "$FN/veh.kn5" "$FN/endurance.kn5" \
    --ac-alignment "$OUT/align/alignment.json" --ac-field "$F" --ac-collision "$TRN" \
    --ac-keepout --ac-visible-ground --ac-exclude "$EX" ${SC_CUT:+--ac-cut-boxes "$SC_CUT"} > "$OUT/terrain.log" 2>&1
cd "$R"
$PY tools/wglen/terrain_ns.py "$OUT/watkins_terrain_private.erp" "$OUT/watkins_terrain.erp"
