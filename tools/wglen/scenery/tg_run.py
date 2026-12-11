"""Run a KMT terraingen module (terraingen build, terraingen.acexport) for Aragón's AC scenery import.

    . tools/wglen/env.sh && cd vendor/kuwait-f1-mod/tools/terraingen && \
        $PY <repo>/tools/wglen/scenery/tg_run.py <module> [args...]

The Kuwait toolchain is a pinned submodule and is not edited; two runtime adjustments are made instead:

  * egoformats.track.CFG["objects"]["tower_xz"]: acprops reads KMT's pit-tower polygon at import (its H74
    RESTYLE of `kmtsquares`, a KMT material Fenryr's files do not have).  Aragón's track.json has no
    objects, so the import failed with KeyError.  An empty polygon far outside the grid is set (nothing is
    restyled).  ARAGON_TOWER_XZ (json) overrides it.
  * acformats.kn5.read: acprops and acexport read RAW vertex positions (KMT's kn5 have identity node
    matrices).  Fenryr's aragon.kn5 does too, but others.kn5 (the vehicles, cranes, tents: 130 of 141 mesh
    nodes) and gp.kn5 (the AC_POBJECT cones) place each mesh with its node matrix: read raw they all
    stand at the origin.  Every mesh is baked to its world matrix (positions, normals; winding flipped if
    a matrix mirrors, none does in Fenryr's files) and the node matrices set to identity, so world == raw.
    Identity nodes (all of aragon.kn5) are untouched, byte for byte.
"""
from __future__ import annotations

import json
import os
import runpy
import sys

import numpy as np


def _bake(k):
    from acformats import kn5 as K
    stats = {"baked": 0, "mirrored": 0}
    for node, m in list(k.world_meshes()):
        if node.verts is None or np.allclose(m, np.eye(4), atol=1e-7):
            continue
        v = node.verts.copy()
        p = v["pos"].astype(np.float64)
        v["pos"] = (np.c_[p, np.ones(len(p))] @ m)[:, :3]
        R = m[:3, :3]
        nrm = v["normal"].astype(np.float64) @ np.linalg.inv(R).T
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
        v["normal"] = nrm
        if "tangent" in (v.dtype.names or ()):
            t = v["tangent"].astype(np.float64) @ R
            t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
            v["tangent"] = t
        if np.linalg.det(R) < 0:
            node.indices = node.indices.reshape(-1, 3)[:, ::-1].reshape(-1).copy()
            stats["mirrored"] += 1
        node.verts = v
        stats["baked"] += 1
    for n in k.iter_nodes():
        if n.cls == 1 and n.matrix is not None:
            n.matrix = np.eye(4)
    return stats


# Printed boards on Fenryr's start gantry and signs are layered within millimetres of a parallel face (another
# board, or the frame they hang on): in the game they flicker (scenery REPORT open item 3; checks.py board_fight:
# start 1,541, signs 316 triangles).  Not the digiflag poles: tiny parts packed together, not prints (moved, they
# chain-pushed each other up to 0.3 m).  Each such piece of a board (a connected component of its mesh) is moved
# forward along its normal until it stands BOARD_GAP_M in front of the face it overlapped; back-to-back faces move
# apart.  Shapes are kept (whole components translate); where the two layers belong to one piece (a sign's face
# and its backing plate), only the front face's corners move.  0.24.
BOARD_GAP_M = float(os.environ.get("ARAGON_BOARD_GAP_M", "0.05"))
BOARD_FIGHT_M = 0.04
BOARD_PASSES = 6
BOARD_MATS = __import__("re").compile(r"(?i)^(signs|sponsors?|digiflag(?!_pole)\w*|screen\w*|dist\w*|marquez|start|podium|"
                                      r"mi_ara_bridgestripes_01|tower_gsm)$")


def _components(faces, nv):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    f = faces.reshape(-1, 3)
    r = np.r_[f[:, 0], f[:, 1], f[:, 2]]
    c = np.r_[f[:, 1], f[:, 2], f[:, 0]]
    _, lab = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(nv, nv)), directed=False)
    return lab


