"""The pit lane's track space and safety car as EA's Bahrain and Kyalami have them (0.47).

    python kmt_run.py pit_space <pkg dir> <gamedata dir> <out pkg dir>

The user (19 Nov, 0.46): "drive out" handed the car back the moment it left the garage, then "within a second it turns
360 degrees instantly ... and parks at the garage"; another time it drove straight into the pit wall, kept driving
to the exit by itself and stuck behind "a safety car parked in the middle of the exit".

The game places a car on the lap by the track-space volumes (<code>_common.trackspacedata: a main list round the
lap, a pit list along pit_1).  Measured in pit_1's frame along the pit boxes (tools: pitvol.py, docs/LESSONS_ARAGON.md 42):

                 pit volume, garage side   pit volume, far side      main volume over the pit lane
    Bahrain (EA) 40 m                      4.5 m (its pit wall)      none (s 320-760)
    Kyalami      26 m                      3 m   (its pit wall)      none (s 240-820)
    Aragón 0.46  17.5 m (= the garage      17.5 m (over the pit wall none nowhere: 4-5 m past pit_1's centre, s 240-680
                 cars' own lateral)        and the main straight)

tsreach keeps every main section at least OUTER_M (10 m) past the track limits; Aragón's pit wall stands 4-5 m past
them, so the main list ran through the wall over the fast lane, and ts_rebuild's pit list (gates +-7.6 m + OUTER_M)
ran over the wall onto the main straight.  A car in the fast lane was on the pit lane and the main straight at once,
and a car leaving its garage was on the pit list's very edge: the game handed it back, then took it again as a car
coming in (the 360 into the garage).

Here, wherever the pit lane is apart from the track (its edge more than SEP_MIN_M from pit_1, or the pit wall between
them), the boundary between the lists is the pit wall where one stands (the package's own collision),
else half way between the pit lane's edge and the track's edge:
  * a main section's outer point past the boundary is moved back along its section onto it;
  * a pit section's outer point on the track's side likewise, OVERLAP_M past the wall, or OPEN_OVERLAP_M past the
    half-way line where no wall stands (its track-limit point kept inside it);
  * a pit section's outer point on the garages' side is moved out to GARAGE_M from pit_1 (Kyalami 26, Bahrain 40)
    along the boxes (+-BOX_PAD_M), behind the garage cars (PitGarage, 17.5 m).
Every copy of a section (a volume shares its sections with its neighbours) gets the same change.

The safety car (safety_car.layer VehiclePlacement_safetycar) stood 1.6 m from pit_1's centre 144 m past the last box,
in both lists, in the fast lane at the exit; Kyalami's is in the box row 54 m past its last box, Bahrain's 96 m, both
inside the speed limit: it goes SC_AFTER_BOX_M past the last box at the boxes' lateral, facing along the lane.
"""
from __future__ import annotations

import copy
import csv
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from egoformats import bxml
from egoformats.erp import Erp, Resource
from egoformats.track import CODE
from egoformats.trn import WALL_MATERIALS, TrackCollision
from kuwaitpkg.aigen import ts_knots
from kuwaitpkg.assemble import pkg_bytes_fresh
from kuwaitpkg.pkgfmt import Pkg, Val, get_path, set_path

SEP_MIN_M = 5.0          # the pit lane is apart from the track where its edge is this far from pit_1, or a wall between
WALL_SEARCH_M = 8.0      # a wall this close to pit_1 on the track's side is the pit wall
LANE_HALF_M = 3.0        # the pit lane's half width on the track's side (pit_1 to its edge; measured 2.4-3.3 m)
OVERLAP_M = 0.3          # the pit list ends this far past the pit wall (no gap a car could fall into)
OPEN_OVERLAP_M = 6.0     # and this far past the half-way line where no wall stands: the two lists' straight edges
                         # between sections spaced differently left 78 m2 of ground in neither (lint trackspace.reach)
