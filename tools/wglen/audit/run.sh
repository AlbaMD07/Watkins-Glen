#!/bin/sh
# Run one of Dubai's audit tools (tools/dubai/*.py, by module name) or a KMT module on Aragón's shipped package,
# without editing either project (constitution Art. 12): Aragón's env, TRACK_JSON = the ship code (watkins_glen),
# Dubai's tools and KMT's audit tools on the path, KMT's modules through Aragón's import hook (kmt_run.py).
#   sh tools/wglen/audit/run.sh <module> [args...]      (paths absolute; DUBAI=<Dubai-Autodrome checkout>)
R="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$R" && . tools/wglen/env.sh
export TRACK_JSON="${TRACK_JSON_AUDIT:-$R/tracks/watkins_glen/track.json}"
D="${DUBAI:-$R/../Dubai-Autodrome}"   # the checkout's real name (RA, fleet scorecard 9 Dec; lesson 45)
K="$R/vendor/kuwait-f1-mod/tools"
export PYTHONPATH="$PYTHONPATH:$R/tools/wglen/audit:$R/tools/wglen/dubai:$D/tools/dubai:$K/camtrack:$K/audit/community/audit:$K/telemetry:$R/tools/wglen"
cd "$K/package" && exec "$PY" "$R/tools/wglen/kmt_run.py" "$@"
