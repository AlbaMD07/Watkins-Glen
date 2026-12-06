"""Move terraingen's output from KMT's hard-coded namespace to Aragón's build code.

    python tools/wglen/terrain_ns.py <terrain .erp in> <terrain .erp out> [code]

terraingen writes every resource and reference under eaid://.../tracks/kuwaitc/ (build.py: KWT, still
hard-coded in the toolchain).  Aragón builds under `watkins` (7 letters, as kuwaitc), so names and payload
references are renamed byte for byte; pixel and vertex fragments are left untouched (assemble's protected
fragments).
"""
import sys
from pathlib import Path

from egoformats.erp import Erp
from kuwaitpkg.assemble import Renamer

PROTECTED = {"GfxSurfaceRes": [1, 2], "GfxBufferRes": [0, 1], "TRN~": [0]}


def main(argv):
    src, dst = Path(argv[1]), Path(argv[2])
    code = argv[3] if len(argv) > 3 else "watkins"
    e = Erp.read(src)
    rn = Renamer([("environment_package/tracks/kuwaitc/", f"environment_package/tracks/{code}/")], "kuwaitc", code,
                 PROTECTED)
    out, names, frags = [], 0, 0
    for r in e.resources:
        r2, n = rn.resource(r)
        names += r2.name != r.name
        frags += n
        out.append(r2)
    left = sum("tracks/kuwaitc/" in r.name for r in out) + sum(
        f.data().count(b"tracks/kuwaitc/") for r in out for i, f in enumerate(r.fragments)
        if i not in PROTECTED.get(r.type, ()))
    o = Erp(e.version)
    o.resources = out
    o.write(dst)
    print(f"{names} names, {frags} fragments renamed; {left} 'tracks/kuwaitc/' left")
    return 1 if left else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
