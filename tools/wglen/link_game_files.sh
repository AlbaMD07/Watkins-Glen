#!/bin/sh
# Point KMT's game_files/ and out/ at the private copies and Aragón's work folders (run from the repo root).
# Nothing is copied into the submodule; everything here is private and excluded from git.  Idempotent.
set -e
R="$PWD"; K="$R/vendor/kuwait-f1-mod"; G="$K/game_files"; GAME="$R/third_party_private/game/2025_asset_groups"
PYP="$K/tools/egoformats:$K/tools/package"
# 1. KMT's out/ is a link to work/kmt_out: made first, so the links put inside it below survive
mkdir -p "$R/work/kmt_out" "$R/work/a1/lighting"
if [ ! -L "$K/out" ]; then rm -rf "${K:?}/out"; ln -s "$R/work/kmt_out" "$K/out"; fi
# 2. the user's Bahrain files and database in KMT's batch layout
mkdir -p "$G/batch1/game_package/gamedatabases"
for b in batch1 batch2 batch3 batch4 batch5; do mkdir -p "$G/$b"; ln -sfn "$GAME" "$G/$b/2025_asset_groups"; done
ln -sfn "$R/third_party_private/db/gamedatabases.2025.bin" "$G/batch1/game_package/gamedatabases/gamedatabases.2025.bin"
#    stocklayers: garage probe 01 from batch3, 02-10 from batch6/**/probes/ (a real folder: ** skips symlinked ones)
B6="$G/batch6/2025_asset_groups/environment_package/tracks/bahrain/probes"; rm -rf "${G:?}/batch6"; mkdir -p "$B6"
for k in 02 03 04 05 06 07 08 09 10; do ln -sfn "$GAME/environment_package/tracks/bahrain/probes/probes_garage_$k.erp" "$B6/probes_garage_$k.erp"; done
# 3. Autopolis 1.1.5 as route4's 25 MiB parts, and the inputs made from the private sources.  Watkins Glen: skipped
#    (with a notice) until the user's autopolis.erp is in third_party_private/autopolis/; only the assembly needs it
if [ -f "$R/third_party_private/autopolis/autopolis.erp" ]; then
    ( cd "$R/third_party_private" && mkdir -p autopolis_parts && cd autopolis_parts \
      && { [ -e autopolis.erp.part001 ] || split -b 26214400 -d -a 3 --numeric-suffixes=1 ../autopolis/autopolis.erp autopolis.erp.part; } \
      && for f in manifest.json ui swofty.json; do ln -sfn ../autopolis/$f $f; done )
    ln -sfn "$R/third_party_private/autopolis_parts" "$G/autopolis"
    PYTHONPATH="$PYP" "$R/vendor/kuwait-f1-mod/.venv/bin/python" "$R/tools/wglen/make_refs.py" "$R"
    ln -sfn "$R/work/kmt_out/autopolis_listing.txt" "$K/research/game_decode/erp_listings/autopolis.txt"
    ln -sfn "$R/work/kmt_out/autopolis_ui_textures.json" "$R/third_party_private/autopolis_parts/ui_textures.json"
else
    echo "link_game_files: no third_party_private/autopolis/autopolis.erp: route4 (the assembly) cannot run yet" >&2
fi
# the inputs made from the private sources (the daylight lamp file always; Autopolis's listings once it is there:
# lesson 18)
PYTHONPATH="$PYP" "$R/vendor/kuwait-f1-mod/.venv/bin/python" "$R/tools/wglen/make_refs.py" "$R"
# 4. Bahrain fragments KMT reads from game_files/decoded/
[ -e "$G/decoded/ai/mclaren__mclaren.vp_times.bin" ] && [ -e "$G/decoded/pkg/bahrain_f1_26_myteam__bahrain-objects_garages_f1_26_myteam.layer.temp0.bin" ] || PYTHONPATH="$PYP" "$R/vendor/kuwait-f1-mod/.venv/bin/python" "$R/tools/wglen/decode_donor.py" \
    "$GAME/environment_package/tracks/bahrain" "$G/decoded"
# 5. the AI library: the user's (28 stock tracks + KMT_team_laps.csv.gz, 7 Nov) in third_party_private/ai;
#    without it, a Bahrain-only one collected from the private copy
if [ -d "$R/third_party_private/ai/KMT_ai_library" ]; then
    ln -sfn "$R/third_party_private/ai" "$G/ai_library"
else
    [ -d "$R/work/kmt_out/ai_library/KMT_ai_library/bahrain" ] || "$R/vendor/kuwait-f1-mod/.venv/bin/python" -I "$K/tools/egoformats/collect_ai_library.py" \
        --game "$R/third_party_private/game" --out "$R/work/kmt_out/ai_library/KMT_ai_library"
    ln -sfn "$R/work/kmt_out/ai_library" "$G/ai_library"
fi
# 6. KMT's fixed input paths -> Aragón's (inside out/ = work/kmt_out)
mkdir -p "$R/work/kmt_out/kuwait_v1" "$R/work/kmt_out/scenery_v0"
ln -sfn "$R/work/a1/assembled" "$R/work/kmt_out/test_v1"                                        # bisect: test1
ln -sfn "$R/work/wg_v1/gamedata" "$R/work/kmt_out/kuwait_v1/gamedata"                      # route6+
ln -sfn "$R/work/wg_v1/Watkins Glen_visual.obj" "$R/work/kmt_out/kuwait_v1/KuwaitMotorTown_visual.obj"   # camtrack
ln -sfn "$R/work/a1/lighting" "$R/work/kmt_out/lighting_v1"                                     # bakes_gen
ln -sfn "$R/work/a1/lighting/lights_none.json" "$R/work/kmt_out/scenery_v0/lights.json"       # bakes_gen fixtures
# the career estimators (tools/wglen/career/*_estimate.py) read the stock AI library and a database copy here
mkdir -p "$R/work/kmt_out" "$R/work/data"
ln -sfn "$R/third_party_private/ai" "$R/work/kmt_out/ai_library"
[ -f "$R/work/data/gamedatabases.2025.copy.bin" ] || cp "$R/third_party_private/db/gamedatabases.2025.bin" "$R/work/data/gamedatabases.2025.copy.bin"
