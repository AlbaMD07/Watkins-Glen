"""Deliver a shipped package: the Swofty addon (and, with --ego, the EGO zip), split at 400 MiB, each with its sha256.

    python tools/wglen/deliver.py <shipped pkg dir (watkins_glen.erp, manifest.json, ui/)> <out dir> <build name> <version> [--ego]

The user (15 Nov 2026, 0.27): "Swofty is enough so no need for ego zip" - the EGO zip is made only with --ego.

Writes into <out dir>:
  Watkins_Glen_<build>_PRIVATE.zip                  EGO GameDatabases Editor package, manifest.json at the zip root
  Watkins Glen - <version>_PRIVATE.swoftyaddon      the same package as a Swofty addon (tools/wglen/make_swofty.py)
  either one as .partN when over 400 MiB, and DELIVERY.json: names, sizes, sha256 of the whole file and of
  each part, and the Windows commands to join and check it.
Private (LilSki's art: the user's own use only; EA data): never committed, never published.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

PART = 400 * 2**20
HERE = Path(__file__).resolve().parent


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def split(p: Path) -> list[Path]:
    if p.stat().st_size <= PART:
        return [p]
    parts = []
    with open(p, "rb") as f:
        k = 0
        while True:
            b = f.read(PART)
            if not b:
                break
            q = p.with_name(p.name + f".part{k}")
            q.write_bytes(b)
            parts.append(q)
            k += 1
    return parts


def windows(p: Path, parts: list[Path]) -> list[str]:
    cmds = []
    if len(parts) > 1:
        cmds.append("copy /b " + " + ".join(f'"{q.name}"' for q in parts) + f' "{p.name}"')
    cmds.append(f'certutil -hashfile "{p.name}" SHA256')
    return cmds


def main(argv) -> int:
    want_ego = "--ego" in argv
    flags = [a for a in argv if a.startswith("--")]
    argv = [a for a in argv if not a.startswith("--")]
    pkg, out, build, version = Path(argv[1]), Path(argv[2]), argv[3], argv[4]
    # gates before anything is written: the ship code, and no reference the rename (or anything else) broke
    man = json.loads((pkg / "manifest.json").read_text())
    ship = json.loads((HERE.parents[1] / "tracks/watkins_glen/track.json").read_text())["code"]
    if man.get("track_code") != ship or not (pkg / f"{ship}.erp").exists():
        raise SystemExit(f"not a shipped package: track_code {man.get('track_code')!r}, want {ship!r} (run shipcode.py)")
    from kuwaitpkg import refcheck
    miss = refcheck.missing(pkg / f"{ship}.erp")
    if miss:
        raise SystemExit(f"{len(miss)} unresolved references, e.g. {miss[:3]}: not delivered")
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("Watkins_Glen_*.zip*")) + list(out.glob("Watkins Glen - *.swoftyaddon*")):
        old.unlink()                                            # no stale part beside the new ones
    ego = out / f"Watkins_Glen_{build}_PRIVATE.zip"
    if want_ego:
        with zipfile.ZipFile(ego, "w", zipfile.ZIP_STORED, allowZip64=True) as z:
            for f in sorted(pkg.rglob("*")):
                if f.is_file():
                    z.write(f, f.relative_to(pkg).as_posix())    # manifest.json at the zip root
        with zipfile.ZipFile(ego) as t:
            assert t.testzip() is None and "manifest.json" in t.namelist()
    import os
    env = dict(os.environ, TRACK_JSON=str(HERE.parents[1] / "tracks/watkins_glen/track.json"))   # the ship code's config
    subprocess.run([sys.executable, str(HERE / "make_swofty.py"), str(pkg), str(out), version] + [a for a in flags if a == "--db-sets"],
                   check=True, env=env)
    sw = next(out.glob("Watkins Glen - *_PRIVATE.swoftyaddon"))    # make_swofty's name (its x.y.z version)
    rep = {"build": build, "version": version, "files": []}
    for p in ((ego, sw) if want_ego else (sw,)):
        whole = sha256(p)
        parts = split(p)
        rep["files"].append({
            "file": p.name, "bytes": p.stat().st_size, "sha256": whole,
            "parts": [{"file": q.name, "bytes": q.stat().st_size, "sha256": sha256(q)} for q in parts] if len(parts) > 1 else [],
            "windows": windows(p, parts)})
        if len(parts) > 1:
            p.unlink()                                          # the parts are what ship
    (out / "DELIVERY.json").write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
