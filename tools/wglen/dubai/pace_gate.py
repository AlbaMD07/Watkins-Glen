"""The AI pace gate (lesson 47): a build's AI pace records must be at their calibrated level (data/ai_pace_reference.json).
K2 shipped with D1's records (top-step lap 73.99 s, 4.4% too fast, braking 20-30% too hard: D1's late cue) instead of
D2's levelled ones (77.72 s), and every build after it took K2's; nothing checked. Exit 1 when off by more than the
tolerance.

    python pace_gate.py <package erp> [reference json]"""
import json, sys
from pathlib import Path
import numpy as np
from egoformats.erp import Erp
from kuwaitpkg import aigen as A

erp = sys.argv[1]
ref = json.loads(Path(sys.argv[2] if len(sys.argv) > 2 else Path(__file__).resolve().parents[2] / "data/ai_pace_reference.json").read_text())
r = next(r for r in Erp.read(erp).resources if r.type == "VPTimes" and "f1_2026_vehicle_package/mclaren/" in r.name)
lt = [x["t"][-1] for x in A.vpt_parse(r.fragments[0].data())[0]["recs"] if abs(x["head"][6] - 1) < 1e-3 and x["head"][3] == 0 and x["head"][4] == 1]
top, med = min(lt), float(np.median(lt))
d_top = 100 * (top / ref["mclaren_2026_top_lap_s"] - 1); d_med = 100 * (med / ref["mclaren_2026_median_lap_s"] - 1)
ok = abs(d_top) <= ref["tolerance_pct"] and abs(d_med) <= ref["tolerance_pct"]
print(f"{'PASS' if ok else 'FAIL'} pace gate: top-step lap {top:.2f} s ({d_top:+.2f}%), median {med:.2f} s ({d_med:+.2f}%) "
      f"against the calibrated {ref['mclaren_2026_top_lap_s']} / {ref['mclaren_2026_median_lap_s']} (+-{ref['tolerance_pct']}%)")
# lesson 67 (Kyalami: every record spiked to 350 km/h for 26 m at an apex): no record of any package may change speed by
# more than SPIKE_KMH between two samples (lap ends excluded: the closure is vp_endfix's). Dubai's largest is 12.7.
from egoformats import bxml
SPIKE_KMH = 40.0
res = Erp.read(erp).resources
L = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data())).main.L
worst, bad = 0.0, []
for r in res:
    if r.type != "VPTimes":
        continue
    for x in A.vpt_parse(r.fragments[0].data())[0]["recs"]:
        v = L / (len(x["t"]) - 1) / np.maximum(np.diff(x["t"]), 1e-6) * 3.6
        st = np.abs(np.diff(v))[3:-3]
        worst = max(worst, float(st.max()))
        if st.max() > SPIKE_KMH:
            bad.append(r.name.split("/ai/")[-1])
spk = not bad
print(f"{'PASS' if spk else 'FAIL'} spike gate: largest one-sample speed step {worst:.1f} km/h (limit {SPIKE_KMH:g})"
      + (f"; {len(bad)} records over it, first in {bad[0]}" if bad else ""))
sys.exit(0 if ok and spk else 1)
