#!/bin/sh
# Road America: the terrain render mesh with LilSki's AC scenery (private: personal use only).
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
# Road America (LilSki's files, docs/reviews/RA_SOURCE.md): left out: what trackgen draws (his road, kerbs, kerb ends and
# edges, pit marks, oil, wear, the road split; groove.kn5's rubber, lines and blends and sandtrapblends.kn5 are not
# imported at all), his gravel (SANDTRAP: trackgen's gravel), and AC-only kn5s (crew, people, animated marshals, blimp,
# plane, spawns), OUTERLAND and TREEWALL (his 22 km far plane and the tree-line cards out to 5 km: beyond terraingen's 2,048 m grid, as Aragón's far terrain).  His ground (LAND1, GRASS*, OUTERLAND), ROCKS, LTROAD (access roads; the keep-out cuts what lies on ours),
# buildings, bridges, bleachers, signs, vehicles, tents and light towers are kept.
EX="CURBS|CURBENDS|CURBEDGE|ROAD|DRKROAD|ROADSPLIT|WEAR|WEAR2|PITMARKS|OILSTAINS|SANDTRAP|OUTERLAND|TREEWALL"
# EA_BARRIERS=1: his walls, tyre walls, armco, SAFER, catch fences and fences leave the import; EA's pieces stand on every
# collision wall instead (tools/wglen/eabarriers.py).  His bridges, tunnels (TSO1) and buildings stay.
if [ "${EA_BARRIERS:-0}" = 1 ]; then EX="$EX|TIRES|TIRES.ORANGE|WALLTIRES|TIREWALL|WALLRUBBER|WALLS|WALLSIGNS|WALLSIGNS2|ARMCO|safer1|safer2|catchfence|catchfence2|FENCE|METAL2"; fi
# EA_DRESS=1: his tree and bush cards leave the import (EA's broadleaf stand at their places: tools/wglen/ea_trees.py);
# (his TREEWALL is always out: above)
if [ "${EA_DRESS:-0}" = 1 ]; then EX="$EX|TREE1|TREE2|TREE3|BUSH"; fi
$T terraingen build --obj "$OBJ" --gamedata "$GD" --out "$OUT" \
    --cache "$S/cache" --ac-kn5 "$FN/land.kn5" "$FN/lilski_watkins_glen.kn5" "$FN/objects.kn5" "$FN/trees.kn5" "$FN/veh.kn5" "$FN/generators.kn5" \
    --ac-alignment "$OUT/align/alignment.json" --ac-field "$F" --ac-collision "$TRN" \
    --ac-keepout --ac-visible-ground --ac-exclude "$EX" ${SC_CUT:+--ac-cut-boxes "$SC_CUT"} > "$OUT/terrain.log" 2>&1
cd "$R"
$PY tools/wglen/terrain_ns.py "$OUT/watkins_terrain_private.erp" "$OUT/watkins_terrain.erp"
