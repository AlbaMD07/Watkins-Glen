"""EA's start gantry and working start lights, pit-exit light and pit speed-limit signs, and EA's podium in LilSki's
Victory Lane, for Watkins Glen (Road America's tool, adapted: docs/LESSONS_WG.md 12-13).  Road America's text follows.

EA's working start lights, pit-exit light and pit speed-limit signs for Aragón (Dubai lesson 69's completeness audit,
docs/reviews/ARAGON_VISUAL_STATUS.md).  The route chain never laid Bahrain's objects_sponsors layers, so Aragón had none
of them: the start sequence lit nothing on the gantry, no pit-exit light, no 80 / end-of-limit boards.

Bahrain's own instances are cloned (EA's core assets, bundled as trackside does) and placed by EA's measured offsets:
  start gantry   Watkins Glen: LilSki has none (nothing spans the track within 150 m of the line).  Bahrain's
                 bah_dressing_startgantry_a (a PhysicsEntity), 30.75 m ahead of pole as Bahrain's, its X towards the grid.
  start lights   Bahrain: hung in its gantry (origin 7.215 m up the gantry, 0.31 m towards the grid; 30.3 m ahead of pole,
                 5.7 m above it: Dubai lesson 113), +Z towards the grid.  Here: the same, over the centreline.
  speed signs    80 at the pit limit's start, end-of-limit at its end, 1.5 m beyond the lane's edge on the side away
                 from the track, facing oncoming cars, scale 0.5 (Bahrain's; KMT's scenery_game rule).
  pit-exit light 3 m past the end-of-limit sign (KMT's rule; Bahrain: beside it).
One new layer, objects_functional, loaded by the common world.

    python kmt_run.py functional <pkg dir> <gamedata dir> <out pkg dir>   (through tools/wglen/kmt_run.py)
    python functional.py cutbox <gamedata dir> <garage_boxes.json> <out terrain_cut_boxes.json>   (before the terrain stage)
"""
from __future__ import annotations

import copy
import csv
import json
import shutil
import struct
import sys
from pathlib import Path

import numpy as np

from egoformats.erp import Erp, Resource
from egoformats.track import CODE

from kuwaitpkg import completeness as C
from kuwaitpkg.assemble import pkg_bytes_fresh
from kuwaitpkg.pkgfmt import Pkg, Val, get_path, set_path
from kuwaitpkg.stockbundle import bundle
from kuwaitpkg.trackside import place

T = f"eaid://environment_package/tracks/{CODE}/wep/"
LAYER = "objects_functional"
UP = np.array([0.0, 1.0, 0.0])
# Watkins Glen (lesson 12): EA's start gantry, measured on Bahrain: its origin 30.75 m ahead of GridSlot1 and 1.49 m
# below it; its legs are fins at |z| 12.27-13.72 (unscaled; base plates underground), the beam's underside 6.9-7.3 m up.
# Here it spans from LilSki's pit wall (track face 6.86 m right of the centreline, his edge line 6.6-6.9; the right
# leg's inner face on it, the leg standing on the wall and the 0.8 m strip behind it, clear of the pit asphalt at 7.97)
# to just behind his armco on the left (01WALL.010, 10.6-10.7 m: the left leg's inner face at 11.5), scaled along Z
# only (EA scales its own gantries 0.79-1.05).  The lights hang in it at Bahrain's place in its frame (7.215 m up,
# 0.31 m towards the grid), over the centreline.
GANTRY_AHEAD_M, GANTRY_BELOW_POLE_M = 30.75, 1.49
LEG_INNER_Z = 12.27
PIT_WALL_FACE_M, LEFT_LEG_INNER_M = 6.86, 11.5
LIGHTS_UP_LOCAL, LIGHTS_BACK_LOCAL = 7.215, 0.31
SIGN_OUT_M = 1.5
# Watkins Glen (lesson 13): LilSki's Victory Lane (lilski_watkins_glen.kn5 VL, VL.001-002: a walled courtyard in the
# paddock, x -367..-336, track y 400..432, its floor his ground at 6.35-6.93 m; a canopy over its north side, roof
# ~10 m, its south edge from (-367, 420) to (-353, 418.5)).  EA's podium (+-3.4 m wide, 3.7 m tall) stands in the
# courtyard with its back to the canopy's edge, facing across the courtyard (south); the podium group moves with it
# rigidly, the podium crowd on the courtyard's floor in front of it.  Track (x, y) frame.
VL_PODIUM_XY = (-360.3, 416.3)            # its back (1.6 m) 0.6 m clear of the roof edge (y 418.5-420; roof 3.5 m over the floor)
VL_FACING_XY = (-0.106, -0.994)
VL_BOX_XY = ((-366.0, 401.5), (-337.5, 431.0))          # the courtyard inside its walls (the crowd check)
PODIUM_STAY = ("parfer", "crwd_smke")


