# W6 / Swofty 1.0.3: does the ground draw again? (7 Dec 2026)

**The question:** 1.0.2 (W5) drew no terrain in game (the user's screenshot, 7 Dec: no road, no ground, none of
LilSki's scenery; only EA's own layers: barriers, gantry, garages, crowd, trees). W6 is W5 with one change: 1.0.1's
two filler materials (`kwt_infield_grass_01`, `kwt_outfield_sand_01`) put back, byte for byte. Of 4,044 resources
only those two differ from 1.0.2. If the ground draws, the filler materials were the cause (lesson 34).

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Watkins Glen - 1.0.3_PRIVATE.swoftyaddon` (joined) | 462,723,084 | `b9344a110e054c5172f5d02b7ca5d28b33a0f90861789935d0b209d1dd236aab` |
| `.part0` | 419,430,400 | `56cd66a223a902186d43e493d71287073d74e23cb06d5591bfab38bbe2928548` |
| `.part1` | 43,292,684 | `661a94e26830e311b0ed40f1a0c2eed30ff272cd52f63db7ab57bd7ddac7f2c8` |
| `watkins_glen.erp` inside | 462,663,395 | `4ed4a6c252c938b7f8233d4aaae67b8ed1e4045c2a9797f37e2a7305b0a9935b` |

## 2. Join and check (Windows)

    copy /b "Watkins Glen - 1.0.3_PRIVATE.swoftyaddon.part0" + "Watkins Glen - 1.0.3_PRIVATE.swoftyaddon.part1" "Watkins Glen - 1.0.3_PRIVATE.swoftyaddon"
    certutil -hashfile "Watkins Glen - 1.0.3_PRIVATE.swoftyaddon" SHA256

The hash must read `b9344a11…6aab` (checked here on the joined parts). Remove 1.0.2 from Swofty first (same code).

## 2a. What 1.0.2 was checked for (all equal to 1.0.1 or EA's)

KMT's terrain verifier (tiles, ranges, index bounds, strides, geometry inside tile bounds): 0 errors, as 1.0.1; no NaN
in any vertex stream or tile bound; the roof material is his asphalt's with its own albedo, every texture it names in
the package, its texture BC7 (format 70, as EA's trees) with a full mip chain. What it missed: the filler materials
named EA's sand albedo, a texture the package did not carry (lesson 34, corrected: the shared path was not the cause).
**Result (the user, 7 Dec): 1.0.3 draws the ground.**

## 3. Expected in game

The ground, the road and LilSki's scenery as 1.0.1; the Esses and the Boot clear; the garage roof; his verges green.
Our filler ground back to 1.0.1's dark olive (the patchwork's olive wedges return until the colour is redone safely).
