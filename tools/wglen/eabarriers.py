"""EA's barriers on every collision wall the car can reach (step 4a, 0.31; Dubai lesson 38, the user 16 Nov: "everything
EA has").  Dubai's eabarriers.py, adapted (that file is never edited).

Dubai laid EA's pieces on the AC model's wall lines.  Here the lines are the collision's own walls (the hybrid OBJ:
Fenryr's walls and the trackgen walls the barriers stage keeps), so every wall a car can hit is drawn, and nothing
drawn is missing a wall (the audit's 201 rays of "ours in front of his", Dubai lesson 58's invisible walls).  Per
side, per metre of lap, the first wall out from the edge (within FIRST_M) is a line point; runs split at gaps.
On each line, Bahrain's own pieces as Bahrain lays them (4 m, local x along, +z to the track, origin on the front
face): tyre stacks (core_barr_physical_tyres_a_main_01) where LilSki (Road America) / Fenryr had tyre walls, impact barrier 1 m behind;
elsewhere the impact barrier (EA has no guardrail: Bahrain is concrete), and within FENCE_M of the edge a debris
fence behind it.  The pit wall: core_barr_pitwall_b_main_02 on the collision's pit wall, its lane face on it.
Pieces stand on the collision's ground.  Into a new barriers_static layer (Bahrain's prototype), loaded by the common
world; Bahrain's model files bundled.  His walls, guardrails, fences and tyre walls leave the import
(build_scenery.sh EA_BARRIERS=1).

    python kmt_run.py eabarriers <pkg> <gamedata> <TRN> <hybrid collision OBJ> <fn_aragon> <out pkg>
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

from egoformats.erp import Erp, Resource
from egoformats.track import CODE
from egoformats.trn import TrackCollision, WALL_MATERIALS
from egoformats.trnquery import Ground
from kuwaitpkg import trackside as TS
from kuwaitpkg.assemble import pkg_bytes_fresh
from kuwaitpkg.pkgfmt import Pkg, Val, get_path
from kuwaitpkg.stockbundle import bundle

SEG_M, FENCE_M, DEBRIS_BACK_M, TYRE_BACK_M = 4.0, 20.0, 0.5, 1.0
FIRST_M, GAP_M, MIN_LINE_M, STEP_M = 60.0, 3.0, 6.0, 1.0
GATE_MAX_M, GATE_SETBACK_M, GATE_BAND_M, GATE_OVERLAP_M = 50.0, 5.0, 1.5, 8.0   # WG lesson 41 (_gates)
# 0.49: a wall this far inside the track's edge (gamedata width) still counts.  Along the pit straight the track-side
# wall stands 0.4-0.6 m inside it (lap s 0-218); at -0.5 m it dropped out from lap s 69 and the barrier and debris
# fence were drawn on Fenryr's pit wall behind it, the fence 0.45 m into the pit lane, the wall the cars hit undrawn
# for 142 m (wallextent.py).  At 1.0 m only that stretch changes on the whole lap.
ON_ROAD_M = 1.0
B2 = TS.B2
T = f"eaid://environment_package/tracks/{CODE}/wep/"
LAYER = "barriers_static"
IMPACT, DEBRIS, PITWALL, TYRES = ("core_barr_impact_a_main_01", "core_barr_debris_b_main_01",
                                  "core_barr_pitwall_b_main_02", "core_barr_physical_tyres_a_main_01")
# WG lesson 42: EA ends every run with its end pieces, measured on Bahrain's barriers_static (108 impact runs, 70 debris
# runs): (model, offset along the piece's own x from the first main's origin / from the last main's origin), same rotation.
CAPS = {IMPACT: (("core_barr_impact_a_left_02", -1.741), ("core_barr_impact_a_right_02", 4.0)),
        DEBRIS: (("core_barr_debris_b_left_01", -3.974), ("core_barr_debris_b_right_01", 3.949))}
TYRE_MATS = {"TIRES", "TIRES.ORANGE", "WALLTIRES", "TIREWALL"}   # LilSki's tyre walls (lilski_watkins_glen.kn5: TIRES, TIREWALL at Watkins Glen)


def proto(layer_file, model, template="RenderModel"):
    p = Pkg.parse((B2 / layer_file).read_bytes())
    for it in get_path(p.root, "instances").items:
        if getattr(get_path(it, "template"), "value", None) == template and model in str(TS.to_jsonable(it)):
            return it
    raise KeyError(model)


def frames(line, front, ground, back=0.0):
    """4 m pieces along a polyline (game x, z): row-vector transforms; front(p) -> unit xz towards the track."""
    P = np.asarray(line, float)
    cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    L = cum[-1]
    if L < 2.0:
        return []
    out = []
    for a in [min(k * SEG_M, max(L - SEG_M, 0.0)) for k in range(max(1, int(np.ceil(L / SEG_M))))]:
        b = min(a + SEG_M, L)
        p0 = np.array([np.interp(a, cum, P[:, 0]), np.interp(a, cum, P[:, 1])])
        p1 = np.array([np.interp(b, cum, P[:, 0]), np.interp(b, cum, P[:, 1])])
        x = p1 - p0
        if np.linalg.norm(x) < 1e-3:
            continue
        seg = float(np.linalg.norm(x))
        x /= seg
        z = np.array([-x[1], x[0]])
        if np.dot(z, front(0.5 * (p0 + p1))) < 0:
            p0, x, z = p1, -x, -z
        o = p0 - z * back
        # 1.0.6 (lesson 40): each piece is pitched to the ground between its two ends, so neighbours meet at one height.
        # Level pieces at their middle's height stepped 10-20 cm at every joint on the hills (a staircase of rails).
        y0, y1 = ground(o, z), ground(o + x * seg, z)
        if y0 is None or y1 is None:
            y = ground(o + x * seg * 0.5, z)
            if y is None:
                continue
            y0 = y1 = y
        X = np.array([x[0], (y1 - y0) / seg, x[1]])
        X /= np.linalg.norm(X)
        Z = np.array([z[0], 0.0, z[1]])
        Y = np.cross(Z, X)
        if Y[1] < 0:
            Y = -Y
        M = np.eye(4)
        M[0, :3], M[1, :3], M[2, :3], M[3, :3] = X, Y, Z, [o[0], y0, o[1]]
        out.append(M)
    return out


def wall_lines(obj, C, N, WL, WR, S):
    """First wall out from the edge, per side, per metre of lap: polylines in game (x, z) with their side."""
    from terraingen.objload import load_obj
    W = [p for p in load_obj(obj) if p.obj == "COL_Wall"][0]
    Tw = W.v[W.f]
    # sample along every wall triangle's lowest edge (the foot of the wall)
    pts = []
    for t in Tw:
        lo = t[np.argsort(t[:, 1])[:2]][:, [0, 2]]
        n = max(2, int(np.linalg.norm(lo[1] - lo[0]) / 0.5) + 1)
        pts.append(lo[0] + (lo[1] - lo[0]) * np.linspace(0, 1, n)[:, None])
    Q = np.concatenate(pts)
    kd = cKDTree(C)
    _, i = kd.query(Q)
    lat = ((Q - C[i]) * N[i]).sum(1)
    edge = np.where(lat > 0, lat - WL[i], -lat - WR[i])
    keep = (edge > -ON_ROAD_M) & (edge < FIRST_M)
    Q, i, lat, edge = Q[keep], i[keep], lat[keep], edge[keep]
    lines = []
    for side in (1, -1):
        m = np.sign(lat) == side
        best = {}
        for q, ii, e in zip(Q[m], i[m], edge[m]):
            key = int(S[ii] // STEP_M)
            if key not in best or e < best[key][1]:
                best[key] = (q, e)
        keys = sorted(best)
        run = []
        for k in keys:
            if run and (k - run[-1][0] > GAP_M / STEP_M or np.linalg.norm(best[k][0] - run[-1][1]) > GAP_M + STEP_M):
                if len(run) * STEP_M >= MIN_LINE_M:
                    lines.append((side, np.array([r[1] for r in run])))
                run = []
            run.append((k, best[k][0]))
        if len(run) * STEP_M >= MIN_LINE_M:
            lines.append((side, np.array([r[1] for r in run])))
    return _gates(lines, Q, i, lat, edge, S)


def _gates(lines, Q, i, lat, edge, S):
    """WG lesson 41: a set-back wall seen through a gap in the near wall overlaps the gap's ends, as a marshal gate.

    Per metre the first wall out is drawn, so where the near wall has a gap (a crossing, an access opening) only the
    gap's slice of the wall behind it was drawn: a lone 10-40 m fence standing in the grass (high_04500).  The wall
    behind is real collision and runs on behind the near wall; draw GATE_OVERLAP_M more of it past each end of the gap,
    from its own foot points, so the opening is closed by a staggered fence that overlaps the near one, as at a real
    circuit's marshal gate."""
    out = []
    by_side = {1: [], -1: []}
    for k, (side, line) in enumerate(lines):
        by_side[side].append(k)
    ext = set()
    for side, ks in by_side.items():
        info = []
        for k in ks:
            line = lines[k][1]
            _, j = cKDTree(Q).query(line)
            info.append((float(np.median(edge[j])), np.linalg.norm(np.diff(line, axis=0), axis=1).sum(),
                         float(S[i[j]].min()), float(S[i[j]].max())))
        for n, k in enumerate(ks):
            e, ln, s0, s1 = info[n]
            if ln > GATE_MAX_M or n == 0 or n == len(ks) - 1:
                continue
            if e - max(info[n - 1][0], info[n + 1][0]) < GATE_SETBACK_M:
                continue
            line = lines[k][1]
            sd = np.sign(lat) == side
            ends = []
            for end, nxt, lo, hi in ((line[0], line[1], s0 - 3 * GATE_OVERLAP_M, s0 + 1), (line[-1], line[-2], s1 - 1, s1 + 3 * GATE_OVERLAP_M)):
                # walk on along the wall's own foot points, away from the run, one STEP_M at a time
                m = sd & (S[i] >= lo) & (S[i] <= hi)
                P = Q[m]
                walk, cur, prev = [], end, nxt
                for _ in range(int(GATE_OVERLAP_M / STEP_M) + 2):
                    if not len(P):
                        break
                    d = np.linalg.norm(P - cur, axis=1)
                    ahead = ((P - cur) @ (cur - prev)) > 0
                    c = np.where(ahead & (d > 0.5 * STEP_M) & (d < GATE_BAND_M + STEP_M))[0]
                    if not len(c):
                        break
                    q = P[c[np.argmin(np.abs(d[c] - STEP_M))]]
                    walk.append(q)
                    prev, cur = cur, q
                    if sum(np.linalg.norm(np.diff(np.array([end] + walk), axis=0), axis=1)) >= GATE_OVERLAP_M:
                        break
                ends.append(walk)
            if ends[0] or ends[1]:
                lines[k] = (side, np.array(ends[0][::-1] + list(line) + ends[1]))
                ext.add(k)
    print(f"eabarriers: {len(ext)} set-back gate walls extended {GATE_OVERLAP_M:.0f} m past their gaps", file=sys.stderr)
    return lines


