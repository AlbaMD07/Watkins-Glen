"""Lesson 46's check on a built package: EA's grandstands where LilSki's stood, their people on them, nothing buried.

Per placed bah_building_grandstand_l (trackside_buildings$grandstand_NN): its lap distance and side, its front's
distance from the centreline against his stand's front (tracks/watkins_glen/trackside.json), the ground under its
footprint (spread; how far the ground stands above the model's base at the front edge, where the first rows are),
the barrier line and the road near its footprint, drawn objects inside it.  Per seated member of the grandstands' zones (ids 1,100,000+):
height above the ground under it (a member below 0.5 m is buried, KMT H102: 0 members measured is "not measured").
Fails on a skipped site, a stand more than PUSH_M behind his front, a member buried, the barrier line, a drawn object or the
road inside a footprint.

    python kmt_run.py stands_check <pkg dir> <gamedata dir> <collision trn> <terrain erp> <trackside.json> <out.json>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

import shapely
from shapely.geometry import Polygon

from egoformats.erp import Erp
from egoformats.track import CODE
from kuwaitpkg import trackside as T
from kuwaitpkg.pkgfmt import Pkg, get_path
from kuwaitpkg.stockbundle import _POOL, Pool

sys.path.insert(0, str(Path(__file__).resolve().parent))
import his_stands  # noqa: E402

ZID_LO, ZID_HI = 1100000, 1200000
BURIED_M = 0.5
BARRIER_CLEAR_M = 1.0    # his_stands.WALL_CLEAR_M (1.5) less the barrier pieces' spacing slack


def main(pkg, gd, trn, terrain, cfg, out):
    import os
    os.environ.setdefault("ARAGON_TERRAIN_ERP", str(terrain))
    e = Erp.read(Path(pkg) / f"{CODE}.erp")
    W = T.World([], Path(gd), Path(trn), Path(terrain))
    if _POOL[0] is None:
        _POOL[0] = Pool()
    sites = json.loads(Path(cfg).read_text())["grandstands"]
    stands, zones, crowd = [], [], None
    for r in e.resources:
        if r.name.endswith("trackside_buildings.layer"):
            for it in get_path(Pkg.parse(r.fragments[0].data()).root, "instances").items:
                nm = get_path(it, "name").value
                if "grandstand_" in nm:
                    M = np.array(get_path(it, "overrides.WorldObject.transform").as_floats()).reshape(4, 4)
                    model = get_path(it, "overrides.Model.model").value
                    stands.append((nm, M, model))
        elif r.name.endswith("grandstand-crowd.layer"):
            for it in get_path(Pkg.parse(r.fragments[0].data()).root, "instances").items:
                zid = get_path(it, "overrides.CrowdZone.id")
                if zid is not None and ZID_LO <= zid.as_int() < ZID_HI:
                    c = np.array(get_path(it, "overrides.WorldObject.transform").as_floats()).reshape(4, 4)[3, :3]
                    zones.append((zid.as_int(), c))
        elif r.name == T.OUR_CROWD:
            crowd = {get_path(z, "id").as_int(): z for z in get_path(Pkg.parse(r.fragments[0].data()).root, "zones").items}
    rep = {"sites": len(sites), "placed": len(stands), "stands": [], "members": 0, "buried": 0, "problems": []}
    if len(stands) < len(sites):
        rep["problems"].append(f"{len(sites) - len(stands)} of {len(sites)} sites skipped (no free ground near his stand)")
    for k, (nm, M, model) in enumerate(stands):
        lo, hi = T.model_bounds(model)
        site = sites[int(nm.rsplit("_", 1)[1])]
        xs, zs = np.linspace(lo[0], hi[0], 15), np.linspace(lo[2], hi[2], 35)
        G = np.array([[x, lo[1], z, 1.0] for x in xs for z in zs]) @ M
        g = np.array([his_stands.ground_at(W, p[0], p[2])[0] or np.nan for p in G])
        base = float(G[0, 1])
        if his_stands.MODELS[site["model"]]["face"] == "+x":
            front = G[np.isclose(np.repeat(xs, len(zs)), xs[-1])]
        else:
            front = G[np.isclose(np.tile(zs, len(xs)), zs[-1])]
        gf = np.array([his_stands.ground_at(W, p[0], p[2])[0] or np.nan for p in front])
        fp = np.array([hi[0], 0, 0, 1.0]) if his_stands.MODELS[site["model"]]["face"] == "+x" else np.array([0, 0, hi[2], 1.0])
        s, lat, _ = W.route.project((fp @ M)[:3])
        road = float(np.min([abs(W.route.project(p[:3])[1]) - W.width(W.route.project(p[:3])[0], 1 if W.route.project(p[:3])[1] > 0 else -1)
                             for p in G[::7]]))
        st = {"name": nm, "label": site["label"], "s": round(float(s), 1), "side": site["side"],
              "model": site["model"], "front_m": round(abs(float(lat)), 1), "planned_front_m": site["offset"],
              "off_plan_m": round(abs(float(lat)) - site["offset"], 2),
              "ground_spread_m": round(float(np.nanmax(g) - np.nanmin(g)), 2),
              "ground_over_base_front_m": round(float(np.nanmax(gf) - base), 2),
              "nearest_road_edge_m": round(road, 1)}
        rep["stands"].append(st)
        if abs(st["off_plan_m"]) > 0.5:
            rep["problems"].append(f"{nm}: front {st['off_plan_m']} m off its planned line")
        if road < 2.0:
            rep["problems"].append(f"{nm}: the road within {road:.1f} m of its footprint")
    # every drawn object of every other layer: none inside a stand's footprint (an EA barrier on a wall line, a tree, a
    # post, a marshal post).  Markers nobody sees (audio, vfx, lights, cameras, markup) may stand in it.
    unseen = ("audio_", "vfx", "lights", "camera", "trackmarkup", "-ai.layer", "lightprobes", "route_overrides", "track_data",
              "timeofday", "post_process", "fog", "compass", "straight_mode", "cutscene", "dynamic_racing_line", "skydome",
              "animations", "terrain.layer", "grandstand-crowd", "trackside_buildings", "safety_car",
              "grandstand_dressing")    # the stand's own kit (EA's fan flags and rail banners), placed with it
    polys = [Polygon(st["footprint"]).buffer(-0.3) for st in sites]
    inside, barriers = {}, []
    for r in e.resources:
        if not r.name.endswith(".layer") or any(u in r.name for u in unseen):
            continue
        try:
            items = get_path(Pkg.parse(r.fragments[0].data()).root, "instances").items
        except Exception:
            continue
        for it in items:
            t = get_path(it, "overrides.WorldObject.transform")
            if t is None:
                continue
            x, _, z = np.array(t.as_floats()).reshape(4, 4)[3, :3]
            if r.name.endswith("barriers_static.layer"):
                barriers.append((x, z))
            for k, pg in enumerate(polys):
                if shapely.contains_xy(pg, x, z):
                    lay = r.name.split("-")[-1].replace(".layer", "")
                    inside.setdefault(sites[k]["label"], []).append(f"{lay}: {get_path(it, 'name').value.split('$')[-1]}")
    rep["objects_inside"] = {k: sorted(v)[:12] + ([f"... {len(v)} in all"] if len(v) > 12 else []) for k, v in inside.items()}
    for k, v in inside.items():
        rep["problems"].append(f"{k}: {len(v)} drawn objects inside its footprint")
    # the barrier line (collision walls with EA barriers on them) stays BARRIER_CLEAR_M outside every footprint; the
    # reach edge's back ribbons (no barrier on them, behind the first barrier) are counted, not failed
    bw = his_stands.barrier_walls(W.wall_xz, np.array(barriers)) if barriers else np.zeros((0, 2))
    if not barriers:
        rep["problems"].append("no barriers measured (not measured is not a pass)")
    for st, site in zip(rep["stands"], [sites[int(s["name"].rsplit("_", 1)[1])] for s in rep["stands"]]):
        pg = Polygon(site["footprint"])
        st["barrier_walls_inside"] = int(shapely.contains_xy(pg.buffer(BARRIER_CLEAR_M), bw[:, 0], bw[:, 1]).sum())
        st["back_ribbons_inside"] = int(shapely.contains_xy(pg.buffer(-1.0), *W.wall_xz.T).sum()) - \
            int(shapely.contains_xy(pg.buffer(-1.0), bw[:, 0], bw[:, 1]).sum())
        if st["barrier_walls_inside"]:
            rep["problems"].append(f"{st['name']} ({st['label']}): the barrier line within {BARRIER_CLEAR_M} m of its footprint")
    heights = []
    for zid, c in zones:
        for m in get_path(crowd[zid], "members").items:
            p = c + np.array(get_path(m, "position").as_floats()[:3])
            gnd = his_stands.ground_at(W, p[0], p[2])[0]
            if gnd is not None:
                heights.append(p[1] - gnd)
    h = np.array(heights)
    rep["members"] = int(len(h))
    rep["buried"] = int((h < BURIED_M).sum()) if len(h) else 0
    rep["member_height_m_p0_p5_p50"] = [round(float(np.percentile(h, q)), 2) for q in (0, 5, 50)] if len(h) else None
    if not len(h):
        rep["problems"].append("no grandstand members measured (not measured is not a pass)")
    elif rep["buried"]:
        rep["problems"].append(f"{rep['buried']} members less than {BURIED_M} m above the ground")
    rep["result"] = "PASS" if not rep["problems"] else "FAIL"
    Path(out).write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))
    return 0 if rep["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
