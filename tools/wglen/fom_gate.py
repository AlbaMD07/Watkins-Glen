"""The generic car's (fom_car) pace against McLaren's, per car package (0.55; lesson 48): a gate.

    python tools/wglen/kmt_run.py fom_gate <watkins.erp>

EA's Bahrain: fom_car's corner speeds are 0.98 of McLaren's (never above 1.00) and it brakes where McLaren does
(Dubai lesson 73: +5, -15, +10, +5 m).  0.54 laid fom_car's records from gate 0, not the timing line: corner speeds up
to 1.18 of McLaren's, braking 10-25 m late.  PASS: at every corner minimum fom_car is at most MAX_RATIO of McLaren,
and at every braking corner (a drop of DROP_KPH or more) its braking onset is within ONSET_M of McLaren's.
"""
import sys

import numpy as np
from scipy.ndimage import median_filter

from egoformats import bxml
from egoformats.erp import Erp
from kuwaitpkg import aigen as A

MAX_RATIO = 1.01
ONSET_M = 15.0
DROP_KPH = 30.0
PACKAGES = ("f1_2026_vehicle_package", "f1_2025_vehicle_package")


def profile(res, key, L):
    r = next(r for r in res if r.type == "VPTimes" and key in r.name)
    R = [x for x in A.vpt_parse(r.fragments[0].data())[0]["recs"] if abs(x["head"][6] - 1) < 1e-3]
    return median_filter(np.median(A._speeds(np.array([x["t"] for x in R]), L), 0) * 3.6, 3, mode="wrap")


def check(res, pk, L):
    vs, vm = profile(res, f"{pk}/fom_car/", L), profile(res, f"{pk}/mclaren/", L)
    n = len(vm)
    ds = L / n
    mins = [i for i in range(n) if vm[i] == min(vm[(i + j) % n] for j in range(-12, 13)) and vm[i] < 0.9 * vm.max()]
    ratio = max(vs[i] / vm[i] for i in mins)
    onsets = []
    for i in mins:
        j = i
        while vm[(j - 1) % n] > vm[j % n]:
            j -= 1
        if vm[j % n] - vm[i] < DROP_KPH:
            continue

        def on(v):
            top = max(v[k % n] for k in range(j - 3, j + 4))
            k = j - 3
            while v[k % n] > top - 10 and k < i:
                k += 1
            return k * ds
        onsets.append(round(on(vs) - on(vm)))
    worst = max(onsets, key=abs) if onsets else 0
    ok = ratio <= MAX_RATIO and abs(worst) <= ONSET_M
    print(f"{'PASS' if ok else 'FAIL'} {pk}: fom_car corner speed at most {ratio:.2f} of McLaren's (<= {MAX_RATIO}); "
          f"braking onset fom - McLaren {onsets} m (within {ONSET_M:g})")
    return ok


def main(argv):
    res = Erp.read(argv[1]).resources
    L = A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data())).main.L
    return 0 if all([check(res, pk, L) for pk in PACKAGES]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
