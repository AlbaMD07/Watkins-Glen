"""A neutral world light map for a daylight circuit (MotorLand Aragón has no floodlights).

    python tools/wglen/daylight_lightmap.py <gamedata> <lights.json (>= 1 fixture, georef only)> <code> <out dir>

KMT's world_lightmap.py `kuwait` scales its floodlight model to Bahrain's on-track median, which divides by
zero without lights.  This reuses its georeference, texture container and BC6H encoder, and fills the map with
a constant ambient level (Bahrain's unlit desert reads 0.2-0.6; 0.3 here), so nothing glows at dusk.
Writes <code>_world_light_map.erp, world_light_map_float16.npz and world_light_map.json (the lights-layer override block assemble reads).
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "vendor/kuwait-f1-mod/tools/lighting"))
import world_lightmap as W  # noqa: E402

AMBIENT = 0.3


def main(argv):
    gamedata, lights_json, code, out = Path(argv[1]), Path(argv[2]), argv[3], Path(argv[4])
    P, N, wl, wr, PP, PW, lights = W.load_kuwait(gamedata, lights_json)
    geo = W.kuwait_georef(P, PP, lights, margin=90.0)
    img = np.full((W.SIZE, W.SIZE, 3), AMBIENT, np.float32)
    chain = W.bc6h.encode_chain(img, W.MIPS)
    name = W.tex_name(code)
    erp = W.Erp(version=3, resources=W.texture_resources(name, W.SurfaceHeader(W.FMT_BC6H_UF16, W.SIZE, W.SIZE, W.MIPS), chain))
    out.mkdir(parents=True, exist_ok=True)
    erp.write(out / f"{code}_world_light_map.erp")
    # the float copy KMT's bakes_gen.py reads (from out/lighting_v1, linked to this folder)
    np.savez_compressed(out / "world_light_map_float16.npz", rgb=img.astype(np.float16),
                        extent=np.array([geo.min_x, geo.max_x, geo.min_z, geo.max_z]))
    layer = {"template": "WorldLightMap", "layer": f"{code}-lights.layer (instance Lights$WorldLightMap)",
             "overrides": {"WorldLightMap": {"light map": f"stri {name}",
                                             "min X": f"fp32 {geo.min_x:g}", "max X": f"fp32 {geo.max_x:g}",
                                             "min Y": f"fp32 {geo.min_z:g}", "max Y": f"fp32 {geo.max_z:g}",
                                             "illumination level": "fp32 1", "night light specular scale": "fp32 0.5"}}}
    (out / "world_light_map.json").write_text(json.dumps({"texture": name, "ambient": AMBIENT,
                                                          "units": {"floor": AMBIENT},
                                                          "georef": geo.layer_values(),
                                                          "lights_layer_instance": layer}, indent=1))
    print(name, geo.layer_values())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
