"""Watkins Glen (lesson 46): LilSki's grandstands leave the import and EA's stand in their places.

The user, 11 Dec 2026, on 1.0.7: "The crowds are floating at the stands. Let's replace these creator stands with EA's
stands."  His nine stands (lilski_watkins_glen.kn5, shared atlas TSO2 + railings FENCES) were found by what his crowd
cards stand on (work/stands/under.py: 3,740 of his 10,782 people on them).  Each stand is one object (`<name>_SUB0`
seats and structure, `_SUB1` railings); ATTACHED are the pieces fixed to them (a plan overlap of 1.0 and a base
4-21 m up the stand: the roof fascias objects.00x / Plane.016-017, the back boards Plane.0xx, the main stand's press-box
glazing Cube.309, the Esses stand's upper deck objects.030), which would float once the stand is gone (Dubai lesson 78).
Ground-standing neighbours (the 222 m board Plane.015, the speaker poles, huts, towers) stay.  Every name occurs once in
his file (checked); the drop is scoped to that file.

In their places: Bahrain's free-standing bah_building_grandstand_l (69.2 x 27.6 x 18.8 m, 20 crowd zones, 972 people
seated on its own treads; Bahrain uses it five times), moved rigidly with its people by kuwaitpkg.trackside: one unit
per 69 m of his stand's length (at least one), abutting in a row along the road, centred on his stand's length, its
front on his stand's front line (trackside.json `grandstands`, written by `plan`).  His crowd cards inside his stands
go (crowd_seats.py); the cards on open ground (the spectator banks) stay.

    python kmt_run.py his_stands plan <gamedata dir> <collision trn> <terrain erp> <trackside.json>
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
FILE = "lilski_watkins_glen.kn5"
STANDS = {                      # label: his object names (without _SUB*), by lap order
    "main grandstand (front straight)": ("objects.008",),
    "pit straight bleachers": ("Cube.363", "Cube.362"),
    "T1 outside": ("objects.022",),
    "T1 back": ("objects.023",),
    "Esses": ("objects.011",),
    "the Toe": ("objects.014",),
    "Inner Loop": ("objects.005",),
    "T11 approach": ("objects.012",),
    "last corner": ("objects.013",),
}
STAND_NODES = frozenset([f"{b}_SUB{j}" for v in STANDS.values() for b in v if b.startswith("objects") for j in (0, 1)]
                        + ["Cube.363_SUB0", "Cube.363_SUB1", "Cube.362"])
ATTACHED = frozenset(["objects.001", "objects.002", "objects.003", "objects.004", "objects.006", "objects.007",
                      "objects.030", "Plane.006", "Plane.008", "Plane.009", "Plane.010", "Plane.012", "Plane.013",
                      "Plane.014", "Plane.016", "Plane.017", "Cube.309"])
DROP = STAND_NODES | ATTACHED
CARD_BUFFER_M = 3.0             # his cards within this of a stand's plan outline went with it
UNIT_L, UNIT_D = 69.22, 27.59
PUSH_M = 12.0                   # trackside may set a unit back from his front line this far, no more, to find free ground   # bah_building_grandstand_l's length (local z) and depth (local x)


def enabled() -> bool:
    return os.environ.get("WG_EA_STANDS", "1") == "1"


def drop(k) -> int:
    """Empty every stand and attached node of his main file (k: its kn5, read)."""
    n = 0
    for node, _ in k.world_meshes():
        if node.verts is not None and node.name in DROP and len(node.indices):
            node.indices = node.indices[:0]
            n += 1
    return n


def his_nodes(raw_read=None):
    from acformats import kn5
    k = (raw_read or kn5.read)(str(ROOT / "third_party_private/wg_ac" / FILE), load_textures=False)
    out = {}
    for node, M in k.world_meshes():
        if node.verts is not None and len(node.indices):
            out[node.name] = node.verts["pos"].astype(float) @ np.asarray(M)[:3, :3] + np.asarray(M)[3, :3]
    return out


def outlines(nodes=None) -> dict:
    """label -> his stand's plan outline (convex hull in x, z: game frame = his)."""
    from shapely.geometry import MultiPoint
    nodes = nodes or his_nodes()
    return {lb: MultiPoint(np.concatenate([V for n, V in nodes.items() if n.split("_SUB")[0] in names])[:, [0, 2]]).convex_hull
            for lb, names in STANDS.items()}


