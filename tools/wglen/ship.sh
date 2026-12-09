#!/bin/sh
# Ship a finished build (Road America lesson 32, WG 37: no step may be skipped): the ship code, the Swofty addon, the ship
# gates (dbcheck on the manifest, opcheck on the addon, the addon's shape).  A failed gate removes the deliverables.
#   sh tools/wglen/ship.sh <build pkg dir> <build name, e.g. w9> <version, e.g. 1.0.6> [--db-sets]
# Open (WG 37): Road America's own-values step (R7, own_values_ra.py: the career tables, AI difficulty, fuel, date,
# trophy and trivia set from the track's own data) has no Watkins Glen copy yet; until it has, those are Bahrain's clone.
set -e
R="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$R" && . tools/wglen/env.sh
P="$1"; N="$2"; V="$3"; shift 3; S="work/ship_$N"; D="builds_private/$N"
$PY tools/wglen/shipcode.py "$P" "$S" watkins_glen "$V"
$PY tools/wglen/deliver.py "$S" "$D" "$N" "$V" "$@"
sh tools/wglen/ship_gates.sh "$S" "$D" "$V"
