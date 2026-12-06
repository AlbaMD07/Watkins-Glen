"""kuwaitpkg.collision.run on a hybrid collision OBJ (as tools/wglen/build_all.sh's collision stage).

    . tools/wglen/env.sh && cd vendor/kuwait-f1-mod/tools/package && \
        $PY <repo>/tools/wglen/scenery/build_collision.py <obj> <out dir> <gamedata> <aispline xml>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kmt_run  # noqa: E402

kmt_run.install()
from kuwaitpkg import collision  # noqa: E402
import os  # noqa: E402
import numpy as np  # noqa: E402

if os.environ.get("ARAGON_TEST_MAX_CELLS"):        # road_quick.sh only: see the checks past the cap; never in a build
    collision.MAX_CELLS = int(os.environ["ARAGON_TEST_MAX_CELLS"])

PASSES = 1
if os.environ.get("ARAGON_GRIP_POLY"):
    # Step 2 (0.29; Dubai lesson 72): the run-off is drawn in Fenryr's own shapes (runoff_fenryr.py, trackgen's traced
    # run-off) but the collision keeps the procedural run's proven geometry (traced geometry: 1,578-1,761 cells, the
    # game reads ~1,024).  Only the grip follows the drawing: every off-road ground triangle (run-off asphalt DDT+,
    # sand / gravel HDG+, grass GRS+) centred in one of his surfaces takes that surface's grip.  Road, kerbs, pit and
    # walls are never relabelled; geometry, decimation and seams are unchanged.
    import numpy as np
    import shapely
    from shapely.geometry import shape
    GRIP = {"paint_green": "DDT+", "paint_red": "DDT+", "paved": "DDT+", "gravel": "HDG+", "grass": "GRS+"}
    OFFROAD = ("DDT+", "HDG+", "GRS+")
    _fc = json.load(open(os.environ["ARAGON_GRIP_POLY"]))["features"]
    _by = {}
    for f in _fc:
        if f["properties"]["surface"] in GRIP:
            _by.setdefault(f["properties"]["surface"], []).append(shape(f["geometry"]))
    _polys = {c: shapely.union_all(g) for c, g in _by.items()}
    # 0.43: the kerbs are drawn mirrored (runoff_drawn.yaml) while the collision keeps the procedural kerbs; where his
    # drawing has grass or gravel at the edge, the outside kerbs stood over soft grip (lint surface.drawn: 5.3 % of the
    # drawn kerb sand / grass, limit 2 %).  His grass and gravel give way within KERB_FIRM_M of a drawn kerb (the
    # run-off triangles are up to ~8 m): the procedural run-off asphalt (DDT+) stays under it.
    KERB_FIRM_M = 4.0
    _dobj = Path(os.environ.get("ARAGON_DRAWN_OBJ", str(Path(__file__).resolve().parents[3] / "work/wg_v1_drawn/Watkins Glen_visual.obj")))
    if _dobj.exists():
        _V, _F, _cur = [], [], None
        for _ln in open(_dobj):
            if _ln.startswith("v "):
                _V.append([float(t) for t in _ln.split()[1:4]])
            elif _ln.startswith("o "):
                _cur = _ln.split()[1]
            elif _ln.startswith("f ") and _cur == "Kerbs":
                _F.append([int(t.split("/")[0]) - 1 for t in _ln.split()[1:4]])
        if _F:
            _KT = np.array(_V)[np.array(_F)][:, :, [0, 2]] * [1, -1]          # game (x, z) -> trackgen map (x, y)
            _kfoot = shapely.union_all(shapely.polygons(_KT)).buffer(KERB_FIRM_M)
            for _c in ("grass", "gravel"):
                if _c in _polys:
                    _polys[_c] = _polys[_c].difference(_kfoot)
    AGREE_M, HSTEP = 0.25, 1.0
    EXCL_M, PASSES = 3.0, 4
    _EXCL = {"pts": None, "kd": None}
    _H = {}

    def _his_height(xz):
        """Top of LilSki's physics ground (ROAD, OUT, GRASS, SAND, ...) under each point, on a 1 m lattice."""
        if "H" not in _H:
            import re
            from acformats import kn5
            ac = re.compile(r"^\d+(ROAD|OAD|CURB|GRASS|SAND|OUT|PITS|CLASSIC|PADDOCK)", re.I)   # Watkins Glen: phy.kn5 keys, any case (lesson 2)
            k = kn5.read(os.environ.get("ARAGON_FN", str(Path(__file__).resolve().parents[3] / "third_party_private/wg_ac")) + "/phy.kn5", load_textures=False)
            T = np.concatenate([n.verts["pos"].astype(float)[n.indices.reshape(-1, 3)] for n, _ in k.world_meshes()
                                if n.verts is not None and ac.match(n.name)])
            sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "visual"))
            import ground_ac
            ground_ac.STEP = HSTEP
            lo = T.reshape(-1, 3).min(0) - 2
            hi = T.reshape(-1, 3).max(0) + 2
            nx, nz = int((hi[0] - lo[0]) / HSTEP) + 1, int((hi[2] - lo[2]) / HSTEP) + 1
            _H.update(H=ground_ac.top_raster(T, lo[0], lo[2], nx, nz), lo=lo, n=(nx, nz))
        H, lo, (nx, nz) = _H["H"], _H["lo"], _H["n"]
        i = np.round((xz[:, 0] - lo[0]) / HSTEP).astype(int)
        j = np.round((xz[:, 1] - lo[2]) / HSTEP).astype(int)
        ok = (i >= 0) & (i < nx) & (j >= 0) & (j < nz)
        out = np.full(len(xz), np.nan)
        out[ok] = H[i[ok], j[ok]]
        return np.where(np.isfinite(out), out, np.nan)
    _gather = collision.gather

    def gather(*args, **kw):
        P, ids, rep = _gather(*args, **kw)
        c = P[:, :, [0, 2]].mean(1) * [1, -1]                  # game (x, z) -> trackgen map (x, y)
        ids = ids.copy()
        off = np.isin(ids, OFFROAD)
        hc = _his_height(P[:, :, [0, 2]].mean(1))           # the centre on his ground (all three corners: 10.8 % of his
        agrees = np.isfinite(hc) & (np.abs(P[:, :, 1].mean(1) - hc) <= AGREE_M)   # paving drove as sand; the step passes catch the edges)
        done = np.zeros(len(ids), bool)
        moved = {}
        for cl in ("paint_green", "paint_red", "paved", "gravel", "grass"):   # runoff_fenryr's priority
            if cl not in _polys:
                continue
            k = off & ~done & shapely.contains_xy(_polys[cl], c[:, 0], c[:, 1])
            if _EXCL["pts"] is not None:
                d, _ = _EXCL["kd"].query(c * [1, -1])            # back to game (x, z)
                rad = np.linalg.norm(P[:, :, [0, 2]] - P[:, :, [0, 2]].mean(1, keepdims=True), axis=2).max(1)
                k &= d > EXCL_M + rad                            # a triangle (apron: up to 31 m) that reaches the step
            if GRIP[cl] == "DDT+":
                # 0.29c: asphalt grip only where the collision stands on his ground (within AGREE_M of his physics
                # ground's top).  0.29 promoted all of it, and where the procedural ground is not his (a band of
                # another part of the lap: s 3044 L climbs to +8 m where his is a flat service road at +0.6) its slopes
                # became asphalt (collision.steps FAIL); 0.29b promoted only the band: 24 % of his drawn paving drove
                # as sand (surface.drawn FAIL).
                k &= agrees
            elif GRIP[cl] == "HDG+":
                k &= agrees | (ids == "HDG+")
            moved[cl] = {"faces": int(k.sum()), "changed": int((ids[k] != GRIP[cl]).sum())}
            ids[k] = GRIP[cl]
            done |= k
        rep["grip_poly"] = {"surface": "mixed", "faces": int(done.sum()), "kept": int(done.sum()), "classes": moved}
        return P, ids, rep
    collision.gather = gather

