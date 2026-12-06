"""A brake line inserted where a corner needs a second one (Kyalami's way: in-between ids), its race-AI speed scaled.

    python kmt_run.py brake_insert <pkg dir> <gamedata> <out pkg dir> <new id>:<after id>:<lap m>:<factor> ...

0.45 (the user, 19 Nov: "some of the AI tend to have problems around turn 8-9-10"; the 0.43 race, work/audit/rec_1118):
2 of 80 AI laps ran 4-9 m off on the exit of T8's fast second arc (s 2,420 R; no car within 30 m), the pack 244-256
km/h there, 13-15 km/h faster than the user, 2.5 m from the line.  In a race the AI takes its corner speeds from the
brake lines (Dubai lesson 64), each team's curvature_modifiers scaling the speed it allows for the line's curvature;
T8 has one line (id 70, its first apex, s 1,990) and none on the second arc.  The new line goes on the main route's gate
nearest <lap m>; in every team's brakelinesettings (slicks and wets) it is a copy of <after id>'s settings with every
curvature modifier times <factor> (kept inside EA's 0.81-1.50), placed after it.  Records, gates, routes unchanged.
"""
from __future__ import annotations

import copy
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from egoformats import bxml
from egoformats.erp import Erp
from egoformats.track import CODE
from kuwaitpkg import aigen as A

EA_RANGE = (0.81, 1.50)


def centreline(gd: Path):
    import csv
    r = list(csv.DictReader(open(gd / "centerline.csv")))
    return np.array([float(x["s_m"]) for x in r]), np.array([[float(x["x"]), -float(x["y"])] for x in r])


def main(pkg, gd, out, *specs):
    pkg, gd, out = Path(pkg), Path(gd), Path(out)
    S, C = centreline(gd)
    tc = cKDTree(C)
    e = Erp.read(pkg / f"{CODE}.erp")
    res = e.resources
    si = next(i for i, r in enumerate(res) if r.type == "AISplineData")
    doc = bxml.parse(res[si].fragments[0].data())
    sp = A.load_spline(doc)
    main_gates = [g for g in sp.pos if g < 900]
    lap = {g: float(S[tc.query(sp.pos[g][[0, 2]])[1]]) for g in main_gates}
    have = {b for b, _ in sp.brake}
    plan, rep = [], {"lines": {}}
    bl_root = doc.root.find("brake_lines")
    for spec in specs:
        nid, after, m, f = spec.split(":")
        nid, after, m, f = int(nid), int(after), float(m), float(f)
        if nid in have:
            raise SystemExit(f"brake line {nid} exists already")
        if after not in have:
            raise SystemExit(f"no brake line {after} to copy")
        g = min(main_gates, key=lambda q: abs(lap[q] - m))
        els = list(bl_root.elements())
        k = next(i for i, x in enumerate(els) if int(x.get("id")) == after)
        new = copy.deepcopy(els[k])
        new.set("id", str(nid))
        new.set("gate_id", str(g))
        bl_root.children.insert(bl_root.children.index(els[k]) + 1, new)
        plan.append((nid, after, f))
        rep["lines"][str(nid)] = {"gate": g, "lap_m": round(lap[g]), "copy_of": after, "factor": f}
    res[si] = A.replace_data(res[si], [bxml.encode_stream(doc), bxml.string_stats(doc)])
    n = 0
    for i, r in enumerate(res):
        if r.type != "AIBrakeSettings":
            continue
        d = bxml.parse(r.fragments[0].data())
        for ts in d.root.elements():
            lines = list(ts.elements("brake_line"))
            if not lines:
                continue
            for nid, after, f in plan:
                src = next((x for x in lines if int(x.get("id")) == after), None)
                if src is None:
                    continue
                new = copy.deepcopy(src)
                new.set("id", str(nid))
                for grp in new.elements("curvature_modifiers"):
                    for row in grp.elements():
                        row.set("modifier", f"{float(np.clip(float(row.get('modifier')) * f, *EA_RANGE)):.6f}")
                ts.children.insert(ts.children.index(src) + 1, new)
        res[i] = A.replace_data(r, [bxml.encode_stream(d), bxml.string_stats(d)])
        n += 1
    rep["brake_settings_resources"] = n
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(pkg, out, ignore=shutil.ignore_patterns("*.erp"))
    e.write(out / f"{CODE}.erp")
    (out.parent / "brake_insert.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep))


if __name__ == "__main__":
    main(*sys.argv[1:])
