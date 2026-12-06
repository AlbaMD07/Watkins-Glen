"""The race-intro flag camera at Bahrain's range from its target (lesson 24): run inside kmt_run, after introflag.

    python kmt_run.py flagcam --base <pkg dir> --out <dir> --tag <tag>

KMT's cameras_introplacement keeps each camera's offset from the lap as it carries it round (ambience.LapMap), and
introflag then sets the flag scene at Bahrain's offset from the camera's target.  On Watkins Glen the carry left the
flag camera's eye (01_flag_cam_spline) 14.6 m from its target, Bahrain's 26.1: the flag scene 12.1 m from the eye
against Bahrain's 24.5 (lint scene.placement: "range", tolerance 50 %).  The eye is moved back along its own heading
(the horizontal direction from its target) to Bahrain's horizontal range, and set Bahrain's height below its target,
so it films the scene as Bahrain's does; the target and the scene stay.  Its height is kept at least EYE_CLEAR_M over
the collision ground under it.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np

from egoformats.erp import Erp, Resource
from egoformats.track import CODE, DONOR as STOCK
from kuwaitpkg import ambience as AM
from kuwaitpkg import completeness as C
from kuwaitpkg import sceneaudit as S
from kuwaitpkg.assemble import pkg_bytes_fresh
from kuwaitpkg.pkgfmt import get_path

LAYER, EYE, TGT = "cameras_introplacement", "01_flag_cam_spline", "01_flag_cam_spline_target"
EYE_CLEAR_M = 2.0


def _find(by: dict, code: str, name: str):
    r = AM._layer(by, code, LAYER)
    p = C._pkg(r)
    return r, p, next(it for it in get_path(p.root, "instances").items if AM._name(it) == name)


def build(res: list, rep: dict) -> list:
    res = list(res)
    by = {r.name: r for r in res}
    stock, _f, _m = C.load_stock(STOCK)
    eb, tb = (AM._mat(_find(stock, STOCK, n)[2])[3, :3] for n in (EYE, TGT))
    r, p, eye_it = _find(by, CODE, EYE)
    t = AM._mat(_find(by, CODE, TGT)[2])[3, :3]
    M = AM._mat(eye_it)
    e = M[3, :3].copy()
    hb = float(np.linalg.norm((eb - tb)[[0, 2]]))
    dh = (e - t)[[0, 2]]
    dh /= np.linalg.norm(dh)
    new = t.copy()
    new[[0, 2]] = t[[0, 2]] + dh * hb
    new[1] = t[1] - (tb[1] - eb[1])
    g, _ = S.Collision(by).G.hits(new[0], new[2])
    ground = max([y for y in g if y < new[1] + 30], default=None)
    if ground is not None and new[1] < ground + EYE_CLEAR_M:
        new[1] = ground + EYE_CLEAR_M
    M[3, :3] = new
    AM._set_mat(eye_it, M)
    i = next(k for k, x in enumerate(res) if x.name == r.name)
    res[i] = Resource.like(r.name, r, [pkg_bytes_fresh(p)] + [f.data() for f in r.fragments[1:]])
    rep.update(eye_from=[round(float(x), 1) for x in e], eye_to=[round(float(x), 1) for x in new],
               eye_to_target_m=[round(float(np.linalg.norm(t - e)), 1), round(float(np.linalg.norm(t - new)), 1)],
               bahrain_eye_to_target_m=round(float(np.linalg.norm(tb - eb)), 1),
               ground_under_eye=None if ground is None else round(float(ground), 2))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tag", required=True)
    a = ap.parse_args(argv)
    base, out = Path(a.base), Path(a.out)
    e = Erp.read(base / f"{CODE}.erp")
    rep: dict = {}
    res = build(e.resources, rep)
    if out.exists():
        shutil.rmtree(out)
    pk = out / "package"
    shutil.copytree(base, pk, ignore=shutil.ignore_patterns("*.erp"))
    o = Erp(e.version)
    o.resources = res
    o.write(pk / f"{CODE}.erp")
    man = json.loads((pk / "manifest.json").read_text())
    man["version"] = f"0.{a.tag}"
    (pk / "manifest.json").write_text(json.dumps(man, indent=1) + "\n")
    (out / "build_info.json").write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
