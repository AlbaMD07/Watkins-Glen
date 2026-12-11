#!/bin/sh
# Watkins Glen, the whole build from LilSki's layout and the user's game files to a linted package.
# Run from the repo root:  sh tools/wglen/build_all.sh [tag]      (logs and outputs in work/, private)
#
# Order (docs/PLAN.md §10-11): geometry -> trackgen -> collision -> terrain -> lighting -> KMT's assemble and
# routes 2-12 (the fixes that made KMT drive) -> worlds, regate, track space -> cameras and track info ->
# race scenes, trackside, stock layers, camera and scene fixes -> lint.  AI pace (needs the stock AI
# library) and the ship-code rename come after.
set -e
TAG="${1:-0.17}"
R="$PWD"
sh tools/wglen/link_game_files.sh
. tools/wglen/env.sh
mkdir -p work
[ -f third_party_private/wg_ac/SHIFT.txt ] || $PY -I tools/wglen/shift_source.py third_party_private/wg_ac_orig third_party_private/wg_ac > work/shift_source.log   # the grid fit (lesson 11)
export PYTHONPATH="$PYTHONPATH:$R/vendor/kuwait-f1-mod/tools/trackgen:$R/vendor/kuwait-f1-mod/tools/camtrack:$R/tools/wglen/dubai:$R/vendor/kuwait-f1-mod/tools/telemetry:$R/vendor/kuwait-f1-mod/tools/audit/community/audit"
K="$PY $R/tools/wglen/kmt_run.py"
W="$R/work/a1"
GD="$R/work/wg_v1/gamedata"
mkdir -p "$W"
# the zstd frame cache (env.sh) pays off within a build (route steps recompress the same AI tables); kept across
# builds it grew 5.5 GB in four and filled the disk mid-build (0.25): emptied at each start
rm -rf "${ERP_ZSTD_CACHE:?}"
log() { echo "[$(date +%H:%M:%S)] $*"; }

# BUILD_FROM=assemble: reuse work/a1's geometry, collision, terrain, walls and lighting (each stage's inputs unchanged
# since they were made: the caller's responsibility; for a code-only change after the lighting stage)
# EA's garage set behind LilSki's pit boxes (values explained at garage_boxes.py below; set here: BUILD_FROM skips that block)
GAR_FIRST=415; GAR_PITCH=15; GAR_LAT=7.94
# BUILD_FROM=manifest: the finished stages up to the tree reach step are reused (h_<tag>/reach/package, the only stage
# copy next_stage keeps); the manifest, lint and gates run again (for a failure after it)
if [ "${BUILD_FROM:-}" = manifest ]; then
    H="$W/h_$TAG"; prev="$H/reach/package"
    [ -f "$prev/watkins.erp" ] || { echo "BUILD_FROM=manifest: no $prev/watkins.erp" >&2; exit 1; }
else
if [ "${BUILD_FROM:-}" != assemble ]; then
log "geometry"
$PY tools/wglen/prepare_inputs.py third_party_private/wg_ac work/inputs_v1 > "$W/prepare.log"
$PY tools/wglen/kerbs_ac.py work/inputs_v1 > "$W/kerbs_ac.log"                     # LilSki's 24 kerb runs
cp tracks/watkins_glen/trackgen/watkinsglen.yaml work/inputs_v1/
$PY tools/wglen/trees_xz.py third_party_private/wg_ac work/inputs_v1/trees_xz.json > "$W/trees_xz.log"   # soundzones' trees
export ARAGON_TREES="$R/work/inputs_v1/trees_xz.json"
$PY tools/wglen/pit_wall_follow_ac.py third_party_private/wg_ac work/inputs_v1/pit_lane.csv \
    work/inputs_v1/pit_wall_follow_ac_line.csv > "$W/pit_wall_follow_ac_line.log"   # LilSki's pit wall face from his line
# the teams' stands belong in the pit lane, in front of the pit wall, as at Bahrain (4.0 m from the fast lane): his
# wall's face is 3.8 m from his line along the garages, so the line moves 2.5 m towards the garages (tools/wglen/pit_shift.py,
# lesson 10; GAR_LAT drops by as much), and his wall is measured again from it
mv work/inputs_v1/pit_lane.csv work/inputs_v1/pit_lane_ac.csv
$PY tools/wglen/pit_shift.py work/inputs_v1/pit_lane_ac.csv work/inputs_v1/pit_wall_follow_ac_line.csv \
    work/inputs_v1/pit_lane.csv vendor/kuwait-f1-mod/tools/trackgen/trackgen/config.yaml tracks/watkins_glen/trackgen/watkinsglen.yaml \
    > "$W/pit_shift.log" || { cat "$W/pit_shift.log"; exit 1; }
