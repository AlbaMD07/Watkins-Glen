"""The game hands the car back where the pit exit meets the track, as EA's Bahrain does (0.41).

    python kmt_run.py pit_merge <pkg dir> <gamedata dir> <out pkg dir>

The pit zones plr_pit_trgr (the game drives the player's car), pitlane_exit_zone and show_pitstop_zone ran to the end
of pit_1 (1.0), but Aragón's pit_1 runs on ~170 m on the race track after its exit meets it: the game kept driving the
car out on the track.  Bahrain ends all three at 0.8625 of pit_1, before its merge; KMT test H11: zones to 1.0 froze
Time Trial on a black screen when the player came back into the pits (kuwaitpkg.pitlimit.END_AT_MERGE, which KMT
defines; nothing in our build called it).  The merge: the first point after the pit boxes where the pit lane's centre
comes within CAR_CLEAR_M of the track's edge (a car's half width: the car touches the track); KMT's end_at_merge ends
the three zones there.  Only the track markup changes.
"""
from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from egoformats.erp import Erp
from egoformats.track import CODE
from kuwaitpkg import pitlimit as PL

CAR_CLEAR_M = 1.0


def merge_xy(gd: Path):
    cl = list(csv.DictReader(open(gd / "centerline.csv")))
    C = np.array([[float(r["x"]), float(r["y"])] for r in cl])
    N = np.array([[float(r["nx"]), float(r["ny"])] for r in cl])
    WL = np.array([float(r["width_left_m"]) for r in cl])
    WR = np.array([float(r["width_right_m"]) for r in cl])
    pl = list(csv.DictReader(open(gd / "pit_lane.csv")))
    P = np.array([[float(r["x"]), float(r["y"])] for r in pl])
    s = np.array([float(r["s_pit_m"]) for r in pl])
    boxes = list(csv.DictReader(open(gd / "pit_boxes.csv")))
    bx = np.array([[float(b["x"]), float(b["y"])] for b in boxes])
    s_box = s[cKDTree(P).query(bx)[1]].max()
    _, i = cKDTree(C).query(P)
    lat = ((P - C[i]) * N[i]).sum(1)
    outside = np.where(lat > 0, lat - WL[i], -lat - WR[i])            # + : beyond the track's edge
    after = np.where((s > s_box) & (outside < CAR_CLEAR_M))[0]
    if not len(after):
        raise SystemExit("the pit lane never meets the track after the boxes")
    k = int(after[0])
    return P[k], {"s_pit_m": round(float(s[k]), 1), "s_last_box_m": round(float(s_box), 1),
                  "pit_lane_m": round(float(s[-1]), 1), "xy": [round(float(v), 3) for v in P[k]]}


ENTRY_ZONES = ("pit_lane_entry_zone", "pit_ent_osd")


def entry_off_road(res):
    """0.52 (the user, 25 Nov: practice programmes failed "because they think I have entered the pit" on the racing line
    just before the pit entry, a banner with the speed and the distance to the pit line; only the track's far edge
    stayed clear).  KMT markup starts pit_lane_entry_zone / pit_ent_osd at 0.04 of pit_1 (pit s 41 here); Aragón's pit_1
    runs on the race track's road (between the main list's track limits) until pit s ~214, so 2,584 m2 of race road was
    entry zone.  Kyalami starts them 41 m after its pit_1 leaves the road (none of its road is), Bahrain 31 m before
    (the last ~31 m).  Here they start where pit_1 leaves the road for good before the limiter; their end (the limiter)
    stays.  Returns the new resources and the report."""
    from matplotlib.path import Path as MP
    from egoformats import bxml
    from kuwaitpkg import aigen as A
    by = {r.name: r for r in res}
    K = np.asarray(A.ts_knots(bxml.parse(next(r for n, r in by.items() if n.endswith("_ai_track.trackspacespline"))
                                         .fragments[0].data()))["pit_1"])[:, [0, 2]]
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(K, axis=0), axis=1))]
    ss = np.arange(0.0, seg[-1], 1.0)
    P = np.c_[np.interp(ss, seg, K[:, 0]), np.interp(ss, seg, K[:, 1])]
    doc = bxml.parse(next(r for n, r in by.items() if n.endswith(".trackspacedata")).fragments[0].data())
    on = np.zeros(len(P), bool)
    for vl in doc.root.elements("VolumeList"):
        if vl.get("type") != "main":
            continue
        for v in vl.elements():
            g = v.find("Gates").elements()
            pt = lambda a, k: np.array([float(c) for c in g[a].get(f"point{k}").split(",")])[[0, 2]]   # noqa: E731
            on |= MP(np.array([pt(0, 2), pt(0, 3), pt(1, 3), pt(1, 2)])).contains_points(P)
    tmr = next(r for n, r in by.items() if n.endswith("_common.trackmarkup"))
    tm = bxml.parse(tmr.fragments[0].data())
    els = [m for m in tm.root.iter() if m.name == "MarkupElement" and m.get("SplineName") == "pit_1"
           and {a.get("Type") for a in m.iter() if a.name == "Attribute"} & set(ENTRY_ZONES)]
    end = min(float(m.get("End")) for m in els) * seg[-1]
    k = np.where(on & (ss < end))[0]
    split = float(ss[k.max()] + 1.0) if len(k) else float(ss[0])
    if split > end - 5.0:
        raise SystemExit(f"pit_1 is on the race road until {split:.0f} m, {end - split:.1f} m before the limiter")
    f = round(split / seg[-1], 5)
    was = {}
    for m in els:
        was[m.get("Name") or m.get("name") or str(len(was))] = (round(float(m.get("Start")) * seg[-1], 1), round(end, 1))
        m.set("Start", f"{f:g}")
    new = A.replace_data(tmr, [bxml.encode_stream(tm)])
    return [new if r.name == tmr.name else r for r in res], {
        "entry_zones_from_m": round(split, 1), "entry_zones_were_m": was, "pit_1_m": round(float(seg[-1]), 1)}


def main(pkg, gd, out):
    pkg, gd, out = Path(pkg), Path(gd), Path(out)
    xy, rep = merge_xy(gd)
    e = Erp.read(pkg / f"{CODE}.erp")
    res, r2 = PL.end_at_merge(list(e.resources), tuple(xy))
    rep.update(r2)
    res, r3 = entry_off_road(res)
    rep.update(r3)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(pkg, out, ignore=shutil.ignore_patterns("*.erp"))
    e.resources = res
    e.write(out / f"{CODE}.erp")
    print(json.dumps(rep, indent=1))
    if set(rep["changed"]) != set(PL.END_AT_MERGE):
        raise SystemExit(f"expected {PL.END_AT_MERGE} to end at the merge, changed {sorted(rep['changed'])}")


if __name__ == "__main__":
    main(*sys.argv[1:])
