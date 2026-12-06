"""Track-space overlap judged by territory: which part of the lap a point beside the track belongs to.

    python tools/wglen/ts_territory.py <pkg dir> <gamedata>

kuwaitpkg.lint's trackspace.overlap probes 6-30 m to each side of the centreline and fails any probe inside
the volume of a part of the lap more than 80 m away.  That holds where parts of the lap are more than 60 m
apart (KMT).  At Aragón's T13 hairpin the two legs are 32.7-40 m apart, so probes past the half-way line
(16-20 m in) stand on the other leg's ground and belong in its volume.

Here a probe is judged against the part of the lap whose centreline is nearest to it (its territory):
  wrong   inside the volume of a part of the lap away from the ground it stands on (alone or together with its
          own part's volume: either way a car there can be placed on the wrong leg)
Ground no volume holds is lint's trackspace.reach, not repeated here.
Also reports the probes the lint flags that are legitimately the other leg's.

A volume is judged by its whole span (its start to the next volume's start), not by its start alone as the lint
labels it: at 11 m gates a volume can start 90 m from a probe on its own road and still hold that road.
"""
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from kuwaitpkg import lint as LT


def main(argv):
    cx = LT.Ctx(Path(argv[1]), Path(argv[2]))
    C, N, S = cx.cl["C"], cx.cl["N"], cx.cl["S"]
    tree = cKDTree(C)
    pts, own = [], []
    for i in range(0, len(S), max(1, int(round(cx.step * 2.5)))):
        for lat in list(np.arange(6, 31, 2.0)) + list(-np.arange(6, 31, 2.0)):
            pts.append(C[i] + N[i] * lat)
            own.append((S[i], lat))
    pts = np.array(pts)
    hits = cx.in_volumes(pts, kinds=("main",))
    starts = sorted(s for _, s, k in cx.volumes if k == "main")
    nxt = {a: b for a, b in zip(starts, starts[1:] + [starts[0] + cx.cl["L"]])}

    def span_dist(vs, s):                    # lap distance from s to the nearest point of each volume's span
        out = []
        for a in vs:
            b = nxt.get(a, a)
            if a <= s <= b or a <= s + cx.cl["L"] <= b:
                out.append(0.0)
            else:
                out.append(min(cx.sdist(np.array([a]), s).max(), cx.sdist(np.array([b % cx.cl["L"]]), s).max()))
        return np.array(out)
    _, nearest = tree.query(pts)
    lint_flags = wrong = other_legit = 0
    where = Counter()
    for (s, lat), hs, ni in zip(own, hits, nearest):
        if not (hs and cx.sdist(np.array(hs), s).max() > LT.FAR_M):
            continue
        lint_flags += 1
        territory = S[ni]
        if span_dist(hs, territory).max() <= LT.FAR_M:                   # every volume holding it spans its ground
            other_legit += 1
            continue
        wrong += 1
        where[(int(s // 50 * 50), LT.side_of(lat))] += 1
    print(f"lint overlap flags {lint_flags}: {other_legit} are in the volume of the part of the lap whose ground "
          f"they stand on (as they should be), {wrong} are in a far part's volume on their own part's ground")
    for (s, sd), c in sorted(where.items()):
        print(f"   wrong: s {s} {sd}: {c}")
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
