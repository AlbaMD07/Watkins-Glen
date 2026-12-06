# W3 / Swofty 1.0.1: W2 with the track-info file EA's way (6 Dec 2026)

**The question:** does Watkins Glen load now? W2 (1.0.0) crashed the game on loading (the user's crash dump): an access
violation in a 64 MB stack allocation while the game read `tod/trackinfo_watkins.trackinfobin`, whose tile 0 was grid
cell (0, 2). EA's Bahrain and Autopolis store tile 0 at (0, 0) (Autopolis's holds no data: kept on purpose). W3 stores
an empty tile at (0, 0) first (63 tiles); the heights are unchanged (lesson 27). Everything else is W2's
(`builds/w2/NOTES.md`): of 4,041 resources only that one differs. Private build, for the user's own use only.

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Watkins Glen - 1.0.1_PRIVATE.swoftyaddon` (joined) | 462,733,928 | `fe2f3d4667f818974386ed55e3e2deb587f73d7a5d4ab379c595c24ad8e55228` |
| `.part0` | 419,430,400 | `7750d8cf5bcae52d6821497bed9b74c6c096ad4b4656ba5c230e7d50c9428b1c` |
| `.part1` | 43,303,528 | `24d5b37f6bb0601012dd1e7734966e88c7d5e11094346e946f2d2e021daff97f` |
| `watkins_glen.erp` inside | 462,674,239 | `25b1a9a30c560bcdf511bd9377306dba880847b3b1838b0c6ba5e4f1e01c9bd6` |

## 2. Join and check (Windows)

    copy /b "Watkins Glen - 1.0.1_PRIVATE.swoftyaddon.part0" + "Watkins Glen - 1.0.1_PRIVATE.swoftyaddon.part1" "Watkins Glen - 1.0.1_PRIVATE.swoftyaddon"
    certutil -hashfile "Watkins Glen - 1.0.1_PRIVATE.swoftyaddon" SHA256

The hash must read `fe2f3d46…5228`. Remove 1.0.0 from Swofty first (same code `watkins_glen`).

## 3. Gates (all passed)

Lint 14 pass, 6 warn, 0 fail; trackinfo gate (new, lesson 27) 63 tiles on a 7 x 15 grid, tile 0 at (0, 0); pace gate
71.44 / 84.10 s (+-0.00 %); spike 11.6 km/h; fom_car 0.98 / 0.97, within 5 m; pkg_audit; origin -5 m; 12 AI corner
zones with one brake line each; ship-code rename 597 resources, 0 broken references.

## 4. To test in game

1. It loads (W2 crashed ~80 s after the core loaded, during the track load). If it still crashes, the new dump goes
   first: the crash report names the resource being read.
2. Then W2's list: a career weekend, a pit stop, the start and podium, the AI on laps 2-5, ERS, the crowd.
