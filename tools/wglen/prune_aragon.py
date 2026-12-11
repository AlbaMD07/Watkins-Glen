"""Dead weight out of Aragón's package (0.26; the constitution's audit, check 1): Dubai's prune_dead.py, unedited, with
Aragón's own dead resources added to its list: Bahrain's crowd placement (34,538 people nothing places; Aragón's layers use
its own) and a Bahrain kerb texture nothing references.  Removed only if no remaining resource names them, then to a
fixed point (prune_dead's own rule).  Run on the build-code package (watkins), before shipcode.
    python prune_aragon.py <package dir> <out package dir>"""
import sys

import prune_dead as P

P.DEAD = [d.replace("|bah_building_grandstand_l|", "|") for d in P.DEAD] + [r"terrain/textures/bah_rumble_unique_a_01_dh\.tif"]
# lesson 46: EA's large grandstand stands in LilSki's stands' places; Dubai's list has it dead (Dubai places none).  The
# assert at prune_dead's end stopped W11's first run when the trackside layer named it, as it should
assert not any("grandstand_l" in d for d in P.DEAD)

if __name__ == "__main__":
    P.main(*sys.argv[1:])
