"""Aragón's timing-line gate (action plan step 6): KMT's origin.py (gate 0 against the timing line) and origin_test.py
(read EA's way, "a line+route": the median slowest-point-to-tightest-point offset; pass mark within +-10 m) on a
build, next to the library's stock tracks (each <t>_ai_common.erp + <t>_mclaren_2026.erp) for comparison.

    python origin_check.py <tag>=<watkins.erp> [...]      e.g. before=work/a1/h/wallscenes/package/watkins.erp r0=..."""
import runpy, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ar_common as C
AUD = C.KMT / "tools/audit/community/audit"
args = sys.argv[1:] + [f"{d.name}={d / (d.name + '_ai_common.erp')}+{d / (d.name + '_mclaren_2026.erp')}" for d in C.stock_tracks()]
for script in ("origin.py", "origin_test.py"):
    print(f"--- {script}")
    sys.argv = [script] + args
    runpy.run_path(str(AUD / script), run_name="__main__")
