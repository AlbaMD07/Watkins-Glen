"""Offline checks of the AC scenery in a terrain ERP (or a package), with Aragón's material names.

    $PY tools/wglen/scenery/checks.py --pkg <dir holding watkins.erp> --gamedata <gamedata> --out <json>
                                        [--sample 1500]

kuwaitpkg.lint's visual checks match KMT's imported names (visual.zfight: ac_kmt_roads_*; visual.board_fight:
sponsor|kmtads|tracksigns...), so on Aragón they pass vacuously.  The same tests here, on every ac_* surface:

  zfight       imported faces lying flat within ZFIGHT_M (2 cm) of our top ground (lint visual.zfight)
  board_fight  printed boards (BOARDS) within 4 cm of a parallel upright face they overlap, or of another board
               facing the same way (lint visual.board_fight, its own board_fights())
  coplanar     every other imported material, sampled: faces within 4 cm of a parallel face of a DIFFERENT
               surface that they overlap (the H12-H14 / H40 flicker class), as a % of the sample
  on_surface   imported triangles over our road or pit lane (terraingen.keepout clearance < 0): must be 0
  reachable    imported faces standing > 0.3 m over the ground inside the track-space volumes with no wall
               or barrier between them and the track edge (lint scene.drivable's test, for imported geometry)
               and those over TALL_M (2.5 m: lint scene.tall's height).  Needs the package's track space.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from egoformats.trnquery import Ground
from kuwaitpkg import lint as L
from terraingen.keepout import Keepout

BOARDS = re.compile(r"^ac_[a-z]+_(signs|sponsors|digiflag|screen|dist|marquez|start|podium|"
                    r"mi_ara_bridgestripes_01|tower_gsm|screen_body|screen_back)$")
TREES = re.compile(r"^ac_[a-z]+_(trees_[abc]|treewall|fence|fence_green|fence_net|pitfence|scaffold|seats|"
                   r"tribune_at|mi_ara_paddock_fences|edges|sandbrd)$")    # cut-out cards: fights are hidden


def flat_mask(T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    A = np.linalg.norm(n, axis=1)
    return (A > 4e-4) & (n[:, 1] > 0.9 * A), A / 2


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--gamedata", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sample", type=int, default=1500)
    ap.add_argument("--no-trackspace", action="store_true")
    a = ap.parse_args(argv)
    cx = L.Ctx(Path(a.pkg), Path(a.gamedata))
    S = cx.surfaces
    ac = {k: T.astype(float) for k, T in S.items() if k.startswith("ac_")}
    ours = [T.astype(float) for k, T in S.items() if not k.startswith("ac_")]
    rep = {"surfaces": len(S), "ac_surfaces": len(ac), "ac_triangles": int(sum(len(T) for T in ac.values())),
           "our_triangles": int(sum(len(T) for T in ours))}
    rng = np.random.default_rng(1)

    def where(c):
        s, lat, _ = cx.s_lat(c[:, [0, 2]])
        return Counter((int(x // 100 * 100), L.side_of(y)) for x, y in zip(s, lat))

    # zfight
    G = Ground(np.concatenate([T[flat_mask(T)[0]] for T in ours]), min_ny=0.9, cell=1.0)
    zf, zw = {}, Counter()
    for k, T in ac.items():
        m, A = flat_mask(T)
        if not m.any():
            continue
        c = T[m].mean(1)
        top = G.top_within(c[:, [0, 2]], c[:, 1], 1.0)
        with np.errstate(invalid="ignore"):
            hit = np.abs(top - c[:, 1]) < L.ZFIGHT_M
        if hit.any():
            zf[k] = round(float(A[m][hit].sum()), 1)
            zw.update(where(c[hit]))
    rep["zfight_m2"] = {"total": round(sum(zf.values()), 1), **dict(sorted(zf.items(), key=lambda kv: -kv[1]))}
    rep["zfight_where"] = [f"s {s} {sd}: {n} faces" for (s, sd), n in zw.most_common(10)]
    print("zfight", rep["zfight_m2"]["total"], "m2", file=sys.stderr)

    # board fight (lint's own geometry test)
    boards = {k: T for k, T in ac.items() if BOARDS.search(k)}
    others = np.concatenate([T for k, T in S.items() if not BOARDS.search(k)]).astype(float)
    BB = np.concatenate(list(boards.values())) if boards else np.zeros((0, 3, 3))
    bf, bw = {}, Counter()
    for k, T in boards.items():
        hit = L.board_fights(T, others) | L.board_fights(T, BB, min_d=1e-4, same_facing=True)
        if hit.any():
            bf[k] = f"{int(hit.sum())} of {len(T)}"
            bw.update(where(T[hit].mean(1)))
    rep["board_fight"] = {"boards": sorted(boards), "hits": bf,
                          "where": [f"s {s} {sd}: {n}" for (s, sd), n in bw.most_common(10)]}
    print("board_fight", bf, file=sys.stderr)

    # coplanar, sampled, against every other surface (ours and imported)
    names = list(S)
    allT = np.concatenate([S[k].astype(float) for k in names])
    owner = np.concatenate([np.full(len(S[k]), i) for i, k in enumerate(names)])
    upright = np.ones(len(allT), bool)
    cop = {}
    for k, T in ac.items():
        if BOARDS.search(k):
            continue
        idx = rng.choice(len(T), min(a.sample, len(T)), replace=False)
        i = names.index(k)
        O = allT[owner != i]
        hit = _coplanar(T[idx], O)
        if hit.any():
            cop[k] = {"pct": round(100 * float(hit.mean()), 2), "est_faces": int(round(hit.mean() * len(T))),
                      "cutout": bool(TREES.search(k))}
    rep["coplanar_sampled"] = dict(sorted(cop.items(), key=lambda kv: -kv[1]["est_faces"]))
    print("coplanar", len(cop), "materials", file=sys.stderr)

    # on our road / pit lane
    ko = Keepout(Path(a.gamedata))
    on = {}
    for k, T in ac.items():
        c = ko.clearance(T[:, :, [0, 2]].reshape(-1, 2)).reshape(-1, 3)
        n = int((c < 0).any(1).sum())
        if n:
            on[k] = n
    rep["on_road_or_pit_triangles"] = on

    if not a.no_trackspace:
        rep["reachable"] = reachable(cx, ac)
    Path(a.out).write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps({k: rep[k] for k in ("ac_triangles", "zfight_m2", "on_road_or_pit_triangles")}, indent=1)[:2000])


def _coplanar(B, O, tol=0.04):
    """B faces within tol of a parallel face of O whose plane they overlap (any orientation)."""
    from scipy.spatial import cKDTree
    on = np.cross(O[:, 1] - O[:, 0], O[:, 2] - O[:, 0])
    a = np.linalg.norm(on, axis=1)
    ok = a > 1e-6
    O, on = O[ok], on[ok] / a[ok, None]
    oc = O.mean(1)
    orad = np.linalg.norm(O - oc[:, None], axis=2).max(1)
    tree = cKDTree(oc)
    rmax = min(float(np.percentile(orad, 99.9)), 20.0)
    bc = B.mean(1)
    bn = np.cross(B[:, 1] - B[:, 0], B[:, 2] - B[:, 0])
    bn /= np.maximum(np.linalg.norm(bn, axis=1, keepdims=True), 1e-12)
    out = np.zeros(len(B), bool)
    for j, idx in enumerate(tree.query_ball_point(bc, rmax)):
        idx = np.array(idx, int)
        if not len(idx):
            continue
        idx = idx[np.linalg.norm(oc[idx] - bc[j], axis=1) <= orad[idx] + 0.05]
        idx = idx[np.abs(on[idx] @ bn[j]) > 0.995]
        d = ((bc[j] - O[idx, 0]) * on[idx]).sum(1)
        keep = np.abs(d) < tol
        idx, d = idx[keep], d[keep]
        if not len(idx):
            continue
        p = bc[j][None] - d[:, None] * on[idx]
        v0, v1, v2 = O[idx, 1] - O[idx, 0], O[idx, 2] - O[idx, 0], p - O[idx, 0]
        d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
        d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
        den = np.maximum(d00 * d11 - d01 * d01, 1e-12)
        u, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
        out[j] = bool(((u >= -0.02) & (w >= -0.02) & (u + w <= 1.02)).any())
    return out


def reachable(cx, ac, cell=1.0, min_h=0.3):
    """1 m cells of imported faces standing > min_h over the ground, inside a track-space volume, with no wall
    between the cell and the nearest track edge (lint.reachable's test)."""
    out, tall = defaultdict(Counter), defaultdict(Counter)
    for k, T in ac.items():
        V = T.reshape(-1, 3)
        cells = {}
        for p in V:
            key = (int(np.floor(p[0] / cell)), int(np.floor(p[2] / cell)))
            cells[key] = max(cells.get(key, -1e9), p[1])
        keys = np.array(list(cells))
        xz = (keys + 0.5) * cell
        top = np.array([cells[tuple(q)] for q in keys])
        # cheap filter first: only cells within 40 m of the track
        dist = cx.cl_tree.query(xz)[0]
        m = dist < 40
        xz, top = xz[m], top[m]
        if not len(xz):
            continue
        g = np.array([cx.top(x, z, y, window=8.0)[0] for (x, z), y in zip(xz, top)], dtype=object)
        gh = np.array([np.nan if v is None else float(v) for v in g])
        h = top - gh
        m = np.isfinite(h) & (h > min_h)
        xz, h = xz[m], h[m]
        if not len(xz):
            continue
        inv = cx.in_volumes(xz)
        for p, hh, vol in zip(xz, h, inv):
            if not vol:
                continue
            s, lat, j = cx.s_lat(p[None])
            j = j[0]
            edge = cx.cl["C"][j] + cx.cl["N"][j] * np.sign(lat[0]) * (cx.cl["WL"][j] if lat[0] > 0 else cx.cl["WR"][j])
            if cx.walled(edge, p):
                continue
            tag = f"s {int(s[0] // 50 * 50)} {L.side_of(lat[0])}"
            out[k][tag] += 1
            if hh > L.TALL_M:
                tall[k][tag] += 1
    return {"cells_reachable": {k: sum(v.values()) for k, v in out.items()},
            "cells_reachable_over_2.5m": {k: sum(v.values()) for k, v in tall.items()},
            "where": {k: v.most_common(8) for k, v in out.items()}}


if __name__ == "__main__":
    main()
