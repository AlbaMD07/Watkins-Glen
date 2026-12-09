#!/bin/sh
# MotorLand Aragón: the AI pace chain (KMT's community-track action plan, steps 4-7; Sochi's scripts adapted).
# Run from the repo root:  sh tools/wglen/pace/run_pace.sh <package dir>
#   PACE_WORK=<out dir>       (default work/pace)
#   PACE_SEED=<earlier PACE_WORK>   reuse its asphalt edges and solved line when its collision is byte-identical
#   AI_LIBRARY, TEAM_LAPS     (default: KMT's game_files/ai_library links: KMT_ai_library, KMT_team_laps.csv.gz)
# Stops on a failed pass mark.  The finished package: $PACE_WORK/race/package.
set -e
R="$PWD"
. tools/wglen/env.sh
SRC="${1:-$R/work/a1/h/wallscenes/package}"
WK="${PACE_WORK:-$R/work/pace}"; export PACE_WORK="$WK"; mkdir -p "$WK/inputs"
P="$PY $R/tools/wglen/pace"
log() { echo "[$(date +%H:%M:%S)] $*"; }

# frozen inputs: a concurrent build_all.sh rewrites work/a1/h and work/wg_v1
export PACE_PKG="$WK/base/package" GAMEDATA="$WK/inputs/gamedata"
if ! cmp -s "$SRC/watkins.erp" "$PACE_PKG/watkins.erp"; then
    rm -rf "$WK/base"; mkdir -p "$WK/base"; cp -r "$SRC" "$PACE_PKG"
    rm -f "$WK/relined.erp" "$WK/reline_info.json"
fi
[ -d "$GAMEDATA" ] || cp -r "$R/work/wg_v1/gamedata" "$GAMEDATA"
sha256sum "$PACE_PKG/watkins.erp" > "$WK/base/sha256.txt"
$PY - "$PACE_PKG/watkins.erp" "$WK/trn_new.bin" <<'PY'
import sys
from egoformats.erp import Erp
open(sys.argv[2], "wb").write(next(r for r in Erp.read(sys.argv[1]).resources if r.type == "TRN~").fragments[0].data())
PY
if ! cmp -s "$WK/trn_new.bin" "$WK/trn_orig.bin"; then      # new collision: new edges, new line
    rm -rf "$WK/gamedata_asph" "$WK/line_cache.npz" "$WK/relined.erp" "$WK/reline_info.json"
fi
for f in stockdb.json pkgratio.json; do                     # the stock database dumps (track-independent)
    [ -f "$WK/$f" ] || [ -z "$PACE_SEED" ] || [ ! -f "$PACE_SEED/$f" ] || cp "$PACE_SEED/$f" "$WK/"
done
cd vendor/kuwait-f1-mod/tools/package           # KMT's modules read paths relative to here

log "1 car model (all seven table types EA's)"
$P/car_model.py "$PACE_PKG/watkins.erp" "$WK/car_model.json" | tail -1
grep -q '"differ": \[\]' "$WK/car_model.json" || { echo "car model not EA's: run car_model.py --fix first"; exit 1; }

