"""Aragón: the solved line ($PACE_WORK/line_cache.npz) against the collision, every 1 m: how much asphalt (SDT+, paint
MKNG counted as asphalt: lesson 5) is free either side of the car's centre, out to 3 m in 0.1 m steps.  Pass mark:
no point under 1.4 m (the 1.5 m rule, SHRINK_M).  Reports what blocks.  Output: margin3.txt (apex_margin.py reads it)."""
import collections, csv, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ar_common as C
import kuwaitpkg.lint as L
W = C.WORK
cx = L.Ctx(C.PKG, C.GAMEDATA)
d = np.load(W / "line_cache.npz")
P = d["xy"] + d["nrm"] * d["n"][:, None]
cl = list(csv.DictReader(open(W / "gamedata_asph/centerline.csv"))); Z = np.array([float(r["z"]) for r in cl])
s = d["s"]; Zs = np.interp(s, [float(r["s_m"]) for r in cl], Z)
seg = np.linalg.norm(np.roll(P, -1, 0) - P, axis=1)
bad, mins, WHO = [], [], collections.Counter()
for i in range(len(P)):
    t = (P[(i + 1) % len(P)] - P[i]) / seg[i]; nn = np.array([-t[1], t[0]])
    for f in np.arange(0, 1, 1 / max(1, int(seg[i]))):
        p = P[i] + (P[(i + 1) % len(P)] - P[i]) * f
        free, blk = [], []
        for sg in (1, -1):
            last, who = 0.0, None
            for dd in np.arange(0, 3.01, 0.1):
                q = p + nn * sg * dd; h, sid = cx.top(q[0], -q[1], Zs[i], window=3.0)
                if sid not in ("SDT+", "MKNG"):
                    who = sid; break
                last = dd
            free.append(last); blk.append(who)
        mins.append(min(free))
        if min(free) < 1.4:
            WHO[blk[int(np.argmin(free))]] += 1
            bad.append((round(float(s[i] + f * seg[i])), round(free[0], 1), round(free[1], 1)))
out = [f"blocking surfaces: {dict(WHO)}", f"{len(mins)} points; free asphalt min {min(mins):.1f} m, "
       f"median {np.median(mins):.1f} m; under 1.4 m at {len(bad)}"] + [f"  s {b[0]} free L {b[1]} R {b[2]}" for b in bad]
(W / "margin3.txt").write_text("\n".join(out) + "\n")
print("\n".join(out[:60]))
