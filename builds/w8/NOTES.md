# W8 / Swofty 1.0.5: the pit lane's track space as EA's Bahrain (9 Dec 2026)

**The question** (the user, 9 Dec: "Go ahead", after `docs/reviews/PIT_AUDIT_1.0.4.md`): with every garage, box and
the safety car in the pit list only, do drive-out, the return to the garage and a race pit stop behave? (lesson 36)

1.0.5 = 1.0.4 (W7, not yet tested in game: T10's brake line, lesson 35; the green ground with its texture, lesson 34)
+ one change, the track-space volumes along the pit lane. Collision, walls, perches, garages, scenery, AI line and
pace records: unchanged (pace gate +-0.00 %). Private build, for the user's own use only (LilSki's art).

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Watkins Glen - 1.0.5_PRIVATE.swoftyaddon` (joined) | 462,728,421 | `aad1fc9597f9fbbab5ed68a3df316d72e8c377e28119cbaf68d29ffa4444abf9` |
| `.part0` | 419,430,400 | `a6095c591baae209de2b1c0790a533128fa1381a07f6064b8074867f3644e433` |
| `.part1` | 43,298,021 | `afb803b79e2f01b120265c2fc8cddfb92a4fd34c06e786b76cd09f06b7d1accd` |
| `watkins_glen.erp` inside | 462,668,732 | `91e2b9e44ca85357e23d510f06f95b4c8311e46543564521ee9c6f1299b4ac2c` |

## 2. Join and check (Windows)

    copy /b "Watkins Glen - 1.0.5_PRIVATE.swoftyaddon.part0" + "Watkins Glen - 1.0.5_PRIVATE.swoftyaddon.part1" "Watkins Glen - 1.0.5_PRIVATE.swoftyaddon"
    certutil -hashfile "Watkins Glen - 1.0.5_PRIVATE.swoftyaddon" SHA256

The hash must read `aad1fc95…abf9` (checked here on the joined parts). Remove 1.0.4 from Swofty first (same code).

## 3. What changed

| | 1.0.4 | 1.0.5 | EA Bahrain |
|---|---|---|---|
| Pit objects (garages, boxes, safety car) in the main list | 41 of 41 | 0 of 41 | 0 |
| Main volumes over the pit lane (pit s 280-860) | 38 m behind the garages to 30 m past the track | none: the main list stops at the pit wall | none |
| Pit list on the track's side, along the boxes | 4.0-5.5 m (short of the wall) | 5.0-6.0 m: the wall's face + 0.3 m | its pit wall |
| Lint trackspace.reach / road | 200 m2 / 0 m2 | 200 m2 / 0 m2 | |

The cause: `pit_space.py`'s margins were Aragón's (a wall 4-5 m off the track); Watkins Glen's wall stands on the
track's edge (lesson 36).

## 4. Gates (all passed before the zip)

Lint 14 pass, 6 warn, 0 fail; **pitvol (new): 41 pit objects, 0 in the main list** (fails 1.0.4); textures 0 missing;
brake line 100 on gate 357 (R 122.6 m); pace +-0.00 %; spike 11.6 km/h; fom_car 0.98 / 0.97; track info 63 tiles;
origin median -5 m; pkg_audit pass.

## 5. To check in game

1. Practice: drive out of the garage, all the way to the pit exit: control handed back only at the exit, no spin.
2. Return to the garage: the car drives in forwards, straight into its own garage.
3. A race pit stop, in and out.
4. From 1.0.4: the ground in one green; a race recording for T10's exit (the AI's laps 2-5).
