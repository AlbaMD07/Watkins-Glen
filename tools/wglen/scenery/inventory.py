"""Inventory of Fenryr's kn5 scenery: per material, triangles, nodes, shader, diffuse, bounds, flags.

    $PY tools/wglen/scenery/inventory.py <fn_aragon dir> <out.json> [kn5 names...]

Writes only numbers and names (no art) to the output, which stays under work/scenery (private anyway).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from acformats import kn5


def main(argv):
    src, out = Path(argv[1]), Path(argv[2])
    names = argv[3:] or ["aragon.kn5", "others.kn5", "gp.kn5"]
    rep = {}
    for nm in names:
        k = kn5.read(src / nm, load_textures=False)
        mats = defaultdict(lambda: {"tris": 0, "nodes": 0, "invisible_nodes": 0, "lo": [1e9] * 3, "hi": [-1e9] * 3,
                                    "node_names": []})
        for node, _ in k.world_meshes():
            if node.verts is None or not len(node.indices):
                continue
            m = k.materials[node.material]
            d = mats[m.name]
            d["shader"], d["diffuse"] = m.shader, m.samplers.get("txDiffuse", (0, ""))[1]
            d["alpha_blend"], d["alpha_tested"] = int(m.alpha_blend), int(m.alpha_tested)
            d["tris"] += len(node.indices) // 3
            d["nodes"] += 1
            if (node.flags and not node.flags[1]) or not node.renderable:
                d["invisible_nodes"] += 1
            p = node.verts["pos"]
            d["lo"] = np.minimum(d["lo"], p.min(0)).tolist()
            d["hi"] = np.maximum(d["hi"], p.max(0)).tolist()
            if len(d["node_names"]) < 6:
                d["node_names"].append(node.name)
        rep[nm] = {"version": k.version, "materials": dict(sorted(mats.items(), key=lambda kv: -kv[1]["tris"]))}
        print(nm, sum(v["tris"] for v in mats.values()), "tris", len(mats), "materials", file=sys.stderr)
    out.write_text(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(sys.argv)