log "2 asphalt centreline"
# The line solve reads nothing of the road but this step's output (the asphalt edges, gamedata_asph, asph_raw.npy;
# best_line(gamedata_asph, EA's car)).  So the cache is keyed on exactly that (0.25): the step always runs (~20 s)
# and a solve from the same edges is reused.  The 0.24 key (the road triangles' x/z) missed when the collision
# builder split the same road differently around changed walls and ground.
rm -rf "$WK/gamedata_asph" "$WK/asph_raw.npy"
$P/asphalt_cl.py > "$WK/asphalt_cl.txt"
ROADKEY=$( (cd "$WK" && cat gamedata_asph/*.csv asph_raw.npy) | sha256sum | cut -c1-20)
CACHE="$R/work/pace_cache/edges_$ROADKEY"
if [ -f "$CACHE/line_cache.npz" ]; then
    rm -rf "$WK/gamedata_asph"; cp -r "$CACHE/gamedata_asph" "$CACHE/line_cache.npz" "$CACHE/asph_raw.npy" "$WK/"
    log "line reused from work/pace_cache/edges_$ROADKEY (same asphalt edges)"
else
    rm -f "$WK/line_cache.npz" "$WK/relined.erp" "$WK/reline_info.json"
fi

for pass in 1 2 3; do
    log "3 line + r0 build (pass $pass)"
    ROUND=r0 BRK_FILE=none $P/ar_build.py > "$WK/r0.log" 2>&1
    $P/margin3.py > /dev/null; sed -n 2p "$WK/margin3.txt"
    grep -q "under 1.4 m at 0$" "$WK/margin3.txt" && break
    $P/apex_margin.py                              # pulls the edges in, clears the line cache
done
grep -q "under 1.4 m at 0$" "$WK/margin3.txt" || { echo "margins still under 1.4 m after 3 solves"; exit 1; }
mkdir -p "$CACHE" && cp -r "$WK/gamedata_asph" "$WK/line_cache.npz" "$WK/asph_raw.npy" "$CACHE/"   # for the next build

log "4 EA's braking by difficulty, neighbours"
$P/brkcurve.py "$WK/r0/package/watkins.erp" "$WK/brkcurve_r0.json" > "$WK/brkcurve_r0.txt"; tail -1 "$WK/brkcurve_r0.txt"
$P/similar.py "$WK/r0/package/watkins.erp" "$WK/similar.json" > "$WK/similar.txt"; tail -1 "$WK/similar.txt"

# Watkins Glen (lesson 22): the r0 scale leaves the build a few % gentler than EA's (the build's own shaping); a
# second pass corrects the scale by EA's / the build's per step, ERS mode and load, and the pass mark is a gate
BRK=brkcurve_r0.json
for bpass in 1 2; do
    log "5 the build (team balance, level, tops, re-time from the timing line, EA's braking)"
    ROUND=build BRK_FILE="$BRK" $P/ar_build.py > "$WK/build.log" 2>&1

    log "6 race build (zones, overtake points, pit, sound, tyres, packages)"
    [ -f "$WK/stockdb.json" ] || $PY ../audit/community/sepang/dbdump.py "$WK/stockdb.json" > /dev/null
    [ -f "$WK/pkgratio.json" ] || $PY ../audit/community/sepang/pkgratio.py "$WK/stockdb.json" "$WK/pkgratio.json" > /dev/null
    for f in stockdb.json pkgratio.json; do                     # seeded for the next build and make_swofty (work/pace)
        [ -z "$PACE_SEED" ] || { mkdir -p "$PACE_SEED"; [ -f "$PACE_SEED/$f" ] || cp "$WK/$f" "$PACE_SEED/"; }
    done
    $P/ar_race.py > "$WK/race.log" 2>&1
    $P/ar_ers.py "$WK/race/package/watkins.erp" "$WK/race_build.json" > "$WK/ers.log"; tail -1 "$WK/ers.log"

    log "7 pass marks"
    $P/brkcurve.py "$WK/race/package/watkins.erp" "$WK/brkcurve_build.json" > "$WK/brkcurve_build.txt"; tail -1 "$WK/brkcurve_build.txt"
    $P/origin_check.py "aragon=$WK/race/package/watkins.erp" > "$WK/origin_build.txt"; grep -i aragon "$WK/origin_build.txt"
    $PY "$R/tools/wglen/kmt_run.py" kuwaitpkg.lint --pkg "$WK/race/package" --gamedata "$GAMEDATA" \
        --out "$WK/lint_race" --only ai.pace,ai.gates > "$WK/lint_race.log" 2>&1 || true
    grep -E "^\| ai\." "$WK/lint_race/LINT.md"
    grep -q "^| ai.pace | \*\*FAIL" "$WK/lint_race/LINT.md" && { echo "ai.pace FAIL"; exit 1; }
    W5=$(tail -1 "$WK/brkcurve_build.txt" | grep -oE "[0-9.]+%" | head -1 | tr -d %)
    awk -v w="$W5" 'BEGIN{exit !(w <= 5.0)}' && break
    [ "$bpass" = 2 ] && { echo "EA braking by difficulty: worst $W5% after two passes (pass mark 5%)"; exit 1; }
    $PY - "$WK" <<'PYEOF'
import json, sys
from pathlib import Path
wk = Path(sys.argv[1])
r0 = json.loads((wk / "brkcurve_r0.json").read_text()); b = json.loads((wk / "brkcurve_build.json").read_text())
# ours' = r0 x build / EA: ar_build then scales by EA / ours' = (EA / r0) x (EA / build)
out = {k: [ea, ours * b[k][1] / ea] if (ours and b.get(k) and b[k][1]) else [ea, ours] for k, (ea, ours) in r0.items()}
(wk / "brkcurve_r1.json").write_text(json.dumps(out, indent=1))
PYEOF
    BRK=brkcurve_r1.json
    log "braking: worst $W5%, second pass with the corrected scale (brkcurve_r1.json)"
done
# 1.0.7 (lesson 44; the user, 9 Dec: "Slow down the ai"): the race AI ~1.2 % slower at 60, through the records' corner
# speeds (Dubai 122 / 127, ai_corner_slow.py), solved on the dry records at difficulty 60; then the pass marks again
AI_SLOW_PCT="${AI_SLOW_PCT:-1.2}"
if [ "$AI_SLOW_PCT" != 0 ]; then
    log "8 the AI slower in the corners: +$AI_SLOW_PCT % at 60 (ai_corner_slow.py)"
    $P/ai_corner_slow.py "$WK/race/package/watkins.erp" "$WK/race/package/watkins.slow.erp" "$AI_SLOW_PCT" "$WK/ai_slow.json"
    mv "$WK/race/package/watkins.slow.erp" "$WK/race/package/watkins.erp"
    $P/brkcurve.py "$WK/race/package/watkins.erp" "$WK/brkcurve_slow.json" > "$WK/brkcurve_slow.txt"; tail -1 "$WK/brkcurve_slow.txt"
    W5=$(tail -1 "$WK/brkcurve_slow.txt" | grep -oE "[0-9.]+%" | head -1 | tr -d %)
    awk -v w="$W5" 'BEGIN{exit !(w <= 5.0)}' || { echo "EA braking by difficulty after the slowdown: worst $W5% (pass mark 5%)"; exit 1; }
    $PY "$R/tools/wglen/kmt_run.py" kuwaitpkg.lint --pkg "$WK/race/package" --gamedata "$GAMEDATA" \
        --out "$WK/lint_slow" --only ai.pace,ai.gates > "$WK/lint_slow.log" 2>&1 || true
    grep -E "^\| ai\." "$WK/lint_slow/LINT.md"
    grep -q "^| ai.pace | \*\*FAIL" "$WK/lint_slow/LINT.md" && { echo "ai.pace FAIL after the slowdown"; exit 1; }
fi
log "done: $WK/race/package (ERS settings: $WK/ers.json)"
