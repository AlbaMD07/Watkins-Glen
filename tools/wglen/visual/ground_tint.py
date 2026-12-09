"""One ground, EA's grass (Watkins Glen 1.0.6, lesson 38; 1.0.2 lesson 29, 1.0.4 lesson 34).

The user (1.0.5): "The grass is way to green, it doesn't fit the nature of the land of Watkins Glen ... Use the grass
textures of other stock tracks that fits geographically."  Three grounds meet beside the road:
  * LilSki's land (LAND1, LAND2, 98 and 86 ha) was drawn with two 4k aerial-photo maps: a light lime green
    (149/151/109 and 126/134/85, linear means) with car parks, roads and building outlines painted into the grass;
  * his mown verge (GRASS: landstrip-dif.dds), a grey stripe map that 1.0.2 tinted to his land's green;
  * our filler (trackgen's grass band and apron), from 1.0.2 EA's desert sand tinted to his land's green.
Only Bahrain's art is on this machine, but EA's temperate grass is EA's core biome, not Bahrain's: core_grass_a
(textures core_grass_a_02/_03/_04, a dried-olive meadow grass) is the grass EA's terrain shader draws at its grass
tracks, and Bahrain carries it with EA's own grass tint (0.595, 0.708, 0.571: bah_infield/outfield_grass layers 2
and 4).  All three grounds now take it, so the ground is one grass, EA's (as albedo 67/71/32: a natural olive-green
that the sun lifts, against LilSki's lime):
  * his land: EA's core_grass_a_04 (albedo, normal, surface) world-mapped (me_baseMapWSM 1, as EA's own world-mapped
    ribbons, bah_offtrack_*) at EA's terrain grass repeat (wsm_scale 0.032 x layer scale 2.001 = 0.064 /m, 15.6 m),
    EA's grass tint, and the broad map on (colour 0.25, normal 1.0, as bah_offtrack_beige_a_01) for large-scale
    variation: the painted car parks and roads go with the photo;
  * his verge: his mowing stripes kept, tinted so their linear mean is EA's grass's (VERGE_TINT, every channel < 1);
  * our filler: EA's core_grass_a_04 on all four layers (albedo, normal, surface) at EA's grass tint, EA's ground
    cover as EA set it.
Materials, plus the textures EA ships with Bahrain (lesson 34: bundled, tex_gate): no mesh or collision change.

    python ground_tint.py <package dir> <out package dir>       (kmt_run: CODE)
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

VERGE = "ac_land_grass"
LANDS = ("ac_land_land1", "ac_land_land2")
FILLERS = ("kwt_infield_grass_01", "kwt_outfield_sand_01")
EA_GRASS_TINT = (0.595, 0.708, 0.571)         # EA's Bahrain grass layers (core_grass_a_02 / _04)
VERGE_TINT = (0.132, 0.161, 0.039)            # his stripes' linear mean (0.423, 0.386, 0.376) -> EA's grass's
GRASS_WSM = 0.064                             # EA's terrain grass repeat (0.032 x 2.001)
BROAD = {"me_broadMapColourIntensity": 0.25, "me_broadMapNormalIntensity": 1.0}   # bah_offtrack_beige_a_01
_G = "eaid://environment_package/core_assets/shared_textures/terrain/biomes/core_grass_a_01/core_grass_a_04_"
GRASS = {"dh": _G + "dh.tif", "n": _G + "n.tif", "s": _G + "s.tif"}


def main(pkg, out):
    from egoformats.erp import Erp, Resource
    from egoformats.material import Material
    from egoformats.track import CODE
    pkg, out = Path(pkg), Path(out)
    e = Erp.read(pkg / f"{CODE}.erp")
    res, done = list(e.resources), {}
    for i, r in enumerate(res):
        if r.type != "GfxMaterialRes":
            continue
        short = r.name.rsplit("/", 1)[-1].removesuffix(".material")
        if short == VERGE:
            m = Material.parse(r.fragments[0].data())
            m.set("me_baseMapTint", VERGE_TINT)
        elif short in LANDS:
            m = Material.parse(r.fragments[0].data())
            for slot, t in (("me_baseAlbedoMap", "dh"), ("me_baseNormalMap", "n"), ("me_baseSurfaceMap", "s")):
                m.set_texture(slot, GRASS[t])
            m.set("me_baseMapTint", EA_GRASS_TINT)
            m.set("me_baseMapWSM", 1)
            m.set("me_baseMapUScale", GRASS_WSM)
            m.set("me_baseMapVScale", GRASS_WSM)
            for k, v in BROAD.items():
                m.set(k, v)
        elif short in FILLERS:
            m = Material.parse(r.fragments[0].data())
            for k in (1, 2, 3, 4):
                m.set_texture(f"me_layer{k}_albedoMap", GRASS["dh"])
                m.set_texture(f"me_layer{k}_normalMap", GRASS["n"])
                m.set_texture(f"me_layer{k}_surfaceMap", GRASS["s"])
                m.set(f"me_layer{k}_tint", EA_GRASS_TINT)
        else:
            continue
        res[i] = Resource.like(r.name, r, [m.to_bytes()] + [f.data() for f in r.fragments[1:]])
        done[short] = done.get(short, 0) + 1
    missing = {VERGE, *LANDS, *FILLERS} - set(done)
    if missing:
        raise SystemExit(f"ground_tint: no material {sorted(missing)} in {pkg / f'{CODE}.erp'}")
    # lesson 34: EA's track packages carry their own copies of the core textures their materials name (Bahrain's
    # wep/bahrain_common.erp holds core_grass_a_04_{dh,n,s}); a material naming a texture the package lacks drew no
    # terrain at all in game (1.0.2). Bring every resource the changed materials reference from Bahrain's archives.
    from kuwaitpkg.stockbundle import bundle
    mats = [r for r in res if r.type == "GfxMaterialRes" and r.name.rsplit("/", 1)[-1].removesuffix(".material") in done]
    res, brep = bundle(res, mats)
    names = {r.name for r in res}
    for t in GRASS.values():
        if t not in names or t + ".image" not in names:
            raise SystemExit(f"ground_tint: {t} not carried after the bundle")
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(pkg, out, ignore=shutil.ignore_patterns("*.erp"))
    o = Erp(e.version)
    o.resources = res
    o.write(out / f"{CODE}.erp")
    print(json.dumps({"materials": done, "verge_tint": VERGE_TINT, "grass_tint": EA_GRASS_TINT, "grass": GRASS,
                      "grass_wsm": GRASS_WSM, "bundle": brep}))


if __name__ == "__main__":
    main(*sys.argv[1:3])
