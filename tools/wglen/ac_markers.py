"""AC layout markers (timing gates, grid, pit boxes, hot-lap start) in AC world coordinates.

    python tools/wglen/ac_markers.py <AC track folder> <layout>    ->  JSON on stdout
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

import os; sys.path.insert(0, os.environ.get("KMT", "/home/user/work/kmt") + "/tools/acformats")
from acformats import kn5  # noqa: E402


def markers(path):
    k = kn5.read(str(path), load_textures=False)
    stack, out = [(k.root, np.eye(4))], {}
    while stack:
        n, m = stack.pop()
        if n.cls == 1 and n.matrix is not None:
            m = n.matrix @ m
        if n.name.startswith("AC_"):
            # row-vector convention: translation in row 3; forward = local -z? keep the z axis for heading
            out[n.name] = dict(pos=[round(float(v), 3) for v in m[3, :3]],
                               fwd=[round(float(v), 4) for v in m[2, :3]])
        stack.extend((c, m) for c in n.children)
    return out


def main(argv):
    root, lay = Path(argv[1]), argv[2]
    res = {}
    for f in (f"timings_{lay}.kn5", "spawns.kn5", "pb.kn5", "lt.kn5" if lay == "boot" else "st.kn5"):   # Watkins Glen: pb + lt (boot) / st (short)
        p = root / f
        if p.exists():
            res.update(markers(p))
    keys = sorted(res, key=lambda s: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)])
    print(json.dumps({k: res[k] for k in keys}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
