"""EA's working start lights, pit-exit light and pit speed-limit signs, and EA's podium on LilSki's Victory Circle, for
Road America (Aragón's tool, adapted: lesson 11).  Aragón's text follows.

EA's working start lights, pit-exit light and pit speed-limit signs for Aragón (Dubai lesson 69's completeness audit,
docs/reviews/ARAGON_VISUAL_STATUS.md).  The route chain never laid Bahrain's objects_sponsors layers, so Aragón had none
of them: the start sequence lit nothing on the gantry, no pit-exit light, no 80 / end-of-limit boards.

Bahrain's own instances are cloned (EA's core assets, bundled as trackside does) and placed by EA's measured offsets:
  start lights   Bahrain: hung under its beam (origin 5.8 m above the racing line), +Z towards the grid.  Here: from
                 Fenryr's beam where his static box hung (the terrain stage cuts his box: cutbox).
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
# Road America (lesson 11): no gantry spans the line.  LilSki's flag stand (objects.kn5 SF_Flag_bridge) reaches from
# the start building over the left edge: its deck 0.0-1.9 m past the timing line, across -12..-4.2 m (the track's left
# edge at -5.2), underside 5.07 m over the line.  EA's unit (origin -1.41..+1.14 m tall, +-0.48 deep, +-2.99 wide) hangs
# under it as Bahrain's hangs under its beam: top at the underside, centred along the deck, its inner end at the deck's
# end (over the left edge, the real starter's stand).  Nothing of his is cut (no static box).
DECK_F, DECK_ACROSS, DECK_UNDER_M = (-0.05, 1.86), (-12.0, -4.17), 5.07
LIGHTS_F = (DECK_F[0] + DECK_F[1]) / 2
LIGHTS_ACROSS = DECK_ACROSS[1] - 2.99
LIGHTS_UP_M = DECK_UNDER_M - 1.14
SIGN_OUT_M = 1.5
# Road America: LilSki's Victory Circle (objects.kn5 victory_circle): a stage 10.6 x 18.5 m at 2.2 m under the timing
# line, 77.5-88.1 m before the line, 51.4-69.9 m to the pit side, facing along the race (its forecourt in front at
# -3.0..-3.3 m, f -80..-70; flagpoles at f -81.7, a 61-64; the TV screen at f -81.5).  EA's podium (+-3.9 m wide,
# 1.6 m behind to 0.8 m in front of its origin) stands on the stage in front of the flagpoles, facing the forecourt; the
# podium group moves with it rigidly; the podium crowd stands on the forecourt.
STAGE_F, STAGE_ACROSS, STAGE_UP = -79.0, 60.65, -2.2
FORECOURT_UP = -3.05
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


def podium_onto_stage(res, gd: Path) -> dict:
    """Road America: the podium group (EA's podium, its placement, sun overrides, ticker tape, studio placements; not the
    parc ferme or the crowd smoke: STAY) moved rigidly onto LilSki's Victory Circle stage, facing its forecourt (along
    the race); the podium crowd zones with it, on the forecourt's floor."""
    mid, fwd, across, _ = start_frame(gd)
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
    f1 = fwd.copy()                                                   # wanted: facing the forecourt, along the race
    a0, a1 = np.arctan2(f0[0], f0[2]), np.arctan2(f1[0], f1[2])
    c, sn = np.cos(a1 - a0), np.sin(a1 - a0)
    Ry = np.array([[c, 0, -sn], [0, 1, 0], [sn, 0, c]])               # row vectors: v @ Ry turns f0 into f1
    p1 = mid + fwd * STAGE_F + across * STAGE_ACROSS
    p1[1] = mid[1] + STAGE_UP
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
    m = 0
    for it in get_path(pc.root, "instances").items:
        tr = get_path(it, "overrides.WorldObject.transform")
        if tr is None:
            continue
        M = np.array(tr.as_floats()).reshape(4, 4) @ T
        M[3, 1] = mid[1] + FORECOURT_UP
        set_path(it, "overrides.WorldObject.transform", Val.mat4([float(v) for v in M.ravel()]))
        m += 1
    res[j] = Resource.like(res[j].name, res[j], [pkg_bytes_fresh(pc)])
    return {"podium_items_moved": n, "crowd_items_moved": m, "turn_deg": round(float(np.degrees(a1 - a0)), 1),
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
            for key, k in (("core_lights_start", "lights"), ("lights_pit_exit", "pitexit"),
                           ("sp_limit_80", "sign80"), ("sp_limit_none", "signend")):
                if key in n or key in json.dumps(C.to_jsonable(it), default=str):
                    out.setdefault(k, it)
        if lay == "objects_sponsors_pit_limits_f1":
            out["_pkg"] = p
    missing = {"lights", "pitexit", "sign80", "signend"} - set(out)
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
    """The terrain stage's cut boxes: the garages' (Road America: LilSki has no static start-light box or podium to cut)."""
    boxes = json.loads(Path(garage_boxes).read_text())
    Path(out).write_text(json.dumps(boxes, indent=1) + "\n")
    print(f"{len(boxes)} cut boxes (the garages)")


def placements(gd: Path) -> dict:
    mid, fwd, across, cl = start_frame(gd)
    out = {"lights": mat(basis_z(-fwd), mid + fwd * LIGHTS_F + across * LIGHTS_ACROSS + UP * LIGHTS_UP_M)}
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
    items = [place(pr[k], LAYER, f"{k}_01", M[k]) for k in ("lights", "pitexit", "sign80", "signend")]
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
    rep["podium_stage"] = podium_onto_stage(res, gd)
    rep["podium_crowd"] = podium_crowd_face(res)
    o = Erp(e.version)
    o.resources = res
    o.write(out / f"{CODE}.erp")
    rep["placed"] = {k: [round(float(v), 2) for v in M[k][3, :3]] for k in M}
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "cutbox":
        cutbox(*sys.argv[2:])
    else:
        main(*sys.argv[1:])
