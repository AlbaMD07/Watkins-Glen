# W11 / Swofty 1.0.8: EA's grandstands in LilSki's stands' places (11 Dec 2026)

**The question** (the user, 11 Dec, on 1.0.7): "The crowds are floating at the stands. Let's replace these creator
stands with EA's stands." The user chose "Mix by size". Do EA's stands stand right, with their people on them?

1.0.8 = 1.0.7 (W10) + lesson 46. One question: the stands. Private build, for the user's own use only (LilSki's art).

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Watkins Glen - 1.0.8_PRIVATE.swoftyaddon` (joined) | 470,566,266 | `c2e3afc3a79a94586fba4ac3ff1dbe5702773f7debd4dd3a0a6ab9ceb31b43b5` |
| `.part0` | 419,430,400 | `15823cc73875c826f77baaab4676626064d8c06c6b83d5ae4f885286b6074f1a` |
| `.part1` | 51,135,866 | `e4a094663a79c67b09d350a780601e9dfa4447d6d7713eabb30ee277808c7259` |
| `watkins_glen.erp` inside | 470,505,695 | `69424df8dc52b9dcfed80db03744753683c8af6399196c687977f382a52b9eaf` |

## 2. Join and check (Windows)

    copy /b "Watkins Glen - 1.0.8_PRIVATE.swoftyaddon.part0" + "Watkins Glen - 1.0.8_PRIVATE.swoftyaddon.part1" "Watkins Glen - 1.0.8_PRIVATE.swoftyaddon"
    certutil -hashfile "Watkins Glen - 1.0.8_PRIVATE.swoftyaddon" SHA256

The hash must read `c2e3afc3…43b5`. Remove 1.0.7 from Swofty first (same code `watkins_glen`).

## 3. What changed (lesson 46)

- **His 9 stands out of the import** (36 nodes: seats, railings, fascias, back boards, press-box glazing, an upper deck).
- **18 EA Bahrain stands in their places**, mixed by size (`data/stands_plan.json`, `tracks/watkins_glen/trackside.json`):
  - `bah_building_grandstand_l` (69 m, 972 people): main grandstand x2, T1 outside, T1 back, the Esses, the Inner Loop,
    T11 approach;
  - `bah_building_grandstand_k` (25.5 m, 222 people): pit-straight bleachers x7, the Toe x2, the last corner x2.
- On his front lines, except the pit-straight row: his bleachers stood on a barriered wall, so that row is 10 m back.
- Only his speaker poles inside the new stands were cut (two pole-line pieces, 11,838 triangles); his buildings stay.
- His crowd cards inside his stands' outlines go; 10 EA trees that would stand in the pit-straight row are not planted.
- EA's stand kit comes with each large stand: fan flags (among them 3 Bahraini per stand, 21 in all) and rail banners
  (one US). Left as EA ships it; US fan flags would be their own build.

## 4. Gates (all passed before the zip)

Lint 13 pass, 7 warn (new: `scene.stand_back`, 11 of 18 stands with lap within 160 m behind; EA's stands are open
behind), 0 fail; **stands_check PASS: 18 / 18 placed, 9,246 people, 0 buried, no barrier line or drawn object in a
footprint**; pace gate 71.83 / 85.12 (+-0.00 %), no step over 12.6 km/h; origin -5 m; fom 0.98 / 0.97; trackinfo 63
tiles; textures 0 missing; pit_smooth 0.045 m; pitvol 0 in the main list; pkg_audit PASS. Ship gates PASS (code
`watkins_glen`, 59 + 357 values; opcheck not measured, no `db.set`s: lesson 45).
Renders of all nine stand sites from the track and the air (`work/render/stands_w11`, private): every stand on its
ground, its people seated.

## 5. To test in game

Drive a lap and look at each stand: the people sit on the seats (none in the air), the stands stand on the ground.
