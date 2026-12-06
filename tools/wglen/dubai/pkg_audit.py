"""Package audit (lesson 61): what a build carries, against EA's Bahrain, and what it shouldn't carry.

    python pkg_audit.py <package dir> [--bahrain <bahrain_common.erp>] [--b2 <decoded Bahrain layers dir>] [--json out]

Reports, and exits 1 on any FAIL:
  size        bytes per resource type, against Bahrain's common archive
  layers      placed instances per world layer, against Bahrain's (draw load: ours should not exceed it)
  duplicates  identical data under several names (the game looks resources up by name: informational)
  foreign     resources under another track's path, and those of them nothing references (FAIL: dead weight)
  leftovers   names from earlier tracks (kwt / kuwait / kmt) that are placed or referenced: a Kuwaiti thing a player
              sees is a FAIL (G11: the race intro's flag); our terrain materials keep KMT's kwt_ names (allowed)"""
import argparse, collections, glob, hashlib, json, re, sys
from pathlib import Path

ALLOWED_KWT = re.compile(r"/kwt_[a-z0-9_]+\.material$|terrain/textures|/tracks/kuwaitc/terrain/")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("pkg"); ap.add_argument("--bahrain"); ap.add_argument("--b2"); ap.add_argument("--json")
    a = ap.parse_args(argv)
    from egoformats.erp import Erp
    from egoformats.track import CODE
    from kuwaitpkg.pkgfmt import Pkg, get_path
    e = Erp.read(Path(a.pkg) / f"{CODE}.erp")
    data = {r.name: b"".join(f.data() for f in r.fragments) for r in e.resources}
    typ = {r.name: r.type for r in e.resources}
    rep, fails = {}, []
    size = collections.defaultdict(lambda: [0, 0])
    for n, d in data.items():
        size[typ[n]][0] += 1; size[typ[n]][1] += len(d)
    rep["total_mb"] = round(sum(len(d) for d in data.values()) / 1e6, 1)
    rep["size_mb"] = {t: round(b / 1e6, 1) for t, (c, b) in sorted(size.items(), key=lambda x: -x[1][1])[:12]}
    if a.bahrain:
        bs = collections.Counter()
        for r in Erp.read(Path(a.bahrain)).resources:
            bs[r.type] += sum(len(f.data()) for f in r.fragments)
        rep["bahrain_common_mb"] = {t: round(bs[t] / 1e6, 1) for t in rep["size_mb"]}
    lay = {}
    for n, d in data.items():
        if n.endswith(".layer") and "/wep/" in n:
            try:
                lay[n.split("-")[-1][:-6]] = len(get_path(Pkg.parse(d).root, "instances").items)
            except Exception:
                pass
    rep["instances"] = sum(lay.values())
    if a.b2:
        bl = {f.split("bahrain-")[-1][:-11]: len(json.load(open(f)).get("instances", []))
              for f in glob.glob(str(Path(a.b2) / "*.layer.json"))}
        rep["instances_bahrain"] = sum(bl.values())
        over = {k: (v, bl[k]) for k, v in lay.items() if k in bl and v > bl[k] and v > 100}
        rep["layers_over_bahrain"] = over
    hs = collections.defaultdict(list)
    for n, d in data.items():
        hs[(typ[n], hashlib.md5(d).hexdigest())].append(n)
    rep["duplicate_mb"] = round(sum(len(data[v[0]]) * (len(v) - 1) for v in hs.values() if len(v) > 1) / 1e6, 1)
    blob = b"\n".join(data.values())
    def referenced(n):
        stem = n.split("environment_package/")[-1].split("ui_package/")[-1].split("?")[0]
        stem = stem[:-6] if stem.endswith(".image") else stem
        return any(stem.encode() in d for m, d in data.items() if m != n)
    foreign = [n for n in data if "/tracks/" in n and f"/tracks/{CODE}/" not in n and "/tracks/kuwaitc/terrain/" not in n]
    dead = [n for n in foreign if not referenced(n)]
    rep["foreign"] = len(foreign); rep["foreign_unreferenced"] = [n.split("environment_package/")[-1] for n in dead]
    if dead:
        fails.append(f"foreign.dead {len(dead)}")
    left = [n for n in data if re.search(r"kwt|kuwait|kmt", n.lower()) and not ALLOWED_KWT.search(n)]
    seen = [n for n in left if referenced(n)]
    rep["leftovers"] = [n.split("environment_package/")[-1] for n in left]
    rep["leftovers_referenced"] = [n.split("environment_package/")[-1] for n in seen]
    # a leftover counts as seen only when something that is placed reaches it: report, FAIL on the intro flag kind
    if any(n.endswith("intro_flag_kwt_02_d.tif.image") and _kuwaiti(data, n) for n in left):
        fails.append("leftovers.kuwaiti_intro_flag")
    rep["fails"] = fails
    print(json.dumps(rep, indent=1))
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=1))
    print("FAIL pkg_audit: " + ", ".join(fails) if fails else "PASS pkg_audit")
    sys.exit(1 if fails else 0)


def _kuwaiti(data, name):
    """the intro flag texture still Kuwait's: its texture data unchanged from KMT's (the UAE repaint changes it)"""
    return hashlib.md5(data[name]).hexdigest() in KMT_INTRO_FLAG_MD5


KMT_INTRO_FLAG_MD5 = {'17b2d6edeee9ca1a9714ca936fb81fc2'}   # KMT's Kuwaiti intro-flag texture (G1-G11); introflag_uae.py replaces it


if __name__ == "__main__":
    main()
