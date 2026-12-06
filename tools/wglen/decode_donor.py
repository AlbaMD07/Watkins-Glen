"""Decode the Bahrain fragments KMT's tools read from game_files/decoded/ (KMT made these once, by hand).

    python tools/wglen/decode_donor.py <bahrain track folder> <decoded dir>

  b2/environment_package/tracks/bahrain/ai/bahrain_ai_track.aispline!!!tempNNN   (route6, trackside, vpbrake)
  b2pkg/bahrain_common__bahrain-<layer>.layer.temp0.bin + .layer.json             (wep/bahrain_common.erp)
  pkg/bahrain_f1_26__bahrain-<layer>.layer.temp0.bin + .json, pkg/bahrain_f1__... (wep/bahrain_f1_26.erp, _f1.erp),
  and the other modes' archives (MODES: their own garage sets)
  ai/mclaren__mclaren.vp_times.bin                                                (vpbrake)
The .json is kuwaitpkg.pkgfmt.to_jsonable of the parsed layer, as KMT's review dumps are.  EA data: private.
"""
import json
import sys
from pathlib import Path

from egoformats.erp import Erp
from kuwaitpkg.pkgfmt import Pkg, to_jsonable


MODES = ("f1_26_myteam", "f1_myteam", "classic", "f1_previous_story", "f2", "f2_26")


def dump_layers(erp: Path, stem: str, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for r in Erp.read(erp).resources:
        if not r.name.endswith(".layer"):
            continue
        base = f"{stem}__{r.name.rsplit('/', 1)[1]}"
        data = r.fragments[0].data()
        (out / f"{base}.temp0.bin").write_bytes(data)
        try:
            (out / f"{base}.json").write_text(json.dumps(to_jsonable(Pkg.parse(data).root), indent=1))
        except Exception as e:  # noqa: BLE001  (a layer pkgfmt can't parse keeps its raw dump)
            print(f"  {base}: no json ({e})")
        n += 1
    return n


def main(argv):
    bah, dec = Path(argv[1]), Path(argv[2])
    ai = dec / "b2/environment_package/tracks/bahrain/ai"
    ai.mkdir(parents=True, exist_ok=True)
    for r in Erp.read(bah / "wep/bahrain_common.erp").resources:
        if r.name.endswith("/ai/bahrain_ai_track.aispline"):
            for i, f in enumerate(r.fragments):
                (ai / f"bahrain_ai_track.aispline!!!{f.name}{i:03d}").write_bytes(f.data())
    print("b2pkg", dump_layers(bah / "wep/bahrain_common.erp", "bahrain_common", dec / "b2pkg"))
    print("pkg f1_26", dump_layers(bah / "wep/bahrain_f1_26.erp", "bahrain_f1_26", dec / "pkg"))
    print("pkg f1", dump_layers(bah / "wep/bahrain_f1.erp", "bahrain_f1", dec / "pkg"))
    for m in MODES:                      # 0.26: every mode's own garage set (Dubai lesson 68; the Aragón audit, §8)
        print("pkg", m, dump_layers(bah / f"wep/bahrain_{m}.erp", f"bahrain_{m}", dec / "pkg"))
    (dec / "ai").mkdir(exist_ok=True)
    for r in Erp.read(bah / "ai/f1_2026_vehicle_package/mclaren/mclaren.erp").resources:
        if r.type == "VPTimes":
            (dec / "ai/mclaren__mclaren.vp_times.bin").write_bytes(r.fragments[0].data())
            print("vp_times", r.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
