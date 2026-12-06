"""A lint-sized test package: a built package with a new terrain render and/or a new collision, its textures and
AI data left out (the scene, collision and track-space checks read neither).

    $PY tools/wglen/scenery/mini_package.py <base package dir> <out dir> [--old-terrain e --new-terrain e]
                                             [--trn <code>_terrain_only.erp]
"""
import argparse
import json
import shutil
from pathlib import Path

from egoformats.erp import Erp

DROP_TYPES = {"GfxSurfaceRes", "GfxSRVResource", "AIAcceleration", "AIBrakeSettings", "AIBraking", "AICornering",
              "AICruising", "AIThrottle", "FuelBurnGran", "TyreWearData", "AIVPChar", "VPTimes", "ERSBoost",
              "ERSUseGran", "IBLSH"}

ap = argparse.ArgumentParser()
ap.add_argument("base")
ap.add_argument("out")
ap.add_argument("--old-terrain")
ap.add_argument("--new-terrain")
ap.add_argument("--trn")
a = ap.parse_args()
base, out = Path(a.base), Path(a.out)
e = Erp.read(base / "watkins.erp")
res = list(e.resources)
info = {}
if a.new_terrain:
    old = {r.name for r in Erp.read(a.old_terrain).resources}
    new = Erp.read(a.new_terrain).resources
    i = next(k for k, r in enumerate(res) if r.name in old)
    res = [r for r in res if r.name not in old]
    res[i:i] = new
    info["terrain"] = {"dropped": len(old), "added": len(new)}
if a.trn:
    t = Erp.read(a.trn).resources[0]
    k = [j for j, r in enumerate(res) if r.name == t.name]
    assert len(k) == 1, (t.name, k)
    res[k[0]] = t
    info["trn"] = t.name
n0 = len(res)
res = [r for r in res if r.type not in DROP_TYPES]
info["dropped_types"] = n0 - len(res)
if out.exists():
    shutil.rmtree(out)
out.mkdir(parents=True)
o = Erp(e.version)
o.resources = res
o.write(out / "watkins.erp")
shutil.copy(base / "manifest.json", out / "manifest.json")
print(json.dumps(info))
