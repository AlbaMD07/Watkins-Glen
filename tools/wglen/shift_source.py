"""A translated copy of LilSki's Watkins Glen (boot layout), so the whole circuit fits KMT's terrain grid.

    python tools/wglen/shift_source.py <wg_ac dir> <out dir>        (writes <out>, private: LilSki's files)

Why (docs/LESSONS_WG.md 11): KMT's terrain grid is fixed at -1,024..+1,024 m in x and z (terraingen GRID_MIN /
GRID_SIZE; acprops keeps triangles 4 m inside it).  His Turn 1 run-off (02OUT) and its outer wall reach AC z -1,043:
about 23 m of run-off and the wall itself would fall outside, while his north end stops at z +814.  Every AC position
is moved by SHIFT_AC = (0, 0, +115) m: track content (walls, run-off) then spans z -928..+929, centred.  A pure
translation: no shape, distance, height or heading changes.  Every tool downstream reads this copy unchanged.

What moves (and nothing else changes, byte for byte):
  * every kn5 mesh's raw vertex positions and bounding-sphere centre, by the world shift expressed in that mesh's
    parent frame (e = d @ inv(M_linear)), so raw readers (identity frames, all of phy/land) and world readers
    (acformats world_meshes, tg_run's bake) both see the same +115 m;
  * AC_ marker dummies (AC_START, AC_PIT, AC_TIME, AC_HOTLAP_START, AC_AUDIO, ...), their local translation, so
    ac_markers.py reads them moved; the meshes below a marker are not moved again (they ride on it);
  * the layout's AI lines (fast_lane.ai, pit_lane.ai, ideal_line.ai: n points of x, y, z, ... at 16 + 20 i);
  * side_l.csv / side_r.csv: their third column holds -z (prepare_inputs.py measures EDGE_Z_SIGN = -1), so it
    moves by -115.
Other files (textures inside the kn5, ini, ui) are copied as they are.
"""
from __future__ import annotations

import shutil
import struct
import sys
from pathlib import Path

import numpy as np

SHIFT_AC = np.array([0.0, 0.0, 115.0])     # AC frame (x, y up, z)
LAYOUT = "boot"
VERT_SIZE, SKIN_SIZE = 44, 76


