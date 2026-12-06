"""Run KMT's `kuwaitpkg assemble` on Aragón's inputs (tracks/watkins_glen/assemble_a1.json).

    . tools/wglen/env.sh && $PY tools/wglen/assemble_a1.py <out dir>

One runtime adjustment, kept here instead of editing the pinned submodule: KMT's bakes_gen tints its object
palette with the mean colour of floodlit terrain (> 50 map units).  Aragón is a daylight track with a flat
ambient map (tools/wglen/daylight_lightmap.py), so nothing is that bright and the mean would be NaN; the tint
falls back to neutral white.
And the terrain AO slice: bakes_gen writes a constant 255 (no occlusion); with ARAGON_AO set (an npz from
tools/wglen/visual/ao_bake.py, baked from the terrain stage's mesh) slice 0 carries that map instead.
"""
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KMT = ROOT / "vendor/kuwait-f1-mod"
sys.path.insert(0, str(KMT / "tools/lighting"))


def patched_bakes_gen():
    path = KMT / "tools/lighting/bakes_gen.py"
    src = path.read_text()
    old = "    tint = terr.reshape(-1, 3)[(terr @ WL.LUMA).ravel() > 50].mean(0)\n"
    new = ("    _lit = (terr @ WL.LUMA).ravel() > 50\n"
           "    tint = terr.reshape(-1, 3)[_lit].mean(0) if _lit.any() else np.ones(3, np.float32)  # Aragón: daylight\n")
    assert src.count(old) == 1, "bakes_gen.py changed: review the Aragón daylight patch"
    src = src.replace(old, new)
    old, new = "    ao255 = const_chain_bc4(255)\n", (
        "    import os as _os\n"
        "    ao255 = (bc4_chain(np.load(_os.environ['ARAGON_AO'])['ao'], MIPS) if _os.environ.get('ARAGON_AO')\n"
        "             else const_chain_bc4(255))      # Aragón: the terrain AO (tools/wglen/visual/ao_bake.py)\n")
    assert src.count(old) == 1, "bakes_gen.py changed: review the Aragón AO patch"
    mod = types.ModuleType("bakes_gen")
    mod.__file__ = str(path)
    sys.modules["bakes_gen"] = mod
    exec(compile(src.replace(old, new), str(path), "exec"), mod.__dict__)
    return mod


def main(argv):
    out = Path(argv[1]).resolve()
    patched_bakes_gen()
    from kuwaitpkg import assemble as asm
    rep = asm.assemble(out, str(ROOT / "tracks/watkins_glen/assemble_a1.json"),
                       str(ROOT / "work/a1/collision/watkins_terrain.trn"), None, KMT)
    keys = ("zip", "zip_bytes", "erp_bytes", "resources", "collision", "origins", "validation")
    print(json.dumps({k: rep.get(k) for k in keys}, indent=1, default=str)[:6000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
