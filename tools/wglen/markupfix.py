"""Aragón's per-corner HUD markup to EA's convention (0.26; the constitution's audit, check 7):

  suggested gear   Dubai's rule (gearzones.py, lesson 53: from 150 m before the braking point to 70 m past the slowest
                   point, never into the previous zone, `gear` empty, radius modifier by the slowest speed; EA's Bahrain
                   starts them a median ~160 m before braking), one zone per official turn a human brakes for (a 15 km/h
                   drop on lapsim's human trace: Dubai's 121 m minima merged T8 into T9 and T14 into T15 here).  KMT's
                   markup.build_markup had started them 10-58 m before braking at T1, T5, T12 and T16 (gear mid-corner).
  line display     a `drl` zone may not cross the timing line (KMT, Sochi 1.1.0): drl_10 ran 5310 -> 292 m; any such
                   zone is split into two that meet at the line.

    python markupfix.py <package dir> <gamedata> <out package dir>"""
import csv
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


LEAD_M, TAIL_M, GAP_M, MIN_DROP_KMH = 150.0, 70.0, 10.0, 15.0     # Dubai's gearzones.py; a corner = a 15 km/h drop


def braking_corners(pkg, gd):
    """Per official turn: where a human on EA's car starts braking for it and where it is slowest (lapsim's human
    trace).  Dubai's gearzones finds corners as 121 m minima and so merges T8 into T9 and T14 into T15 here."""
    import numpy as np
    import lapsim
    try:
        lapsim.simulate(pkg, gd, quiet=True, gear_from_recordings=False)
    except Exception:                                  # its turn table is Dubai's; the traces are set before it
        pass
    lap, v = lapsim.LAST["lap"], lapsim.LAST["human"]
    o = np.argsort(lap)
    lap, v = lap[o], v[o]
    n, L = len(lap), float(lap[-1])
    out = []
    for r in csv.DictReader(open(ROOT / "tracks/watkins_glen/corners_official.csv")):
        apex = float(r["apex_s"])
        m = int(np.argmin(np.abs(((lap - apex + L / 2) % L) - L / 2)))
        m0 = m
        while abs(m - m0) < 60:                         # downhill to the corner's own slowest point (sim 1 m steps)
            if v[(m - 1) % n] < v[m % n]:
                m -= 1
            elif v[(m + 1) % n] < v[m % n]:
                m += 1
            else:
                break
        m %= n
        j = m
        while v[(j - 1) % n] >= v[j % n] - 1e-4 and (m - j) < 800:   # back while it keeps rising (or level: the
            j -= 1                                                    # sim's speeds come in plateaus)
        while j < m and v[(j + 1) % n] >= v[j % n] - 1e-4:            # a level stretch before braking isn't braking
            j += 1
        DROPS[r["label"]] = round(float(v[j % n] - v[m]))
        if v[j % n] - v[m] >= MIN_DROP_KMH:
            out.append({"turn": r["label"], "brake_at": float(lap[j % n]), "min_at": float(lap[m]), "min": float(v[m])})
    return sorted(out, key=lambda c: c["brake_at"])


DROPS = {}


