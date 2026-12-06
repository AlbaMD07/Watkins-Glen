"""Generated inputs the KMT chain reads, made from the private sources (idempotent; link_game_files.sh runs it).

    python tools/wglen/make_refs.py <repo root>

  work/kmt_out/autopolis_listing.txt        "type size name" per resource of Autopolis 1.1.5 (route4's listing)
  work/kmt_out/autopolis_ui_textures.json   Autopolis's UI texture headers / byte counts / views (route4's check)
  work/a1/lighting/lights_none.json         a daylight fixtures file: KMT's lights.json frame + one near-zero lamp
                                            at the start line (the light-map tools need >= 1 fixture)
"""
import csv
import json
import struct
import sys
from pathlib import Path

from egoformats.erp import Erp


def main(argv):
    R = Path(argv[1])
    out = R / "work/kmt_out"
    out.mkdir(parents=True, exist_ok=True)
    lst, uit = out / "autopolis_listing.txt", out / "autopolis_ui_textures.json"
    ap = R / "third_party_private/autopolis/autopolis.erp"
    # Watkins Glen (lesson 18): the Autopolis listings only when its file is there; the lamp file always
    if ap.exists() and not (lst.exists() and uit.exists()):
        e = Erp.read(ap)
        with open(lst, "w") as f:
            for r in e.resources:
                f.write(f"{r.type:22s} {r.size:10d} {r.name}\n")
        ui = {}
        for r in e.resources:
            if r.name.startswith("eaid://ui_package/") and r.type == "GfxSurfaceRes":
                ui[r.name] = {"u32": list(struct.unpack("<10I", r.fragments[0].data()[:40])),
                              "data": len(r.fragments[1].data())}
            elif r.name.startswith("eaid://ui_package/") and r.type == "GfxSRVResource":
                ui[r.name] = {"srv": r.fragments[0].data().hex()}
        uit.write_text(json.dumps(ui, indent=1))
    ln = R / "work/a1/lighting/lights_none.json"
    if not ln.exists():
        ln.parent.mkdir(parents=True, exist_ok=True)
        d = json.loads((R / "vendor/kuwait-f1-mod/builds/scenery_v0/lights.json").read_text())
        lamp = dict(d["lights"][0])
        gd = R / "work/wg_v1/gamedata/centerline.csv"
        r0 = next(csv.DictReader(open(gd))) if gd.exists() else {"x": 0, "y": 0, "z": 0}
        lamp.update(x=float(r0["x"]), y=float(r0["y"]), z=float(r0["z"]) + 6, lumens=1000, peak_candela=2000, watts=10)
        d.update(lights=[lamp], counts={}, note_aragon="daylight track: one lamp for the georeference only")
        ln.write_text(json.dumps(d, indent=1))
    print("refs ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