$PY tools/wglen/pit_wall_follow_ac.py third_party_private/wg_ac work/inputs_v1/pit_lane.csv \
    work/inputs_v1/pit_wall_follow.csv > "$W/pit_wall_follow.log"     # LilSki's pit wall face (trackgen pit.wall_follow_csv)
rm -rf "${R:?}/work/wg_v1"
( cd vendor/kuwait-f1-mod/tools/package && $K trackgen.cli build --centerline "$R/work/inputs_v1/centerline.csv" --config "$R/work/inputs_v1/watkinsglen.yaml" \
    --out "$R/work/wg_v1" > "$W/trackgen.log" 2>&1 )         # through kmt_run: the collision road (collision_rows.py)

log "drawn ground: the run-off in LilSki's own shapes (tools/wglen/scenery/runoff_ra.py from his physics; visual only)"
$PY tools/wglen/scenery/runoff_ra.py work/inputs_v1 work/inputs_v1/runoff_ra.geojson > "$W/runoff_ra.log"
cat tracks/watkins_glen/trackgen/watkinsglen.yaml tracks/watkins_glen/trackgen/runoff_drawn.yaml > work/inputs_v1/watkinsglen_drawn.yaml
rm -rf "${R:?}/work/wg_v1_drawn"
( cd vendor/kuwait-f1-mod/tools/package && $K trackgen.cli build --centerline "$R/work/inputs_v1/centerline.csv" \
    --config "$R/work/inputs_v1/watkinsglen_drawn.yaml" --out "$R/work/wg_v1_drawn" > "$W/trackgen_drawn.log" 2>&1 )
export ARAGON_GRIP_POLY="$R/work/inputs_v1/runoff_ra.geojson"   # the collision's grip follows the drawing (build_collision.py)
# Watkins Glen (lesson 31): no ARAGON_GRIP_PKG.  Aragón's grip-step passes (build_collision.py, 0.29c: probe the last
# build's track space, keep the old grip near each step, rebuild, up to 4 times) do not converge here: W4's first full
# build with W3's package found 97, 198, 202, 202 steps and relabelled the bank into the Esses underpass trench
# (s 1,090-1,098 R, 12-18 m out) from grass to run-off asphalt: lint collision.steps FAIL (150, 21 over 0.25 m).  W1
# (FIRST_BUILD=1: no earlier package) built its collision in the single pass, the one W1-W3 shipped and the user drove
# (91 steps, none over 0.25 m off the pit lane).  The single pass, rerun for W4: every surface's triangle count as W1's
# shipped collision but grass / pit tarmac (the assembly's own later edits), the trench grass again (builds/w4/NOTES.md).
unset ARAGON_GRIP_PKG

log "ground onto LilSki's (trackgen's off-road ground, barriers and signs moved by his ground - ours; tools/wglen/visual/ground_ac.py)"
$PY tools/wglen/visual/ground_ac.py "$R/work/wg_v1" "$R/third_party_private/wg_ac" "$W/ground_ac.json" > "$W/ground_ac.log" 2>&1
$PY tools/wglen/visual/ground_ac.py "$R/work/wg_v1_drawn" "$R/third_party_private/wg_ac" "$W/ground_ac_drawn.json" \
    > "$W/ground_ac_drawn.log" 2>&1
# 0.29c: one ground: our drawn apron clipped out wherever he has ground (tools/wglen/visual/apron_clip.py)
$PY tools/wglen/visual/apron_clip.py "$R/work/wg_v1_drawn/Watkins Glen_visual.obj" "$R/third_party_private/wg_ac" \
    "$W/apron_clip.json" > "$W/apron_clip.log" 2>&1
# 0.51 (the user: the box markings should line up with the garages): EA's garage set paints every team's box (15 m
# apart); trackgen's own plain rectangles (11, 18 m apart) are dropped from the drawn ground (the user's choice)
$PY tools/wglen/visual/strip_objects.py "$R/work/wg_v1_drawn/Watkins Glen_visual.obj" Pit_BoxMarks \
    > "$W/strip_boxmarks.log" || { cat "$W/strip_boxmarks.log"; exit 1; }

