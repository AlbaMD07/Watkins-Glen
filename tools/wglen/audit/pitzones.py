"""Pit-lane markup zones on pit_1 in metres, and where the boxes are.  python pitzones.py <erp> [<erp> ...]"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import kmt_run; kmt_run.install()
import sys, numpy as np, re
from egoformats.erp import Erp
from egoformats import bxml
from kuwaitpkg.aigen import ts_knots
from kuwaitpkg.pkgfmt import Pkg, get_path
from scipy.spatial import cKDTree
for path in sys.argv[1:]:
    e = Erp.read(path); by = {r.name: r for r in e.resources}
    code = re.search(r"tracks/([a-z0-9_]+)/", next(n for n in by if n.endswith(".trackmarkup"))).group(1)
    pit = np.array(ts_knots(bxml.parse(next(r for n, r in by.items() if n.endswith("_ai_track.trackspacespline")).fragments[0].data()))["pit_1"])
    L = float(np.sum(np.linalg.norm(np.diff(pit[:, [0, 2]], axis=0), axis=1)))
    tm = bxml.parse(next(r for n, r in by.items() if n.endswith("_common.trackmarkup")).fragments[0].data())
    zones = []
    for m in tm.root.iter():
        if m.name != "MarkupElement" or m.get("SplineName") != "pit_1": continue
        types = sorted({a.get("Type") for a in m.iter() if a.name == "Attribute"})
        zones.append((float(m.get("Start")) * L, float(m.get("End")) * L, ",".join(types)))
    veh = next(r for n, r in by.items() if n.endswith(f"{code}-vehicles.layer"))
    B = []
    for it in get_path(Pkg.parse(veh.fragments[0].data()).root, "instances").items:
        n = str(get_path(it, "name").value).split("$")[-1]
        if re.fullmatch(r"PitBox\d+", n): B.append(np.array(get_path(it, "overrides.WorldObject.transform").as_floats())[[12, 14]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pit[:, [0, 2]], axis=0), axis=1))]
    _, i = cKDTree(pit[:, [0, 2]]).query(np.array(B))
    print(f"== {code}: pit_1 {L:.0f} m, {len(pit)} knots, first knot {pit[0].round(2).tolist()}; boxes {s[i].min():.0f}-{s[i].max():.0f}")
    for a, b, t in sorted(zones): print(f"   {a:7.1f} - {b:7.1f}  {t}")
