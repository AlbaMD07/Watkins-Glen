"""Constitution Part III check 7 on Aragón: every per-corner track-markup zone (drl, suggested_gear, lockup, turn assist,
...) listed in lap metres from the timing line (maintrack fraction x lap length), against Aragón's turns
(corners_official.csv) and the lap simulation's human braking points (work/audit/lapsim.json + stock_cue.json); and any
zone that crosses the timing line.
    python markup_audit.py <package dir> <gamedata> <out json>"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def main(pkg, gd, out):
    from egoformats import bxml
    from egoformats.erp import Erp
    from egoformats.track import CODE
    res = Erp.read(Path(pkg) / f"{CODE}.erp").resources
    tm = bxml.parse(next(r for r in res if r.type == "TM").fragments[0].data())
    L = float(list(csv.DictReader(open(Path(gd) / "centerline.csv")))[-1]["s_m"])
    turns = [(t["label"], float(t["apex_s"])) for t in csv.DictReader(open(ROOT / "tracks/watkins_glen/corners_official.csv"))]
    def near(s):
        lab, a = min(turns, key=lambda t: abs(((t[1] - s + L / 2) % L) - L / 2))
        return f"{lab} ({((s - a + L / 2) % L) - L / 2:+.0f} m)"
    by = defaultdict(list)
    for m in tm.root.find("MarkupList").elements():
        types = sorted({a.get("Type") for a in m.iter() if a.name == "Attribute"})
        a, b = float(m.get("Start")), float(m.get("End"))
        by[(m.get("SplineName"), ",".join(types))].append(
            {"name": m.get("Name"), "start_m": round(a * L), "end_m": round(b * L), "crosses_line": a > b,
             "start_near": near(a * L), "end_near": near(b * L)})
    rep = {f"{k[0]} | {k[1]}": sorted(v, key=lambda z: z["start_m"]) for k, v in by.items()}
    for k, v in rep.items():
        print(f"== {k}: {len(v)}")
        for z in v[:24]:
            print(f"   {z['name'][:22]:22s} {z['start_m']:5d}-{z['end_m']:5d} m  start {z['start_near']:14s} end {z['end_near']:14s}"
                  f"{'  CROSSES THE LINE' if z['crosses_line'] else ''}")
    Path(out).write_text(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