[ "${BUILD_UNTIL:-}" = "collision" ] && { log "stop before collision (BUILD_UNTIL)"; exit 0; }
log "collision"
$PY - <<PY > "$W/collision.log"
from pathlib import Path
import sys; sys.path.insert(0, "$R/tools/wglen"); import kmt_run; kmt_run.install()
from kuwaitpkg import aispline, collision
collision.MAX_CELLS = 1100      # this TRN is only the ground the scenery and walls stand on; the shipped one (walls) keeps 1,000
gd, out = Path("$GD"), Path("$W/track")
out.mkdir(parents=True, exist_ok=True)
aispline.write_aispline(gd, out, "watkins")
collision.run(Path("$R/work/wg_v1/Watkins Glen_collision.obj"), Path("$W/collision_tg"), gamedata=gd,
              aispline_xml=out / "watkins_ai_track.aispline.xml", code="watkins")
PY
TRN0="$W/collision_tg/watkins_terrain.trn"     # trackgen's collision: the ground the scenery and walls stand on

# EA's garage set behind LilSki's pit boxes: garage 1's box at GAR_FIRST m of pit lane, EA's pitch, the car stop GAR_LAT m
# from the lane line.  Watkins Glen: EA's 12 garages stand centred on his 43 boxes (pit s 299-696, middle 497.5; ours
# 415-580), the car stop where his boxes are (9.64 m from his line - the line's 1.7 m shift = 7.94 m), and their boxes
# cut his buildings there (functional.py cutbox).
$PY tools/wglen/garage_boxes.py "$GD" $GAR_FIRST $GAR_PITCH $GAR_LAT "$W/garage_boxes.json" > "$W/garage_boxes.log"

# (Aragón cut Fenryr's start-light box and podium here; LilSki has neither: functional.py cutbox passes the garages)
$PY tools/wglen/functional.py cutbox "$GD" "$W/garage_boxes.json" "$W/terrain_cut_boxes.json" > "$W/terrain_cut.log"
[ "${BUILD_UNTIL:-}" = "terrain" ] && { log "stop before terrain (BUILD_UNTIL)"; exit 0; }
log "terrain (with LilSki's AC scenery, cut where the garages stand: private build)"
# 0.29b: one ground. Over our apron his ground was kept but sunk 0.2 m, and the apron's 31 m triangles meet his hills
# only at their corners: the two poked through each other in blobs (the ragged pale/brown patchwork).  Now his is drawn
# 0.15 m over ours there: his ground wherever he has one, ours only where he has none.
WG_ROOF_BOXES="$W/garage_boxes.json" EA_BARRIERS=1 EA_DRESS=1 ARAGON_HIS_OVER_APRON_SINK_M=0.05 SC_CUT="$W/terrain_cut_boxes.json" SC_OBJ="$R/work/wg_v1_drawn/Watkins Glen_visual.obj" SC_GD="$GD" SC_TRN="$TRN0" \
    sh tools/wglen/scenery/build_scenery.sh "$W/terrain" drape > "$W/terrain_stage.log" 2>&1

log "barriers (LilSki's walls into the collision: private build; fails over 1,000 cells)"
sh tools/wglen/scenery/build_walls.sh "$W/collision" "$R/work/wg_v1/Watkins Glen_collision.obj" \
    "$R/work/wg_v1/Watkins Glen_visual.obj" "$GD" "$TRN0" "$W/track/watkins_ai_track.aispline.xml" \
    "$W/terrain/align/drape.npz" > "$W/walls.log" 2>&1
TRN="$W/collision/watkins_terrain.trn"          # assemble_a1.py reads this path

log "lighting (terrain AO from the terrain stage's mesh: EA-strength contact shading; tools/wglen/visual/ao_bake.py)"
mkdir -p "$W/lighting"
$PY tools/wglen/visual/ao_bake.py "$W/terrain/watkins_terrain.erp" "$W/lighting/ao_terrain.npz" "$W/lighting/ao_terrain.png" \
    > "$W/ao.log" 2>&1
export ARAGON_AO="$W/lighting/ao_terrain.npz"
$PY tools/wglen/daylight_lightmap.py "$GD" "$W/lighting/lights_none.json" watkins "$W/lighting" > /dev/null
( cd vendor/kuwait-f1-mod/tools/lighting && $PY world_lightmap.py ddgi --gamedata "$GD" \
    --lights "$W/lighting/lights_none.json" --code watkins --out "$W/lighting" > /dev/null )
# the baked light list (emissive lights for the night pass): Watkins Glen has no floodlights, so only the daylight
# file's one 1,000 lm georeference lamp over the start line (assemble needs the resource; RA lesson 15)
( cd vendor/kuwait-f1-mod/tools/egoformats && $PY -m egoformats.lightlist "$W/lighting/lights_none.json" \
    "$W/lighting/watkins_light_list.bake.erp" > /dev/null )