def gear_zones(res, gd, corners):
    import copy
    import numpy as np
    from egoformats import bxml
    from kuwaitpkg import aigen as A
    kn = A.ts_knots(bxml.parse(next(r for r in res if r.type == "TrackSpace").fragments[0].data()))["maintrack"]
    cl = list(csv.DictReader(open(Path(gd) / "centerline.csv")))
    S = np.array([float(r["s_m"]) for r in cl])
    P = np.array([[float(r["x"]), float(r["z"]), -float(r["y"])] for r in cl])
    Lc = S[-1]

    def frac(s):
        return A.spline_fraction(kn, P[int(np.argmin(np.abs(S - (s % Lc))))])
    i_tm = next(i for i, r in enumerate(res) if r.type == "TM")
    tm = bxml.parse(res[i_tm].fragments[0].data())
    ml = tm.root.find("MarkupList")
    is_g = lambda m: any(a.get("Type") == "suggested_gear" for a in m.iter() if a.name == "Attribute")   # noqa: E731
    old = [m for m in ml.elements() if is_g(m) and m.get("SplineName") == "maintrack"]
    proto, pos = old[0], ml.children.index(old[0])
    ids = {id(m) for m in old}
    ml.children = [c for c in ml.children if id(c) not in ids]
    new, rep, prev_end = [], [], -1e9
    for k, c in enumerate(corners):
        a = max(c["brake_at"] - LEAD_M, prev_end + GAP_M, 0.0)            # never across the timing line
        nxt = corners[k + 1]["brake_at"] if k + 1 < len(corners) else Lc + LEAD_M
        # in a complex (the next braking within TAIL_M + LEAD_M) hand over at the slowest point + 10 m, so the next
        # corner's gear shows from there (T8 -> T9, T14 -> T15), never past the next braking point
        b = min(c["min_at"] + TAIL_M, max(c["min_at"] + 10.0, nxt - LEAD_M), nxt - GAP_M, Lc - 1)
        prev_end = b
        rm = "0.9" if c["min"] < 110 else "0.95" if c["min"] < 170 else "1.0"
        el = copy.deepcopy(proto)
        el.set("Name", f"gear_{(k + 1) * 10}"); el.set("Start", f"{frac(a):.5f}"); el.set("End", f"{frac(b):.5f}")
        for p in el.iter():
            if p.name == "Property" and p.get("Type") == "gear":
                p.set("Value", "")
            if p.name == "Property" and p.get("Type") == "radius_modifier":
                p.set("Value", rm)
        new.append(el)
        rep.append({"turn": c["turn"], "zone_m": [round(a), round(b)], "before_braking_m": round(c["brake_at"] - a),
                    "radius_modifier": rm, "handover": a > c["brake_at"] - LEAD_M + 1e-6 and a > 0.0})
    ml.children[pos:pos] = new
    res[i_tm] = A.replace_data(res[i_tm], [bxml.encode_stream(tm)] + [f.data() for f in res[i_tm].fragments[1:]])
    return {"old": len(old), "zones": rep}


def split_drl(res):
    import copy
    from egoformats import bxml
    from kuwaitpkg import aigen as A
    i = next(i for i, r in enumerate(res) if r.type == "TM")
    tm = bxml.parse(res[i].fragments[0].data())
    ml = tm.root.find("MarkupList")
    split = []
    for m in list(ml.elements()):
        if m.get("SplineName") != "maintrack" or not any(a.get("Type") == "drl" for a in m.iter() if a.name == "Attribute"):
            continue
        if float(m.get("Start")) <= float(m.get("End")):
            continue
        m2 = copy.deepcopy(m)
        m.set("End", "1.00000")
        m2.set("Start", "0.00000")
        m2.set("Name", m.get("Name") + "_b")
        ml.children.insert(ml.children.index(m) + 1, m2)
        split.append(m.get("Name"))
    res[i] = A.replace_data(res[i], [bxml.encode_stream(tm)] + [f.data() for f in res[i].fragments[1:]])
    return split


def main(pkg, gd, out):
    from egoformats.erp import Erp
    from egoformats.track import CODE
    e = Erp.read(Path(pkg) / f"{CODE}.erp")
    rep = {"gear": gear_zones(e.resources, gd, braking_corners(pkg, gd)), "drl_split_at_the_line": split_drl(e.resources),
           "drop_kmh_per_turn": DROPS}
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(pkg, out, ignore=shutil.ignore_patterns("*.erp"))
    e.write(out / f"{CODE}.erp")
    (out.parent / "markupfix.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep))
    # the gate (constitution Part III check 7): no drl zone across the line; every gear zone >= 120 m ahead of its
    # braking, or a complex hand-over (it starts right after the previous corner's slowest point)
    bad = [z for z in rep["gear"]["zones"] if z["before_braking_m"] < 120 and not z.get("handover")]
    if bad or crossing(e.resources):
        print("FAIL markup gate:", bad, "drl across the line:", crossing(e.resources))
        return 1
    print("PASS markup gate")
    return 0


def crossing(res):
    from egoformats import bxml
    tm = bxml.parse(next(r for r in res if r.type == "TM").fragments[0].data())
    return [m.get("Name") for m in tm.root.find("MarkupList").elements() if m.get("SplineName") == "maintrack"
            and any(a.get("Type") == "drl" for a in m.iter() if a.name == "Attribute")
            and float(m.get("Start")) > float(m.get("End"))]


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
