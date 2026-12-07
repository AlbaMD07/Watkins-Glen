"""Gate (lesson 34): every texture a material names is carried by the package.

1.0.2's filler materials named EA's desert sand (core_desert_sand_a_02_dh.tif), which the package did not carry: the
game drew no terrain at all. EA's track packages carry their own copies of every core texture their materials use
(Bahrain's bahrain_common.erp), so a texture a material names must be a resource of ours. Exits 1 on any miss.

    python tex_gate.py <package dir>       (kmt_run: CODE)
"""
import re
import sys
from pathlib import Path

TEX = re.compile(rb"eaid://[\x21-\x7e]+?\.(?:tif|tga|dds|png|psd|exr)\b")


def main(pkg):
    from egoformats.erp import Erp
    from egoformats.track import CODE
    res = Erp.read(Path(pkg) / f"{CODE}.erp").resources
    have = {r.name.split("?")[0] for r in res}
    miss, n = {}, 0
    for r in res:
        if r.type != "GfxMaterialRes":
            continue
        for f in r.fragments:
            for m in TEX.findall(f.data()):
                n += 1
                t = m.decode()
                if t not in have:
                    miss.setdefault(t, []).append(r.name.rsplit("/", 1)[-1])
    print(f"tex_gate: {n} texture references in materials, {len(miss)} textures missing from the package")
    for t, ms in sorted(miss.items()):
        print(f"  MISSING {t}  (named by {len(ms)}: {', '.join(sorted(set(ms))[:4])})")
    if n == 0:
        print("tex_gate: 0 references measured: not measured, FAIL (KMT H102)")
        return 1
    return 1 if miss else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