def cards_off_stands(feet: np.ndarray) -> np.ndarray:
    """Mask of his crowd cards' feet (n, 3) NOT on a stand that left."""
    import shapely
    keep = np.ones(len(feet), bool)
    for h in list(outlines().values()) + site_polys():      # his stands, and EA's stands' footprints (none inside EA's)
        keep &= ~shapely.contains_xy(h.buffer(CARD_BUFFER_M), feet[:, 0], feet[:, 2])
    return keep


MODELS = {   # EA's stands (Bahrain): local axis facing the track, length / depth along the road / across it
    "l": {"model": "bah_building_grandstand_l", "face": "+x", "length": 69.22, "depth": 27.59, "people": 972},
    "k": {"model": "bah_building_grandstand_k", "face": "+z", "length": 25.5, "depth": 15.0, "people": 222},
}
SMALL = ("pit straight bleachers", "the Toe", "last corner")       # his low bleachers: rows of EA's small stand
SHIFTS_M = (0.0, 2.5, -2.5, 5.0, -5.0, 7.5, -7.5, 10.0, -10.0)    # a large stand may step along the road this far
# what of his may go to make room (the user, 11 Dec: "Mix by size": tents, cars, bins and poles); his buildings, signs
# and everything else stay, and a stand steps around them
CLUTTER_MATS = {"TENTS", "PARKED_CARS", "VEHICLE", "SEMITRAILER", "vehicle2"}
CLUTTER_NODES = ("trashcan", "speaker pole", "powerpole", "BezierCurve")
IMPORTED = ("land.kn5", "lilski_watkins_glen.kn5", "veh.kn5", "endurance.kn5")
GROUND_MATS = {"GRASS", "LAND1", "LAND2", "asphaltlight", "concrete"}
# build_scenery.sh's --ac-exclude with EA_BARRIERS and EA_DRESS (they never reach the game), and tg_run's node drops
EXCLUDED_MATS = set(("asphalt CURB CURBEND lines linespit ROADBLEND STRP_TRANSITIONS_2_ WEAR oilstains pitburnouts SFLINE "
                     "drains drainspit T1Signs SANDTRAP VLARGE TREELINE TIRES TIREWALL ARMCO catchfence CFENCE safer1 "
                     "safer2 pitwall FENCES MARSHAL TREE1 TREE2 TREE3 TREE4 TREE5 bushes").split())
EXCLUDED_NODES = ("CAMERAFACING", "catchfence", "barrierSAND", "cfence", "flagstation", "bmarker", "walltires", "tirewall",
                  "armco", "NParmco", "orange armco")
CLEAR_M = 1.0                    # nothing of his within this of a footprint


def is_clutter(node: str, mat: str) -> bool:
    return mat in CLUTTER_MATS or node.startswith(CLUTTER_NODES)


def imported_objects(raw_read=None):
    """(file, node, material, vertices (n, 3), triangles (m, 3)) of every object of his that reaches the game, less
    his ground and his stands."""
    from acformats import kn5
    out = []
    for f in IMPORTED:
        k = (raw_read or kn5.read)(str(ROOT / "third_party_private/wg_ac" / f), load_textures=False)
        for n, M in k.world_meshes():
            if n.verts is None or not len(n.indices):
                continue
            mt = k.materials[n.material].name
            if mt in EXCLUDED_MATS or mt in GROUND_MATS or n.name.startswith(EXCLUDED_NODES) or (f == FILE and n.name in DROP):
                continue
            M = np.asarray(M)
            out.append((f, n.name, mt, n.verts["pos"].astype(float) @ M[:3, :3] + M[3, :3], n.indices.reshape(-1, 3)))
    return out


