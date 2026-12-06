"""Dead weight out of the package (lesson 61): resources nothing references and nothing places.

The G11 audit: Bahrain's own crowd placement (the donor's, under tracks/bahrain/: every crowd layer uses ours), eight
orphan material bindings of Bahrain buildings, and KMT's Kuwaiti grandstand flags and banners (kuwaitpkg.standflags:
flag_kwt1, bespokebanner_kwt_vert02/10 with their materials and textures; Dubai's stands don't use that kit) are in the
package but referenced by nothing. Each is removed only if, after the removal, no remaining resource's data names it.

    python prune_dead.py <package dir> <out package dir>"""
import json, re, shutil, sys
from pathlib import Path

DEAD = [r"tracks/bahrain/crowd/bahrain\.crowdplacement",
        r"tracks/bahrain/objects/idf/(bah_building_airport_[abc]|bah_building_grandstand_l|bah_gen_build_01|bah_building_a|"
        r"bah_building_oasis_a|antenna_pole_high_a)\.emb\?context=default$",
        r"/flag_kwt1[._]", r"bespokebanner_kwt_vert", r"crowd_bespokebanners2_kwt", r"flag_scrolling_kwt"]


def main(pkg, out):
    from egoformats.erp import Erp
    from egoformats.track import CODE
    e = Erp.read(Path(pkg) / f"{CODE}.erp")
    dead = [r for r in e.resources if any(re.search(p, r.name) for p in DEAD)]
    keep = [r for r in e.resources if r not in dead]
    data = {r.name: b"".join(f.data() for f in r.fragments) for r in keep}
    def stem(n):
        s = n.split("environment_package/")[-1].split("?")[0]
        return s[:-6] if s.endswith(".image") else s
    rounds = 0
    while True:                                      # then, to a fixed point: under another track's path, referenced by
        rounds += 1                                  # nothing left (a removal can orphan what only it referenced)
        foreign = [r for r in keep if "/tracks/" in r.name and f"/tracks/{CODE}/" not in r.name
                   and "/tracks/kuwaitc/terrain/" not in r.name]
        gone = [r for r in foreign if not any(stem(r.name).encode() in data[m.name] for m in keep if m is not r)]
        if not gone:
            break
        dead += gone
        keep = [r for r in keep if r not in gone]
        for r in gone:
            data.pop(r.name, None)
    stems = {r.name.split("environment_package/")[-1].split("?")[0] for r in dead}
    stems = {s[:-6] if s.endswith(".image") else s for s in stems}
    for r in keep:                                   # nothing kept may still name a removed resource
        d = b"".join(f.data() for f in r.fragments)
        hit = [s for s in stems if s.encode() in d]
        assert not hit, (r.name, hit)
    e.resources = keep
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(pkg, out, ignore=shutil.ignore_patterns("*.erp"))
    e.write(out / f"{CODE}.erp")
    rep = {"removed": len(dead), "rounds": rounds, "bytes": sum(len(f.data()) for r in dead for f in r.fragments),
           "by_type": {t: sum(1 for r in dead if r.type == t) for t in sorted({r.type for r in dead})}}
    print(json.dumps(rep))
    (out.parent / "prune_dead.json").write_text(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