def _yaw(v) -> float:
    return float(np.arctan2(v[0], v[2]))           # a member's facing: +Z turned by yaw towards +X (TS.yaw_quat)


def _qrot(q, v):
    u, w = np.asarray(q[:3], float), float(q[3])
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


def _podium_xz(p) -> np.ndarray:
    for it in get_path(p.root, "instances").items:
        if str(get_path(it, "name").value).endswith("podium_placement"):
            return np.array(get_path(it, "overrides.WorldObject.transform").as_floats())[[12, 14]]
    raise SystemExit("no podium_placement")


def _member_offsets(layer, crowd, pod_xz) -> dict:
    """Per zone: each member's (world position, facing minus the bearing to the podium)."""
    Z = {}
    for it in get_path(layer.root, "instances").items:
        zid = get_path(it, "overrides.CrowdZone.id")
        if zid is not None:
            Z[zid.as_int()] = np.array(get_path(it, "overrides.WorldObject.transform").as_floats()).reshape(4, 4)
    out = {}
    for z in get_path(crowd.root, "zones").items:
        zid = get_path(z, "id").as_int()
        if zid not in Z:
            continue
        M = Z[zid]
        rows = []
        for m in get_path(z, "members").items:
            p = np.array(get_path(m, "position").as_floats()[:3])
            fw = _qrot(get_path(m, "orientation").as_floats()[:4], np.array([0.0, 0.0, 1.0])) @ M[:3, :3]
            pw = p @ M[:3, :3] + M[3, :3]
            d = np.array([pod_xz[0] - pw[0], 0.0, pod_xz[1] - pw[2]])
            rows.append(np.angle(np.exp(1j * (_yaw(fw) - _yaw(d)))))
        out[zid] = (M, rows)
    return out


def podium_crowd_face(res) -> dict:
    """0.37: the podium crowd faces the podium (the user's 0.36 drive: "facing the opposite way").  racescenes moves
    Bahrain's podium-crowd zones along the main straight (straight()), keeping each spectator's facing; Aragón's podium
    is on the other side of its crowd, so they faced away (median 132 deg off the podium, Bahrain's own 14 deg).  Each
    member is turned to the bearing of our podium plus its own offset in Bahrain's file (EA's spread kept); only
    the members' orientations change."""
    from kuwaitpkg import trackside as TS
    from kuwaitpkg.stockbundle import _POOL, Pool
    if _POOL[0] is None:
        _POOL[0] = Pool()
    bl = Pkg.parse((TS.B2 / "bahrain_common__bahrain-podium-crowd.layer.temp0.bin").read_bytes())
    bp = Pkg.parse((TS.B2 / "bahrain_common__bahrain-podium.layer.temp0.bin").read_bytes())
    bc = Pkg.parse(_POOL[0].res[TS.BAH_CROWD].fragments[0].data())
    bah = _member_offsets(bl, bc, _podium_xz(bp))
    li = next(i for i, r in enumerate(res) if r.name.endswith(f"{CODE}-podium-crowd.layer"))
    pi = next(i for i, r in enumerate(res) if r.name.endswith(f"{CODE}-podium.layer"))
    ci = next(i for i, r in enumerate(res) if r.name == TS.OUR_CROWD)
    lay, pod = Pkg.parse(res[li].fragments[0].data()), Pkg.parse(res[pi].fragments[0].data())
    crowd = Pkg.parse(res[ci].fragments[0].data())
    pxz = _podium_xz(pod)
    ours = _member_offsets(lay, crowd, pxz)
    before = np.abs(np.degrees(np.concatenate([r for _, r in ours.values()])))
    n = 0
    for z in get_path(crowd.root, "zones").items:
        zid = get_path(z, "id").as_int()
        if zid not in ours:
            continue
        M = ours[zid][0]
        Ri = np.linalg.inv(M[:3, :3])
        for k, m in enumerate(get_path(z, "members").items):
            p = np.array(get_path(m, "position").as_floats()[:3])
            pw = p @ M[:3, :3] + M[3, :3]
            want = _yaw([pxz[0] - pw[0], 0.0, pxz[1] - pw[2]]) + bah[zid][1][k]
            fl = np.array([np.sin(want), 0.0, np.cos(want)]) @ Ri
            th = _yaw(fl)
            m.set("orientation", Val("quat", struct.pack("<4f", 0.0, float(np.sin(th / 2)), 0.0, float(np.cos(th / 2)))))
            n += 1
    res[ci] = Resource.like(res[ci].name, res[ci], [pkg_bytes_fresh(crowd)])
    after = np.abs(np.degrees(np.concatenate([r for _, r in _member_offsets(lay, crowd, pxz).values()])))
    ref = np.abs(np.degrees(np.concatenate([r for _, r in bah.values()])))
    return {"members_turned": n, "deg_off_podium_before": round(float(np.median(before)), 1),
            "deg_off_podium_after": round(float(np.median(after)), 1), "bahrain_deg": round(float(np.median(ref)), 1)}


