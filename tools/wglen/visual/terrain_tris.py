"""Read back a terrain ERP's render mesh: world triangles and their material names.

    tris, mats = load(<terrain.erp>)     # tris (n, 3, 3) game frame; mats (n,) str, material short names
"""
from __future__ import annotations

import numpy as np

from egoformats import gfx
from egoformats.erp import Erp
from egoformats.terrain import TerrainRes, decode_stream


def load(path):
    e = Erp.read(str(path))
    by = {r.name: r for r in e.resources}
    T, M = [], []
    for n, res in by.items():
        if res.type != "TerrainRes" or not n.endswith("?context=render"):
            continue
        t = TerrainRes.parse(res.fragments[0].data())
        _, ibd = gfx.read_buffer(by[t.ib_name])
        ib = np.frombuffer(ibd, "<u2")
        pos = {}
        for i, ms in enumerate(t.material_streams):
            if ms and ms[0] not in pos:
                _, d = gfx.read_buffer(by[t.vb_names[ms[0]]])
                pos[ms[0]] = decode_stream("position", d)
        for r in t.ranges:
            ms = t.material_streams[r.material]
            if not ms:
                continue
            seg = ib[r.index_start:r.index_start + r.index_count].astype(np.int64) + r.base_vertex
            T.append(pos[ms[0]][seg.reshape(-1, 3)])
            M.append(np.full(len(T[-1]), t.materials[r.material].rsplit("/", 1)[-1].replace(".material", ""), object))
    return np.concatenate(T).astype(np.float64), np.concatenate(M)
