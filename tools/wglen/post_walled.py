"""Marshal posts behind a real barrier, judged as lint's scene.drivable judges them (0.24).

trackside's require_wall asks only whether a wall triangle's centroid lies within 0.7 m of the panel's own
normal line; the hut, marshals and car stand metres to the side of it.  At s 3188 L (0.24) the hut's line from
the track edge ran through an opening in Fenryr's barrier: lint FAIL.  Here every piece of the post must have a
wall on the straight line from the nearest track edge to 1 m beyond it (lint.reachable), on a 0.25 m raster of
the collision's wall triangles (lint's barrier raster, dilated one cell).

0.25: and a barrier you can see.  The collision also holds our invisible walls (where Fenryr's barrier line has
openings, or ours stand a few metres in front of his), so the posts stood in the open run-off, in front of his
guardrail, behind a wall nobody sees (the user's 0.24 photos: 9 of 13 posts).  With ARAGON_AC_WALLS (his barrier
faces, build_walls.sh's ac_walls.obj) the same line must also cross one of his.
"""
import os
import numpy as np

CELL = 0.25


def _ac_tris():
    p = os.environ.get("ARAGON_AC_WALLS")
    if not p:
        return None
    V, F = [], []
    for ln in open(p):
        if ln.startswith("v "):
            V.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith("f "):
            F.append([int(x.split("/")[0]) - 1 for x in ln.split()[1:4]])
    return np.asarray(V)[np.asarray(F)][:, :, [0, 2]]


class _Visible:                                                # his barriers only, rasterised as the collision's
    def __init__(self, T):
        self._pw_tris, self._pw_raster = T, None


def _raster(W):
    if getattr(W, "_pw_raster", None) is not None:
        return W._pw_raster
    from scipy.ndimage import binary_dilation
    T = W._pw_tris                                             # (n, 3, 2) xz
    lo = T.reshape(-1, 2).min(0) - 2.0
    hi = T.reshape(-1, 2).max(0) + 2.0
    G = np.zeros(tuple(np.ceil((hi - lo) / CELL).astype(int) + 1), bool)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        A, B = T[:, a], T[:, b]
        k = np.maximum(1, np.ceil(np.linalg.norm(B - A, axis=1) / (CELL / 2)).astype(int))
        for s in range(int(k.max()) + 1):
            p = A + (B - A) * np.minimum(s / k, 1.0)[:, None]
            ij = ((p - lo) / CELL).astype(int)
            G[ij[:, 0], ij[:, 1]] = True
    W._pw_raster = (binary_dilation(G, np.ones((3, 3), bool)), lo)
    return W._pw_raster


def _walled(W, a, b):
    G, lo = _raster(W)
    n = max(2, int(np.linalg.norm(b - a) / (CELL / 2)) + 1)
    ij = ((a + (b - a) * np.linspace(0, 1, n)[:, None] - lo) / CELL).astype(int)
    ok = (ij >= 0).all(1) & (ij < np.array(G.shape)).all(1)
    return bool(G[ij[ok, 0], ij[ok, 1]].any())


def members_walled(W, mats) -> bool:
    """True when every piece (its placement point) has a wall between it and the nearest track edge."""
    for *_, M in mats:
        p3 = M[3, :3]
        s, lat, _ = W.route.project(p3)
        side = 1 if lat > 0 else -1
        F = W.route.frame(s)
        e = W.width(s, side)
        if abs(lat) <= e:
            return False
        edge = (F[3, :3] + F[2, :3] * side * e)[[0, 2]]
        p = p3[[0, 2]]
        beyond = p + (p - edge) / max(np.linalg.norm(p - edge), 1e-6) * 1.0
        if not _walled(W, edge, beyond):
            return False
        if getattr(W, "_pw_visible", 0) == 0:
            T = _ac_tris()
            W._pw_visible = _Visible(T) if T is not None and len(T) else None
        if W._pw_visible is not None and not _walled(W._pw_visible, edge, beyond):
            return False
    return True
