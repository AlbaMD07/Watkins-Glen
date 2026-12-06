"""ERS on Aragón's built records (Sochi's soc_ers.py + ers_cap.py in one): EA's net-zero rule on the final lap
(ersaudit's model, McLaren 2026 profile read from the timing line), grid over deploy / derate / harvest torque: net
about 0 MJ a lap and ~1.27 MJ deployed per km (the stock median), harvest cap = what the lap harvests.  That rule
cap is the QUALIFYING cap; the RACE cap is 1.42 MJ/km x 5.470 km = 7.77 MJ (the user's margin, Singapore's).
Settings start from the donor's (Bahrain's 2026 TrackSettings: deploy 0.8, derate 0.1, cap 7.4 MJ, torque 0.9).

    python ar_ers.py <watkins.erp> [<race_build.json with ers_override>]   -> $PACE_WORK/ers.json"""
import itertools, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ar_common as C
from egoformats.erp import Erp
from kuwaitpkg import ersaudit as E
import vporigin
DONOR = "bahrain"
e = Erp.read(sys.argv[1]); res = list(e.resources)
vporigin.install(res)
sp = C.ai_res(res)
m = Erp(); m.resources = [r for r in res if "/f1_2026_vehicle_package/mclaren/" in r.name]
v = E.profile(m, sp.main.L); ds = sp.main.L / len(v)
base = E.settings(DONOR)
K = ("net_mj", "cap_use", "deploy_mj_per_km", "harvest_uncapped_mj")
donor = {k: round(float(x), 3) for k, x in E.lap(v, ds, base).items() if k in K}
print("donor settings on Aragón:", donor)
rows = []
for dep, der, tq in itertools.product([0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95], [0.1, 0.2, 0.25, 0.3], [0.8, 0.9, 1.0]):
    st = dict(base, MediumDeployFactor=dep, MediumDerateFactor=der, HarvestTorqueFactor=tq, HarvestLimitMGUK=50e6)
    r = E.lap(v, ds, st); cap = round(r["harvest_uncapped_mj"] * 10) / 10 * 1e6
    st["HarvestLimitMGUK"] = cap; r = E.lap(v, ds, st)
    rows.append((round(abs(r["net_mj"] - 0.05) + abs(r["deploy_mj_per_km"] - 1.27) * 0.5, 3), dep, der, tq, cap / 1e6,
                 round(r["net_mj"], 2), round(r["cap_use"], 2), round(r["deploy_mj_per_km"], 2)))
rows.sort()
for x in rows[:6]:
    print(x)
_, dep, der, tq, cap, net, use, dpk = rows[0]
race = int(round(C.ERS_RACE_MJ_PER_KM * C.LAP_KM * 100) / 100 * 1e6)          # 7.77 MJ (Watkins Glen)
ers = {"MediumDeployFactor": dep, "MediumDerateFactor": der, "HarvestTorqueFactor": tq, "HarvestLimitMGUK": race,
       "HotLapDeployFactor": dep, "HotLapDerateFactor": der, "HarvestLimitQualifyingMGUK": int(cap * 1e6)}
if len(sys.argv) > 2:
    ers.update(json.loads(Path(sys.argv[2]).read_text()).get("ers_override", {}))
(C.WORK / "ers.json").write_text(json.dumps({"ers": ers, "donor_model": donor, "model": {"net_mj": net, "cap_use": use, "deploy_mj_per_km": dpk},
                                             "note": f"net-zero rule cap {cap:.1f} MJ ({cap / C.LAP_KM:.2f} MJ/km): qualifying; "
                                                     f"race cap {race / 1e6:.2f} MJ ({C.ERS_RACE_MJ_PER_KM} MJ/km x {C.LAP_KM} km)",
                                             "grid_top": rows[:6]}, indent=1))
print(ers)