class Patcher:
    def __init__(self, b: bytearray):
        self.b, self.o = b, 0
        self.stats = {"meshes": 0, "verts": 0, "markers": 0, "skinned": 0}

    def u8(self):
        v = self.b[self.o]; self.o += 1; return v

    def u32(self):
        v = struct.unpack_from("<I", self.b, self.o)[0]; self.o += 4; return v

    def s(self):
        n = self.u32(); v = bytes(self.b[self.o:self.o + n]).decode("latin-1"); self.o += n; return v

    def node(self, M_parent, frozen=False):
        cls = self.u32()
        name = self.s()
        nch = self.u32()
        self.u8()
        M = M_parent
        mat_off = None
        has_mesh = False
        marker = cls == 1 and name.startswith("AC_") and not frozen
        if cls == 1:
            mat_off = self.o
            L = np.array(struct.unpack_from("<16f", self.b, self.o), float).reshape(4, 4)
            self.o += 64
            M = L @ M_parent
        elif cls in (2, 3):
            has_mesh = True
            self.o += 3
            if cls == 3:
                for _ in range(self.u32()):
                    self.s(); self.o += 64
            nv = self.u32()
            size = VERT_SIZE if cls == 2 else SKIN_SIZE
            # world shift in this mesh's own (parent chain) frame; none below a moved AC_ marker (it moves them)
            e = np.zeros(3) if frozen else SHIFT_AC @ np.linalg.inv(M[:3, :3])
            buf = np.frombuffer(self.b, np.float32, count=nv * size // 4, offset=self.o).reshape(nv, size // 4).copy()
            buf[:, 0:3] += e.astype(np.float32)
            self.b[self.o:self.o + nv * size] = buf.tobytes()
            self.o += nv * size
            ni = self.u32(); self.o += 2 * ni
            self.u32(); self.u32()                           # material, layer
            if cls == 2:
                self.o += 8                                  # lod in / out
                c = np.array(struct.unpack_from("<3f", self.b, self.o), float) + e
                struct.pack_into("<3f", self.b, self.o, *c)
                self.o += 16                                 # sphere centre + radius
                self.u8()                                    # renderable
            else:
                self.o += 8
                self.stats["skinned"] += 1
            self.stats["meshes"] += 1
            self.stats["verts"] += nv
        else:
            raise ValueError(f"unknown node class {cls} at {self.o}")
        below = False
        for _ in range(nch):
            below |= self.node(M, frozen or marker)
        if marker:
            # a marker (AC_START, AC_PIT, AC_TIME, ...; in pb.kn5 each carries a small mesh): its own translation
            # (row 3) moves by the shift in its parent's frame, and what hangs below it moves with it
            t = SHIFT_AC @ np.linalg.inv(M_parent[:3, :3])
            L = np.array(struct.unpack_from("<16f", self.b, mat_off), float)
            L[12:15] += t
            struct.pack_into("<16f", self.b, mat_off, *L)
            self.stats["markers"] += 1
        return has_mesh or below


def shift_kn5(src: Path, dst: Path) -> dict:
    b = bytearray(src.read_bytes())
    p = Patcher(b)
    p.o = 6
    ver = p.u32()
    if ver > 5:
        p.u32()
    for _ in range(p.u32()):
        p.u32(); p.s(); n = p.u32(); p.o += n
    for _ in range(p.u32()):
        p.s(); p.s(); p.u8(); p.u8(); p.u32()
        for _ in range(p.u32()):
            p.s(); p.o += 4 + 36
        for _ in range(p.u32()):
            p.s(); p.u32(); p.s()
    p.node(np.eye(4))
    if p.o != len(b):
        raise ValueError(f"{src.name}: {len(b) - p.o} bytes left over")
    dst.write_bytes(bytes(b))
    return p.stats


def shift_ai(src: Path, dst: Path) -> int:
    b = bytearray(src.read_bytes())
    _v, n, _l, _s = struct.unpack_from("<4i", b, 0)
    for i in range(n):
        o = 16 + 20 * i
        x, y, z = struct.unpack_from("<3f", b, o)
        struct.pack_into("<3f", b, o, x + SHIFT_AC[0], y + SHIFT_AC[1], z + SHIFT_AC[2])
    dst.write_bytes(bytes(b))
    return n


def shift_edges(src: Path, dst: Path) -> int:
    out, n = [], 0
    for ln in src.read_text().splitlines():
        sep = "," if "," in ln else None
        r = ln.split(sep) if sep else ln.split()
        if len(r) >= 3:
            try:
                v = [float(r[0]) + SHIFT_AC[0], float(r[1]) + SHIFT_AC[1], float(r[2]) - SHIFT_AC[2]]   # z stored negated
            except ValueError:
                out.append(ln); continue
            r[:3] = [f"{q:.6f}" for q in v]
            ln = (sep or " ").join(r); n += 1
        out.append(ln)
    dst.write_text("\n".join(out) + "\n")
    return n


def main(src, out):
    src, out = Path(src), Path(out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(src, out, ignore=shutil.ignore_patterns("*.kn5", "*.ai", "side_l.csv", "side_r.csv"))
    for f in sorted(src.glob("*.kn5")):
        st = shift_kn5(f, out / f.name)
        print(f"{f.name}: {st}")
    for lay in sorted(p.name for p in src.iterdir() if p.is_dir() and (p / "ai").is_dir()):
        for f in list((src / lay).rglob("*.ai")):
            print(f"{lay}/{f.relative_to(src / lay)}: {shift_ai(f, out / f.relative_to(src))} points")
        for f in list((src / lay / "data").glob("side_*.csv")):
            print(f"{lay}/data/{f.name}: {shift_edges(f, out / f.relative_to(src))} rows")
    (out / "SHIFT.txt").write_text(f"every AC position moved by {SHIFT_AC.tolist()} (tools/wglen/shift_source.py)\n")


if __name__ == "__main__":
    main(*sys.argv[1:3])
