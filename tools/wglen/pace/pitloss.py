"""Pit-lane time loss (Sochi's pitloss.py, records read as EA lays them out: main-loop sample i at route s
O + i L / (n - 1), O = gate 0 to the timing line, vporigin.origin): the pit block's time minus the main block's time
between the branch and the rejoin (McLaren 2026 median record).  Stock range 12-29 s.

    python pitloss.py <watkins.erp> [...]          (no arguments: the library's stock tracks)"""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ar_common as C
from egoformats.erp import Erp
from kuwaitpkg import aigen as A
import vporigin


def loss(res):
    sp = C.ai_res(res); O = vporigin.origin(res)
    r = next(x for x in res if x.type == "VPTimes" and "/mclaren/" in x.name)
    b = A.vpt_parse(r.fragments[0].data())
    T = np.stack([x["t"] for x in b[0]["recs"]]); k = np.argsort(T[:, -1])[len(T) // 2]
    tm = T[k]; tp = b[1]["recs"][k]["t"]
    L = sp.main.L; n = len(tm)
    s_b = float(sp.main.s[sp.main.gates.index(sp.pit.gates[0])]); s_r = float(sp.main.s[sp.main.gates.index(sp.pit.gates[-1])])
    S = np.arange(n) * L / (n - 1)
    tb, tr = np.interp((s_b - O) % L, S, tm), np.interp((s_r - O) % L, S, tm)
    main = (tr - tb) % tm[-1]
    return float(tp[-1]), float(main), float(tp[-1] - main)


items = [(p, Erp.read(p).resources) for p in sys.argv[1:]] if len(sys.argv) > 1 else \
    [(d.name, Erp.read(d / f"{d.name}_ai_common.erp").resources + Erp.read(d / f"{d.name}_mclaren_2026.erp").resources) for d in C.stock_tracks()]
out = []
for name, res in items:
    p, m, l = loss(res); out.append(l)
    print(f"{str(name).split('/work/')[-1]:40s} pit {p:.1f} s, main {m:.1f} s, loss {l:.1f} s")
if len(out) > 1:
    print(f"range {min(out):.1f} .. {max(out):.1f} s, median {np.median(out):.1f}")
