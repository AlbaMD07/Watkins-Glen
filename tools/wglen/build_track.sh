#!/bin/sh
# Aragón, the donor-independent stages: geometry -> trackgen -> track logic -> collision.
# Run from the repo root.  Reads third_party_private/wg_ac (Fenryr, personal use); writes work/ (private).
set -e
. tools/wglen/env.sh
$PY tools/wglen/prepare_inputs.py third_party_private/wg_ac work/inputs_v1
cp tracks/watkins_glen/trackgen/watkinsglen.yaml work/inputs_v1/
rm -rf work/wg_v1
$PY -m trackgen.cli build --centerline work/inputs_v1/centerline.csv --config work/inputs_v1/watkinsglen.yaml --out work/wg_v1
$PY - <<'PY'
from pathlib import Path
from kuwaitpkg import aispline, collision, stockfiles
gd, out = Path("work/wg_v1/gamedata"), Path("work/a1/track")
out.mkdir(parents=True, exist_ok=True)
docs, rep = stockfiles.build(gd)                        # AI spline, track space, quadtree, markup
aispline.write_aispline(gd, out, "watkins_glen")
aispline.write_trackspacespline(gd, out, "watkins_glen")
collision.run(Path("work/wg_v1/Watkins Glen_collision.obj"), Path("work/a1/collision"), gamedata=gd,
              aispline_xml=out / "watkins_glen_ai_track.aispline.xml", code="watkins_glen")
PY
