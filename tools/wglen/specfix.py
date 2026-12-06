"""Mirror the default spectator cameras across their pit box, as Aragón's pit set is mirrored from Bahrain's.

    python tools/wglen/specfix.py <pkg dir> <out pkg dir>

camtrack places cameras_spectator's spec_default_1 / spectator_default_1 at Bahrain's offset from pit box 2.
Bahrain's pit lane is on the driver's right, Aragón's on the left (f1garages lays the garages mirrored), so at
Bahrain's offset the camera looked through EA's garage_main_a (lint scene.placement: blocked; Bahrain's is clear).
Each camera's transform is taken into pit box 2's frame, reflected across the box's local x (position and
orientation: S M S keeps it a rotation), and put back.

0.40: mirrored, the camera stands on the pit wall's line (a piece centre 0.12 m off its sight line, 0.7 m in front: lint
scene.placement "blocked" once the pit wall's pieces shifted; 0.39 passed by 0.61 m, by luck).  It moves CLEAR_M along
its sight line to pit box 2 (height and aim kept): past the wall's far face, nothing between it and the box.
"""
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kmt_run  # noqa: E402

kmt_run.install()
from egoformats.erp import Erp, Resource  # noqa: E402
from kuwaitpkg.assemble import pkg_bytes_fresh  # noqa: E402
from kuwaitpkg.pkgfmt import Pkg, Val, get_path, set_path  # noqa: E402

CAMS = ("spec_default_1", "spectator_default_1")
CLEAR_M = 2.0
CODE = kmt_run.CODE


def mat(v):
    return np.array(v.as_floats(), float).reshape(4, 4)


def garage_heading(e, by) -> int:
    """0.44 (the user's practice session: "drive out ... immediately struck the barrier where the team principal and
    engineers sit"; driving in "it passed my garage ... did an impossible 360 and drove to the garage the wrong
    direction"): each F1Garage<n> (where the game drives a car into / out of its garage) faces, in Bahrain, along the
    pit lane's travel turned 12 deg towards its garage (the way a car arrives).  f1garages rotates Bahrain's garage set
    onto Aragon's other side of the lane, so ours faced against travel (168 deg in the box's frame; Kyalami's the same):
    the car was steered in from the far end and out upstream.  Each F1Garage is reflected in its pit box's frame across
    the box's x axis (its yaw theta -> 180 - theta, z -> -z, built as a rotation): along travel, turned towards our garages."""
    boxes = {}
    for r in e.resources:
        if r.name.endswith(f"/{CODE}-vehicles.layer"):
            for it in get_path(Pkg.parse(r.fragments[0].data()).root, "instances").items:
                nm = get_path(it, "name").text().split("$")[-1]
                if nm.startswith("PitBox"):
                    boxes[nm] = mat(get_path(it, "overrides.WorldObject.transform"))
    n = 0
    for r in list(e.resources):
        if not (r.type == "WOInstances" and "vehicles" in r.name.split("/")[-1]):
            continue
        p = Pkg.parse(r.fragments[0].data())
        changed = False
        for it in get_path(p.root, "instances").items:
            if not get_path(it, "name").text().split("$")[-1].startswith("F1Garage"):
                continue
            M = mat(get_path(it, "overrides.WorldObject.transform"))
            box = min(boxes.values(), key=lambda B: np.linalg.norm((B[3, :3] - M[3, :3])[[0, 2]]))
            L = M @ np.linalg.inv(box)
            if L[2, 2] > 0:                       # already along travel
                continue
            th = np.arctan2(L[2, 0], L[2, 2])            # yaw of its facing in the box's frame (168 deg)
            th2 = np.pi - th                              # reflected across the box's x axis: z -> -z (12 deg)
            sc = float(np.linalg.norm(L[0, :3]))
            L2 = np.eye(4)
            L2[0, :3] = [np.cos(th2) * sc, 0.0, -np.sin(th2) * sc]
            L2[1, :3] = L[1, :3]
            L2[2, :3] = [np.sin(th2) * sc, 0.0, np.cos(th2) * sc]
            L2[3, :3] = [L[3, 0], L[3, 1], -L[3, 2]]
            M2 = L2 @ box
            set_path(it, "overrides.WorldObject.transform", Val.mat4([float(x) for x in M2.reshape(-1)]))
            n += 1
            changed = True
        if changed:
            e.resources[by[r.name]] = Resource.like(r.name, r, [pkg_bytes_fresh(p)])
    print(f"{n} F1Garage placements turned to face along the pit lane's travel")
    return n


def main(argv):
    src, dst = Path(argv[1]), Path(argv[2])
    e = Erp.read(src / f"{CODE}.erp")
    by = {r.name: i for i, r in enumerate(e.resources)}
    veh = next(r for r in e.resources if r.name.endswith(f"/{CODE}-vehicles.layer"))
    box = None
    for it in get_path(Pkg.parse(veh.fragments[0].data()).root, "instances").items:
        if get_path(it, "name").text().endswith("$PitBox2"):
            box = mat(get_path(it, "overrides.WorldObject.transform"))
    assert box is not None, "no PitBox2"
    S = np.diag([-1.0, 1.0, 1.0, 1.0])
    n = 0
    for r in list(e.resources):
        if not r.name.endswith(f"/{CODE}-cameras_spectator.layer"):
            continue
        p = Pkg.parse(r.fragments[0].data())
        for it in get_path(p.root, "instances").items:
            if get_path(it, "name").text().split("$")[-1] in CAMS:
                M = mat(get_path(it, "overrides.WorldObject.transform"))
                L = M @ np.linalg.inv(box)              # row-vector convention: world = local @ box
                M2 = (S @ L @ S) @ box
                d = box[3, [0, 2]] - M2[3, [0, 2]]
                M2[3, [0, 2]] += CLEAR_M * d / np.linalg.norm(d)
                set_path(it, "overrides.WorldObject.transform", Val.mat4([float(x) for x in M2.reshape(-1)]))
                n += 1
        e.resources[by[r.name]] = Resource.like(r.name, r, [pkg_bytes_fresh(p)])
    n += garage_heading(e, by)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.erp"))
    e.write(dst / f"{CODE}.erp")
    print(f"{n} spectator cameras mirrored across pit box 2, moved {CLEAR_M} m towards it")
    return 0 if n else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
