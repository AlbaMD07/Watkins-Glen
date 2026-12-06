"""Rebuild the track-space volumes from the package's own AI spline (after kuwaitpkg.regate re-lays the gates).

    python tools/wglen/ts_rebuild.py <pkg dir in> <pkg dir out>

KMT's trackspacedata.build_trackspacedata cuts its cross-sections from the .aispline gates (every 2nd gate);
regate changes the gates but not the volumes.  The TS resource is replaced (same name, type and fragment
layout); everything else is copied.  tsreach widens the result afterwards.

Where the track turns more than TIGHT_DEG from one gate to the next (Aragón: the T13 hairpin, ~57 deg per gate)
every gate gets a cross-section instead of every 2nd: round a hairpin the sections fan out like spokes, and the
straight outer edge between two spoke ends 50-60 m out cut off the run-off between them (lint trackspace.reach,
209 m2 on the hairpin's outside).
"""
import shutil
import sys
from pathlib import Path

from egoformats import bxml
from egoformats.erp import Erp
from kuwaitpkg import route6 as R6
from kuwaitpkg import trackspacedata as TSD

TIGHT_DEG = 20.0


def build(ai_root):
    """TSD.build_trackspacedata with every gate kept round the tightest corners."""
    import math
    g = TSD._gates(ai_root, False)
    n = len(g)

    def heading(i):
        a, b = g[(i - 1) % n][0], g[(i + 1) % n][0]
        return math.atan2(b[2] - a[2], b[0] - a[0])
    turn = [abs((heading(i + 1) - heading(i - 1) + math.pi) % (2 * math.pi) - math.pi) / 2 for i in range(n)]
    tight = {i for i in range(n) if math.degrees(turn[i]) > TIGHT_DEG}
    keep = [g[i] for i in range(n) if i % TSD.STRIDE == 0 or i in tight]
    main = TSD.sections(keep, True, 1, TSD.OUTER_M)
    pit = TSD.sections(TSD._gates(ai_root, True), False, TSD.STRIDE, TSD.OUTER_M)
    kids = [TSD._volume_list("trackspace_0", "main", main, True)]
    if len(pit) > 1:
        kids.append(TSD._volume_list("trackspace_pit_0", "pit", pit, False))
    print(f"{len(tight)} gates in corners tighter than {TIGHT_DEG:g} deg per gate; {len(keep)} main sections")
    return TSD.Node("Trackspace", [("Version", TSD.VERSION)], kids)


def main(argv):
    src, dst = Path(argv[1]), Path(argv[2])
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.erp"))
    e = Erp.read(src / f"{R6.CODE}.erp")
    ai = next(r for r in e.resources if r.type == "AISplineData" and "?" not in r.name)
    ts = next(r for r in e.resources if r.type == "TS")
    root = bxml.parse(ai.fragments[0].data()).root
    raw = ts.fragments[0].data()
    enc = bxml.encode_stream if bxml.is_stream_bxml(raw) else bxml.encode_table      # as the original is stored
    new = enc(bxml.Document(build(root)))
    old = bxml.parse(ts.fragments[0].data()).root
    ts.fragments[0].set_data(new)
    ts.update_hash()
    print("volumes before", TSD.summary(old), "after", TSD.summary(bxml.parse(new).root))
    e.write(dst / f"{R6.CODE}.erp")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
