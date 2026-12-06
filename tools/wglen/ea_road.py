"""EA's road cross-section for trackgen (0.27; the user: "use the asphalt of stock tracks that are known to be smooth";
docs/LESSONS_ARAGON.md §27).

Measured on EA's Bahrain and on Kyalami (whose road the user calls amazing), tools/wglen/qa/road_section.py: the road
is ONE plane across, no crown (the middle 1 mm off the chord; trackgen's crown stood 58 mm, a ridge the racing line
crosses), tilted ~2.5-2.9% (Kyalami 1.6%) and, in corners, down to the inside (Bahrain 97%, Kyalami 94% of corner
sections), turning over gradually (twist p99 ~1.9 % per m).  So the crossfall here is our own centreline's: full
CROSSFALL_PCT down to the inside wherever the radius is under R_FULL_M (scaled by curvature above it), smoothed along
the lap over SMOOTH_M (Gaussian sigma) so that it turns over between corners instead of flipping.  Nothing of the AC
source is used.  trackgen's road height becomes z(s) + xf(s) * d (d positive to the left; crown crossfall 0).
"""
import numpy as np
from scipy.ndimage import gaussian_filter1d

CROSSFALL_PCT = 2.5
R_FULL_M = 1000.0
SMOOTH_M = 40.0    # 0.27 test 4: 12 m turned the crossfall 0.1 %/m (p99); a twisted quad split in two kinks by
                   # (dc/ds) x strip width at its diagonal: 4-7 mm/m2 on the T16 approach.  40 m: 0.036 %/m, ~1.2 on 3.2 m strips
_CACHE = {}


def crossfall(track) -> np.ndarray:
    """Per dense station of a trackgen Track: the slope (dz/dd, d + = left), EA's rule."""
    key = id(track)
    if key not in _CACHE:
        k = np.asarray(track.k_dense, float)
        c = -CROSSFALL_PCT / 100.0 * np.clip(k * R_FULL_M, -1.0, 1.0)      # k > 0 turns left: the left (inside) low
        ds = float(np.median(np.diff(track.s_dense)))
        _CACHE[key] = gaussian_filter1d(c, SMOOTH_M / ds, mode="wrap")
    return _CACHE[key]