GARAGE_M = 30.0
BOX_PAD_M = 60.0
SC_AFTER_BOX_M = 52.0
STEP_M = 1.0
PIT_STEP_M = 10.0       # 0.48: a pit section every this far along pit_1 (Kyalami ~12 m)
NORMAL_SMOOTH_M = 4.0   # pit_1's normal averaged over +-this for the sections
WALL_GAP_M = 6           # 0.48: gaps in the pit wall shorter than this (m) count as wall (spikes at s 250-300)
EDGE_KEEP_M = 1.0       # 0.48: the pit list stops this short of the track's edge


def P3(s):
    return np.array([float(c) for c in s.split(",")])


def fmt(p):
    return ", ".join(f"{v:g}" for v in p)


class PitFrame:
    def __init__(self, pit_xz):
        seg = np.linalg.norm(np.diff(pit_xz, axis=0), axis=1)
        self.s = np.r_[0, np.cumsum(seg)]
        ss = np.arange(0, self.s[-1], STEP_M)
        self.P = np.c_[np.interp(ss, self.s, pit_xz[:, 0]), np.interp(ss, self.s, pit_xz[:, 1])]
        t = np.gradient(self.P, axis=0)
        self.T = t / np.linalg.norm(t, axis=1, keepdims=True)
        self.N = np.c_[-self.T[:, 1], self.T[:, 0]]
        self.ss = ss
        self.tree = cKDTree(self.P)

    def at(self, xz):
        d, i = self.tree.query(xz)
        return i, float(self.ss[i]), float(np.dot(np.asarray(xz) - self.P[i], self.N[i])), float(d)