def pit_line(obj, lane):
    """The collision pit wall's lane face, ordered along the lane."""
    from terraingen.objload import load_obj
    W = [p for p in load_obj(obj) if p.obj == "COL_PitWall"]
    if not W:
        return None
    V = W[0].v[W[0].f].reshape(-1, 3)[:, [0, 2]]
    kd = cKDTree(lane)
    d, j = kd.query(V)
    face = {}
    for v, dd, jj in zip(V, d, j):
        if jj not in face or dd < face[jj][0]:
            face[jj] = (dd, v)
    return np.array([face[k][1] for k in sorted(face)])


def main(pkg, gd, trn, obj, fn, out):
    pkg, gd, out = Path(pkg), Path(gd), Path(out)
    cl = list(csv.DictReader(open(gd / "centerline.csv")))
    C = np.array([[float(r["x"]), -float(r["y"])] for r in cl])
    N = np.array([[float(r["nx"]), -float(r["ny"])] for r in cl])
    WL = np.array([float(r["width_left_m"]) for r in cl]); WR = np.array([float(r["width_right_m"]) for r in cl])
    S = np.array([float(r["s_m"]) for r in cl])
    TC = cKDTree(C)
    tc = TrackCollision.parse(Path(trn).read_bytes())
    P, ids, _ = tc.all_triangles()
    G = Ground(P[~np.isin(ids, list(WALL_MATERIALS))])

    def front(xz):
        _, i = TC.query(xz)
        v = C[i] - xz
        return v / max(np.linalg.norm(v), 1e-9)

    def ground(xz, z):
        for d in (0.0, 0.5, 1.0, 2.0, 3.0):                     # just in front of the wall, towards the track
            q = xz + z * d
            h = np.asarray(G.hits(float(q[0]), float(q[1]))[0], float)
            if len(h):
                return float(h.max())
        return None

    def edge_dist(xz):
        _, i = TC.query(xz)
        lat = float(np.dot(xz - C[i], N[i]))
        return abs(lat) - (WL[i] if lat > 0 else WR[i])

    from acformats import kn5
    tyre = []
    for f in ("lilski_watkins_glen.kn5",):
        k = kn5.read(str(Path(fn) / f), load_textures=False)
        for n, M in k.world_meshes():
            if n.verts is not None and k.materials[n.material].name in TYRE_MATS:
                tyre.append((np.c_[n.verts["pos"].astype(float), np.ones(len(n.verts))] @ M)[:, [0, 2]])
    TT = cKDTree(np.vstack(tyre))
    protos = {IMPACT: proto("bahrain_common__bahrain-barriers_static.layer.temp0.bin", IMPACT),
              DEBRIS: proto("bahrain_common__bahrain-barriers_static.layer.temp0.bin", DEBRIS),
              PITWALL: proto("bahrain_common__bahrain-barriers_static.layer.temp0.bin", PITWALL),
              TYRES: proto("bahrain_common__bahrain-barriers_dynamic.layer.temp0.bin", TYRES)}
    for left, right in CAPS.values():
        for m, _ in (left, right):
            protos[m] = proto("bahrain_common__bahrain-barriers_static.layer.temp0.bin", m)
    items, rep = [], {"lines": 0, "tyre_lines": 0, "length_m": 0, "pieces": {}}

    def add(model, Ms, tag):
        for M in Ms:
            items.append(TS.place(protos[model], LAYER, f"ea_{tag}_{len(items):05d}", M))
            rep["pieces"][model] = rep["pieces"].get(model, 0) + 1

    lines = wall_lines(obj, C, N, WL, WR, S)
    ENDS = cKDTree(np.array([l[e] for _, l in lines for e in (0, -1)]))

    def capped(model, line, Ms, tag):
        """The run's pieces and EA's end piece at each open end (an end within GAP_M + 1 of another run's is a joint)."""
        add(model, Ms, tag)
        if model not in CAPS or not Ms:
            return
        for end, M in ((line[0], Ms[0]), (line[-1], Ms[-1])):
            if len(ENDS.query_ball_point(end, GAP_M + 1.0)) > 1:
                continue
            o, X = M[3, :3], M[0, :3]
            near_origin = np.linalg.norm(o[[0, 2]] - end) < np.linalg.norm((o + X * SEG_M)[[0, 2]] - end)
            cap, off = CAPS[model][0] if near_origin else CAPS[model][1]
            Mc = M.copy()
            Mc[3, :3] = o + X * off
            add(cap, [Mc], tag + "_end")

    for side, line in lines:
        rep["lines"] += 1
        rep["length_m"] += int(np.linalg.norm(np.diff(line, axis=0), axis=1).sum())
        d, _ = TT.query(line)
        if (d < 2.5).mean() > 0.5:
            rep["tyre_lines"] += 1
            add(TYRES, frames(line, front, ground), "tyres")
            capped(IMPACT, line, frames(line, front, ground, back=TYRE_BACK_M), "impact")
        else:
            capped(IMPACT, line, frames(line, front, ground), "impact")
            if np.mean([edge_dist(p) < FENCE_M for p in line]) > 0.5:
                capped(DEBRIS, line, frames(line, front, ground, back=DEBRIS_BACK_M), "debris")
    lane_rows = list(csv.DictReader(open(gd / "pit_lane.csv")))
    lane = np.array([[float(r["x"]), -float(r["y"])] for r in lane_rows])
    pl = pit_line(obj, lane)
    if pl is not None and len(pl) > 2:
        LT = cKDTree(lane)

        def to_lane(xz):
            _, i = LT.query(xz)
            v = lane[i] - xz
            return v / max(np.linalg.norm(v), 1e-9)
        add(PITWALL, frames(pl, to_lane, ground), "pitwall")
    # the layer: Bahrain's barriers_static as the prototype, our items, loaded by the common world
    e = Erp.read(pkg / f"{CODE}.erp")
    res = list(e.resources)
    p = Pkg.parse((B2 / "bahrain_common__bahrain-barriers_static.layer.temp0.bin").read_bytes())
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
    res, st = bundle(res, [new])
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(pkg, out, ignore=shutil.ignore_patterns("*.erp"))
    e.resources = res
    e.write(out / f"{CODE}.erp")
    rep["stock"] = st
    (out.parent / "eabarriers.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep))


if __name__ == "__main__":
    main(*sys.argv[1:])