fi
export ARAGON_TREES="$R/work/inputs_v1/trees_xz.json" ARAGON_GRIP_POLY="$R/work/inputs_v1/runoff_ra.geojson"
export ARAGON_AO="$W/lighting/ao_terrain.npz"
TRN0="$W/collision_tg/watkins_terrain.trn"; TRN="$W/collision/watkins_terrain.trn"
[ "${BUILD_UNTIL:-}" = "assemble" ] && { log "stop before assemble (BUILD_UNTIL)"; exit 0; }
log "assemble (test1)"
rm -rf "${W:?}/assembled"
( cd vendor/kuwait-f1-mod && $PY "$R/tools/wglen/assemble_a1.py" "$W/assembled" > "$W/assemble.log" 2>&1 )

cd vendor/kuwait-f1-mod/tools/package
O="$R/work/kmt_out"
# the Bahrain controls (A -> G -> G4 -> G5) feed nothing but route6's checks against G5 (per-team AI types and names)
# and hold no Aragon content: built again only when KMT's code, our hooks or the game files change (LESSONS §23)
# vendor/kuwait-f1-mod is an export, not a git checkout: `git rev-parse` failed and, under set -e, ended the subshell
# before anything was hashed, so the key was always sha256("") = e3b0c442... (RA lesson 16).  KMT's sources are hashed instead
CKEY=$( (cd "$R/vendor/kuwait-f1-mod" && find tools/package tools/egoformats -name '*.py' -not -path '*/tests/*' | sort | xargs cat;
         cat "$R/tools/wglen/kmt_run.py"; ls -lL "$R/vendor/kuwait-f1-mod/game_files" 2>/dev/null || true) \
        | sha256sum | cut -c1-20)
if [ "$(cat "$O/controls.key" 2>/dev/null)" = "$CKEY" ] && [ -f "$O/test_v5/G5_control/package/watkins.erp" ]; then
    A=""; G=""; G4=""; G5=""; log "Bahrain controls reused ($CKEY)"
else
    rm -f "$O/controls.key"; A="A,"; G="G,"; G4="G4,"; G5="G5,"
fi
for step in "bisect --out ../../out/test_v2 --only ${A}B --no-validate" "route3 --out ../../out/test_v3 --only ${G}H --no-validate" \
            "route4 --out ../../out/test_v4 --only ${G4}H4" "route5 --out ../../out/test_v5 --only ${G5}H5" \
            "route6 --out ../../out/test_v6 --only H6 --collision h5" "route7 --only H7a --collision h5" \
            "route9 --collision h5" "route11 --collision h5" "route12 --only e"; do
    m="${step%% *}"; log "$m"
    $K kuwaitpkg.$step > "$W/$m.log" 2>&1
    find "$O" -name "*_PRIVATE.zip" -delete         # read only by the step's own validation: ~0.4 GB each, 13 of them
done
if [ -n "$A" ]; then echo "$CKEY" > "$O/controls.key"; fi

H="$W/h_$TAG"                    # each build its own folder; work/a1/h -> the newest that finished (agents read it)
rm -rf "${H:?}"; mkdir -p "$H"
[ "${BUILD_UNTIL:-}" = "worlds" ] && { log "stop before worlds (BUILD_UNTIL)"; exit 0; }
log "worlds, regate, track space"
$K kuwaitpkg.allworlds --base "$O/test_v12/H12e_kuwait/package" --db "$R/third_party_private/db/gamedatabases.2025.bin" \
    --out "$H/worlds" --tag "$TAG" > "$H/worlds.log" 2>&1
$K kuwaitpkg.regate --base "$H/worlds/package" --out "$H/regate" --tag "$TAG" > "$H/regate.log" 2>&1
$PY "$R/tools/wglen/ts_rebuild.py" "$H/regate/package" "$H/ts" > "$H/ts.log"
$K kuwaitpkg.tsreach --base "$H/ts" --out "$H/tsreach" --tag "$TAG" --centerline "$GD/centerline.csv" > "$H/tsreach.log" 2>&1

$PY "$R/tools/wglen/pit_wall_csv.py" "$R/work/wg_v1/Watkins Glen_collision.obj" "$GD" "$W/pit_wall_follow.csv" \
    > "$H/pitwall.log"
log "garages (EA's F1 garage set and every garage placement behind LilSki's pit boxes; KMT f1garages)"
$K kuwaitpkg.f1garages --base "$H/tsreach/package" --gamedata "$GD" --gamedata-out "$H/gamedata_garages" \
    --out "$H/garages" --tag "$TAG" --first-s $GAR_FIRST --pitch $GAR_PITCH --box-lat $GAR_LAT \
    --pit-wall-csv "$W/pit_wall_follow.csv" > "$H/garages.log" 2>&1