def main(pkg, gd, out):
    pkg, gd, out = Path(pkg), Path(gd), Path(out)
    e = Erp.read(pkg / f"{CODE}.erp")
    res = e.resources
    by = {r.name: i for i, r in enumerate(res)}
    K = ts_knots(bxml.parse(next(r for r in res if r.name.endswith("_ai_track.trackspacespline")).fragments[0].data()))
    F = PitFrame(np.array(K["pit_1"])[:, [0, 2]])

    # the track's centre and edges, world xz (gamedata y is -z)
    cl = list(csv.DictReader(open(gd / "centerline.csv")))
    C = np.array([[float(r["x"]), -float(r["y"])] for r in cl])
    Nc = np.array([[float(r["nx"]), -float(r["ny"])] for r in cl])
    WL = np.array([float(r["width_left_m"]) for r in cl])
    WR = np.array([float(r["width_right_m"]) for r in cl])
    ctree = cKDTree(C)

    # garages' side of pit_1 (sign of N): where the PitGarages stand
    veh = next(r for r in res if r.name.endswith(f"/{CODE}-vehicles.layer"))
    objs = {}
    for it in get_path(Pkg.parse(veh.fragments[0].data()).root, "instances").items:
        nm = get_path(it, "name").text().split("$")[-1]
        objs[nm] = np.array(get_path(it, "overrides.WorldObject.transform").as_floats()).reshape(4, 4)
    garage_side = np.sign(np.mean([F.at(M[3, [0, 2]])[2] for n, M in objs.items() if n.startswith("PitGarage")]))
    box = {n: F.at(M[3, [0, 2]]) for n, M in objs.items() if n.startswith("PitBox")}
    s_box = (min(b[1] for b in box.values()), max(b[1] for b in box.values()))
    box_lat = float(np.median([b[2] for b in box.values()]))

    # along pit_1: the track's edge and the pit wall on the track's side (lat > 0 = towards the track)
    tc = TrackCollision.parse(next(r for r in res if r.name.endswith("terrain.idf?context=physics_terrain")).fragments[0].data())
    Pt, ids, _ = tc.all_triangles()
    W = Pt[np.isin(ids, list(WALL_MATERIALS))]
    wpts = np.concatenate([W[:, k][:, [0, 2]] for k in range(3)] + [W[:, [a, b]][:, :, [0, 2]].mean(1) for a, b in ((0, 1), (1, 2), (0, 2))])
    wt = cKDTree(wpts)
    n = len(F.ss)
    edge = np.full(n, np.inf)
    wall = np.full(n, np.inf)
    for i in range(n):
        toward = -garage_side * F.N[i]                     # unit vector from pit_1 towards the track's side
        _, j = ctree.query(F.P[i])
        rel = F.P[i] - C[j]
        lat_c = float(np.dot(rel, Nc[j]))
        half = WL[j] if lat_c > 0 else WR[j]
        edge[i] = max(0.0, abs(lat_c) - half)
        for d in np.arange(0.5, WALL_SEARCH_M, 0.1):
            if wt.query(F.P[i] + toward * d)[0] < 0.35:
                wall[i] = d
                break
    from scipy.ndimage import minimum_filter1d
    wall = minimum_filter1d(wall, size=WALL_GAP_M + 1, mode="nearest")   # 0.48: a gap in the wall shorter than this is wall
    apart = (edge > SEP_MIN_M) | (wall < edge)              # apart: far from the track, or a wall between
    bound = np.where(wall < edge, wall, (LANE_HALF_M + edge) / 2)
    rep = {"garage_side": int(garage_side), "boxes_s": [round(v, 1) for v in s_box], "box_lat": round(abs(box_lat), 2),
           "apart_s": [float(F.ss[apart].min()), float(F.ss[apart].max())] if apart.any() else None,
           "walled_m": int(np.sum(apart & (wall < edge)) * STEP_M)}

    def tlat(xz):                                           # (index, s, lateral towards the track, distance)
        i, s, lat, d = F.at(xz)
        return i, s, -garage_side * lat, d

    def clip(inner, outer, lim):
        """The point on inner->outer where the lateral towards the track reaches lim (outer if it never does)."""
        side_in = tlat(inner[[0, 2]])[2] > lim             # the inner point's side of lim (either way round)
        a, b = 0.0, 1.0
        for _ in range(40):
            m = (a + b) / 2
            p = inner + (outer - inner) * m
            if (tlat(p[[0, 2]])[2] > lim) == side_in:
                a = m
            else:
                b = m
        return inner + (outer - inner) * a

    doc = bxml.parse(next(r for r in res if r.name.endswith(".trackspacedata")).fragments[0].data())
    cache, stats = {}, {"main_clipped": 0, "pit_track_side_clipped": 0, "pit_garage_side_widened": 0}

    def fix(gate, kind):
        key = (kind, tuple(tuple(a) for a in gate.attrs))
        if key not in cache:
            p = {k: P3(gate.get(f"point{k}")) for k in (1, 2, 3, 4)}
            new = dict(p)
            for o, li in ((1, 2), (4, 3)):
                i, s, lat, d = tlat(p[o][[0, 2]])
                if not apart[i] or d > 40:
                    continue
                if kind == "main":
                    _, _, lat_in, _ = tlat(p[li][[0, 2]])
                    # Watkins Glen (lesson 36): any track-limit point beyond the boundary; Aragón's 0.5 m margin
                    # assumed a wall 4-5 m off the track, and Watkins Glen's stands on the track's edge (0.3-0.4 m)
                    if lat < bound[i] and lat_in > bound[i]:
                        new[o] = clip(p[li], p[o], bound[i])
                        stats["main_clipped"] += 1
                else:
                    ov = OVERLAP_M if wall[i] < edge[i] else OPEN_OVERLAP_M
                    # behind a wall the pit list ends OVERLAP_M past its face (lesson 36: EDGE_KEEP_M, meant for open
                    # ground, left a strip in neither list in front of a wall standing on the track's edge)
                    lim = min(bound[i] + ov, edge[i]) if wall[i] < edge[i] else min(bound[i] + ov, edge[i] - EDGE_KEEP_M)
                    if lat > lim:                                # the track's side
                        mid = (p[2] + p[3]) / 2
                        new[o] = clip(mid, p[o], lim)
                        if tlat(p[li][[0, 2]])[2] > lim - 0.25:
                            new[li] = clip(mid, p[li], lim - 0.25)
                        stats["pit_track_side_clipped"] += 1
                    elif lat < 0 and s_box[0] - BOX_PAD_M <= s <= s_box[1] + BOX_PAD_M and -lat < GARAGE_M:
                        mid = (p[2] + p[3]) / 2
                        u = (p[o] - mid) / np.linalg.norm(p[o] - mid)
                        k = (GARAGE_M + lat) / max(1e-6, -tlat((p[o] + u)[[0, 2]])[2] + lat)   # metres along u per lateral metre
                        new[o] = p[o] + u * k
                        stats["pit_garage_side_widened"] += 1
            cache[key] = {f"point{k}": fmt(v) for k, v in new.items()}
        for k, v in cache[key].items():
            gate.set(k, v)

    for vl in doc.root.elements("VolumeList"):
        for v in vl.elements():
            for g in v.find("Gates").elements():
                fix(g, vl.get("type"))

    # 0.48: the pit list again, a section square to pit_1 every PIT_STEP_M (Kyalami's 77 volumes, ~12 m; ours had 25,
    # ~41 m).  At the exit's left turn after the wall (s ~700) the inside edge of a 41 m volume was a chord across the
    # bend: a car turning there was on main-only ground ("as the car turned left it handed me control").  Each section's
    # reach is the fixed sections' (interpolated along s), the track's side set by the boundary rule at its own s; the
    # first and last sections (where the lane leaves and meets the track) are kept as they were.
    pvl = next(vl for vl in doc.root.elements("VolumeList") if vl.get("type") == "pit")
    vols = list(pvl.elements())
    assert len(pvl.children) == len(vols), "pit list holds more than volumes"
    secs = [v.find("Gates").elements()[0] for v in vols] + [vols[-1].find("Gates").elements()[1]]
    cs, cl_lat, cy = [], [], []
    for g in secs:
        p = {k: P3(g.get(f"point{k}")) for k in (1, 2, 3, 4)}
        cs.append(tlat(((p[2] + p[3]) / 2)[[0, 2]])[1])
        cl_lat.append([tlat(p[k][[0, 2]])[2] for k in (1, 2, 3, 4)])
        cy.append(p[1][1])
    cs, cl_lat, cy = np.array(cs), np.array(cl_lat), np.array(cy)
    # which end of a section is the track's side (lateral towards the track largest): point1 at Aragón (pits on the
    # left, sections laid from the track's side), point4 at Road America (pits on the right).  0.47 assumed point1:
    # here it moved the garages' end across the lane onto the wall, every volume a sliver (Road America lesson 22)
    TR = 0 if np.median(cl_lat[:, 0]) > np.median(cl_lat[:, 3]) else 3
    TI = 1 if TR == 0 else 2
    nk = max(2, int(round((cs[-1] - cs[0]) / PIT_STEP_M)))
    grid = np.linspace(cs[0], cs[-1], nk + 1)
    sm = np.cumsum(np.vstack([np.zeros((1, 2)), F.N]), axis=0)          # pit_1's normal, smoothed over +-NORMAL_SMOOTH_M
    h = int(NORMAL_SMOOTH_M / STEP_M)
    new_secs = []
    for k, s in enumerate(grid):
        if k == 0 or k == nk:
            new_secs.append(dict(secs[0].attrs if k == 0 else secs[-1].attrs))
            continue
        i = int(np.clip(np.searchsorted(F.ss, s), 0, len(F.ss) - 1))
        a, b = max(0, i - h), min(len(F.ss), i + h + 1)
        nrm = (sm[b] - sm[a]) / np.linalg.norm(sm[b] - sm[a])
        toward = -garage_side * nrm
        lat = [float(np.interp(s, cs, cl_lat[:, j])) for j in range(4)]
        if apart[i]:
            ov = OVERLAP_M if wall[i] < edge[i] else OPEN_OVERLAP_M
            # never onto the track's road; behind a wall, OVERLAP_M past its face (lesson 36)
            lat[TR] = min(bound[i] + ov, edge[i]) if wall[i] < edge[i] else min(bound[i] + ov, edge[i] - EDGE_KEEP_M)
            lat[TI] = min(lat[TI], lat[TR] - 0.25)
        y = float(np.interp(s, cs, cy))
        new_secs.append({f"point{j + 1}": fmt([*(F.P[i] + toward * lat[j])[:1], y, (F.P[i] + toward * lat[j])[1]])
                         for j in range(4)})
    # every side's points must move forward along the lane from one section to the next (no fan crossing)
    bad = 0
    for k in range(nk):
        for j in (1, 4):
            p0, p1 = (P3(new_secs[k + q][f"point{j}"])[[0, 2]] for q in (0, 1))
            i = tlat((p0 + p1) / 2)[0]
            bad += int(np.dot(p1 - p0, F.T[i]) <= 0)
    if bad:
        raise SystemExit(f"{bad} pit volume sides run backwards (sections crossing in a bend)")
    tmpl = vols[0]
    pvl.children = []
    for k in range(nk):
        v = copy.deepcopy(tmpl)
        v.set("id", str(k))
        for g, attrs in zip(v.find("Gates").elements(), (new_secs[k], new_secs[k + 1])):
            for key, val in attrs.items():
                g.set(key, val)
        pvl.children.append(v)
    pvl.set("numVolumes", str(nk))
    rep["pit_volumes"] = {"from": len(vols), "to": nk}
    tsr = next(r for r in res if r.name.endswith(".trackspacedata"))
    raw = tsr.fragments[0].data()
    enc = bxml.encode_stream if bxml.is_stream_bxml(raw) else bxml.encode_table
    res[by[tsr.name]] = Resource.like(tsr.name, tsr, [enc(doc)])
    rep.update(stats)

    # the safety car: in the box row SC_AFTER_BOX_M past the last box, facing along the lane
    scr = next(r for r in res if r.name.endswith(f"/{CODE}-safety_car.layer"))
    p = Pkg.parse(scr.fragments[0].data())
    for it in get_path(p.root, "instances").items:
        if not get_path(it, "name").text().endswith("VehiclePlacement_safetycar"):
            continue
        M = np.array(get_path(it, "overrides.WorldObject.transform").as_floats()).reshape(4, 4)
        i0, s0, lat0, _ = F.at(M[3, [0, 2]])
        i1 = int(np.searchsorted(F.ss, s_box[1] + SC_AFTER_BOX_M))
        xz = F.P[i1] + F.N[i1] * box_lat
        b10 = max(objs.items(), key=lambda kv: box.get(kv[0], (0, -1))[1])[1]  # the last box's height
        a0 = np.arctan2(F.T[i0][0], F.T[i0][1])
        a1 = np.arctan2(F.T[i1][0], F.T[i1][1])
        da = a1 - a0                                     # yaw by the lane's turn between the two places
        R = np.array([[np.cos(da), 0, -np.sin(da)], [0, 1, 0], [np.sin(da), 0, np.cos(da)]])
        M2 = M.copy()
        M2[:3, :3] = M[:3, :3] @ R
        M2[3, :3] = [xz[0], b10[3, 1], xz[1]]
        f_old = M[2, [0, 2]] / np.linalg.norm(M[2, [0, 2]])
        f_new = M2[2, [0, 2]] / np.linalg.norm(M2[2, [0, 2]])
        ok = abs(np.dot(f_new, F.T[i1]) - np.dot(f_old, F.T[i0])) < 0.02
        if not ok:                                      # the other sense of the yaw
            R = R.T
            M2[:3, :3] = M[:3, :3] @ R
        set_path(it, "overrides.WorldObject.transform", Val.mat4([float(x) for x in M2.reshape(-1)]))
        rep["safety_car"] = {"from": {"s": round(s0, 1), "lat": round(float(lat0 * garage_side), 2)},
                             "to": {"s": round(float(F.ss[i1]), 1), "lat": round(abs(box_lat), 2)}}
    res[by[scr.name]] = Resource.like(scr.name, scr, [pkg_bytes_fresh(p)])

    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(pkg, out, ignore=shutil.ignore_patterns("*.erp"))
    e.write(out / f"{CODE}.erp")
    (out.parent / "pit_space.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
