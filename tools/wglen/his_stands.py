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
    for h in outlines().values():
        keep &= ~shapely.contains_xy(h.buffer(CARD_BUFFER_M), feet[:, 0], feet[:, 2])
    return keep


def plan(gd, trn, terrain_erp, cfg_path):
    """trackside.json `grandstands`: per stand, its units' centres (lap distance), side and front offset."""
    from kuwaitpkg import trackside as T
    W = T.World([], Path(gd), Path(trn), Path(terrain_erp))
    nodes = his_nodes()
    Lr = float(W.s.max() + (W.s[1] - W.s[0]))
    sites, rep = [], {}
    for lb, names in STANDS.items():
        V = np.concatenate([V for n, V in nodes.items() if n.split("_SUB")[0] in names])[::5]
        pr = np.array([W.route.project(v)[:2] for v in V])
        s_, lat = pr[:, 0], pr[:, 1]
        if np.ptp(s_) > Lr / 2:                                      # across the line
            s_ = np.where(s_ > Lr / 2, s_ - Lr, s_)
        side = "L" if np.median(lat) > 0 else "R"
        s0, s1 = np.percentile(s_, 1), np.percentile(s_, 99)
        n = max(1, int(round((s1 - s0) / UNIT_L)))
        front = float(np.abs(lat).min())
        sc = (s0 + s1) / 2
        units = [round(float((sc + (u - (n - 1) / 2) * UNIT_L) % Lr), 1) for u in range(n)]
        for s in units:
            sites.append({"s": s, "side": side, "min_offset": round(front, 1), "max_offset": round(front + PUSH_M, 1),
                          "label": lb})
        rep[lb] = {"his_s": [round(float(s0), 1), round(float(s1), 1)], "his_front_m": round(front, 1),
                   "his_back_m": round(float(np.abs(lat).max()), 1), "his_height_m": round(float(np.ptp(V[:, 1])), 1),
                   "side": side, "units": n}
    cfg = json.loads(Path(cfg_path).read_text())
    cfg["grandstands"] = sites
    Path(cfg_path).write_text(json.dumps(cfg, indent=1) + "\n")
    print(json.dumps(rep, indent=1))
    return rep


if __name__ == "__main__":
    if sys.argv[1] == "plan":
        plan(*sys.argv[2:6])
