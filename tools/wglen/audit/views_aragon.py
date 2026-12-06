"""The lap survey and the off-track survey views for Aragón (constitution Phase 7 / Part III check 10), as Dubai's
data/views_lap.json and views_offtrack.json: kmtrender's drive_views every 250 m at the driver's eye, and from the same
points 15 m up looking 90 m to the left and to the right of travel.
    python views_aragon.py <render package dir (kuwaitc.erp)> <views_lap.json> <views_offtrack.json>"""
import json
import sys
from pathlib import Path

import numpy as np
from kmtrender import views as V


def main(pkg, lap_out, off_out):
    lap = V.drive_views(Path(pkg), every_m=250.0, start_m=100.0, lens=18.0, radius=500.0)
    off = []
    for v in lap:
        e, a = np.array(v["eye"]), np.array(v["at"])
        f = (a - e)[[0, 2]]
        f /= np.linalg.norm(f)
        left = np.array([-f[1], f[0]])
        off.append(dict(v, name=v["name"] + "_ahead", radius=700.0))
        for tag, sg in (("L", 1), ("R", -1)):
            eye = e + [0.0, 15.0, 0.0]
            at = e + [left[0] * sg * 90.0, 2.0, left[1] * sg * 90.0]
            off.append({"name": f"{v['name']}{tag}", "eye": eye.tolist(), "at": at.tolist(), "lens": 20.0, "radius": 700.0})
    Path(lap_out).write_text(json.dumps(lap, indent=1))
    Path(off_out).write_text(json.dumps(off, indent=1))
    print(len(lap), "lap views,", len(off), "off-track views")


if __name__ == "__main__":
    main(*sys.argv[1:])
