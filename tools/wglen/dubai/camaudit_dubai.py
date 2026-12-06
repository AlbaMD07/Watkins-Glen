"""KMT's camera audit (kuwaitpkg.camaudit: can the TV director's cameras see and frame the cars, against Bahrain) on
Dubai's package: KMT's main() reads kuwaitc.erp by name, so this calls its parts with Dubai's code.

    python camaudit_dubai.py <package dir> <out dir> [stock=bahrain]"""
import json, sys
from pathlib import Path
from egoformats.erp import Erp
from egoformats.track import CODE
from kuwaitpkg import camaudit as CM, completeness as C, perfaudit as PA


def main(pkg, out, stock="bahrain"):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    by = {r.name: r for r in Erp.read(Path(pkg) / f"{CODE}.erp").resources}
    ours = CM.audit(by, CODE, PA.our_spline(by))
    sby, _f, _m = C.load_stock(stock)
    st = CM.audit(sby, stock, PA.stock_spline(stock))
    (out / "CAMERAS.md").write_text(CM.markdown(ours, st))
    (out / "cameras.json").write_text(json.dumps({"ours": ours, "stock": st}, indent=1, default=float))
    print(json.dumps({"ours": ours["sets"], "stock": st["sets"]}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
