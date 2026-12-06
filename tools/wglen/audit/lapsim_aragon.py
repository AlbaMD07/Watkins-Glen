"""Dubai's lapsim.simulate (EA's 2026 car tables on the AI line; a human braking at 85% of the table) on Aragón, read at
Aragón's own turns (tracks/watkins_glen/corners_official.csv): Dubai's lapsim reads its turn table from a fixed path, so
only its speed traces (lapsim.LAST) are used.  Per turn: the human's speed drop into it, so a corner where a fast human
lifts or brakes (Dubai lesson 64: it needs a brake line) shows.
    python lapsim_aragon.py <package dir> <gamedata> <out json>"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

import lapsim

ROOT = Path(__file__).resolve().parents[3]


def main(pkg, gd, out):
    try:
        lapsim.simulate(pkg, gd, quiet=True, gear_from_recordings=False)
    except Exception as e:                       # its per-turn table is Dubai's; the traces are set before it
        print("lapsim's own table skipped:", type(e).__name__)
    lap, vh = lapsim.LAST["lap"], lapsim.LAST["human"]
    o = np.argsort(lap)
    lap, vh = lap[o], vh[o]
    L = float(lap.max())
    rows = []
    turns = list(csv.DictReader(open(ROOT / "tracks/watkins_glen/corners_official.csv")))
    for i, t in enumerate(turns):
        a = float(t["apex_s"])
        prev = float(turns[i - 1]["apex_s"])                       # the approach: from the previous turn's apex
        near = np.abs(((lap - a + L / 2) % L) - L / 2) <= 25
        before = ((a - lap) % L) <= ((a - prev) % L)
        vmin, vmax = float(vh[near].min()), float(vh[before].max())
        rows.append({"turn": t["label"], "apex_s": round(a), "min_kmh": round(vmin), "approach_kmh": round(vmax),
                     "drop_kmh": round(vmax - vmin)})
        print(f"{t['label']:4s} apex {a:6.0f}  approach {vmax:4.0f}  min {vmin:4.0f}  drop {vmax - vmin:4.0f} km/h")
    Path(out).write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