cmp -s "$H/garages/garage_boxes.json" "$W/garage_boxes.json" || { echo "garage boxes differ from the terrain's"; exit 1; }
cp "$H/gamedata_garages/pit_boxes.csv" "$GD/pit_boxes.csv"      # later stages read the moved pit boxes

log "cameras and track info"
( cd ../camtrack && for c in cameras trackinfo; do $K camtrack.build $c --out ../../out/${c}_v1 > "$H/camtrack_$c.log" 2>&1; done )
$K kuwaitpkg.full --base "$H/garages/package" --out "$H/full" --no-scenery --cameras --trackinfo --event-graph bahrain \
    > "$H/full.log" 2>&1

log "race scenes, trackside, stock layers, camera and scene fixes"
# racescenes lays the podium group in the pit lane's frame (12.5 m off the lane, before the first box);
# functional.py then moves it rigidly into LilSki's Victory Lane (lesson 13)
PODIUM_S=$($PY -c "import csv; b=[float(r['s_pit']) for r in csv.DictReader(open('$GD/pit_boxes.csv'))]; print(round(min(b) - 64.9, 1))")
$K kuwaitpkg.racescenes --base "$H/full/package" --gamedata "$GD" --collision "$TRN" --pit-wall-csv "$W/pit_wall_follow.csv" \
    --podium-s "$PODIUM_S" --podium-face 12.5 --out "$H/racescenes" --tag "$TAG" > "$H/racescenes.log" 2>&1
ARAGON_TERRAIN_ERP="$W/terrain/watkins_terrain.erp" ARAGON_AC_WALLS="$W/collision/walls/ac_walls.obj" $K kuwaitpkg.trackside --base "$H/racescenes/package" --gamedata "$GD" --collision "$TRN" \
    --terrain-erp "$W/terrain/watkins_terrain.erp" --config "$R/tracks/watkins_glen/trackside.json" \
    --out "$H/trackside" --tag "$TAG" > "$H/trackside.log" 2>&1
