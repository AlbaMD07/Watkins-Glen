"""Flag marshals at the author's marshal posts (Aragón 0.54; Watkins Glen: EA's whole post, its hut included, at each of
LilSki's flag stations, lesson 15): run inside kuwaitpkg.trackside.  Aragón's text follows.

The audit of 0.53 (docs/reviews/ARAGON_AUDIT_053.md): 9 marshal posts against Bahrain's 32.  trackside's search
for open ground behind a wall finds 9; the rest of its slots meet Fenryr's hills and ground in its occupancy map.
Aragón's real posts are already in his scenery: 38 huts (`ac_aragon_marshall_box`, about 7 per km), every one
behind a barrier.  At each hut that stands more than HUT_CLEAR_M from a post trackside placed, this puts EA's kit
(Bahrain's: the light panel, the flag marshal, the marshal crowd) as Bahrain lays it out round its own hut:
the kit's hut (`bah_dressing_marshal_hut_c`) lands on his hut, and EA's huts and marshal car are left out (his hut
is the hut).  The kit is turned to the track at the hut's s, on the hut's side (POST_PROTO: `a` left, `b` right).
Each piece must have a barrier between it and the track edge (post_walled.members_walled, lint's scene.drivable
rule), ground under it, and stay 25 m from the pit lane; if not, the kit moves out from the track in 0.5 m steps
(up to OUT_MAX_M) and along the track by 3 / 6 m, else the hut gets none.  Nothing about the track changes.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

# Watkins Glen (lesson 15): LilSki's flag stations (lilski_watkins_glen.kn5 flagstationLEFT / flagstationRIGHT: a
# platform of TSO1 with a catch-fence wrap, ~5 x 6 m) leave the import with his barriers (EA_BARRIERS: they are part of
# his fence line), so EA's whole post stands at each, Bahrain's hut included (WITH_HUT); nothing of his is left to keep
# clear of (HUT_KEEP_M unused).
HUT_NODES = ("flagstationLEFT", "flagstationRIGHT")
HUT_FILE = "lilski_watkins_glen.kn5"
HUT_PART = "TSO1"                    # the station's platform (its wrap and fence are TSO10 / catchfence)
WITH_HUT = True
AC_DIR = Path(__file__).resolve().parents[2] / "third_party_private" / "wg_ac"
HUT_CLEAR_M = 30.0
OUT_MAX_M = 4.0
HUT_KEEP_M = 2.2
ANCHOR = "bah_dressing_marshal_hut_c"
ZID0 = 3200000
TERRAIN = Path(__file__).resolve().parents[2] / "work" / "a1" / "terrain" / "watkins_terrain.erp"


def huts(terrain_erp: Path | None = None) -> np.ndarray:
    """His flag stations (n, 3) in game space: the centre of each platform's footprint, at its lowest point (his
    ground), clustered 3 m apart (a station is several meshes).  Read from his model: the import no longer has them."""
    from scipy.cluster.hierarchy import fcluster, linkage
    from acformats import kn5
    k5 = kn5.read(str(AC_DIR / HUT_FILE), load_textures=False)
    pts = []
    for n, M in k5.world_meshes():
        if n.verts is None or not n.name.startswith(HUT_NODES) or k5.materials[n.material].name != HUT_PART:
            continue
        v = (np.c_[n.verts["pos"].astype(float), np.ones(len(n.verts))] @ M)[:, :3]
        pts.append(np.r_[(v[:, [0, 2]].min(0) + v[:, [0, 2]].max(0)) / 2, v[:, 1].min()])
    P = np.array(pts)
    lab = fcluster(linkage(P[:, :2], "single"), t=3.0, criterion="distance")
    out = []
    for k in np.unique(lab):
        q = P[lab == k]
        out.append([q[:, 0].mean(), q[:, 2].min(), q[:, 1].mean()])      # (x, y, z)
    return np.array(out)


def kit(T, P):
    """Per side: (Bahrain frame, members without huts and cars, the anchor hut's local position)."""
    bs = T.A.load_spline(T.bxml.parse(T.BAH_AI.read_bytes()))
    BR = T.Route(np.array([bs.pos[g] for g in bs.main.gates]), True)
    out = {}
    for side, light in T.POST_PROTO.items():
        lj, lit = next((j, it) for j, it in P.items_where("sponsors", lambda j: T.short(j["name"]) == light))
        p0 = T.mat(lj["overrides"]["WorldObject"]["transform"])[3, :3]
        sb, _, _ = BR.project(p0)
        Fb = T.frame_at(BR.frame(sb), p0)
        members, anchor = [("sponsors", lj, lit)], None
        for lay, pred in (("sponsors", lambda j: j["template"].endswith("MarshalPlacement")),
                          ("dressing", lambda j: ANCHOR in json.dumps(j["overrides"].get("Model", {}))),
                          ("marshal-crowd", lambda j: j["template"].endswith("CrowdZone"))):
            for j, it in P.items_where(lay, pred):
                M = T.mat(j["overrides"]["WorldObject"]["transform"])
                if np.linalg.norm((M[3, :3] - p0)[[0, 2]]) >= T.POST_RADIUS_M:
                    continue
                if lay == "dressing":
                    anchor = (M @ np.linalg.inv(Fb))[3, :3]
                    if WITH_HUT:
                        members.append((lay, j, it))           # Watkins Glen: EA's hut stands where his station was
                else:
                    members.append((lay, j, it))
        out[side] = (Fb, members, anchor)
    return out


def clear_of_huts(H, mats, crowd, Fb, Fn) -> bool:
    """Every piece's point, and every marshal of the crowd zones, HUT_KEEP_M from his huts' centres (Watkins Glen:
    his stations are gone, EA's hut stands on the place: nothing to keep clear of)."""
    if WITH_HUT:
        return True
    pts = []
    dR = np.linalg.inv(Fb[:3, :3]) @ Fn[:3, :3]
    for lay, j, it, M in mats:
        if lay == "marshal-crowd":
            old = int(j["overrides"]["CrowdZone"]["id"].split()[-1])
            pts += [M[3, :3] + p @ dR for p, _q, _u in crowd.members_of(old)]
        else:
            pts.append(M[3, :3])
    P = np.array(pts)[:, [0, 2]]
    d = np.linalg.norm(P[:, None, :] - H[None, :, [0, 2]], axis=2).min(1)
    return bool(d.min() >= HUT_KEEP_M)


def extend(W, P, crowd, posts: dict, rep: dict, terrain_erp: str | None = None) -> None:
    import post_walled
    from kuwaitpkg import trackside as T
    H = huts(Path(terrain_erp or os.environ.get("ARAGON_TERRAIN_ERP", TERRAIN)))
    K = kit(T, P)
    have = np.array([np.array(T.get_path(it, "overrides.WorldObject.transform").as_floats()).reshape(4, 4)[3, [0, 2]]
                     for it in posts["marshal_posts"] if "lights_marshal" in str(T.get_path(it, "name").value)])
    rep["hut_posts"], rep["hut_posts_skipped"] = [], []
    zid, k = ZID0, 0
    for h in H:
        s, lat, _ = W.route.project(h)
        sd = 1 if lat > 0 else -1
        if len(have) and np.min(np.linalg.norm(have - h[[0, 2]], axis=1)) < HUT_CLEAR_M:
            rep["hut_posts_skipped"].append([round(s), "near a post"])
            continue
        Fb, members, anchor = K[sd]
        done = None
        for ds in (0.0, 3.0, -3.0, 6.0, -6.0):
            for out in np.arange(0.0, OUT_MAX_M + 1e-6, 0.5):
                Fo = W.route.frame(s + ds)
                pos = h - anchor[0] * Fo[0, :3] - anchor[2] * Fo[2, :3] + Fo[2, :3] * sd * out
                pos += Fo[0, :3] * ds
                if W.pit_tree.query(pos[[0, 2]])[0] < 25:
                    continue
                g = W.ground(pos[0], pos[2], h[1])
                if g is None:
                    continue
                pos[1] = g
                Fn = T.frame_at(Fo, pos)
                mats = [(lay, j, it, T.mat(j["overrides"]["WorldObject"]["transform"]) @ np.linalg.inv(Fb) @ Fn)
                        for lay, j, it in members]
                if any(W.ground(M[3, 0], M[3, 2], pos[1]) is None for *_, M in mats):
                    continue
                if not post_walled.members_walled(W, mats):
                    continue
                if not clear_of_huts(H, mats, crowd, Fb, Fn):
                    continue
                done = (Fn, mats, ds, out)
                break
            if done:
                break
        if not done:
            rep["hut_posts_skipped"].append([round(s), "no walled ground"])
            continue
        Fn, mats, ds, out = done
        for lay, j, it, M in mats:
            gy = W.ground(M[3, 0], M[3, 2], M[3, 1])
            if gy is not None and lay != "sponsors":
                M[3, 1] = gy + (0.9 if lay == "marshal-crowd" else 0.0)
            if lay == "marshal-crowd":
                old = int(j["overrides"]["CrowdZone"]["id"].split()[-1])
                dR = np.linalg.inv(Fb[:3, :3]) @ Fn[:3, :3]
                qd = T.quat_from_matrix(dR.T)
                crowd.add(zid, [(p @ dR, T.quat_mul(qd, qq), u) for p, qq, u in crowd.members_of(old)])
                hh = np.abs(T.vec(j["overrides"]["CrowdZone"]["bounds max"])[:3])
                posts["marshal-crowd"].append(T.zone_item(it, "marshal-crowd", 0, zid, M[3, :3], np.abs(np.abs(dR.T) @ hh)))
                zid += 1
            else:
                posts["marshal_posts"].append(T.place(it, "marshal_posts", f"hut{k:02d}_{T.short(j['name'])}", M))
        rep["hut_posts"].append([round(s), "L" if sd > 0 else "R", round(ds), round(out, 1)])
        k += 1
