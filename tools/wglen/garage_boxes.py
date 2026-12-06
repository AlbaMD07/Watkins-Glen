"""The garage cut boxes, before there is a package: what kuwaitpkg.f1garages writes to garage_boxes.json.

    python tools/wglen/garage_boxes.py <gamedata> <first_s> <pitch> <box_lat> <out.json>

f1garages places EA's garage set (Bahrain's) along the pit lane and writes boxes where Fenryr's building must be
cut away (terraingen --ac-cut-boxes).  The boxes depend only on the pit lane and the three garage parameters, so
the terrain stage (before assemble) gets the same boxes the later f1garages stage (on the package) uses.
Aragón: garage 1's pit box at 405 m of pit lane, EA's 15 m pitch, car stop 10.2 m from the lane line (where
Fenryr's own pit boxes are); the 12 garages are centred on his garage block (318-668 m).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kmt_run  # noqa: E402

kmt_run.install()                      # the same edited KMT source the build runs
from kuwaitpkg import f1garages as FG  # noqa: E402


def main(argv):
    gd, first_s, pitch, box_lat, out = Path(argv[1]), float(argv[2]), float(argv[3]), float(argv[4]), Path(argv[5])
    bah = FG.bahrain_frames()
    ours = FG.our_frames(gd, first_s, pitch, box_lat, len(bah), bah)
    boxes = [{"frame": FG._flat(F), "x": [-FG.CUT_X, FG.CUT_X], "y": list(FG.CUT_Y), "z": list(FG.CUT_Z)} for F in ours]
    out.write_text(json.dumps(boxes, indent=1) + "\n")
    print(f"{len(boxes)} garage boxes -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
