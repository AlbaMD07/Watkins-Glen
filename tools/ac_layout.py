"""Measure an Assetto Corsa layout (AI line and edge files) against the official length.

    python tools/ac_layout.py <AC track folder> [layout ...]      e.g. third_party_private/fn_aragon gp

For each layout: the AI line's length, the centreline (midpoint of side_l/side_r, one row per AI point),
track width, elevation range and direction.  Writes nothing; prints a table.  Reads the mod in place: no part
of it is copied into the repository.
"""
from __future__ import annotations

import csv
import math
import struct
import sys
from pathlib import Path

OFFICIAL_M = {"gp": 5345}          # FIA Grand Prix circuit (17 turns); other layouts have no F1 figure


def ai_line(p: Path):
    b = p.read_bytes()
    _ver, n, _lap, _samples = struct.unpack_from("<4i", b, 0)
    return [struct.unpack_from("<3f", b, 16 + i * 20) for i in range(n)]


def edges(p: Path):
    return [tuple(map(float, r[:3])) for r in csv.reader(p.open()) if r]


def loop_len(pts) -> float:
    return sum(math.dist(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))


def main(argv) -> int:
    root = Path(argv[1])
    layouts = argv[2:] or sorted(p.parent.parent.name for p in root.glob("*/ai/fast_lane.ai"))
    print("| layout | AI line m | centre m | official m | Δ | width p5/median/p95 m | elevation range m | direction |")
    print("|---|---|---|---|---|---|---|---|")
    for lay in layouts:
        ai = ai_line(root / lay / "ai" / "fast_lane.ai")
        area = sum(ai[i][0] * ai[(i + 1) % len(ai)][2] - ai[(i + 1) % len(ai)][0] * ai[i][2]
                   for i in range(len(ai))) / 2
        # AC is x right, z forward; a negative x-z area runs anticlockwise seen from above (checked on gp)
        direction = "anticlockwise" if area < 0 else "clockwise"
        ys = [p[1] for p in ai]
        row = [lay, f"{loop_len(ai):.0f}"]
        sl, sr = root / lay / "data" / "side_l.csv", root / lay / "data" / "side_r.csv"
        L, R = (edges(sl), edges(sr)) if sl.exists() and sr.exists() else ([], [])
        if len(L) == len(R) == len(ai):          # one edge row per AI point, else rows don't pair
            C = [tuple((a + b) / 2 for a, b in zip(p, q)) for p, q in zip(L, R)]
            W = sorted(math.dist(p, q) for p, q in zip(L, R))
            n = len(W)
            c = loop_len(C)
            off = OFFICIAL_M.get(lay)
            row += [f"{c:.0f}", str(off or "-"), f"{100 * (c - off) / off:+.2f}%" if off else "-",
                    f"{W[n // 20]:.1f} / {W[n // 2]:.1f} / {W[-n // 20]:.1f}"]
        else:
            row += ["-", "-", "-", "-"]
        row += [f"{max(ys) - min(ys):.1f}", direction]
        print("| " + " | ".join(row) + " |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