def _separate_boards(k):
    from scipy.spatial import cKDTree
    nodes = [n for n, _ in k.world_meshes() if n.verts is not None and len(n.indices)]
    names = {id(n): k.materials[n.material].name for n in nodes}
    allT, owner = [], []
    for i, n in enumerate(nodes):
        T = n.verts["pos"].astype(np.float64)[n.indices.reshape(-1, 3)]
        allT.append(T)
        owner.append(np.full(len(T), i))
    if not allT:
        return {"moved_components": 0}
    O = np.concatenate(allT)
    own = np.concatenate(owner)
    # pieces (node, connected component) for every triangle, and their areas (the coplanar tie-break)
    piece, base = [], 0
    for n in nodes:
        lab_ = _components(n.indices, len(n.verts))
        piece.append(lab_[n.indices.reshape(-1, 3)[:, 0]] + base)
        base += int(lab_.max()) + 1
    piece = np.concatenate(piece)
    on = np.cross(O[:, 1] - O[:, 0], O[:, 2] - O[:, 0])
    a = np.linalg.norm(on, axis=1)
    up = (a > 1e-8) & (np.abs(on[:, 1]) < 0.5 * np.maximum(a, 1e-12))
    on = on / np.maximum(a, 1e-12)[:, None]
    piece_area = np.bincount(piece, weights=a / 2, minlength=int(piece.max()) + 1)
    oc = O.mean(1)
    orad = np.linalg.norm(O - oc[:, None], axis=2).max(1)
    uidx = np.nonzero(up)[0]
    tree = cKDTree(oc[uidx])
    rmax = min(float(orad[uidx].max()), 30.0) if len(uidx) else 0.0
    moved = 0
    for i, n in enumerate(nodes):
        if not BOARD_MATS.match(names[id(n)]):
            continue
        idx_n = np.nonzero(own == i)[0]
        lab = _components(n.indices, len(n.verts))
        tri_lab = lab[n.indices.reshape(-1, 3)[:, 0]]
        push, vpush = {}, []
        for t, j in enumerate(idx_n):
            if a[j] <= 1e-8:
                continue
            cand = uidx[np.array(tree.query_ball_point(oc[j], rmax), int)]
            cand = cand[(cand != j) & (np.linalg.norm(oc[cand] - oc[j], axis=1) <= orad[cand] + 0.05)]
            if not len(cand):
                continue
            dot = (on[cand] * on[j]).sum(1)
            cand, dot = cand[np.abs(dot) > 0.995], dot[np.abs(dot) > 0.995]
            d = ((oc[j] - O[cand, 0]) * on[cand]).sum(1)
            other_piece = piece[cand] != piece[j]
            ok = (np.abs(d) < BOARD_FIGHT_M) & ((np.abs(d) > 1e-4) | (dot < 0) | other_piece)   # one plane: other pieces
            cand, dot, d = cand[ok], dot[ok], d[ok]
            if not len(cand):
                continue
            p = oc[j][None] - d[:, None] * on[cand]
            v0, v1, v2 = O[cand, 1] - O[cand, 0], O[cand, 2] - O[cand, 0], p - O[cand, 0]
            d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
            d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
            den = np.maximum(d00 * d11 - d01 * d01, 1e-12)
            u, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
            ins = (u >= -0.02) & (w >= -0.02) & (u + w <= 1.02)
            if not ins.any():
                continue
            # distance of this face in front of the other along its OWN normal (same facing: >0 = in front;
            # back to back: the gap behind it); same-facing faces behind another board are left to that board
            sep = d[ins] * np.sign(dot[ins])
            same = dot[ins] > 0
            behind_board = same & (sep <= 0) & np.array([bool(BOARD_MATS.match(names[id(nodes[own[c]])]))
                                                         for c in cand[ins]])
            need = np.where(behind_board, 0.0, BOARD_GAP_M - np.where(same, sep, np.abs(sep)))
            # same plane, same facing, another piece: the smaller piece (a display, a print) comes forward
            flat = same & (np.abs(sep) <= 1e-4)
            if flat.any():
                need = np.where(flat, np.where(piece_area[piece[j]] < piece_area[piece[cand[ins]]], BOARD_GAP_M, 0.0), need)
            if need.max() <= 0:
                continue
            oc_ = cand[ins]
            same_piece = (own[oc_] == i) & (tri_lab[np.clip(oc_ - idx_n[0], 0, len(tri_lab) - 1)] == tri_lab[t])
            if (need[same_piece] > 0).any():           # layered inside one piece: move this face's corners only
                vpush.append((n.indices.reshape(-1, 3)[t], on[j], float(need[same_piece].max())))
            if (need[~same_piece] > 0).any():
                c = tri_lab[t]
                push[c] = max(push.get(c, 0.0), float(need[~same_piece].max()))
        if vpush:
            v = n.verts.copy()
            P = v["pos"].astype(np.float64)
            best = {}
            for tri, nrm, dist in vpush:
                for q in tri:
                    if dist > best.get(int(q), (0, None))[0]:
                        best[int(q)] = (dist, nrm)
            for q, (dist, nrm) in best.items():
                P[q] += nrm * dist
            v["pos"] = P
            n.verts = v
            moved += len(vpush)
        if push:
            v = n.verts.copy()
            P = v["pos"].astype(np.float64)
            F = n.indices.reshape(-1, 3)
            for c, dist in push.items():
                tri = F[tri_lab == c]
                nn = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]]).sum(0)
                nn /= max(np.linalg.norm(nn), 1e-12)
                P[lab == c] += nn * dist
                moved += 1
            v["pos"] = P
            n.verts = v
    return {"moved_components": moved}


# Fenryr's own ground (0.25).  It was left out (--ac-exclude) so trackgen's would replace it, but trackgen draws
# only the road, kerbs, run-off and pit; beyond them terraingen lays only its filler (a flat 128 m grid just under
# our lowest surface).  His hills, embankments and cuttings went with it, and everything on them (trees, buildings,
# stairs, fences, the antenna) stood in the air at his heights; his rock faces stood alone as cliffs (the user's
# 0.24 photos).  His ground is kept now, except where our drawn ground lies (centroid over trackgen's visual OBJ,
# barriers and signs aside), and sunk HIS_GROUND_SINK_M so ours wins where an edge triangle overlaps.  Over our
# Terrain_Apron (triangles up to 31 m: its corners follow his hills after ground_ac, its faces cut under his crests,
# 135 trees 1.5-2.6 m up) his is kept too, sunk HIS_OVER_APRON_SINK_M: ours shows wherever it is that high, his
# where his crests rise above it.
# Road America: LilSki's visible ground, land.kn5 (LAND1 the infield strips, GRASSInside / GRASSOutside / GRASSTALL* his
# unique 1.2 km colour maps, OUTERLAND the 22 km far plane; SANDTRAP is drawn by trackgen and left out)
HIS_GROUND = {"GRASS", "LAND1", "LAND2", "asphaltlight", "concrete"}   # Watkins Glen: land.kn5 (VLARGE, his far plane, is excluded)
HIS_GROUND_FILE = "land.kn5"
HIS_GROUND_SINK_M = float(os.environ.get("ARAGON_HIS_GROUND_SINK_M", "0.05"))
HIS_OVER_APRON_SINK_M = float(os.environ.get("ARAGON_HIS_OVER_APRON_SINK_M", "0.2"))
OUR_FOOT_CELL_M = 0.5
_FOOT = {}


