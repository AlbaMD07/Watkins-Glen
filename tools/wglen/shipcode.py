"""Ship the package under its own code watkins_glen: move what the game finds through the track row's fileName.

    python tools/wglen/shipcode.py <pkg dir (watkins.erp, manifest.json, ui/)> <out dir> [ship code] [version]

KMT renamed its whole package byte for byte (kuwaitpkg.recode: kuwaitc -> imola24, both 7 letters).  Aragón is
built as `watkins` (7, like the donor bahrain) and ships as `watkins_glen` (12), so a byte rename can't work.  It
follows Autopolis's split instead (kuwaitpkg.route4, the layout that loads): the content keeps its build name,
and only what the game reaches through tracks/[FILENAME]/ goes under the ship code:

  worlds       tracks/<b>/wep/<b>_<mode>.wep (+ ?event_graph): names, and inside each World (!pkg, rewritten by
               pkgfmt) its own name and event-graph link.  The layer lists keep naming tracks/<b>/wep/<b>-*.layer.
  probes       tracks/<b>/probes/*: names; each texture view's path, the NUL-terminated string at its end
  per-team AI  tracks/<b>/ai/<vehicle package>/<team>/**: names only (the AI and track-space splines stay) (their 'track' key is copy_from_track's, bahrain)
  crowd        a second copy of tracks/<b>/crowd/<b>.crowdplacement as tracks/<s>/crowd/<s>.crowdplacement
               (crowdEri; layers keep pointing at the first), as Autopolis ships two
  UI           ui_package/.../track_installer/<b>/* and <b>_ai_trackspace.tif: names, ui/*.json
  manifest     track_code, erp, and every string naming the build code
Checks: no world, probe, AI or UI resource left under the build code; every World's name and event graph
resolve; every probe view names an existing .image; refcheck finds no reference the rename broke.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from egoformats.erp import Erp, Resource
from kuwaitpkg.assemble import pkg_bytes_fresh
from kuwaitpkg.pkgfmt import Arr, Obj, Pkg, Val

EP = "eaid://environment_package/tracks/"


def walk_vals(node):
    if isinstance(node, Val):
        yield node
    elif isinstance(node, Obj):
        for k, v in node.items:
            yield from walk_vals(v)
    elif isinstance(node, Arr):
        for v in node.items:
            yield from walk_vals(v)


def plan_name(name: str, b: str, s: str) -> str | None:
    """New name for a code-bound resource, else None."""
    if name.startswith(EP + f"{b}/wep/{b}_") and ".wep" in name:
        return name.replace(f"/{b}/wep/{b}_", f"/{s}/wep/{s}_", 1)
    if name.startswith(EP + f"{b}/probes/"):
        return name.replace(f"/{b}/", f"/{s}/", 1)
    # per-team AI only (ai/<vehicle package>/<team>/...), as Autopolis: the AI spline, track-space spline and
    # quadtree in ai/ keep the build name, where the ai and trackspace layers point (review: moving them left
    # those layers' references dangling)
    if name.startswith(EP + f"{b}/ai/"):
        sub = name[len(EP + f"{b}/ai/"):].split("/")
        if len(sub) > 2 and sub[0].endswith("_package"):     # ai/<vehicle package>/<team>/... (every name
            return name.replace(f"/{b}/", f"/{s}/", 1)        # starts environment_package/: test the folder)
    if name.startswith("eaid://ui_package/") and (f"/track_installer/{b}/" in name or f"/{b}_ai_" in name):
        return name.replace(f"/track_installer/{b}/", f"/track_installer/{s}/").replace(f"/{b}_ai_", f"/{s}_ai_")
    return None


def world_payload(data: bytes, b: str, s: str) -> tuple[bytes, int]:
    p = Pkg.parse(data)
    n = 0
    for v in walk_vals(p.root):
        t = v.value if isinstance(v.value, str) else None
        if t is None:
            continue
        new = t.replace(f"/{b}/wep/{b}_", f"/{s}/wep/{s}_")
        if new == t and t.startswith(f"{b}_"):                  # the World's own name, e.g. watkins_f1_26
            new = s + t[len(b):]
        if new != t:
            v.value, v.slot = new, None
            n += 1
    return pkg_bytes_fresh(p), n


def tail_path(data: bytes, b: str, s: str) -> bytes:
    i = data.find(b"eaid://")
    assert i > 0 and data.endswith(b"\x00"), "texture view without a trailing path"
    return data[:i] + data[i:].replace(f"/{b}/".encode(), f"/{s}/".encode()).replace(
        f"/track_installer/{b}/".encode(), f"/track_installer/{s}/".encode()).replace(
        f"/{b}_ai_".encode(), f"/{s}_ai_".encode())


def main(argv) -> int:
    src, dst = Path(argv[1]), Path(argv[2])
    man = json.loads((src / "manifest.json").read_text())
    b = man["track_code"]
    s = argv[3] if len(argv) > 3 else "watkins_glen"
    version = argv[4] if len(argv) > 4 else man.get("version")
    e = Erp.read(src / f"{b}.erp")
    out, rep = [], {"renamed": 0, "worlds": 0, "world_strings": 0, "views": 0}
    for r in e.resources:
        new = plan_name(r.name, b, s)
        if new is None:
            out.append(r)
            continue
        frags = [f.data() for f in r.fragments]
        if r.type == "World":
            frags[0], n = world_payload(frags[0], b, s)
            rep["worlds"] += 1
            rep["world_strings"] += n
        elif r.type == "GfxSRVResource":
            frags[0] = tail_path(frags[0], b, s)
            rep["views"] += 1
        r2 = Resource.like(new, r, frags)
        out.append(r2)
        rep["renamed"] += 1
    crowd = next(r for r in out if r.name == EP + f"{b}/crowd/{b}.crowdplacement")
    out.append(Resource.like(EP + f"{s}/crowd/{s}.crowdplacement", crowd, [f.data() for f in crowd.fragments]))
    names = {r.name for r in out}
    # checks
    left = [r.name for r in out if plan_name(r.name, b, s)]
    assert not left, left[:5]
    for r in out:
        if r.type == "World":
            p = Pkg.parse(r.fragments[0].data())
            strs = [v.value for v in walk_vals(p.root) if isinstance(v.value, str)]
            eg = [t for t in strs if t.endswith("?event_graph")]
            assert eg and all(t in names for t in eg), (r.name, eg)
            layers = [t for t in strs if t.endswith(".layer")]
            missing = [t for t in layers if t not in names]
            assert not missing, (r.name, missing[:3])
        if r.type == "GfxSRVResource" and f"/{s}/" in r.name:
            d = r.fragments[0].data()
            path = d[d.find(b"eaid://"):].rstrip(b"\x00").decode()
            assert path in names, (r.name, path)
    if dst.exists():
        shutil.rmtree(dst)
    from kuwaitpkg import refcheck
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.erp"))
    o = Erp(e.version)
    o.resources = out
    o.write(dst / f"{s}.erp")
    assert Erp.read(dst / f"{s}.erp").resources[0].name == out[0].name
    miss_in = set(refcheck.missing(src / f"{b}.erp"))
    miss_out = set(refcheck.missing(dst / f"{s}.erp"))
    assert miss_out <= miss_in, f"references broken by the rename: {sorted(miss_out - miss_in)[:5]}"
    rep["refcheck"] = {"missing_before": len(miss_in), "missing_after": len(miss_out)}
    for p in (dst / "ui").glob("*.json"):
        p.write_text(p.read_text().replace(f"/track_installer/{b}/", f"/track_installer/{s}/")
                     .replace(f"/{b}_ai_", f"/{s}_ai_"))
    m = json.loads(json.dumps(man).replace(f'"{b}.erp"', f'"{s}.erp"'))
    m["track_code"], m["erp"] = s, f"{s}.erp"
    if version:
        m["version"] = version
    left_m = [k for k in json.dumps(m).split('"') if b in k]
    (dst / "manifest.json").write_text(json.dumps(m, indent=1) + "\n")
    rep.update(resources=len(out), crowd_copy=True, manifest_mentions_left=left_m[:5])
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