prev="$H/trackside/package"
# keep only the last good stage package (Dubai lesson 39; 0.26 filled the disk with 15 stage packages, ~7 GB):
# the packages before trackside are read by nothing after it, and each later stage's goes once the next one is written
for d in worlds regate tsreach garages full racescenes; do rm -rf "${H:?}/${d:?}/package"; done
next_stage() { old="$prev"; prev="$1"; case "$old" in "$H"/*/package) [ "$old" != "$prev" ] && rm -rf "${old:?}" ;; esac; return 0; }
for m in stocklayers camfix introcams pittriggers introflag wallscenes; do
    log "$m"
    $K kuwaitpkg.$m --base "$prev" --out "$H/$m" --tag "$TAG" > "$H/$m.log" 2>&1
    next_stage "$H/$m/package"
done
log "flag camera at Bahrain's range from its target (lesson 24; tools/wglen/flagcam.py)"
$K flagcam --base "$prev" --out "$H/flagcam" --tag "$TAG" > "$H/flagcam.log" 2>&1 || { tail -3 "$H/flagcam.log"; exit 1; }
next_stage "$H/flagcam/package"

log "the stands: EA's crowd in LilSki's stands (0.30, step 3; tools/wglen/crowd_seats.py), then Bahrain's sound and effects layers and race director (KMT ambience)"
$K crowd_seats "$prev" "$GD" "$H/crowd/package" > "$H/crowd.log" 2>&1 || { tail -3 "$H/crowd.log"; exit 1; }
next_stage "$H/crowd/package"
$K kuwaitpkg.ambience --base "$prev" --out "$H/ambience" --tag "$TAG" > "$H/ambience.log" 2>&1
next_stage "$H/ambience/package"

log "myteamslots (2026 career: the 12th team's grid slots, garage, pit box; KMT H83)"
$K kuwaitpkg.myteamslots --base "$prev" \
    --bahrain-myteam "$R/third_party_private/game/2025_asset_groups/environment_package/tracks/bahrain/wep/bahrain_f1_26_myteam.erp" \
    --collision "$TRN" --out "$H/myteamslots" --tag "$TAG" > "$H/myteamslots.log" 2>&1
next_stage "$H/myteamslots/package"

[ "${BUILD_UNTIL:-}" = "pace" ] && { log "stop before pace (BUILD_UNTIL)"; exit 0; }
log "AI pace (tools/wglen/pace: EA car model, own line, timing-line re-time, EA braking, race build, ERS)"
( cd "$R" && PACE_WORK="$H/pace" PACE_SEED="$R/work/pace" sh tools/wglen/pace/run_pace.sh "$prev" > "$H/pace.log" 2>&1 )
grep -E "^\| ai\.|origin|worst" "$H/pace.log" || true
next_stage "$H/pace/race/package"
rm -rf "${H:?}/pace/base" "${H:?}/pace/r0" "${H:?}/pace/build" "${H:?}/pace/relined.erp"
# (Aragón 0.45's second brake line at its T8 is Aragón's own fix: not carried over)

log "the track's sound zones: ambient reverb and background, corner pass-bys, fence whooshes (0.30; KMT soundzones)"
$K kuwaitpkg.soundzones --base "$prev" --gamedata "$GD" --out "$H/sound" --tag "$TAG" > "$H/sound.log" 2>&1
next_stage "$H/sound/package"

log "colours: kerbs red / yellow from track.json (LilSki's curbs.dds, brighter)"
$K kuwaitpkg.colourfix --base "$prev" --out "$H/colourfix" --tag "$TAG" > "$H/colourfix.log" 2>&1
next_stage "$H/colourfix/package"

log "EA's grass: his land and our filler on core_grass_a_04 at EA's tint, world-mapped (lesson 38; tools/wglen/visual/ground_tint.py)"
$K visual.ground_tint "$prev" "$H/groundtint/package" > "$H/groundtint.log" 2>&1 || { tail -3 "$H/groundtint.log"; exit 1; }
next_stage "$H/groundtint/package"

log "minimap (clean band; straight-mode rulers on the x-mode textures only)"
$K kuwaitpkg.minimapfix --base "$prev" --out "$H/minimap" --tag "$TAG" > "$H/minimap.log" 2>&1
next_stage "$H/minimap/package"

log "menu art (the US flag; LilSki's render: private)"
[ -d "$R/work/data/ui_art" ] || $PY "$R/tools/wglen/career/menu_art.py" make "$R/work/data/ui_art" > "$H/menu_art_make.log" 2>&1
$PY "$R/tools/wglen/career/menu_art.py" apply "$prev" "$R/work/data/ui_art" "$H/menu_art/package" --tag "$TAG" \
    > "$H/menu_art.log" 2>&1
next_stage "$H/menu_art/package"

# (Aragón's specfix mirrored the spectator cameras for its left-hand pit lane; Road America's is on the right, as
# Bahrain's: nothing to mirror, lesson 7)

log "HUD markup to EA's convention: suggested gear 150 m before braking, no line-display zone across the line (gate)"
$K markupfix "$prev" "$GD" "$H/markupfix/package" > "$H/markupfix.log" 2>&1 || { tail -3 "$H/markupfix.log"; exit 1; }
next_stage "$H/markupfix/package"
log "the game hands the car back where the pit exit meets the track, as EA's Bahrain (0.41; tools/wglen/pit_merge.py)"
$K pit_merge "$prev" "$GD" "$H/pitmerge/package" > "$H/pitmerge.log" 2>&1 || { tail -3 "$H/pitmerge.log"; exit 1; }
next_stage "$H/pitmerge/package"
log "the pit lane's track space and safety car as EA's Bahrain and Kyalami (0.47; tools/wglen/pit_space.py)"
$K pit_space "$prev" "$GD" "$H/pitspace/package" > "$H/pitspace.log" 2>&1 || { tail -3 "$H/pitspace.log"; exit 1; }
next_stage "$H/pitspace/package"
log "dead weight out (Bahrain's crowd file, an unused texture; Dubai's prune_dead)"
$K prune_aragon "$prev" "$H/prune/package" > "$H/prune.log" 2>&1
next_stage "$H/prune/package"

log "EA's working start lights, pit-exit light and pit speed-limit signs (0.28; Dubai lesson 69's completeness audit)"
$K functional "$prev" "$GD" "$H/functional/package" > "$H/functional.log" 2>&1 || { tail -3 "$H/functional.log"; exit 1; }
next_stage "$H/functional/package"

log "EA's barriers on every collision wall: impact, debris fence, tyre stacks, pit wall (0.31, step 4a; tools/wglen/eabarriers.py)"
$K eabarriers "$prev" "$GD" "$TRN" "$W/collision/walls/hybrid_collision.obj" "$R/third_party_private/wg_ac" \
    "$H/barriers/package" > "$H/barriers.log" 2>&1 || { tail -3 "$H/barriers.log"; exit 1; }
next_stage "$H/barriers/package"

log "EA's dressing: pit kit, recovery vehicles by the marshal posts (KMT dressing, its own trees off), EA trees at LilSki's (0.32, step 4b)"
$K kuwaitpkg.dressing --base "$prev" --gamedata "$GD" --collision "$TRN" --terrain-erp "$W/terrain/watkins_terrain.erp" \
    --out "$H/dress" --tag "$TAG" > "$H/dress.log" 2>&1 || { tail -3 "$H/dress.log"; exit 1; }
next_stage "$H/dress/package"
$K ea_trees "$prev" "$GD" "$R/third_party_private/wg_ac" "$H/trees/package" > "$H/trees.log" 2>&1 || { tail -3 "$H/trees.log"; exit 1; }
next_stage "$H/trees/package"
log "EA's knock-over brake boards, 150 / 100 / 50 m before the heavy stops: official T1 (265 -> 107 km/h), the Inner Loop (294 -> 111), T6 (230 -> 124), the Toe T7 (226 -> 106), the Heel T8 (253 -> 100) (trackgen T1, T5, T11, T12, T13; LilSki's own markers are dropped)"
$K kuwaitpkg.brakeboards --base "$prev" --gamedata "$GD" --collision "$TRN" --out "$H/boards" --tag "$TAG" \
    --corners T1:pzero,T5:dhl,T11:gulf_air,T12:louis_vuitton,T13:dhl > "$H/boards.log" 2>&1 || { tail -3 "$H/boards.log"; exit 1; }
next_stage "$H/boards/package"
# trees on his slopes: a footprint corner stood up to 6 m over the falling ground (0.32: lint scene.seating 82 / 12);
# Dubai's seat_fix (never edited) moves each tree by lint's own gap, nothing else (Dubai lesson 71)
PYTHONPATH="$PYTHONPATH:$R/../Dubai-Autodrome/tools/dubai" $K seat_fix "$prev" "$GD" "$H/seat/package" speedtrees speedtrees_b speedtrees_c speedtrees_d \
    > "$H/seat.log" 2>&1 || { tail -3 "$H/seat.log"; exit 1; }
next_stage "$H/seat/package"
# R2 (lesson 26): no tree where a car can reach it without a wall between (lint scene.drivable's own test; Dubai's
# drop_reachable, never edited): 30 of 27,478 (R1's 1,550 had 3, which lint only warned about)
PYTHONPATH="$PYTHONPATH:$R/../Dubai-Autodrome/tools/dubai" $K drop_reachable "$prev" "$GD" "$H/reach/package" \
    speedtrees speedtrees_b speedtrees_c speedtrees_d > "$H/reach.log" 2>&1 || { tail -3 "$H/reach.log"; exit 1; }
next_stage "$H/reach/package"
fi   # BUILD_FROM=manifest

log "manifest: Aragón's values (route3 wrote KMT's); then the database-checked values win where both set one"
$PY "$R/tools/wglen/manifest_aragon.py" "$prev" "$GD" > "$H/manifest.log"
$PY "$R/tools/wglen/career/apply_manifest.py" "$prev" "$R/tracks/watkins_glen/manifest_aragon.json" \
    --db "$R/third_party_private/db/gamedatabases.2025.bin" >> "$H/manifest.log" 2>&1
$PY "$R/tools/wglen/pace/ar_manifest.py" "$prev" "$H/pace" >> "$H/manifest.log"   # ERS block + difficulty slider
# the crowd in EA's United States colours (texas: EA's Austin row, red / blue / black, bias 0.8), Dubai's tool, never edited; the copy slot's were Bahrain's
$PY "$R/../Dubai-Autodrome/tools/dubai/crowd_colours.py" "$prev" "$H/pace/stockdb.json" texas >> "$H/manifest.log"

[ "${BUILD_UNTIL:-}" = "lint" ] && { log "stop before lint (BUILD_UNTIL)"; exit 0; }
log "lint"
$K kuwaitpkg.lint --pkg "$prev" --gamedata "$GD" --out "$H/lint" > "$H/lint.log" 2>&1 || true
$PY "$R/tools/wglen/ts_territory.py" "$prev" "$GD" > "$H/territory.log" 2>&1 || true
sed -n 3p "$H/lint/LINT.md"
grep -E "^\| [a-z]" "$H/lint/LINT.md" | grep -v "| PASS |" | cut -c1-200
cat "$H/territory.log"

log "gates (docs/CONSTITUTION.md section 10): a failed gate means no zip"
B="$R/third_party_private/game/2025_asset_groups/environment_package/tracks/bahrain"
G_FAIL=""
grep -E "^\| [a-z.]+ \| \*\*FAIL" "$H/lint/LINT.md" | grep -v "^| trackspace.overlap " > "$H/gate_lint.log" && G_FAIL="$G_FAIL lint"
$K pace_gate "$prev/watkins.erp" "$R/tracks/watkins_glen/ai_pace_reference.json" > "$H/gate_pace.log" 2>&1 || G_FAIL="$G_FAIL pace"
$K fom_gate "$prev/watkins.erp" > "$H/gate_fom.log" 2>&1 || G_FAIL="$G_FAIL fom"   # 0.55, lesson 48: the generic car against McLaren
$K pkg_audit "$prev" --bahrain "$B/bahrain_common.erp" --b2 "$R/vendor/kuwait-f1-mod/game_files/decoded/b2pkg" \
    --json "$H/pkg_audit.json" > "$H/gate_pkg.log" 2>&1 || G_FAIL="$G_FAIL pkg_audit"
$K trackinfo_gate "$prev/watkins.erp" > "$H/gate_trackinfo.log" 2>&1 || G_FAIL="$G_FAIL trackinfo"   # lesson 27
sh "$R/tools/wglen/audit/run.sh" pitvol "$prev/watkins.erp" > "$H/gate_pitvol.log" 2>&1   # lesson 36: pit objects in the pit list only (EA's Bahrain)
$PY -c "import re,sys; t=open('$H/gate_pitvol.log').read(); o=re.findall(r'^  \S+ +s .* in (\[.*\])$', t, re.M); print(f'pitvol: {len(o)} pit objects, {sum(\"main\" in x for x in o)} in the main list'); sys.exit(0 if o and not any('main' in x for x in o) else 1)" \
    >> "$H/gate_pitvol.log" || G_FAIL="$G_FAIL pitvol"
$K visual.tex_gate "$prev" > "$H/gate_tex.log" 2>&1 || G_FAIL="$G_FAIL tex"   # lesson 34: 1.0.2 named a texture it lacked
$K qa.pit_smooth_gate "$prev" "$GD" > "$H/gate_pitsmooth.log" 2>&1 || G_FAIL="$G_FAIL pit_smooth"   # lesson 37: the pit exit's stairs
rm -f "$H/stands_check.json"   # a crash must not leave the last run's verdict to be read
ARAGON_TERRAIN_ERP="$W/terrain/watkins_terrain.erp" $K stands_check "$prev" "$GD" "$W/collision/watkins_terrain.trn" "$W/terrain/watkins_terrain.erp" \
    "$R/tracks/watkins_glen/trackside.json" "$H/stands_check.json" > "$H/gate_stands.log" 2>&1 || G_FAIL="$G_FAIL stands"   # lesson 46
$PY - "$H/pace/reline_info.json" "$R/tracks/watkins_glen/brake_seat.json" > "$H/gate_brakeseat.log" 2>&1 <<'PY' || G_FAIL="$G_FAIL brake_seat"
import json, sys                                    # lesson 35: every forced brake line seated on a real corner
L = json.load(open(sys.argv[1]))["brakes"]["lines"]
for b in json.load(open(sys.argv[2]))["lines"]:
    v = L[b]; print(f"brake line {b}: gate {v['gate']}, R {v['radius_m']} m, forced {v.get('forced')}")
    assert "forced" in v and v["radius_m"] < 200, f"brake line {b} not on a corner"
PY
$K origin_test "watkinsglen=$prev/watkins.erp" > "$H/gate_origin.log" 2>&1
$PY -c "import re,sys; m=re.search(r'a line\+route: median +([-+0-9]+)', open('$H/gate_origin.log').read()); sys.exit(0 if m and abs(int(m.group(1))) <= 10 else 1)" \
    || G_FAIL="$G_FAIL origin"
{ grep -E '"(result|placed|members|buried)"' "$H/stands_check.json" || tail -1 "$H/gate_stands.log"; } | tr -d '\n '; echo; cat "$H/gate_pace.log" "$H/gate_fom.log" "$H/gate_trackinfo.log" "$H/gate_tex.log" "$H/gate_brakeseat.log" "$H/gate_pitsmooth.log"; tail -1 "$H/gate_pitvol.log"; tail -1 "$H/gate_pkg.log"; tail -1 "$H/gate_origin.log"
if [ -n "$G_FAIL" ]; then log "GATES FAILED:$G_FAIL (no zip)"; exit 1; fi
log "gates PASS (markup gate ran at its step)"
KEEP="$(dirname "$prev")/"                       # the final stage's folder (prev is <stage>/package)
for d in "$H"/*/; do                              # keep the final package and lint; stage copies are ~300 MB each
    case "$d" in "$KEEP"|"$H/lint/") ;; *) [ -d "$d/package" ] && rm -rf "${d:?}" ;; esac
done
[ -f "$prev/watkins.erp" ] || { echo "cleanup removed the final package: $prev"; exit 1; }
ln -sfn "$H" "$W/h.new" && mv -T "$W/h.new" "$W/h"   # repoint atomically, only after a finished build
log "done: $prev"
