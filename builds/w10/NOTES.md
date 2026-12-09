# W10 / Swofty 1.0.7: the user's 1.0.5 verdict fixed, the AI slowed (9 Dec 2026)

**The questions** (the user, 9 Dec, on 1.0.5): is the grass Watkins Glen's colour now; does the pit exit run smoothly
onto the race road; are the visual faults gone; is the AI slower at 60 ("Slow down the ai")?

1.0.7 = 1.0.5 (W8) + lessons 37-44. 1.0.6 (W9) was built and rendered here, never delivered. Private build, for the
user's own use only (LilSki's art).

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Watkins Glen - 1.0.7_PRIVATE.swoftyaddon` (joined) | 469,508,007 | `063bf4886f47f23a11d1e840ded781e4ac54c5aaaaf8a78b13ac4db4f5c4f907` |
| `.part0` | 419,430,400 | `df2f203b1bdb2eecfcd59d146289c51ccff8a7d89d12c96707c0d5c4ad1237f0` |
| `.part1` | 50,077,607 | `c741a109f5934984e6031d7847498db1b4bfec5da24e3e48ef9ebcee5d4b3dee` |
| `watkins_glen.erp` inside | 469,448,316 | `178a0420350e9413408a1cb7a9f6840384e3ea94dabf18ea7b0b9ef6a11bfe84` |

## 2. Join and check (Windows)

    copy /b "Watkins Glen - 1.0.7_PRIVATE.swoftyaddon.part0" + "Watkins Glen - 1.0.7_PRIVATE.swoftyaddon.part1" "Watkins Glen - 1.0.7_PRIVATE.swoftyaddon"
    certutil -hashfile "Watkins Glen - 1.0.7_PRIVATE.swoftyaddon" SHA256

The hash must read `063bf488…f907`. Remove 1.0.5 from Swofty first (same code `watkins_glen`).

## 3. What changed

- **Grass** (38): LilSki's lime aerial-photo land and our filler on EA's `core_grass_a_04` at EA's tint, world-mapped.
- **Pit exit** (37, 43): the lane on LilSki's own heights, smoothed (pit_smooth gate: max step 0.045 m); the ground
  beside the lane follows it; the paddock edge's 0.9-1.3 m drop is now mostly <= 0.4 m.
- **Ground seams** (39): his ground's edges meet ours (apron_meet) instead of stepping 6-28 cm.
- **Barriers** (40-42): rails pitched to the ground (no staircase); set-back walls behind gaps drawn as overlapping
  marshal gates (9); EA's end pieces at every open run end (62 impact, 38 debris fence).
- **AI** (44): corner speeds of the pace records 3.7 % lower over 150-250 km/h (factor 0.9628), ~1.2 % slower lap at
  difficulty 60. Reference moved to 71.83 / 85.12 s with the reason (`ai_pace_reference.json`).
- Collision vs W9: <= 46 triangles differ per surface (the ground under the pit exit); layout, walls, garages unchanged.

## 4. Gates (all passed before the zip)

Lint 14 pass, 6 warn, 0 fail; pace gate 71.83 / 85.12 (+-0.00 % of the new reference), no step over 12.6 km/h;
origin -5 m; fom 0.98 / 0.97; trackinfo 63 tiles; textures 0 missing; pit_smooth 0.045 m; pitvol 0 in the main
list; pkg_audit PASS; braking cue: red moves <= 2 m at every corner.
**Ship gates, run for the first time on this track (lesson 45):** dbcheck: code `watkins_glen`, 59 Track values and
349 data-set values on the user's database, 0 problems; swofty.json shape PASS; **opcheck: not measured** (the addon has
no `db.set`: every value rides in the manifest, as in every WG build; RA lesson 32 not yet carried over).

## 5. Known, not fixed here

- Pit s 850-880: 0.6-0.8 m from the paddock edge down to his land (off the lane, not driven).
- Pit s 830: a hairline crack on apron_meet's cut line (already in 1.0.6).

## 6. To check in game

The grass colour; drive out of the pits onto the track (smooth?); a race at 60, the AI's laps 2-5 (the AI's best
against yours: was 1.014, stock 1.026-1.027).
