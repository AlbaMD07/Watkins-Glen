"""One green ground (Watkins Glen 1.0.2, lesson 29; the user, 1.0.1: "ground patchwork").

Three grounds meet beside the road, and each showed a different colour:
  * LilSki's mown verge (GRASS: landstrip-dif.dds) is a grey stripe map (sRGB 172/165/163, saturation 0.05). AC colours
    it in its multilayer shader: three green grass detail maps through landstrip-mask.dds (weights 0.565 / 0.263 /
    0.172). The import keeps only the diffuse, so his verges were pale grey slabs along the road.
  * His land (LAND1, LAND2: 4k photo maps, 98 and 86 ha) is a light green, 139/143/99 (area-weighted linear mean).
  * Our filler (trackgen's grass band and apron, tg_run GRASS_SHORTS) is EA's core_grass_a_02: a dark olive,
    87/81/46. It shows wherever his mesh stops: olive wedges and bands in the plan view.
One target for all three: his grass's own hue (the mask-weighted mean of his three detail maps, 69/77/50) at his land's
brightness (linear luminance), 132/145/98 (saturation 0.33, as his land's 0.31; value 0.57). Tints are linear-albedo
multipliers (EA: albedo x tint, KMT build.py), computed from the textures' own linear means:
  * his verge: me_baseMapTint (0.548, 0.740, 0.327) on its own stripes (the mowing pattern stays);
  * our filler: EA's grass needs (2.4, 3.4, 4.4) to reach it, past anything EA ships (EA's largest terrain tint is
    1.29, Bahrain's grass layer 3). Its four layers take EA's desert sand albedo instead (core_desert_sand_a_02, 205/192/
    157: the texture the apron was drawn in up to Aragón 0.37), tinted (0.380, 0.538, 0.361): every tint under 1, the
    grass normal and surface maps kept (EA's grass bumps).
Materials, plus the sand texture EA ships with Bahrain (lesson 34): no mesh or collision change.  The constants are checked by `--check` against the textures.

    python ground_tint.py <package dir> <out package dir>       (kmt_run: CODE)
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

VERGE = "ac_land_grass"
VERGE_TINT = (0.548, 0.740, 0.327)
FILLERS = ("kwt_infield_grass_01", "kwt_outfield_sand_01")
FILLER_TINT = (0.380, 0.538, 0.361)
SAND = "eaid://environment_package/core_assets/shared_textures/terrain/textures/biomes/core_desert_sand_a_02_dh.tif"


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
        elif short in FILLERS:
            m = Material.parse(r.fragments[0].data())
            for k in (1, 2, 3, 4):
                m.set_texture(f"me_layer{k}_albedoMap", SAND)
                m.set(f"me_layer{k}_tint", FILLER_TINT)
        else:
            continue
        res[i] = Resource.like(r.name, r, [m.to_bytes()] + [f.data() for f in r.fragments[1:]])
        done[short] = done.get(short, 0) + 1
    missing = {VERGE, *FILLERS} - set(done)
    if missing:
        raise SystemExit(f"ground_tint: no material {sorted(missing)} in {pkg / f'{CODE}.erp'}")
    # lesson 34: EA's track packages carry their own copies of the core textures their materials name (Bahrain's
    # bahrain_common.erp holds core_desert_sand_a_02_{dh,n,s}); a material naming a texture the package lacks drew no
    # terrain at all in game (1.0.2). Bring every resource the changed materials reference from Bahrain's archives.
    from kuwaitpkg.stockbundle import bundle
    mats = [r for r in res if r.type == "GfxMaterialRes" and r.name.rsplit("/", 1)[-1].removesuffix(".material") in done]
    res, brep = bundle(res, mats)
    names = {r.name for r in res}
    if SAND not in names or SAND + ".image" not in names:
        raise SystemExit(f"ground_tint: {SAND} not carried after the bundle")
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(pkg, out, ignore=shutil.ignore_patterns("*.erp"))
    o = Erp(e.version)
    o.resources = res
    o.write(out / f"{CODE}.erp")
    print(json.dumps({"materials": done, "verge_tint": VERGE_TINT, "filler_tint": FILLER_TINT, "filler_albedo": SAND, "bundle": brep}))


if __name__ == "__main__":
    main(*sys.argv[1:3])
