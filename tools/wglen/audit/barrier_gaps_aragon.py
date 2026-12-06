"""Dubai's barrier_gaps.py (drawn barriers with no collision within 1.5 m, runs of 6 m or more) on Aragón: the drawn
barriers are Fenryr's (guardrails, tyre walls, concrete walls; Dubai's are EA's core_barr_*), the collision is the
hybrid OBJ's COL_Wall / COL_PitWall.  Runs further than REACH_M from the track are listed apart (car-park rails a car
can't reach).
    python barrier_gaps_aragon.py <kmtrender scene dir> <hybrid collision OBJ> <gamedata> <out json>"""
import json
import sys

import barrier_gaps as BG

BG.DRAWN = ("ac_aragon_grail", "ac_aragon_tyrewall", "ac_gp_tyrewall", "ac_aragon_small_concrete_wall",
            "ac_aragon_concwall", "ac_gp_concwall")
REACH_M = 30.0

if __name__ == "__main__":
    BG.main(*sys.argv[1:])
    rep = json.load(open(sys.argv[4]))
    near = [l for l in rep["lines"] if l["lat_median"] <= REACH_M]
    far = [l for l in rep["lines"] if l["lat_median"] > REACH_M]
    rep["within_reach"] = [{k: v for k, v in l.items() if k != "xz"} for l in near]
    rep["summary"] = {"runs_within_reach": len(near), "metres_within_reach": sum(l["s_to"] - l["s_from"] for l in near),
                      "runs_beyond": len(far)}
    json.dump(rep, open(sys.argv[4], "w"), indent=1)
    print("within", REACH_M, "m:", rep["summary"])
    for l in near:
        print(" ", l["side"], l["s_from"], "-", l["s_to"], "lat", l["lat_median"])
