"""Road bumps: our collision's height profile along the lap against Fenryr's AC road surface (physics.kn5 ASPH).

    python tools/wglen/qa/bumps.py <pkg dir> <gamedata> <out dir>

Samples the top road height every 0.25 m along lines at lateral offsets -4, -2, 0, 2, 4 m (and the racing line), in
both surfaces. Per line: the residual after a 10 m running mean (what a car feels as bumps; the long hills cancel),
its RMS, the number of vertical steps > 1 / 2 / 5 cm between neighbours 0.25 m apart, and the 20 worst places
(s, offset, step in cm, ours vs AC). The AC frame is the game's (identity alignment), so AC heights compare directly.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import kmt_run  # noqa: E402

kmt_run.install()
from acformats import kn5  # noqa: E402
from egoformats.trnquery import Ground  # noqa: E402
from kuwaitpkg.lint import Ctx  # noqa: E402

ROOT = HERE.parents[1]
STEP = 0.25
OFFS = (-4.0, -2.0, 0.0, 2.0, 4.0)


def ac_road():
    k = kn5.read(str(ROOT / "third_party_private/wg_ac/physics.kn5"), load_textures=False)
    T = []
    import re
    for node, _m in k.world_meshes():
        if node.verts is None or not re.match(r"^\d*(ASPH|KERB|PITS)", node.name):
            continue
        v = np.asarray(node.verts["pos"], float)
        T.append(v[np.asarray(node.indices).reshape(-1, 3)])
    return Ground(np.concatenate(T), min_ny=0.3)


def top(g, x, z, yref, win=3.0):
    h, _ = g.hits(float(x), float(z))
    h = np.asarray(h, float)
    h = h[np.abs(h - yref) < win]
    return float(h.max()) if len(h) else np.nan


def line(cx, lat):
    C, N, Y, S = cx.cl["C"], cx.cl["N"], cx.cl["Y"], cx.cl["S"]
    s = np.arange(0, cx.cl["L"], STEP)
    i = np.minimum(np.searchsorted(S, s, side="right") - 1, len(S) - 1)
    f = (s - S[i])[:, None]
    j = (i + 1) % len(S)
    T = C[j] - C[i]
    T /= np.linalg.norm(T, axis=1)[:, None]
    P = C[i] + T * f + N[i] * lat
    return s, P, Y[i]


def stats(s, h, lat):
    ok = ~np.isnan(h)
    hh = np.interp(np.arange(len(h)), np.nonzero(ok)[0], h[ok])
    res = hh - uniform_filter1d(hh, int(10 / STEP), mode="wrap")
    d = np.abs(np.diff(hh))
    return {"rms_mm": round(float(np.sqrt((res ** 2).mean()) * 1000), 2),
            "steps_1cm": int((d > 0.01).sum()), "steps_2cm": int((d > 0.02).sum()), "steps_5cm": int((d > 0.05).sum()),
            "missing": int((~ok).sum())}, d


def main(argv):
    pkg, gd, out = Path(argv[1]), Path(argv[2]), Path(argv[3])
    out.mkdir(parents=True, exist_ok=True)
    cx = Ctx(pkg, gd)
    ac = ac_road()
    rep, worst = {}, []
    for lat in OFFS:
        s, P, Y = line(cx, lat)
        ours = np.array([cx.top(p[0], p[1], y)[0] or np.nan for p, y in zip(P, Y)], float)
        theirs = np.array([top(ac, p[0], p[1], y) for p, y in zip(P, Y)], float)
        a, da = stats(s, ours, lat)
        b, db = stats(s, theirs, lat)
        rep[f"{lat:+.0f}"] = {"ours": a, "ac": b}
        for k in np.argsort(-da)[:40]:
            worst.append((float(da[k]), round(float(s[k]), 1), lat, round(float(db[k]) * 100, 2)))
        print(f"{lat:+.0f} m  ours {a}  ac {b}", flush=True)
    worst.sort(reverse=True)
    rep["worst"] = [{"s": w[1], "lat": w[2], "ours_cm": round(w[0] * 100, 2), "ac_cm": w[3]} for w in worst[:30]]
    (out / "bumps.json").write_text(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