obj, out, gd, xml = (Path(a) for a in sys.argv[1:5])


def grip_steps(trn: Path) -> np.ndarray:
    """Lint's own step probe (collision.steps) on this TRN with the last package's track space: the game (x, z) of
    every sample on a step > 0.15 m that is not in the pit lane."""
    from kuwaitpkg import lint
    data = trn.read_bytes()
    lint.Ctx.trn = property(lambda self: data)
    cx = lint.Ctx(Path(os.environ["ARAGON_GRIP_PKG"]), gd, 2.0)
    g = lint._ground_scan(cx)
    meta, y, ins, sid = g["meta"], g["y"], g["inside"], g["sid"]
    pts = []
    for k in range(1, len(y)):
        if meta[k - 1][0] != meta[k][0] or not (ins[k] and ins[k - 1]) or np.isnan(y[k]) or np.isnan(y[k - 1]):
            continue
        if sid[k] not in lint.DRIVE_SIDS or sid[k - 1] not in lint.DRIVE_SIDS or abs(y[k] - y[k - 1]) <= lint.STEP_M:
            continue
        if bool(cx.near_pit(g["pts"][k][None], lint.PIT_CLEAR_M)[0]):
            continue
        pts += [g["pts"][k - 1], g["pts"][k]]
    return np.array(pts).reshape(-1, 2)


grip_rep = []
for it in range(PASSES if os.environ.get("ARAGON_GRIP_POLY") and os.environ.get("ARAGON_GRIP_PKG") else 1):
    try:
        r = collision.run(obj, out, gamedata=gd, aispline_xml=xml, code="watkins")
    except ValueError as e:
        print("FAILED:", e)
        raise SystemExit(1)
    if not (os.environ.get("ARAGON_GRIP_POLY") and os.environ.get("ARAGON_GRIP_PKG")):
        break
    # 0.29c: where his grip still meets a step (the builder's decimation moves the apron's borders: Dubai lesson 72's
    # slot; keeping them fixed costs 1,191 cells), that grip is left as 0.28's within EXCL_M and the TRN rebuilt
    new = grip_steps(out / "watkins_terrain.trn")
    grip_rep.append(len(new) // 2)
    if not len(new):
        break
    from scipy.spatial import cKDTree
    allp = new if _EXCL["pts"] is None else np.concatenate([_EXCL["pts"], new])
    _EXCL.update(pts=allp, kd=cKDTree(allp))
print(json.dumps({"grip_step_passes": grip_rep}))
rep, chk = r["report"], r["check"]
print(json.dumps({"cells": rep["cells"], "triangles": rep["triangles"], "surfaces": rep["surfaces"],
                  "walls": {k: v for k, v in rep["objects"].items() if v["surface"] == "SCON"},
                  "check": {k: chk.get(k) for k in ("gates", "gates_without_collision", "track_holes", "pit_lane_holes",
                                                    "height_steps_over_25cm", "spots_with_ground", "spots_without_ground",
                                                    "wall_triangles", "defa_triangles", "wall_triangles_in_source")}},
                 indent=1))
