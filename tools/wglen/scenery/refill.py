"""Fill the cracks KMT's collision builder opens in our ground, after it has run (0.25).

    $PY tools/wglen/scenery/refill.py <built TRN> <hybrid collision OBJ (rewritten)> <report.json>

kuwaitpkg.collision decimates COL_Terrain with free borders (they are meant to lie under the run-off), and culls
terrain hidden under other surfaces.  Where a border lies in the open, it can move off its neighbour: 0.25 opened a
0.2 m crack at s 4474 L, 17.5 m out (lint collision.holes FAIL, 0.26 m2 in 1 m2); hybrid_walls' gap fill cannot
see it (it runs before the builder, on a 0.25 m outline raster that closes such a crack).  Keeping the terrain's
borders costs 1,195 cells (> 1,000).  So: read the built ground, find every gap of at most hybrid_walls.GAP_FILL_M
on a strict raster (a 0.25 m cell is ground only when all 16 of its 6 cm sub-cells are), fill it with
hybrid_walls.gap_fill's flat strips (COL_Runoff_Grass) at the surrounding height, and the caller builds again.
Exit 0: strips added; 3: nothing to add.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "vendor/kuwait-f1-mod/tools/terraingen"))
import hybrid_walls as HW  # noqa: E402
import wallmap as M  # noqa: E402


def main(argv):
    from egoformats.trn import TrackCollision, WALL_MATERIALS
    from egoformats.trnquery import Ground
    from terraingen.objload import load_obj
    trn, obj, report = Path(argv[1]), Path(argv[2]), Path(argv[3])
    P, ids, _ = TrackCollision.parse(trn.read_bytes()).all_triangles()
    G = P[~np.isin(ids, list(WALL_MATERIALS))]
    xz = G.reshape(-1, 3)[:, [0, 2]]
    grid = M.Grid(xz.min(0) - M.PAD_M, xz.max(0) + M.PAD_M)
    fillT, cells = HW.gap_fill(grid, M.ground_mask_strict(grid, G), Ground(G))
    rep = {"cells": int(cells.sum()), "triangles": int(len(fillT))}
    report.write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps(rep))
    if not len(fillT):
        return 3
    parts = {}
    for p in load_obj(obj):
        parts.setdefault(p.obj, []).append(p.v[p.f])
    parts.setdefault("COL_Runoff_Grass", []).append(fillT)
    M.write_obj(obj, [(o, np.concatenate(T)) for o, T in parts.items()])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
