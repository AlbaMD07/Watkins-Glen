"""Gate: the track-info height field is laid out as EA's (lesson 27): run inside kmt_run.

    python kmt_run.py trackinfo_gate <track .erp>

EA's Bahrain and Autopolis (which loads) both store tile 0 at grid cell (0, 0) - Autopolis's holds no data at all, so
it is there on purpose - and stay at or under 67 tiles (KMT: 87 crashed the game on loading; our cap 64).  W2 stored
tile 0 at (0, 2) and the game crashed on loading it: an access violation in a 64 MB stack allocation, with
trackinfo_watkins.trackinfobin the resource being read (the user's crash dump, 6 Dec 2026).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "vendor/kuwait-f1-mod/tools/camtrack"))
from camtrack import trackinfo as T
from egoformats.erp import Erp

MAX_TILES = 64


def main(argv) -> int:
    e = Erp.read(argv[1])
    rs = [r for r in e.resources if r.type == "TrackInfoBinary"]
    if len(rs) != 1:
        print(f"FAIL trackinfo: {len(rs)} TrackInfoBinary resources (want 1)")
        return 1
    hf = T.parse_bin(b"".join(f.data() for f in rs[0].fragments))
    nr, nc = hf.grid
    bad = []
    if hf.order[0] != (0, 0):
        bad.append(f"tile 0 at {hf.order[0]}, not (0, 0)")
    if len(hf.tiles) > MAX_TILES:
        bad.append(f"{len(hf.tiles)} tiles (cap {MAX_TILES})")
    if any(r >= nr or c >= nc for r, c in hf.tiles):
        bad.append("a tile outside the bounds' grid")
    if sorted(hf.order) != sorted(set(hf.order)):
        bad.append("a cell twice")
    msg = f"{len(hf.tiles)} tiles on a {nr} x {nc} grid, tile 0 at {hf.order[0]}"
    print(("FAIL trackinfo: " + "; ".join(bad) + f" ({msg})") if bad else f"PASS trackinfo: {msg}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