def footprint(F: np.ndarray, side: int, o: float, length: float, depth: float, shift: float = 0.0):
    """A stand's plan rectangle: front `o` m from the centre line on `side`, centred `shift` m along the road."""
    from shapely.geometry import Polygon
    t, nv = F[0, [0, 2]], F[2, [0, 2]] * side
    c = F[3, [0, 2]] + t * shift + nv * (o + depth / 2)
    return Polygon([c + a * t * length / 2 + b * nv * depth / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def components(tris: np.ndarray, nv: int) -> np.ndarray:
    """Connected-component label per vertex (triangles sharing a vertex index)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    f = tris
    A = coo_matrix((np.ones(3 * len(f)), (np.r_[f[:, 0], f[:, 1], f[:, 2]], np.r_[f[:, 1], f[:, 2], f[:, 0]])), shape=(nv, nv))
    return connected_components(A, directed=False)[1]


def clutter_hits(V: np.ndarray, tris: np.ndarray, polys) -> np.ndarray:
    """Mask of triangles of a clutter object whose whole piece (connected component) touches a footprint."""
    import shapely
    lab = components(tris, len(V))
    hit = np.zeros(len(V), bool)
    for p in polys:
        hit |= shapely.contains_xy(p.buffer(CLEAR_M), V[:, 0], V[:, 2])
    gone = np.unique(lab[hit])
    return np.isin(lab[tris[:, 0]], gone)


def cut_clutter(k, fname: str, polys) -> int:
    """tg_run: his tents, cars, bins and poles inside EA's stands' footprints leave the import, whole pieces."""
    n = 0
    for node, M in k.world_meshes():
        if node.verts is None or not len(node.indices) or not is_clutter(node.name, k.materials[node.material].name):
            continue
        M = np.asarray(M)
        V = node.verts["pos"].astype(float) @ M[:3, :3] + M[3, :3]
        f = node.indices.reshape(-1, 3)
        g = clutter_hits(V, f, polys)
        if g.any():
            node.indices = f[~g].reshape(-1).astype(node.indices.dtype)
            n += int(g.sum())
    return n


def site_polys(cfg_path=None):
    from shapely.geometry import Polygon
    cfg = json.loads(Path(cfg_path or ROOT / "tracks/watkins_glen/trackside.json").read_text())
    return [Polygon(st["footprint"]) for st in cfg.get("grandstands", [])]


WALL_CLEAR_M = 1.5    # a stand's footprint stays this far behind the collision's wall line (our barriers stand on it)
WALLS_OBJ = ROOT / "work/a1/collision/walls/hybrid_collision.obj"


def wall_points(path=None) -> np.ndarray:
    """Every 0.5 m along the collision's walls (COL_Wall, COL_PitWall faces of build_walls.sh's hybrid OBJ), (x, z).
    The wall line comes from the road and his ground, not from the stands: the last build's is this build's."""
    p = Path(os.environ.get("WG_WALLS_OBJ", path or WALLS_OBJ))
    if not p.exists():
        raise SystemExit(f"his_stands.plan: no walls OBJ at {p} (WG_WALLS_OBJ)")
    V, F, cur = [], [], None
    for ln in open(p):
        if ln.startswith("v "):
            V.append([float(t) for t in ln.split()[1:4]])
        elif ln.startswith("o "):
            cur = ln.split(None, 1)[1].strip()
        elif ln.startswith("f ") and cur in ("COL_Wall", "COL_PitWall"):
            F.append([int(t.split("/")[0]) - 1 for t in ln.split()[1:4]])
    V, F = np.array(V), np.array(F)
    T = V[F][:, :, [0, 2]]
    pts = [T.mean(1)]
    for a, b in ((0, 1), (1, 2), (2, 0)):
        d = np.linalg.norm(T[:, b] - T[:, a], axis=1)
        k = np.maximum(1, np.ceil(d / 0.5)).astype(int)
        for n in np.unique(k):
            m = k == n
            w = np.linspace(0, 1, n + 1)[:, None, None]
            pts.append((T[m, a][None] * (1 - w) + T[m, b][None] * w).reshape(-1, 2))
    return np.concatenate(pts)


BARRIER_PKG = ROOT / "work/a1/h_w10/reach/package"


def barrier_points(pkg=None) -> np.ndarray:
    """(x, z) of every EA barrier the last build drew (its barriers_static layer).  The barriers follow the wall line, not
    the stands, so the last build's are this build's; walls with none on them are the reach edge's back ribbons, unseen
    and behind the first barrier (a stand may stand across one: no car reaches it)."""
    from egoformats.erp import Erp
    from egoformats.track import CODE
    from kuwaitpkg.pkgfmt import Pkg, get_path
    p = Path(os.environ.get("WG_BARRIER_PKG", pkg or BARRIER_PKG))
    e = Erp.read(p / f"{CODE}.erp")
    out = []
    for r in e.resources:
        if r.name.endswith("barriers_static.layer"):
            for it in get_path(Pkg.parse(r.fragments[0].data()).root, "instances").items:
                t = get_path(it, "overrides.WorldObject.transform")
                if t is not None:
                    out.append(np.array(t.as_floats()).reshape(4, 4)[3, [0, 2]])
    if not out:
        raise SystemExit(f"his_stands.plan: no barriers in {p} (WG_BARRIER_PKG): not measured is not a pass")
    return np.array(out)


def barrier_walls(wall_xz: np.ndarray, barriers: np.ndarray, near_m: float = 3.0) -> np.ndarray:
    """The wall points with an EA barrier within near_m: the barrier line a car meets."""
    from scipy.spatial import cKDTree
    return wall_xz[cKDTree(barriers).query(wall_xz)[0] <= near_m]


def plan(gd, cfg_path):
    """trackside.json `grandstands`: EA's stands in his stands' places, clear of everything of his that stays."""
    import csv
    import shapely
    from kuwaitpkg.racescenes import Route
    cl = list(csv.DictReader(open(Path(gd) / "centerline.csv", newline="")))
    route = Route(np.array([[float(r["x"]), float(r["z"]), -float(r["y"])] for r in cl]), True)
    nodes = his_nodes()
    objs = imported_objects()
    keep = [(f, n, m, np.r_[V, V[t].mean(1)]) for f, n, m, V, t in objs if not is_clutter(n, m)]
    clut = [(f, n, m, V, t) for f, n, m, V, t in objs if is_clutter(n, m)]

    wall_xz = barrier_walls(wall_points(), barrier_points())

    def blockers(poly):
        b = poly.buffer(CLEAR_M)
        out = {f"{n} ({m})" for f, n, m, P in keep if shapely.contains_xy(b, P[:, 0], P[:, 2]).any()}
        if len(wall_xz) and shapely.contains_xy(poly.buffer(WALL_CLEAR_M), wall_xz[:, 0], wall_xz[:, 1]).any():
            out.add("the barrier line (a collision wall with EA barriers on it)")
        return sorted(out)

    sites, rep = [], {}
    for lb, names in STANDS.items():
        V = np.concatenate([V for n, V in nodes.items() if n.split("_SUB")[0] in names])[::5]
        pr = np.array([route.project(v)[:2] for v in V])
        s_, lat = pr[:, 0], pr[:, 1]
        if np.ptp(s_) > route.L / 2:
            s_ = np.where(s_ > route.L / 2, s_ - route.L, s_)
        side = 1 if np.median(lat) > 0 else -1
        s0, s1 = np.percentile(s_, 1), np.percentile(s_, 99)
        front = float(np.abs(lat).min())
        kind = "k" if lb in SMALL else "l"
        Lm, Dm = MODELS[kind]["length"], MODELS[kind]["depth"]
        n = max(1, int(round((s1 - s0) / Lm)))
        sc = (s0 + s1) / 2
        r = {"his_s": [round(float(s0), 1), round(float(s1), 1)], "his_front_m": round(front, 1), "model": MODELS[kind]["model"],
             "units_planned": n}
        if kind == "l":                  # the row moves as one: the least set-back, then the least step along the road
            best = None
            for o in np.arange(front, front + PUSH_M + 0.01, 0.5):
                for sh in SHIFTS_M:
                    us = [sc + sh + (u - (n - 1) / 2) * Lm for u in range(n)]
                    ps = [footprint(route.frame(u % route.L), side, o, Lm, Dm) for u in us]
                    if not any(blockers(p) for p in ps):
                        best = (o, sh, us, ps)
                        break
                if best:
                    break
            if best is None:             # no room for a 69 m stand behind the barrier: a row of the small one instead
                ps0 = [footprint(route.frame((sc + (u - (n - 1) / 2) * Lm) % route.L), side, front, Lm, Dm) for u in range(n)]
                r["large_blocked_by"] = sorted({b for p in ps0 for b in blockers(p)})
                kind = "k"
                Lm, Dm = MODELS[kind]["length"], MODELS[kind]["depth"]
                n = max(1, int(round((s1 - s0) / Lm)))
                r.update(model=MODELS[kind]["model"], units_planned=n)
            else:
                o, sh, us, ps = best
                r.update(set_back_m=round(float(o - front), 1), step_m=sh, units=n)
        if kind == "k":                            # a row on one front line; a unit that still meets his building is left out
            us_all = [sc + (u - (n - 1) / 2) * Lm for u in range(n)]
            best = None
            for o in np.arange(front, front + PUSH_M + 0.01, 0.5):
                ok = [u for u in us_all if not blockers(footprint(route.frame(u % route.L), side, o, Lm, Dm))]
                if best is None or len(ok) > len(best[1]):
                    best = (o, ok)
                if len(ok) == len(us_all):
                    break
            o, us = best
            if not us:
                r["skipped"] = sorted({b for u in us_all for b in blockers(footprint(route.frame(u % route.L), side, front, Lm, Dm))})
                rep[lb] = r
                continue
            ps = [footprint(route.frame(u % route.L), side, o, Lm, Dm) for u in us]
            r.update(set_back_m=round(float(o - front), 1), units=len(us),
                     left_out=[sorted(set(blockers(footprint(route.frame(u % route.L), side, o, Lm, Dm))))
                               for u in us_all if u not in us])
        cut = sorted({f"{nm} ({m})" for f, nm, m, V, t in clut if clutter_hits(V, t, ps).any()})
        r["clutter_cut"] = cut
        for u, p in zip(us, ps):
            sites.append({"s": round(float(u % route.L), 2), "side": "L" if side > 0 else "R", "offset": round(float(o), 2),
                          "model": kind, "label": lb, "footprint": [[round(float(x), 2), round(float(z), 2)] for x, z in
                                                                     list(p.exterior.coords)[:4]]})
        rep[lb] = r
    cfg = json.loads(Path(cfg_path).read_text())
    cfg["grandstands"] = sites
    Path(cfg_path).write_text(json.dumps(cfg, indent=1) + "\n")
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data/stands_plan.json").write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps(rep, indent=1))
    return rep


_DRAWN = {}
DRAWN_GROUND = ("kwt_", "ac_land_grass", "ac_land_land1", "ac_land_land2", "ac_land_asphaltlight", "ac_land_concrete")


def drawn_ground(W):
    """The drawn ground's height (our surfaces and his land; the terrain erp trackside reads), where the collision has
    none: it reaches only a band beyond the track, and the stands' backs stand past it."""
    if "g" not in _DRAWN:
        from egoformats.trnquery import Ground
        from kuwaitpkg import trackside as T
        sys.path.insert(0, str(T.ROOT / "tools" / "terraingen"))
        from egoformats.erp import Erp
        from terraingen.verify import mesh_from_erp
        e = Erp.read(os.environ["ARAGON_TERRAIN_ERP"])
        name = next(r.name for r in e.resources if r.name.endswith("_terrain.idf?context=render") and "outer" not in r.name)
        m = mesh_from_erp(e, name.split(".idf")[0])
        tris = []
        for i in range(len(m.res.materials)):
            if not m.res.material_streams[i] or not m.res.material_short(i).startswith(DRAWN_GROUND):
                continue
            t = m.material_triangles(i)
            if len(t):
                tris.append(m.stream_group(i)["position"][:, :3][t].astype(float))
        _DRAWN["g"] = Ground(np.concatenate(tris))
    return _DRAWN["g"]


def ground_at(W, x, z):
    h = W.ground(x, z)
    if h is not None:
        return h, "collision"
    hs, _ = drawn_ground(W).hits(x, z)
    return (float(hs.max()), "drawn") if len(hs) else (None, None)


def place(W, P, crowd, sites: list, rep: dict, zid0: int = 1100000):
    """kuwaitpkg.trackside's grandstands(), generalised (kmt_run edit): each site's EA model, its Bahrain instance's
    crowd zones moved rigidly with it, at exactly the planned place (no search: plan() cleared it of his objects).
    Local axes: the model's track-facing axis to the track, y up; base on the lowest ground under the footprint."""
    from kuwaitpkg import trackside as T
    out_items, crowd_items = [], []
    zid = zid0
    zones = P.items_where("grandstand-crowd", lambda j: j["template"].endswith("CrowdZone"))
    proto = {}
    for kind, m in MODELS.items():
        j, it = next((j, it) for j, it in P.items_where("buildings", lambda j: m["model"] + ".idf" in json.dumps(j["overrides"].get("Model", {}))))
        Mb = T.mat(j["overrides"]["WorldObject"]["transform"])
        lo, hi = T.model_bounds(j["overrides"]["Model"]["model"])
        inv = np.linalg.inv(Mb)
        mine = []
        for jz, itz in zones:
            c = np.r_[T.mat(jz["overrides"]["WorldObject"]["transform"])[3, :3], 1.0] @ inv
            if all(lo[i] - 3 <= c[i] <= hi[i] + 3 for i in range(3)):
                mine.append((jz, itz, c[:3]))
        proto[kind] = (it, Mb, lo, hi, mine)
    for k, st in enumerate(sites):
        it, Mb, lo, hi, mine = proto[st["model"]]
        side = 1 if st["side"] == "L" else -1
        F = W.route.frame(float(st["s"]))
        nv = F[2, :3] * side
        to_track = -nv / np.linalg.norm(nv)
        if MODELS[st["model"]]["face"] == "+x":
            fx = to_track
            fz = np.cross(fx, T.UP)
            depth_ax, front = 0, hi[0]
        else:                                                     # +z faces the track
            fz = to_track
            fx = np.cross(T.UP, fz)
            depth_ax, front = 2, hi[2]
        R = np.stack([fx, T.UP, fz])
        poly = np.array(st["footprint"])
        g, src = [], []
        for a in np.linspace(0, 1, 9):
            for b in np.linspace(0, 1, 5):
                q = poly[0] + a * (poly[1] - poly[0]) + b * (poly[3] - poly[0])
                h, w = ground_at(W, q[0], q[1])
                if h is not None:
                    g.append(h)
                    src.append(w)
        if len(g) < 40:
            rep.setdefault("grandstands_skipped", []).append({**{x: st[x] for x in ("s", "side", "label")},
                                                              "why": f"ground under {len(g)} of 45 points"})
            continue
        centre_l = (lo + hi) / 2
        centre_l[depth_ax] = front                                # the front face's middle
        target = F[3, :3] + nv * float(st["offset"])
        M = np.eye(4)
        M[:3, :3] = R
        M[3, :3] = target - centre_l @ R
        M[3, 1] = min(g) - T.SINK_M - lo[1]
        W.claim(poly)
        out_items.append(T.place(it, "trackside_buildings", f"grandstand_{k:02d}", M))
        dR = np.linalg.inv(Mb[:3, :3]) @ R
        qd = T.quat_from_matrix(dR.T)
        n_people = 0
        for jz, itz, c in mine:
            new_c = np.r_[c, 1.0] @ M
            old_z = jz["overrides"]["CrowdZone"]
            h = np.abs(T.vec(old_z["bounds max"])[:3])
            h2 = np.abs(np.abs(dR.T) @ h)
            zold = int(old_z["id"].split()[-1])
            members = [(p @ dR, T.quat_mul(qd, q), u) for p, q, u in crowd.members_of(zold)]
            crowd.add(zid, members)
            crowd_items.append(T.zone_item(itz, "grandstand-crowd", 0, zid, new_c[:3], h2))
            zid += 1
            n_people += len(members)
        rep.setdefault("grandstands", []).append({"s": st["s"], "side": st["side"], "label": st["label"], "model": st["model"],
                                                  "offset_m": st["offset"], "ground_spread_m": round(float(np.ptp(g)), 2),
                                                  "ground_from_drawn": f"{src.count('drawn')} of {len(src)}",
                                                  "zones": len(mine), "people": n_people})
    return out_items, crowd_items


if __name__ == "__main__":
    if sys.argv[1] == "plan":
        plan(*sys.argv[2:4])
