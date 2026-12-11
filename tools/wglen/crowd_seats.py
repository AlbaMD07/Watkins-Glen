"""Watkins Glen (lesson 16): EA's crowd where LilSki's crowd cards are (people.kn5: people_sit / people_stand cut-out
cards, one per person; Dubai's eacrowd.py rule): each card is one member at its feet + HIP_M, raised by the scenery
import's own lift there (his vertices matched to the drawn terrain's, which carries every lift: Dubai lesson 40),
facing the nearest point of the track.  His stands share one atlas material (TSO2) with fences and buildings, so
Road America's seat-material lattice cannot find them.  The cards leave the import (people.kn5 is not imported).
Road America's text follows (its seat lattice, SEAT_SOURCE = "material").

Road America: EA's crowd in LilSki's bleachers (RoadAM_bleachers).  Aragón's text follows.

EA's crowd in Fenryr's stands (step 3, "are the stands full and alive?"; Dubai lessons 41, 68; the audit's 679 people
against Bahrain's 34,538).

His model has no crowd cards (Dubai's eacrowd.py turns AC cards into EA members): the stands are tier geometry with
a painted seat texture (`seats`) and a terraced grandstand hill (`MI_ARA_GrandStandHill_01`).  Here the seats come
from the package's own drawn terrain (every lift the import applied is in it): each tread (a connected flat strip)
gets a lattice in its own frame, SEAT_M along its length and ROW_M across (neat rows, the OCD rule), points inside
the tread kept at the tread's height + HIP_M (EA's members stand at hip height: Dubai E1), facing the track across the
tread, OCCUPANCY of them filled.  Zones as Dubai's (lesson 41): a ZONE_M grid, at most ZONE_MAX members, ids above
every id in our file and Bahrain's; Bahrain's grandstand-crowd CrowdZone prototype; our crowd placement file.

    python kmt_run.py crowd_seats <pkg dir> <gamedata dir> <out pkg dir>
"""
from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from egoformats.erp import Erp, Resource
from egoformats.track import CODE
from kuwaitpkg import trackside as TS
from kuwaitpkg.assemble import pkg_bytes_fresh
from kuwaitpkg.pkgfmt import Pkg, get_path
from kuwaitpkg.stockbundle import _POOL, Pool, bundle

SEAT_SOURCE = "cards"          # Watkins Glen: his crowd cards; "material": Road America's seat lattice
CARD_FILE, CARD_MATS = "people.kn5", ("people_sit", "people_stand")
HIS_FILES = ("lilski_watkins_glen.kn5", "land.kn5")   # his stands and his ground (spectator banks): their vertices give
                                                       # the import's lift under the cards
LIFT_R_M, DEDUP_M = 6.0, 0.3
SEAT_KEYS = ("bleachers",)      # Road America: LilSki's RoadAM_bleachers (aluminium bleachers; Aragón: seats, grandstandhill)
SEAT_M, ROW_M, EDGE_M = 0.55, 0.85, 0.3
HIP_M, OCCUPANCY = 0.92, 0.9
ZONE_M, ZID0, ZONE_MAX = 12.0, 5000000, 120
MIN_TREAD_M2 = 2.0


def seat_triangles(erp: Erp) -> np.ndarray:
    sys.path.insert(0, str(Path(TS.__file__).resolve().parents[2] / "terraingen"))
    from terraingen.verify import mesh_from_erp
    out = []
    for r in erp.resources:
        if not r.name.endswith("terrain.idf?context=render"):
            continue
        m = mesh_from_erp(erp, r.name.split(".idf")[0])
        for k, name in enumerate(m.res.materials):
            if not m.res.material_streams[k] or not any(s in name.lower() for s in SEAT_KEYS):
                continue
            F = m.material_triangles(k)
            if len(F):
                out.append(m.stream_group(k)["position"][:, :3][F].astype(float))
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def treads(T: np.ndarray) -> list[np.ndarray]:
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    ln = np.linalg.norm(n, axis=1)
    T = T[(ln > 1e-9) & (np.abs(n[:, 1]) > 0.95 * ln)]
    _, inv = np.unique(np.round(T.reshape(-1, 3), 2), axis=0, return_inverse=True)
    f = inv.ravel().reshape(-1, 3)
    N = int(f.max()) + 1
    A = coo_matrix((np.ones(3 * len(f)), (np.r_[f[:, 0], f[:, 1], f[:, 2]], np.r_[f[:, 1], f[:, 2], f[:, 0]])), shape=(N, N))
    _, lab = connected_components(A, directed=False)
    tl = lab[f[:, 0]]
    return [T[tl == k] for k in np.unique(tl)]


