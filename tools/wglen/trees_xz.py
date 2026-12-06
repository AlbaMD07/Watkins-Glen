"""Watkins Glen: LilSki's tree positions (trees.kn5 TREE1-5 cards; TREELINE, his edge cards, aside).  Aragón's text: Fenryr's tree
positions (aragon.kn5 trees_a / trees_b / trees_c cards: one per connected card) as game (x, z), for
KMT's soundzones (its ambient background is `trees_birds` where 3+ trees stand within 60 m; KMT read its EA speedtrees
layer, which Aragón doesn't have: its trees are his, in the terrain).  Step 3 (0.30).
    python trees_xz.py <fn_aragon dir> <out.json>"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from acformats import kn5


def main(fn, out):
    k = kn5.read(str(Path(fn) / "trees.kn5"), load_textures=False)
    T = []
    for n, M in k.world_meshes():
        if n.verts is not None and k.materials[n.material].name in ("TREE1", "TREE2", "TREE3", "TREE4", "TREE5"):
            P = np.c_[n.verts["pos"].astype(float), np.ones(len(n.verts))] @ M
            T.append(P[n.indices.reshape(-1, 3), :3])
    T = np.concatenate(T)
    _, inv = np.unique(np.round(T.reshape(-1, 3), 3), axis=0, return_inverse=True)
    f = inv.ravel().reshape(-1, 3)
    N = int(f.max()) + 1
    A = coo_matrix((np.ones(3 * len(f)), (np.r_[f[:, 0], f[:, 1], f[:, 2]], np.r_[f[:, 1], f[:, 2], f[:, 0]])), shape=(N, N))
    _, lab = connected_components(A, directed=False)
    tl = lab[f[:, 0]]
    _, g = np.unique(tl, return_inverse=True)                # per card: mean of its triangles' corners (grouped)
    xz = T[:, :, [0, 2]].mean(1)
    c = np.column_stack([np.bincount(g, xz[:, 0]), np.bincount(g, xz[:, 1])]) / np.bincount(g)[:, None]
    Path(out).write_text(json.dumps(np.round(c, 2).tolist()))
    print(f"{len(c)} trees")


if __name__ == "__main__":
    main(*sys.argv[1:])
