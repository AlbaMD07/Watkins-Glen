"""collision.build with the cell limit lifted, to see what a candidate OBJ costs (no TRN written).
    $PY collision_stats.py <obj> <gamedata> <aispline xml> [KEY=VALUE collision globals, json values ...]"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kmt_run  # noqa: E402

kmt_run.install()
from kuwaitpkg import collision as C  # noqa: E402

obj, gd, xml = (Path(a) for a in sys.argv[1:4])
C.MAX_CELLS = 100000
for kv in sys.argv[4:]:
    k, v = kv.split("=", 1)
    v = json.loads(v)
    if isinstance(getattr(C, k), dict) and isinstance(v, dict):
        getattr(C, k).update(v)
    else:
        setattr(C, k, v)
tc, rep = C.build(obj, gd, aispline_xml=xml)
print(json.dumps({"cells": rep["cells"], "triangles": rep["triangles"], "surfaces": rep["surfaces"],
                  "levels": rep.get("levels"), "max_cell_triangles": rep.get("max_cell_triangles"),
                  "walls": {k: v for k, v in rep["objects"].items() if v["surface"] == "SCON"},
                  "terrain": rep["objects"].get("COL_Terrain")}, indent=1))
