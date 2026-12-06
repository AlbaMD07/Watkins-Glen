"""A doorway in the collision wall across every EA garage's mouth (0.53), in place on the hybrid collision OBJ.

    python tools/wglen/scenery/garage_mouths.py <hybrid collision OBJ> <garage_boxes.json>

The user (25 Nov): back in the garage in practice, "front wing damage", a minute's wait.  hybrid_walls.py's flood from
the track stops at Fenryr's building front, and its ribbon wall (2.2 m tall) runs straight across every EA garage's
mouth, 2.7 m behind the box (his building is cut from what is drawn there, SC_CUT; its front stayed in the collision).
The game drives the car box (0, 0) -> drive-in point (0, -3.3) -> its spot (+-3.8, -7.3), all in the box's frame, so
the car met the wall at z -2.7.

Here every wall face (COL_Wall, COL_PitWall) that crosses a garage's doorway (its box frame: |x| < DOOR_HALF_M, z from
DOOR_Z_M[0] to [1]) is clipped against the doorway's sides: the parts with |x| >= DOOR_HALF_M stay (his front beside
the garage), the part in the doorway goes.  The kept parts are appended as new faces (same object and material);
vertices stay, so every other face keeps its indices.
"""
import json
import sys
from pathlib import Path

import numpy as np

DOOR_HALF_M = 2.5                   # 5 m doorway for a 2 m car (the drive-in point is within 0.35 m of the centre line)
DOOR_Z_M = (-4.5, -1.0)             # his front stands at z -2.5 .. -3.0 in every box's frame
WALL_OBJECTS = {"COL_Wall", "COL_PitWall"}


def clip(poly, ax, o, sign, at):
    """Sutherland-Hodgman: the part of poly (n, 3) with sign * (x_local - at) >= 0, x_local = (p_xz - o) . ax."""
    out = []
    f = [sign * ((p[[0, 2]] - o) @ ax - at) for p in poly]
    for i in range(len(poly)):
        a, b, fa, fb = poly[i], poly[(i + 1) % len(poly)], f[i], f[(i + 1) % len(poly)]
        if fa >= 0:
            out.append(a)
        if (fa >= 0) != (fb >= 0):
            out.append(a + (b - a) * (fa / (fa - fb)))
    return out


def main(argv):
    path, boxes = Path(argv[1]), json.load(open(argv[2]))
    doors = []
    for b in boxes:
        F = np.array(b["frame"], float).reshape(4, 4)
        doors.append((F[3, [0, 2]], F[0, [0, 2]] / np.linalg.norm(F[0, [0, 2]]), F[2, [0, 2]] / np.linalg.norm(F[2, [0, 2]])))
    lines = path.read_text().splitlines(keepends=True)
    V = np.array([[float(t) for t in ln.split()[1:4]] for ln in lines if ln.startswith("v ")])
    out, cur, mat = [], None, None
    added = {}                                           # (object, material) -> list of polygons kept
    per, cut = {}, 0
    for ln in lines:
        if ln.startswith("o "):
            cur = ln[2:].strip()
        elif ln.startswith("usemtl "):
            mat = ln[7:].strip()
        elif ln.startswith("f ") and cur in WALL_OBJECTS:
            idx = [int(t.split("/")[0]) - 1 for t in ln.split()[1:]]
            P = V[idx]
            hit = None
            for g, (o, ax, az) in enumerate(doors):
                x = (P[:, [0, 2]] - o) @ ax
                z = (P[:, [0, 2]] - o) @ az
                if x.min() < DOOR_HALF_M and x.max() > -DOOR_HALF_M and z.max() > DOOR_Z_M[0] and z.min() < DOOR_Z_M[1]:
                    hit = g
                    break
            if hit is not None:
                o, ax, az = doors[hit]
                pieces = [clip(list(P), ax, o, -1.0, -DOOR_HALF_M), clip(list(P), ax, o, 1.0, DOOR_HALF_M)]
                added.setdefault((cur, mat), []).extend(p for p in pieces if len(p) >= 3)
                per[hit + 1] = per.get(hit + 1, 0) + 1
                cut += 1
                continue
        out.append(ln)
    n = len(V)
    tail = []
    for (obj, m), polys in added.items():
        tail.append(f"o {obj}\n")
        if m:
            tail.append(f"usemtl {m}\n")
        for poly in polys:
            for p in poly:
                tail.append(f"v {p[0]:.5f} {p[1]:.5f} {p[2]:.5f}\n")
            k = list(range(n + 1, n + 1 + len(poly)))
            for i in range(1, len(poly) - 1):
                tail.append(f"f {k[0]} {k[i]} {k[i + 1]}\n")
            n += len(poly)
    path.write_text("".join(out + tail))
    print(json.dumps({"wall_faces_cut": cut, "per_garage": per, "doorway_m": 2 * DOOR_HALF_M}))


if __name__ == "__main__":
    main(sys.argv)