def seats_on(tread: np.ndarray, track: cKDTree, C: np.ndarray):
    """Lattice points inside one tread (game x, y, z) and the yaw facing the track across it."""
    area = 0.5 * np.abs(np.cross(tread[:, 1] - tread[:, 0], tread[:, 2] - tread[:, 0])[:, 1]).sum()
    if area < MIN_TREAD_M2:
        return np.zeros((0, 3)), np.zeros(0)
    V = tread.reshape(-1, 3)
    c = V[:, [0, 2]].mean(0)
    _, _, vt = np.linalg.svd(V[:, [0, 2]] - c, full_matrices=False)
    u, v = vt[0], np.array([-vt[0][1], vt[0][0]])
    _, i = track.query(c)
    if np.dot(C[i][[0, 2]] - c, v) < 0:
        v = -v                                                     # v points at the track
    uu, vv = (V[:, [0, 2]] - c) @ u, (V[:, [0, 2]] - c) @ v
    us = np.arange(uu.min() + EDGE_M, uu.max() - EDGE_M + 1e-6, SEAT_M)
    nrow = max(1, int((vv.max() - vv.min()) // ROW_M))
    vs = vv.min() + (vv.max() - vv.min()) * (np.arange(nrow) + 0.5) / nrow
    G = np.array([c + a * u + b * v for a in us for b in vs]) if len(us) else np.zeros((0, 2))
    P, out = [], []
    A, B, Cc = tread[:, 0], tread[:, 1], tread[:, 2]
    for q in G:
        d1 = (B[:, 0] - A[:, 0]) * (q[1] - A[:, 2]) - (B[:, 2] - A[:, 2]) * (q[0] - A[:, 0])
        d2 = (Cc[:, 0] - B[:, 0]) * (q[1] - B[:, 2]) - (Cc[:, 2] - B[:, 2]) * (q[0] - B[:, 0])
        d3 = (A[:, 0] - Cc[:, 0]) * (q[1] - Cc[:, 2]) - (A[:, 2] - Cc[:, 2]) * (q[0] - Cc[:, 0])
        hit = np.flatnonzero(((d1 >= 0) & (d2 >= 0) & (d3 >= 0)) | ((d1 <= 0) & (d2 <= 0) & (d3 <= 0)))
        if len(hit):
            out.append([q[0], tread[hit[0], :, 1].mean() + HIP_M, q[1]])
    yaw = float(np.arctan2(v[0], v[1]))
    return np.array(out).reshape(-1, 3), np.full(len(out), yaw)


FILL_R_M = 30.0
DRAPE = Path(__file__).resolve().parents[2] / "work" / "a1" / "terrain" / "align" / "drape.npz"


def drape(xz: np.ndarray) -> np.ndarray:
    """The import's drape field (KMT terraingen.acexport.DrapeField, evaluated as it does: a 4 m lattice from x0, z0,
    linear, clamped to its extent); read here because importing acexport loads KMT's own track config."""
    from scipy.interpolate import RegularGridInterpolator
    z = np.load(DRAPE)
    g, x0, z0, st = z["grid"], float(z["x0"]), float(z["z0"]), 4.0
    xs, zs = x0 + st * np.arange(g.shape[0]), z0 + st * np.arange(g.shape[1])
    q = np.column_stack([np.clip(xz[:, 0], xs[0], xs[-1]), np.clip(xz[:, 1], zs[0], zs[-1])])
    return RegularGridInterpolator((xs, zs), g)(q)


def card_feet() -> np.ndarray:
    """His crowd cards' feet (n, 3) in game space (= his frame): each card's lowest edge's centre; crossed pairs
    (two quads per person) within DEDUP_M are one person."""
    from acformats import kn5
    from scipy.cluster.hierarchy import fcluster, linkage
    root = Path(__file__).resolve().parents[2] / "third_party_private" / "wg_ac"
    k = kn5.read(str(root / CARD_FILE), load_textures=False)
    T = np.concatenate([(n.verts["pos"].astype(float) @ M[:3, :3] + M[3, :3])[n.indices.reshape(-1, 3)]
                        for n, M in k.world_meshes() if n.verts is not None and k.materials[n.material].name in CARD_MATS])
    _, inv = np.unique(np.round(T.reshape(-1, 3), 3), axis=0, return_inverse=True)
    f = inv.ravel().reshape(-1, 3)
    N = int(f.max()) + 1
    A = coo_matrix((np.ones(2 * len(f)), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), shape=(N, N))
    _, lab = connected_components(A, directed=False)
    tl = lab[f[:, 0]]
    order = np.argsort(tl)
    tl, T = tl[order], T[order]
    feet = []
    for Q in np.split(T, np.flatnonzero(np.diff(tl)) + 1):
        Q = Q.reshape(-1, 3)
        y0 = Q[:, 1].min()
        low = Q[Q[:, 1] < y0 + 0.05]
        feet.append([low[:, 0].mean(), y0, low[:, 2].mean()])
    F = np.array(feet)
    # crossed pairs: one person (cluster on a 3 m grid of cells, so linkage stays small)
    out = []
    cell = np.floor(F[:, [0, 2]] / 3.0).astype(int)
    _, ci = np.unique(cell, axis=0, return_inverse=True)
    for c in np.unique(ci):
        G = F[ci.ravel() == c]
        if len(G) == 1:
            out.append(G[0]); continue
        lb = fcluster(linkage(G[:, [0, 2]], "single"), t=DEDUP_M, criterion="distance")
        out += [G[lb == q].mean(0) for q in np.unique(lb)]
    return np.array(out)


def import_lift(erp: Erp, feet: np.ndarray) -> tuple[np.ndarray, dict]:
    """The scenery import's vertical lift at each foot: his stands' and ground's vertices (HIS_FILES) matched by (x, z) to the drawn
    terrain's (the import moves his geometry vertically only), the median dy of the matches within LIFT_R_M."""
    from acformats import kn5
    sys.path.insert(0, str(Path(TS.__file__).resolve().parents[2] / "terraingen"))
    from terraingen.verify import mesh_from_erp
    root = Path(__file__).resolve().parents[2] / "third_party_private" / "wg_ac"
    H = []
    for f in HIS_FILES:
        k = kn5.read(str(root / f), load_textures=False)
        H += [n.verts["pos"].astype(float) @ M[:3, :3] + M[3, :3] for n, M in k.world_meshes() if n.verts is not None]
    H = np.concatenate(H)
    ftree = cKDTree(feet[:, [0, 2]])
    near = ftree.query(H[:, [0, 2]], distance_upper_bound=LIFT_R_M)[0] < LIFT_R_M
    H = H[near]
    his = {}
    for v in H:
        his.setdefault((round(v[0], 2), round(v[2], 2)), []).append(v[1])
    mx, my = [], []
    for r in erp.resources:
        if not r.name.endswith("terrain.idf?context=render"):
            continue
        m = mesh_from_erp(erp, r.name.split(".idf")[0])
        for kk in range(len(m.res.materials)):
            if not m.res.material_streams[kk]:
                continue
            V = m.stream_group(kk)["position"][:, :3].astype(float)
            V = V[ftree.query(V[:, [0, 2]], distance_upper_bound=LIFT_R_M)[0] < LIFT_R_M]
            for v in V:
                ys = his.get((round(v[0], 2), round(v[2], 2)))
                if ys:
                    dy = v[1] - np.array(ys)
                    j = int(np.abs(dy).argmin())
                    mx.append([v[0], v[2]]); my.append(dy[j])
    if not mx:
        raise SystemExit("no vertex of his stands found in the drawn terrain")
    mx, my = np.array(mx), np.array(my)
    tr = cKDTree(mx)
    lift = np.zeros(len(feet))
    nmatch = np.zeros(len(feet), int)
    for i, q in enumerate(feet[:, [0, 2]]):
        idx = tr.query_ball_point(q, LIFT_R_M)
        if idx:
            lift[i] = float(np.median(my[idx])); nmatch[i] = len(idx)
    # lesson 19: a foot with no match of its own takes its matched neighbours' lift (the import's lift is a smooth
    # function of x, z: KMT acprops dy + resid), within FILL_R_M; else the import's own drape field there
    miss = nmatch == 0
    got = ~miss
    n_nb = n_field = 0
    if miss.any() and got.any():
        ft = cKDTree(feet[got][:, [0, 2]])
        d, j = ft.query(feet[miss][:, [0, 2]], k=min(8, int(got.sum())))
        d, j = np.atleast_2d(d), np.atleast_2d(j)
        near = d[:, 0] < FILL_R_M
        fill = np.array([np.median(lift[got][jj[dd < FILL_R_M]]) if (dd < FILL_R_M).any() else np.nan for dd, jj in zip(d, j)])
        idx = np.flatnonzero(miss)
        lift[idx[near]] = fill[near]
        n_nb = int(near.sum())
        rest = idx[~near]
        if len(rest) and DRAPE.exists():
            lift[rest] = drape(feet[rest][:, [0, 2]])
            n_field = int(len(rest))
    return lift, {"matched_vertices": int(len(mx)), "feet_without_match": int(miss.sum()),
                  "filled_from_neighbours": n_nb, "filled_from_drape_field": n_field,
                  "lift_m_p5_p50_p95": [round(float(np.percentile(lift, q)), 2) for q in (5, 50, 95)]}


def card_members(erp: Erp, C: np.ndarray, track: cKDTree):
    F = card_feet()
    n_all = len(F)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import his_stands
    if his_stands.enabled():                     # lesson 46: his stands left, EA's (trackside) stand there with their people
        F = F[his_stands.cards_off_stands(F)]
    lift, rep = import_lift(erp, F)
    rep["cards_on_his_stands_dropped"] = int(n_all - len(F))
    P = F.copy()
    P[:, 1] += lift + HIP_M
    _, i = track.query(P[:, [0, 2]])
    d = C[i][:, [0, 2]] - P[:, [0, 2]]
    yaw = np.arctan2(d[:, 0], d[:, 1])                    # members face local +z: towards the track
    rep["cards"] = int(len(F))
    return P, yaw, rep


def main(pkg, gd, out):
    pkg, gd, out = Path(pkg), Path(gd), Path(out)
    cl = list(csv.DictReader(open(gd / "centerline.csv")))
    C = np.array([[float(r["x"]), float(r["z"]), -float(r["y"])] for r in cl])
    track = cKDTree(C[:, [0, 2]])
    e = Erp.read(pkg / f"{CODE}.erp")
    rng = np.random.default_rng(7)
    if SEAT_SOURCE == "cards":
        P, yaw, crep = card_members(e, C, track)
        T, ntr = np.zeros((0, 3, 3)), 0
    else:
        crep = {}
        T = seat_triangles(e)
        pts, yaws, ntr = [], [], 0
        for tr in treads(T):
            p, y = seats_on(tr, track, C)
            if len(p):
                pts.append(p); yaws.append(y); ntr += 1
        P, yaw = np.concatenate(pts), np.concatenate(yaws)
        keep = rng.random(len(P)) < OCCUPANCY
        P, yaw = P[keep], yaw[keep]
    xz = P[:, [0, 2]]
    if _POOL[0] is None:
        _POOL[0] = Pool()
    crowd = TS.Crowd(_POOL[0].res)
    res = list(e.resources)
    ours = next((r for r in res if r.name == TS.OUR_CROWD), None)
    if ours is not None:
        crowd.zones = list(get_path(Pkg.parse(ours.fragments[0].data()).root, "zones").items)
    li = next(i for i, r in enumerate(res) if r.name.endswith(f"{CODE}-grandstand-crowd.layer"))
    lp = Pkg.parse(res[li].fragments[0].data())
    arr = get_path(lp.root, "instances")
    zj, zit = next((j, it) for j, it in TS.Protos().items_where("grandstand-crowd",
                                                                   lambda j: j["template"].endswith("CrowdZone")))
    cell = np.floor(xz / ZONE_M).astype(int)
    keys, inv = np.unique(cell, axis=0, return_inverse=True)
    inv = inv.ravel()
    groups = []
    for k in range(len(keys)):
        m = np.flatnonzero(inv == k)
        ax = int(np.ptp(xz[m, 1]) > np.ptp(xz[m, 0]))
        m = m[np.argsort(xz[m, ax])]
        groups += np.array_split(m, -(-len(m) // ZONE_MAX))
    have = [get_path(z, "id").as_int() for z in crowd.zones]
    zid = max([ZID0] + [i + 1 for i in have])
    for m in groups:
        Q = P[m]
        c = 0.5 * (Q.min(0) + Q.max(0))
        half = 0.5 * (Q.max(0) - Q.min(0)) + np.array([1.0, 1.5, 1.0])
        members = [(q - c, TS.yaw_quat(float(y + rng.normal(0, 0.15))), bool(rng.random() < 0.05)) for q, y in zip(Q, yaw[m])]
        crowd.add(zid, members)
        arr.items.append(TS.zone_item(zit, "grandstand-crowd", 0, zid, c, half))
        zid += 1
    res[li] = Resource.like(res[li].name, res[li], [pkg_bytes_fresh(lp)])
    cr = crowd.resource()
    if ours is not None:
        res[[r.name for r in res].index(TS.OUR_CROWD)] = cr
    else:
        res.insert(li + 1, cr)
    res, st = bundle(res, [res[li]])
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(pkg, out, ignore=shutil.ignore_patterns("*.erp"))
    e.resources = res
    e.write(out / f"{CODE}.erp")
    ids = [get_path(z, "id").as_int() for z in crowd.zones]
    assert len(ids) == len(set(ids)), "duplicate crowd zone ids"
    assert max(len(m) for m in groups) <= ZONE_MAX
    rep = {"source": SEAT_SOURCE, **crep, "seat_triangles": int(len(T)), "treads": ntr, "people": int(len(P)), "zones": len(groups),
           "max_members": int(max(len(m) for m in groups)), "zone_ids": [zid - len(groups), zid - 1],
           "all_people": int(sum(len(get_path(z, "members").items) for z in crowd.zones)), "stock": st}
    (out.parent / "crowd_seats.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep))


if __name__ == "__main__":
    main(*sys.argv[1:])