def his_ground(xy) -> float:
    """LilSki's physics ground (phy.kn5's surfaces) under a track (x, y) point: the highest triangle there."""
    import os
    import re
    from acformats import kn5
    root = Path(os.environ.get("ARAGON_FN", str(Path(__file__).resolve().parents[2] / "third_party_private/wg_ac")))
    k = kn5.read(root / "phy.kn5", load_textures=False)
    ac = re.compile(r"^\d+(ROAD|OAD|CURB|GRASS|SAND|OUT|PITS|CLASSIC|PADDOCK)", re.I)
    p = np.array([xy[0], -xy[1]])                                    # AC (x, z)
    best = None
    for n, M in k.world_meshes():
        if n.verts is None or not ac.match(n.name):
            continue
        V = np.c_[n.verts["pos"], np.ones(len(n.verts))] @ M
        T = V[n.indices.reshape(-1, 3)][:, :, :3]
        a, b, c = T[:, 0][:, [0, 2]], T[:, 1][:, [0, 2]], T[:, 2][:, [0, 2]]
        d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        ok = np.abs(d) > 1e-9
        l1 = np.where(ok, ((b[:, 1] - c[:, 1]) * (p[0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (p[1] - c[:, 1])) / np.where(ok, d, 1), -1)
        l2 = np.where(ok, ((c[:, 1] - a[:, 1]) * (p[0] - c[:, 0]) + (a[:, 0] - c[:, 0]) * (p[1] - c[:, 1])) / np.where(ok, d, 1), -1)
        l3 = 1 - l1 - l2
        inside = ok & (l1 >= 0) & (l2 >= 0) & (l3 >= 0)
        for i in np.flatnonzero(inside):
            y = l1[i] * T[i, 0, 1] + l2[i] * T[i, 1, 1] + l3[i] * T[i, 2, 1]
            best = y if best is None else max(best, y)
    if best is None:
        raise SystemExit(f"no ground of his under {xy}")
    return float(best)


def podium_into_victory_lane(res, gd: Path) -> dict:
    """Watkins Glen: the podium group (EA's podium, its placement, sun overrides, ticker tape, studio placements; not the
    parc ferme or the crowd smoke: STAY) moved rigidly into LilSki's Victory Lane, its back to the canopy, facing across
    the courtyard; the podium crowd zones with it, on the courtyard's floor (his ground)."""
    i = next(i for i, r in enumerate(res) if r.name.endswith(f"{CODE}-podium.layer"))
    p = Pkg.parse(res[i].fragments[0].data())
    items = get_path(p.root, "instances").items
    ea = next(it for it in items if "race_day_podium_a" in str(get_path(it, "name").value))
    M0 = np.array(get_path(ea, "overrides.WorldObject.transform").as_floats()).reshape(4, 4)
    p0 = M0[3, :3].copy()
    lane = np.array([game([float(r["x"]), float(r["y"]), float(r["z"])])
                     for r in csv.DictReader(open(gd / "pit_lane.csv"))])
    k = int(np.linalg.norm((lane - p0)[:, [0, 2]], axis=1).argmin())
    f0 = lane[k] - p0; f0[1] = 0; f0 /= np.linalg.norm(f0)            # now: facing the pit lane, as Bahrain's
    f1 = game([VL_FACING_XY[0], VL_FACING_XY[1], 0.0])                # wanted: facing across the courtyard
    a0, a1 = np.arctan2(f0[0], f0[2]), np.arctan2(f1[0], f1[2])
    c, sn = np.cos(a1 - a0), np.sin(a1 - a0)
    Ry = np.array([[c, 0, -sn], [0, 1, 0], [sn, 0, c]])               # row vectors: v @ Ry turns f0 into f1
    floor = his_ground(VL_PODIUM_XY)
    p1 = game([VL_PODIUM_XY[0], VL_PODIUM_XY[1], floor])
    T = np.eye(4)
    T[:3, :3] = Ry
    T[3, :3] = p1 - p0 @ Ry
    n = 0
    for it in items:
        nm = str(get_path(it, "name").value).split("$")[-1]
        tr = get_path(it, "overrides.WorldObject.transform")
        if tr is None or nm.startswith(PODIUM_STAY):
            continue
        M = np.array(tr.as_floats()).reshape(4, 4) @ T
        set_path(it, "overrides.WorldObject.transform", Val.mat4([float(v) for v in M.ravel()]))
        n += 1
    res[i] = Resource.like(res[i].name, res[i], [pkg_bytes_fresh(p)])
    j = next(j for j, r in enumerate(res) if r.name.endswith(f"{CODE}-podium-crowd.layer"))
    pc = Pkg.parse(res[j].fragments[0].data())
    m, outside = 0, []
    (bx0, by0), (bx1, by1) = VL_BOX_XY
    for it in get_path(pc.root, "instances").items:
        tr = get_path(it, "overrides.WorldObject.transform")
        if tr is None:
            continue
        M = np.array(tr.as_floats()).reshape(4, 4) @ T
        x, y = float(M[3, 0]), float(-M[3, 2])
        M[3, 1] = his_ground((x, y)) if bx0 <= x <= bx1 and by0 <= y <= by1 else floor
        if not (bx0 <= x <= bx1 and by0 <= y <= by1):
            outside.append([round(x, 1), round(y, 1)])
        set_path(it, "overrides.WorldObject.transform", Val.mat4([float(v) for v in M.ravel()]))
        m += 1
    res[j] = Resource.like(res[j].name, res[j], [pkg_bytes_fresh(pc)])
    return {"podium_items_moved": n, "crowd_items_moved": m, "crowd_zones_outside_courtyard": outside,
            "turn_deg": round(float(np.degrees(a1 - a0)), 1), "floor_m": round(floor, 2),
            "podium_world": [round(float(v), 2) for v in p1]}


def game(p):
    p = np.asarray(p, float)
    return np.array([p[0], p[2], -p[1]])


def mat(rows3, t):
    M = np.eye(4)
    M[:3, :3] = rows3
    M[3, :3] = t
    return M


def basis_z(zdir, s=1.0):
    z = np.array(zdir, float); z[1] = 0; z /= np.linalg.norm(z)
    x = np.cross(UP, z)
    return np.stack([x * s, UP * s, z * s])


def protos():
    by, _f, _m = C.load_stock("bahrain")
    out = {}
    for lay in ("objects_sponsors_next", "objects_sponsors_pit_limits_f1"):
        r = by[f"eaid://environment_package/tracks/bahrain/wep/bahrain-{lay}.layer"]
        p = C._pkg(r)
        for it in get_path(p.root, "instances").items:
            n = str(get_path(it, "name").value)
            for key, k in (("startgantry", "gantry"), ("core_lights_start", "lights"), ("lights_pit_exit", "pitexit"),
                           ("sp_limit_80", "sign80"), ("sp_limit_none", "signend")):
                if key in n or key in json.dumps(C.to_jsonable(it), default=str):
                    out.setdefault(k, it)
                    break
        if lay == "objects_sponsors_pit_limits_f1":
            out["_pkg"] = p
    missing = {"gantry", "lights", "pitexit", "sign80", "signend"} - set(out)
    if missing:
        raise SystemExit(f"Bahrain's layers lack {missing}")
    return out


def start_frame(gd: Path):
    """(mid of the timing line, forward along the race, across left -> right), in game space."""
    tl = {r["name"]: r for r in csv.DictReader(open(gd / "timing_lines.csv"))}
    sf = tl["start_finish"]
    L = game([float(sf["lx"]), float(sf["ly"]), float(sf["lz"])])
    R = game([float(sf["rx"]), float(sf["ry"]), float(sf["rz"])])
    mid = (L + R) / 2
    across = R - L; across[1] = 0; across /= np.linalg.norm(across)
    fwd = np.cross(UP, across)
    cl = [game([float(r["x"]), float(r["y"]), float(r["z"])]) for r in csv.DictReader(open(gd / "centerline.csv"))]
    cl = np.array(cl)
    k = int(np.linalg.norm((cl - mid)[:, [0, 2]], axis=1).argmin())
    if np.dot(cl[(k + 3) % len(cl)] - cl[k], fwd) < 0:
        fwd, across = -fwd, -across
    return mid, fwd, across, cl


def cutbox(gd, garage_boxes, out):
    """The terrain stage's cut boxes: the garages' (Watkins Glen: nothing of LilSki's stands where the gantry or the
    podium go)."""
    boxes = json.loads(Path(garage_boxes).read_text())
    Path(out).write_text(json.dumps(boxes, indent=1) + "\n")
    print(f"{len(boxes)} cut boxes (the garages)")


def placements(gd: Path) -> dict:
    mid, fwd, across, cl = start_frame(gd)
    out = {}
    # pole and the point GANTRY_AHEAD_M ahead of it along the centreline
    C = list(csv.DictReader(open(gd / "centerline.csv")))
    S = np.array([float(r["s_m"]) for r in C])
    g1 = next(r for r in csv.DictReader(open(gd / "grid_slots.csv")) if r["slot"] == "1")
    pole = game([float(g1["x"]), float(g1["y"]), float(g1["z"])])
    # the centreline point GANTRY_AHEAD_M ahead of pole, measured along pole's heading (the straight), as on Bahrain
    P = np.array([game([float(r["x"]), float(r["y"]), float(r["z"])]) for r in C])
    h = np.radians(float(g1["heading_deg"]))
    hd = game([np.cos(h), np.sin(h), 0.0])
    ahead = (P - pole) @ hd
    near = np.linalg.norm((P - pole)[:, [0, 2]], axis=1) < GANTRY_AHEAD_M + 20
    i = int(np.flatnonzero(near)[np.abs(ahead[near] - GANTRY_AHEAD_M).argmin()])
    r = C[i]
    c0 = game([float(r["x"]), float(r["y"]), float(r["z"])])
    t = game([float(r["tx"]), float(r["ty"]), 0.0]); t /= np.linalg.norm(t)       # forward
    left = game([float(r["nx"]), float(r["ny"]), 0.0]); left /= np.linalg.norm(left)
    if np.dot(np.cross(UP, t), left) < 0:                                         # nx, ny: the left normal
        left = -left
    wr, wl = float(r["width_right_m"]), float(r["width_left_m"])
    lat_c = (LEFT_LEG_INNER_M - PIT_WALL_FACE_M) / 2                              # the gantry's centre, + = left
    sz = (LEFT_LEG_INNER_M + PIT_WALL_FACE_M) / (2 * LEG_INNER_Z)
    X = -t                                                                        # Bahrain: the gantry's X at the grid
    Z = np.cross(X, UP)                                                           # right-handed, as Bahrain's rows
    c0 = c0 + t * (GANTRY_AHEAD_M - float((c0 - pole) @ hd))                    # the centreline is sampled every 1 m
    org = c0 + left * lat_c
    org[1] = pole[1] - GANTRY_BELOW_POLE_M
    out["gantry"] = mat(np.stack([X, UP, Z * sz]), org)
    lights = c0 + X * LIGHTS_BACK_LOCAL
    lights[1] = org[1] + LIGHTS_UP_LOCAL
    out["lights"] = mat(basis_z(-t), lights)
    out["_check"] = {
        "gantry_s_m": round(float(S[i]), 2), "gantry_ahead_of_pole_m": round(float(np.dot(org - pole, t)), 2),
        "lights_ahead_of_pole_m": round(float(np.dot(lights - pole, t)), 2),
        "lights_above_pole_m": round(float(lights[1] - pole[1]), 2),
        "lights_above_road_m": round(float(lights[1] - c0[1]), 2), "z_scale": round(sz, 3),
        "right_leg_m": [-PIT_WALL_FACE_M, round(-PIT_WALL_FACE_M - 1.45 * sz, 2)],
        "left_leg_m": [LEFT_LEG_INNER_M, round(LEFT_LEG_INNER_M + 1.45 * sz, 2)],
        "track_edges_m": [-wr, wl]}
    if not (25 <= out["_check"]["lights_ahead_of_pole_m"] <= 35):
        raise SystemExit(f"start lights {out['_check']['lights_ahead_of_pole_m']} m ahead of pole (Dubai 113: 25-35)")
    if PIT_WALL_FACE_M < wr - 0.3 or LEFT_LEG_INNER_M < wl + 2:
        raise SystemExit(f"a gantry leg stands on the track: edges {wr}/{wl} m")
    td = json.loads((gd / "track_data.json").read_text())["pit"]
    lane = list(csv.DictReader(open(gd / "pit_lane.csv")))
    S = np.array([float(r["s_pit_m"]) for r in lane])
    P = np.array([game([float(r["x"]), float(r["y"]), float(r["z"])]) for r in lane])
    W = np.array([float(r["width_m"]) for r in lane])
    for key, s in (("sign80", td["speed_limit_start_pit_s_m"]), ("signend", td["speed_limit_end_pit_s_m"])):
        i = int(np.clip(np.abs(S - s).argmin(), 1, len(S) - 2))
        d = P[i + 1] - P[i - 1]; d[1] = 0; d /= np.linalg.norm(d)
        side = np.cross(d, UP)
        j = int(np.linalg.norm((cl - P[i])[:, [0, 2]], axis=1).argmin())
        if np.dot(side, cl[j] - P[i]) > 0:
            side = -side                                   # away from the track
        pos = P[i] + side * (W[i] / 2 + SIGN_OUT_M)
        out[key] = mat(basis_z(-d, 0.5), pos)
        if key == "signend":
            out["pitexit"] = mat(basis_z(-d), pos + d * 3.0)
    return out


def main(pkg, gd, out):
    pkg, gd, out = Path(pkg), Path(gd), Path(out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(pkg, out, ignore=shutil.ignore_patterns("*.erp"))
    e = Erp.read(pkg / f"{CODE}.erp")
    res = list(e.resources)
    pr = protos()
    M = placements(gd)
    items = [place(pr[k], LAYER, f"{k}_01", M[k]) for k in ("gantry", "lights", "pitexit", "sign80", "signend")]
    p = copy.deepcopy(pr["_pkg"])
    p.root.get("layer").value = LAYER
    get_path(p.root, "instances").items = items
    tmpl = next(r for r in res if r.type == "WOInstances")
    new = Resource.like(T + f"{CODE}-{LAYER}.layer", tmpl, [pkg_bytes_fresh(p)])
    res = [r for r in res if r.name != new.name]
    at = max(i for i, r in enumerate(res) if r.type == "WOInstances")
    res.insert(at + 1, new)
    wn = T + f"{CODE}_common.wep"
    wi = next(i for i, r in enumerate(res) if r.name == wn)
    w = Pkg.parse(res[wi].fragments[0].data())
    lay = w.root.get("layers")
    if new.name not in {str(v.value) for v in lay.items}:
        lay.items.append(Val.str(new.name))
    res[wi] = Resource.like(wn, res[wi], [pkg_bytes_fresh(w)])
    res, rep = bundle(res, [new])
    rep["podium_victory_lane"] = podium_into_victory_lane(res, gd)
    rep["podium_crowd"] = podium_crowd_face(res)
    o = Erp(e.version)
    o.resources = res
    o.write(out / f"{CODE}.erp")
    rep["start_check"] = M.pop("_check")
    rep["placed"] = {k: [round(float(v), 2) for v in M[k][3, :3]] for k in M}
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "cutbox":
        cutbox(*sys.argv[2:])
    else:
        main(*sys.argv[1:])