def _mask(T):
    m = np.zeros(_FOOT["shape"], bool)
    lo = _FOOT["lo"]
    e = np.linalg.norm(T - np.roll(T, 1, axis=1), axis=2).max(1)
    n = np.clip(np.ceil(e / (OUR_FOOT_CELL_M * 0.5)), 1, 2000).astype(int)
    for k in np.unique(n):                          # dense barycentric samples, as ground_ac's raster
        sel = T[n == k]
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
        w = (i + j) <= k
        W = np.stack([1 - i[w] / k - j[w] / k, i[w] / k, j[w] / k], 1)
        step = max(1, 2_000_000 // len(W))
        for c in range(0, len(sel), step):
            Q = np.einsum("sk,tkd->tsd", W, sel[c:c + step]).reshape(-1, 2)
            ij = np.floor((Q - lo) / OUR_FOOT_CELL_M).astype(int)
            m[ij[:, 0], ij[:, 1]] = True
    return m


def _our_footprint():
    """(drawn ground but the apron, the apron, lo): masks at OUR_FOOT_CELL_M."""
    if "m" not in _FOOT:
        from terraingen.objload import load_obj
        parts = [p for p in load_obj(os.environ["ARAGON_OBJ"])
                 if p.obj not in ("Barrier_Wall", "Barrier_Fence", "Signs_Regulation")]
        allT = np.concatenate([p.v[p.f] for p in parts])[:, :, [0, 2]]
        _FOOT["lo"] = allT.reshape(-1, 2).min(0) - 2
        _FOOT["shape"] = tuple(np.ceil((allT.reshape(-1, 2).max(0) + 2 - _FOOT["lo"]) / OUR_FOOT_CELL_M).astype(int) + 1)
        # 0.42: the grass band (Runoff_Grass) is filler like the apron: his ground is never cut for it (it is clipped under his)
        _FOOT["m"] = _mask(np.concatenate([p.v[p.f] for p in parts if p.obj not in ("Terrain_Apron", "Runoff_Grass")])[:, :, [0, 2]])
        ap = [p.v[p.f] for p in parts if p.obj == "Terrain_Apron"]
        _FOOT["apron"] = _mask(np.concatenate(ap)[:, :, [0, 2]]) if ap else np.zeros(_FOOT["shape"], bool)
    return _FOOT["m"], _FOOT["apron"], _FOOT["lo"]


def _over(mask, lo, xz):
    ij = np.floor((xz - lo) / OUR_FOOT_CELL_M).astype(int)
    ok = (ij >= 0).all(1) & (ij < np.array(mask.shape)).all(1)
    out = np.zeros(len(xz), bool)
    out[ok] = mask[ij[ok, 0], ij[ok, 1]]
    return out


def _cut_his_ground(k):
    st = {"kept": 0, "cut": 0, "over_apron_vertices": 0}
    if "ARAGON_OBJ" not in os.environ:
        return st
    m, apron, lo = _our_footprint()
    for node, _ in k.world_meshes():
        if node.verts is None or k.materials[node.material].name not in HIS_GROUND:
            continue
        f = node.indices.reshape(-1, 3)
        p = node.verts["pos"].astype(np.float64)
        over = _over(m, lo, p[f].mean(1)[:, [0, 2]])
        node.indices = f[~over].reshape(-1).astype(node.indices.dtype)
        va = _over(apron, lo, p[:, [0, 2]])
        v = node.verts.copy()
        v["pos"][:, 1] -= np.where(va, HIS_OVER_APRON_SINK_M, HIS_GROUND_SINK_M)
        node.verts = v
        st["kept"] += int((~over).sum())
        st["cut"] += int(over.sum())
        st["over_apron_vertices"] += int(va.sum())
    return st


# 0.33: Fenryr's opaque materials whose diffuse texture carries an alpha channel (an AC detail / gloss mask, not
# transparency: the kn5 material is neither alpha-blended nor alpha-tested).  EA's lt_ribbon shader takes the base
# map's alpha as opacity, so his gravel (`sand`, gravel_det_b.dds: 93 % of it under 128) and his concrete strips by the
# kerbs (`concrete_ext`, concrete.dds: alpha ~151) drew see-through in game; our apron under them hid it until 0.29c
# clipped it (the user's 0.32 photos: the ground by the kerbs and on a bank).  Their alpha is set to 255 (colour
# untouched); a texture any alpha-blended / alpha-tested material also uses is left alone.
OPAQUE_ALPHA_MIN = 250
OPAQUE_SALT = 3          # bump with any change to opaque_textures or _cut_his_ground's mask (the import's stage cache)


def opaque_textures(k) -> int:
    import io
    from PIL import Image
    alpha_use, opaque_use = set(), set()
    for m in k.materials:
        tn = (m.samplers.get("txDiffuse") or (0, None))[1]
        if tn:
            (alpha_use if (m.alpha_blend or m.alpha_tested) else opaque_use).add(tn)
    n = 0
    for t in k.textures:
        if t.name not in opaque_use or t.name in alpha_use or not t.data:
            continue
        try:
            im = Image.open(io.BytesIO(t.data))
            if "A" not in im.getbands():
                continue
            im = im.convert("RGBA")
            a = im.getchannel("A")
            if a.getextrema()[0] >= OPAQUE_ALPHA_MIN:
                continue
            im.putalpha(255)
            buf = io.BytesIO()
            im.save(buf, "PNG")
            t.data = buf.getvalue()
            n += 1
        except Exception:                                       # noqa: BLE001  (a texture Pillow can't read stays)
            continue
    return n


# 0.38 (the user, 17 Nov: "refer to Kyalami ... clean looking, no random shapes"; docs/reviews/KYALAMI_LOOK_COMPARE.md):
# Kyalami has one ground under everything.  Ours had two: his grass / rock (86 ha) as islands on 539 ha of KMT's pale
# Kuwait desert sand (kwt_outfield_sand_01, 205/192/157), the ragged pale shapes from the air.  The apron's EA terrain
# material keeps its shader, cbuffer and names (physics untouched); its four layers take his own ground's colour map
# (grass_ext's soil, 102/88/69, which repeats every 254 m in his mesh) at that period, EA's grass bump maps instead of
# sand ripples, and a neutral tint (the sand's 0.68 tint darkened it; never duller than his).
ONE_GROUND = os.environ.get("ARAGON_ONE_GROUND", "1") == "1"
HIS_SOIL = "eaid://environment_package/tracks/kuwaitc/terrain/textures/ac/aragon_t_ara_soil_01_d_dh.tif"
SOIL_REPEAT_M = 254.0
ONE_GROUND_SHORTS: tuple = ()          # Road America: no soil; Wisconsin green (below)
# 0.42: trackgen's grass (Runoff_Grass: the band beside the road, runoff_drawn.yaml) is drawn in EA's grass: all four
# layers = the Bahrain source's own grass layer (layer 1: core_grass_a_02, 87/81/46 against his grass_mult's 77/75/47),
# neutral tint, its own scale.  0.38-0.41 drew it in his soil (it was in ONE_GROUND_SHORTS): bare earth by the road
GRASS_SHORTS = ("kwt_infield_grass_01", "kwt_outfield_sand_01")   # Road America: the apron in EA's grass too


def _install_one_ground():
    import terraingen.build as B
    if getattr(B.make_materials, "_aragon_one_ground", False):
        return
    raw = B.make_materials

    def make_materials(stock, used):
        used = dict(used)
        for short in ONE_GROUND_SHORTS:
            if short not in used:
                continue
            src, patches, swaps = used[short][:3]
            m = stock.material(stock.material_eaid(src))
            patches = dict(patches)
            tset = {}
            for k in (1, 2, 3, 4):
                ws = float(m.get(f"me_layer{k}_wsm_scale") or 0.032)
                patches[f"me_layer{k}_tint"] = (1.0, 1.0, 1.0)
                patches[f"me_layer{k}_uscale"] = 1.0 / (SOIL_REPEAT_M * ws)
                patches[f"me_layer{k}_vscale"] = 1.0 / (SOIL_REPEAT_M * ws)
                tset[f"me_layer{k}_albedoMap"] = HIS_SOIL
                tset[f"me_layer{k}_normalMap"] = m.get("me_layer1_normalMap")     # EA's grass bumps
                tset[f"me_layer{k}_surfaceMap"] = m.get("me_layer1_surfaceMap")
            used[short] = (src, patches, {}, tset)
        for short in GRASS_SHORTS:
            if short not in used:
                continue
            src, patches, swaps = used[short][:3]
            m = stock.material(stock.material_eaid(src))
            patches = dict(patches)
            tset = {}
            for k in (1, 2, 3, 4):
                patches[f"me_layer{k}_tint"] = (1.0, 1.0, 1.0)
                for kind in ("uscale", "vscale"):
                    v = m.get(f"me_layer1_{kind}")
                    if v is not None:
                        patches[f"me_layer{k}_{kind}"] = float(v)
                for mp in ("albedo", "normal", "surface"):
                    tset[f"me_layer{k}_{mp}Map"] = m.get(f"me_layer1_{mp}Map")
            used[short] = (src, patches, {}, tset)
        return raw(stock, used)
    make_materials._aragon_one_ground = True
    B.make_materials = make_materials


# 0.39: one ground in shape: the apron meets his ground at his height (tools/wglen/scenery/apron_meet.py)
APRON_MEET = os.environ.get("ARAGON_APRON_MEET", "1") == "1"


def _install_apron_meet():
    import terraingen.build as B
    if getattr(B.assemble, "_aragon_meet", False):
        return
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import apron_meet
    raw = B.assemble

    def assemble(materials, base, *a, **k):
        if any(s is not None and str(getattr(s, "material", "")).endswith(apron_meet.APRON) for _, s, _ in materials):
            rep = apron_meet.meet(materials, B._rasterise_max, B.vertex_normals, B.tangents)
            print(f"[tg_run] apron_meet: {json.dumps(rep)}", file=sys.stderr)
            out = os.environ.get("ARAGON_APRON_MEET_REPORT")
            if out:
                with open(out, "w") as fh:
                    json.dump(rep, fh, indent=1)
        return raw(materials, base, *a, **k)
    assemble._aragon_meet = True
    B.assemble = assemble


# Road America: AC-only nodes inside materials that stay: the camera-facing crowd cards (CAMERAFACING_*: AC turns them to
# the camera; static in the game they'd be flat boards; EA's crowd fills his bleachers: crowd_seats.py)
DROP_NODES = ("CAMERAFACING",)
# Watkins Glen: his barrier pieces share texture atlases with his buildings (TSO1: catchfence.big/.med/.small, barrierSAND,
# the flag stations; TSO2: cfence; TSO10: flagstationWRAP*; signs1: the brake markers bmarker*, EA's knock-over boards
# stand instead): with EA_BARRIERS (build_scenery.sh exports WG_DROP_BARRIER_NODES=1) they leave the import by node name
DROP_NODES_BARRIERS = ("catchfence", "barrierSAND", "cfence", "flagstation", "bmarker", "walltires", "tirewall", "armco",
                       "NParmco", "orange armco")
if os.environ.get("WG_DROP_BARRIER_NODES") == "1":
    DROP_NODES = DROP_NODES + DROP_NODES_BARRIERS


# Watkins Glen 1.0.2 (lesson 28): his two pedestrian underpasses, the Esses footbridge tunnel (s ~1,090) and the one at
# the Boot (VISLAND.002, s ~4,545), are tunnel shells under his road: their tops sit at road level and their floors 6 m
# below it.  Our ground is solid there (no tunnel cut), so the import's residual lift (acprops: our ground minus his,
# up to 2.5 m) raised them through our bank and road: grey lumps by the road and sheets across the asphalt in the 1.0.1
# drive (262 m2 over the road, up to 2.5 m above it).  A tunnel cannot stand in solid ground: both leave the import by
# exact node name (his land.kn5 has VISLAND.0xx nodes of its own: no prefix match).
DROP_EXACT = {"Esses Bridge", "VISLAND.002"}
TUNNEL_FILE = "lilski_watkins_glen.kn5"   # where both live


# 1.0.2 (lesson 33): his ground that bridged a dropped tunnel goes with it.  His light-asphalt edge strip (land.kn5
# VISLAND_SUB1, one node round the lap) crossed VISLAND.002's roof at road level; over the tunnel his ground below is the
# trench floor, so the residual lift raised the strip into 4.4 m arches either side of the road (80 triangles, s 4,530-
# 4,560, both sides; nothing at the Esses).  Every HIS_GROUND triangle whose centroid lies in a dropped tunnel's plan
# footprint (the node's convex hull in x, z) is cut: a clean crosswise break, our green ground under it.
_TUNNELS = {}


def _tunnel_footprints(raw_read):
    if "p" not in _TUNNELS:
        from pathlib import Path
        from shapely.geometry import MultiPoint
        fn = Path(os.environ.get("ARAGON_FN", Path(__file__).resolve().parents[3] / "third_party_private/wg_ac"))
        k = raw_read(str(fn / TUNNEL_FILE), load_textures=False)
        polys = []
        for node, M in k.world_meshes():
            if node.verts is not None and node.name in DROP_EXACT:
                p = node.verts["pos"].astype(np.float64)
                p = (np.c_[p, np.ones(len(p))] @ np.asarray(M, dtype=np.float64).reshape(4, 4))[:, :3]
                polys.append(MultiPoint(p[:, [0, 2]]).convex_hull)
        _TUNNELS["p"] = polys
    return _TUNNELS["p"]


def _cut_over_tunnels(k, raw_read) -> int:
    import shapely
    polys, n = _tunnel_footprints(raw_read), 0
    for node, _ in k.world_meshes():
        if node.verts is None or not len(node.indices) or k.materials[node.material].name not in HIS_GROUND:
            continue
        f = node.indices.reshape(-1, 3)
        c = node.verts["pos"].astype(np.float64)[f].mean(1)
        over = np.zeros(len(f), bool)
        for poly in polys:
            over |= shapely.contains_xy(poly, c[:, 0], c[:, 2])
        if over.any():
            node.indices = f[~over].reshape(-1).astype(node.indices.dtype)
            n += int(over.sum())
    return n


def _his_stands_salt() -> int:
    """Lesson 46: the stands' drop changes the import; the stage cache's key must know it (1.0.8's first build reused
    1.0.7's import with his stands in: the salt carried DROP_EXACT's length, not this list)."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    import his_stands
    if not his_stands.enabled():
        return 0
    import hashlib                                # the footprints decide the clutter cut: a new plan re-imports
    fp = json.dumps([st["footprint"] for st in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "..", "..", "..", "tracks", "watkins_glen", "trackside.json")))["grandstands"]])
    return 1 + len(his_stands.DROP) + 1000 * (int(hashlib.sha256(fp.encode()).hexdigest()[:6], 16) % 997)


def _drop_nodes(k) -> int:
    n = 0
    for node, _ in k.world_meshes():
        if node.verts is not None and (node.name.startswith(DROP_NODES) or node.name in DROP_EXACT) and len(node.indices):
            node.indices = node.indices[:0]
            n += 1
    return n


def install():
    from egoformats.track import CFG
    CFG.setdefault("objects", {})
    CFG["objects"].setdefault("tower_xz", json.loads(os.environ.get(
        "ARAGON_TOWER_XZ", "[[5000, 5000], [5001, 5000], [5001, 5001]]")))
    from acformats import kn5 as K
    if getattr(K.read, "_aragon_baked", False):
        return
    raw_read = K.read

    def read(path, load_textures=True, load_mesh=True):
        k = raw_read(path, load_textures=load_textures, load_mesh=load_mesh)
        if load_textures and getattr(k, "textures", None):
            n = opaque_textures(k)
            if n:
                print(f"[tg_run] {os.path.basename(str(path))}: {n} opaque materials' textures made fully opaque", file=sys.stderr)
        if load_mesh:
            dropped = _drop_nodes(k)
            if os.path.basename(str(path)) == "lilski_watkins_glen.kn5":      # lesson 46: EA's stands in his stands' places
                sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
                import his_stands
                if his_stands.enabled():
                    print(f"[tg_run] {os.path.basename(str(path))}: {his_stands.drop(k)} stand nodes left out "
                          f"(his 9 stands and what hangs on them; EA's grandstands stand there: lesson 46)", file=sys.stderr)
            if os.path.basename(str(path)) in ("lilski_watkins_glen.kn5", "veh.kn5", "endurance.kn5"):
                sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
                import his_stands
                if his_stands.enabled():
                    c = his_stands.cut_clutter(k, os.path.basename(str(path)), his_stands.site_polys())
                    print(f"[tg_run] {os.path.basename(str(path))}: {c} triangles of his tents, cars, bins and poles "
                          f"inside EA's grandstands' footprints left out (lesson 46)", file=sys.stderr)
            if dropped:
                print(f"[tg_run] {os.path.basename(str(path))}: {dropped} AC-only nodes left out ({DROP_NODES})", file=sys.stderr)
            st = _bake(k)
            if os.path.basename(str(path)) == HIS_GROUND_FILE:
                g = _cut_his_ground(k)
                if g["kept"] or g["cut"]:
                    print(f"[tg_run] {HIS_GROUND_FILE}: his ground kept {g['kept']} triangles ({g['over_apron_vertices']} "
                          f"vertices over our apron), {g['cut']} cut where ours is drawn", file=sys.stderr)
                t = _cut_over_tunnels(k, raw_read)
                print(f"[tg_run] {HIS_GROUND_FILE}: {t} triangles of his ground over the dropped tunnels cut (lesson 33)",
                      file=sys.stderr)
            if BOARD_GAP_M > 0:
                bs = {"moved_components": 0}
                for _ in range(BOARD_PASSES):          # a moved piece can carry its backing along: repeat
                    m = _separate_boards(k)["moved_components"]
                    bs["moved_components"] += m
                    if not m:
                        break
                if bs["moved_components"]:
                    print(f"[tg_run] {os.path.basename(str(path))}: {bs['moved_components']} board pieces moved "
                          f"clear of the face they overlapped", file=sys.stderr)
            if st["baked"]:
                print(f"[tg_run] {os.path.basename(str(path))}: {st['baked']} mesh nodes baked to world "
                      f"({st['mirrored']} mirrored)", file=sys.stderr)
        return k
    read._aragon_baked = True
    K.read = read
    if os.environ.get("ARAGON_KEEPOUT", "1") != "0":
        _install_keepout()
    if ONE_GROUND:
        _install_one_ground()
    if APRON_MEET:
        _install_apron_meet()
    _install_roof()


# --ac-keepout (terraingen.keepout.Keepout) drops every imported triangle with a corner over our road or
# within the pit lane's half-width of its AI line.  Two things KMT's scenery did not have:
#  * overhead structures: Fenryr's start gantry (start, galvanized) and the footbridges span the track;
#    over the road they were cut out of the air (28,686 galvanized + 1,480 gantry triangles).  A triangle
#    whose lowest corner stands OVERHEAD_M or more above our ground is kept.
#  * Aragón's pit AI line is the fast lane next to the pit wall (docs/PLAN.md §11): its symmetric half-width
#    (pit_lane.csv width_m / 2) reaches over the pit wall, and the start booth, the pit wall itself
#    (concwall) and its fence were dropped.  The pit lane is instead the drawn Pit_Surface of our OBJ
#    (rasterised at PIT_CELL_M; signed distance to it).
OVERHEAD_M = float(os.environ.get("ARAGON_OVERHEAD_M", "5.0"))
PIT_CELL_M = 0.25
# Fenryr's pit wall (concwall, the start booth) stands up to 0.2 m on the drawn pit lane's track-side edge and his
# garage facade 1.1 m on its garage-side edge (Pit_Surface runs to 13.8 m from the pit AI line, the doors stand
# at 12.7-13.4 m): the outer PIT_EDGE_M of the drawn pit lane does not count as pit lane.
PIT_EDGE_M = float(os.environ.get("ARAGON_PIT_EDGE_M", "1.5"))
WALL_KEEP_M = float(os.environ.get("ARAGON_WALL_KEEP_M", "0"))   # Road America: his pit wall leaves the import (EA_BARRIERS)   # Fenryr's pit wall footprint, dilated: kept
PIT_WALL_MATS = {"pitwall"}            # Watkins Glen: his pit wall 01WALL.001 (material pitwall)
PIT_WALL_FILE = "lilski_watkins_glen.kn5"
# 0.37: Fenryr's podium balcony (the floor MI_ara_paddock_wall_01, its front lip MI_ara_paddock_podium, its glass railing
# MI_ara_paddock_fences) overhangs the pit apron 3.3 m up, under OVERHEAD_M: the keep-out dropped its outer half (876 +
# 28 + 6 triangles), so the game's floor ended 1.75 m in front of the podium and the drivers stepped off it in the
# champagne spray (the user's 0.36 drive).  KMT measured the celebration using 4.5 m in front (podiumbase CUT_Z); his
# balcony runs to his railing at 3.75 m and his lip to 3.97 m.  Kept: a triangle with every corner inside the balcony's
# box about the podium (BALCONY_F along its front, BALCONY_A across, all corners at or above BALCONY_Y).  Nothing else.
PODIUM_XZ, PODIUM_FRONT = (1e6, 1e6), (1.0, 0.0)    # Road America: no balcony podium (Aragón's deck kept nothing here)
BALCONY_F, BALCONY_A, BALCONY_Y = (-2.0, 4.1), 8.5, 17.0
KEEPOUT_SALT = 7 * 10**18 + 1000 + int(OVERHEAD_M * 10) + 100000 * int(PIT_EDGE_M * 10) + 10**10 * int(round(WALL_KEEP_M * 10)) + 10**8 * int(round(BOARD_GAP_M * 100))    # acprops' stage-cache salt: a changed keepout re-imports


def _install_keepout():
    from pathlib import Path
    from scipy.ndimage import distance_transform_edt
    import terraingen.keepout as KO
    import terraingen.acprops as AP
    from egoformats.trn import TrackCollision, WALL_MATERIALS
    from egoformats.trnquery import Ground
    from terraingen.objload import load_obj
    AP.ACPROPS_SALT = AP.ACPROPS_SALT * 100000 + KEEPOUT_SALT + 10**19 * len(DROP_EXACT) + 10**21 * 33 + 10**12 * int(round((HIS_OVER_APRON_SINK_M + 1) * 100)) + 10**16 * OPAQUE_SALT + 10**23 * _his_stands_salt()  # 0.29b: the apron sink re-imports; 0.33: opaque textures
    obj = Path(os.environ["ARAGON_OBJ"])
    trn = Path(os.environ["ARAGON_TRN"])
    Base = KO.Keepout

    class AragonKeepout(Base):
        def __init__(self, gamedata):
            super().__init__(gamedata)
            T = np.concatenate([p.v[p.f] for p in load_obj(obj, {"Pit_Surface"})])
            lo = T.reshape(-1, 3)[:, [0, 2]].min(0) - 20
            hi = T.reshape(-1, 3)[:, [0, 2]].max(0) + 20
            shape = tuple(np.ceil((hi - lo) / PIT_CELL_M).astype(int) + 1)
            from matplotlib.path import Path as MP
            m = np.zeros(shape, bool)
            for t in T[:, :, [0, 2]]:
                a, b = np.floor((t.min(0) - lo) / PIT_CELL_M).astype(int), np.ceil((t.max(0) - lo) / PIT_CELL_M).astype(int)
                ii, jj = np.meshgrid(np.arange(a[0], b[0] + 1), np.arange(a[1], b[1] + 1), indexing="ij")
                q = np.column_stack([ii.ravel(), jj.ravel()]) * PIT_CELL_M + lo
                ok = MP(t).contains_points(q, radius=1e-6) | MP(t[::-1]).contains_points(q, radius=1e-6)
                m[ii.ravel()[ok], jj.ravel()[ok]] = True
            self.pit_lo, self.pit_shape = lo, shape
            self.pit_sd = (distance_transform_edt(~m) - distance_transform_edt(m)) * PIT_CELL_M
            tc = TrackCollision.parse(trn.read_bytes())
            P, ids, _ = tc.all_triangles()
            self.ground = Ground(P[~np.isin(ids, list(WALL_MATERIALS))])
            # Fenryr's pit wall footprint (0.24): it stands up to 0.5 m over our road's edge (his asphalt runs
            # under it), so the keep-out dropped it, its fence and the steel on it.  Our collision wall now
            # follows it (pit_wall_follow_ac.py), so what stands on its footprint (+ WALL_KEEP_M) is kept.
            self.wall_lo, self.wall_mask = None, None
            fn = Path(os.environ.get("ARAGON_FN", Path(__file__).resolve().parents[3] / "third_party_private/wg_ac"))
            if (fn / PIT_WALL_FILE).exists() and WALL_KEEP_M > 0:
                from acformats import kn5 as K
                from scipy.ndimage import binary_dilation
                k = K.read(str(fn / PIT_WALL_FILE), load_textures=False)
                W = [n.verts["pos"].astype(float)[n.indices.reshape(-1, 3)] for n, _ in k.world_meshes()
                     if n.verts is not None and k.materials[n.material].name in PIT_WALL_MATS]
                if W:
                    W = np.concatenate(W)
                    wl = W.reshape(-1, 3)[:, [0, 2]].min(0) - 5
                    wh = W.reshape(-1, 3)[:, [0, 2]].max(0) + 5
                    shp = tuple(np.ceil((wh - wl) / PIT_CELL_M).astype(int) + 1)
                    wm = np.zeros(shp, bool)
                    for t in W[:, :, [0, 2]]:              # dense samples over each triangle
                        e = max(np.linalg.norm(t[1] - t[0]), np.linalg.norm(t[2] - t[0]), 1e-3)
                        kk = int(np.ceil(e / (PIT_CELL_M * 0.5)))
                        i, j = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1), indexing="ij")
                        m = (i + j) <= kk
                        q = t[0] + np.outer(i[m] / kk, t[1] - t[0]) + np.outer(j[m] / kk, t[2] - t[0])
                        ij = np.floor((q - wl) / PIT_CELL_M).astype(int)
                        wm[ij[:, 0], ij[:, 1]] = True
                    r = int(np.ceil(WALL_KEEP_M / PIT_CELL_M))
                    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
                    self.wall_lo, self.wall_mask = wl, binary_dilation(wm, xx * xx + yy * yy <= r * r)

        def on_pit_wall(self, P):
            if self.wall_mask is None:
                return np.zeros(len(P), bool)
            ij = np.floor((P[:, :, [0, 2]] - self.wall_lo) / PIT_CELL_M).astype(int)
            ok = (ij >= 0).all(2) & (ij < np.array(self.wall_mask.shape)).all(2)
            hit = np.zeros(ij.shape[:2], bool)
            hit[ok] = self.wall_mask[ij[ok][:, 0], ij[ok][:, 1]]
            return hit.all(1)

        def on_podium_balcony(self, P):
            Fv = np.array(PODIUM_FRONT, float); Fv /= np.linalg.norm(Fv)
            Av = np.array([-Fv[1], Fv[0]])
            d = P[:, :, [0, 2]] - np.array(PODIUM_XZ)
            f, a = d @ Fv, d @ Av
            inb = (f >= BALCONY_F[0]) & (f <= BALCONY_F[1]) & (np.abs(a) <= BALCONY_A) & (P[:, :, 1] >= BALCONY_Y)
            return inb.all(1)

        def clearance(self, xz):
            xz = np.atleast_2d(xz)
            _, i = self.tc.query(xz)
            lat = ((xz - self.c[i]) * self.n[i]).sum(1)
            c = np.abs(lat) - np.where(lat >= 0, self.wr[i], self.wl[i])
            ij = np.floor((xz - self.pit_lo) / PIT_CELL_M).astype(int)
            ok = (ij >= 0).all(1) & (ij < np.array(self.pit_shape)).all(1)
            pc = np.full(len(xz), 1e3)
            pc[ok] = self.pit_sd[ij[ok, 0], ij[ok, 1]] + PIT_EDGE_M
            return np.minimum(c, pc)

        def keep_triangles(self, P, margin=0.3):
            ok = super().keep_triangles(P, margin)
            ok |= self.on_pit_wall(P)
            ok |= self.on_podium_balcony(P)
            if (~ok).any():
                k = np.where(~ok)[0]
                for t in k:
                    lowest = P[t, :, 1].min()
                    c = P[t].mean(0)
                    h, _ = self.ground.hits(float(c[0]), float(c[2]))
                    h = np.asarray(h, float)
                    h = h[h < lowest + 0.5]
                    if len(h) and lowest - h.max() >= OVERHEAD_M:
                        ok[t] = True
            return ok

    KO.Keepout = AragonKeepout


# Watkins Glen 1.0.2 (lesson 30): a roof over EA's garage row.  LilSki's paddock behind the pit boxes is open ground
# (fences, Victory Lane, motorhomes): no building stands where EA's twelve garage modules go, so nothing covers them.
# Their ceilings (3.55 m over the box frame) face down only: from above, from the TV cameras and the hill behind, the
# row read as twelve open black boxes (the user's 1.0.1 look, D).  One continuous flat roof over the row, flush on the
# modules (top 3.92 m: the highest module part is 3.87 m), x +-7.5 m per garage (EA's 15 m pitch, joints averaged),
# z -14.8 to -2.95 m (the modules' depth), a 0.45 m fascia on every outer edge; KMT's plain roof grey (H74 RESTYLE,
# 198/201/204).  Added after the import in the final game frame (no lift field: it is not his), from the same garage
# frames f1garages places the modules with (WG_ROOF_BOXES: garage_boxes.json).
ROOF_BOXES = os.environ.get("WG_ROOF_BOXES", "")
ROOF_X, ROOF_Z, ROOF_TOP, ROOF_FASCIA = 7.5, (-14.8, -2.95), 3.92, 0.45
ROOF_RGB = (198, 201, 204)


def roof_mesh(frames):
    """(P, F, N) of the roof: frames = the garages' 4x4 row-vector transforms (x along the row, y up, z to the lane)."""
    Ms = [np.asarray(f, float).reshape(4, 4) for f in frames]
    org = np.array([M[3, :3] for M in Ms])
    ax = Ms[0][0, :3]
    order = np.argsort(org @ ax)                       # along the row's own x
    Ms = [Ms[i] for i in order]
    w = lambda M, x, y, z: np.array([x, y, z, 1.0]) @ M      # noqa: E731
    cols = []                                          # x stations along the row: (front, back) at top height
    for i, M in enumerate(Ms):
        for x in (-ROOF_X, ROOF_X):
            if (x < 0 and i > 0) or (x > 0 and i < len(Ms) - 1):
                continue
            cols.append((w(M, x, ROOF_TOP, ROOF_Z[1])[:3], w(M, x, ROOF_TOP, ROOF_Z[0])[:3]))
        if i < len(Ms) - 1:                            # the joint: mean of the two garages' corners
            N_ = Ms[i + 1]
            cols.append(((w(M, ROOF_X, ROOF_TOP, ROOF_Z[1]) + w(N_, -ROOF_X, ROOF_TOP, ROOF_Z[1]))[:3] / 2,
                         (w(M, ROOF_X, ROOF_TOP, ROOF_Z[0]) + w(N_, -ROOF_X, ROOF_TOP, ROOF_Z[0]))[:3] / 2))
    front = np.array([c[0] for c in cols]); back = np.array([c[1] for c in cols])
    up = np.array([0.0, 1.0, 0.0]); dn = up * ROOF_FASCIA
    P, F, N = [], [], []

    def quad(a, b, c, d, n):                           # a b c d counter-clockwise seen from n
        base = len(P)
        P.extend([a, b, c, d]); N.extend([n] * 4)
        tri = [(base, base + 1, base + 2), (base, base + 2, base + 3)]
        e1, e2 = np.asarray(b) - a, np.asarray(c) - a
        if np.dot(np.cross(e1, e2), n) < 0:            # the game's winding: front faces counter-clockwise from n
            tri = [(t[0], t[2], t[1]) for t in tri]
        F.extend(tri)
    for i in range(len(cols) - 1):
        f0, f1, b0, b1 = front[i], front[i + 1], back[i], back[i + 1]
        quad(f0, f1, b1, b0, up)                                     # the roof
        nf = np.cross(up, f1 - f0); nf /= np.linalg.norm(nf)
        if np.dot(nf, f0 - b0) < 0:
            nf = -nf
        quad(f0 - dn, f1 - dn, f1, f0, nf)                           # front fascia (towards the lane)
        quad(b0 - dn, b1 - dn, b1, b0, -nf)                          # back fascia
    for f0, b0, other in ((front[0], back[0], front[1]), (front[-1], back[-1], front[-2])):
        ne = np.cross(up, b0 - f0); ne /= np.linalg.norm(ne)
        if np.dot(ne, f0 - other) < 0:
            ne = -ne
        quad(f0 - dn, b0 - dn, b0, f0, ne)                           # the two ends
    return np.array(P), np.array(F, int), np.array(N)


def _install_roof():
    import terraingen.acprops as AP
    if not ROOF_BOXES or getattr(AP.build_props, "_wg_roof", False):
        return
    raw = AP.build_props
    AP.ACPROPS_SALT = AP.ACPROPS_SALT * 7 + 30 + int(ROOF_TOP * 100) + 1000 * int(ROOF_FASCIA * 100)

    def build_props(*a, **kw):
        out = raw(*a, **kw)
        frames = [b["frame"] for b in json.loads(open(ROOF_BOXES).read())]
        if not frames:
            return out
        from egoformats.texture import SurfaceHeader, texture_resources
        P, F, N = roof_mesh(frames)
        UV = np.column_stack([P[:, 0], P[:, 2]]) * 0.25
        ref = next(s for s in out.surfaces.values() if s.colour is not None and s.uv1 is not None)
        sname = "ac_wg_garage_roof"
        wx, wz = P[:, 0] * AP.WORLD_UV + 0.5, P[:, 2] * AP.WORLD_UV + 0.5
        out.surfaces[sname] = AP.Surface(sname, P, F, np.column_stack([N, np.full(len(P), ref.normal[0, 3])]),
                                         AP.tangents(P, F, UV, N), np.tile(ref.colour[0], (len(P), 1)),
                                         np.column_stack([UV, wx, wz]), np.column_stack([wx, wz, wx, wz]),
                                         sources=["wg:garage_roof"])
        ptex = AP.TEX + "wg_garage_roof_dh.tif"
        fmt, w, h, mips, chain = AP.plain_texture(ROOF_RGB, "plain")
        out.resources += texture_resources(ptex, SurfaceHeader(fmt, w, h, mips), chain)
        nn, sn = AP.TEX + "ac_neutral_n.tif", AP.TEX + "ac_neutral_s.tif"
        out.materials[sname] = (AP.DONOR, {"me_baseMapUScale": 1.0, "me_baseMapVScale": 1.0}, {},
                                {"me_baseAlbedoMap": ptex, "me_baseNormalMap": nn, "me_baseSurfaceMap": sn})
        out.report.setdefault("restyled", {})[sname] = {"triangles": int(len(F)), "rgb": list(ROOF_RGB), "garages": len(frames)}
        print(f"[tg_run] garage roof: {len(frames)} garages, {len(F)} triangles, top {ROOF_TOP} m", file=sys.stderr)
        return out
    build_props._wg_roof = True
    AP.build_props = build_props


def main():
    install()
    mod = sys.argv[1]
    sys.argv = [mod] + sys.argv[2:]
    runpy.run_module(mod, run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    main()
