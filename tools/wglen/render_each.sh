#!/bin/sh
# Render each view of a views.json on its own (a 260 m crop round its eye), so the 23 M-triangle scene never loads
# whole (16 GB machines: the whole scene took 11 GB in Blender and was killed).
#   sh tools/wglen/render_each.sh <scene dir> <views.json> <out dir> [size] [samples]
set -e
R="$(cd "$(dirname "$0")/../.." && pwd)"
SCENE="$1"; VIEWS="$2"; OUT="$3"; SIZE="${4:-960x540}"; SAMPLES="${5:-12}"
PYR="$R/vendor/render311/bin/python"
export PYTHONPATH="$R/vendor/kuwait-f1-mod/tools/egoformats:$R/vendor/kuwait-f1-mod/tools/render"
mkdir -p "$OUT/_one"
n=$($PYR -c "import json,sys; print(len(json.load(open(sys.argv[1]))))" "$VIEWS")
i=0
while [ $i -lt $n ]; do
    name=$($PYR -c "import json,sys; print(json.load(open(sys.argv[1]))[int(sys.argv[2])]['name'])" "$VIEWS" $i)
    if [ ! -f "$OUT/$name.png" ]; then
        $PYR -c "import json,sys; json.dump([json.load(open(sys.argv[1]))[int(sys.argv[2])]], open(sys.argv[3],'w'))" "$VIEWS" $i "$OUT/_one/v.json"
        (cd "$R/vendor/kuwait-f1-mod/tools/render" && $PYR -m kmtrender render --scene "$SCENE" --views "$OUT/_one/v.json" \
            --out "$OUT/_one/r" --size "$SIZE" --samples "$SAMPLES" > "$OUT/_one/log" 2>&1) || { tail -3 "$OUT/_one/log"; exit 1; }
        mv "$OUT/_one/r/$name.png" "$OUT/$name.png"
        echo "$name"
    fi
    i=$((i + 1))
done
