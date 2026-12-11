# LilSki's elements and EA's stock equivalents (11 Dec 2026)

**The rule** (the user, 11 Dec 2026, on 1.0.7's floating crowd): "Let's replace these creator stands with EA's stands.
Then in future builds we can replace all original creator's elements with EA's if there are available in stock tracks."
Dubai lesson 38 says the same: the author's model shows *what* and *where*; EA's assets are the material, and the
author's model stays only where EA has nothing that fits. One build answers one question, so each family below is its
own build, in the order given, with a render of every place it changes.

The yardstick is what we have of EA's: Bahrain's whole layer set (`vendor/kuwait-f1-mod/game_files/decoded/b2pkg`) and
the shared `core_*` kit it uses. Counts are his imported triangles (`lilski_watkins_glen.kn5`, `trees.kn5`,
`veh.kn5`, `endurance.kn5`; `people.kn5` and `pitobjects.kn5` are not imported).

## Done

| His element | EA's in its place | Build, lesson |
|---|---|---|
| Tyre walls, armco, SAFER, catch fences, chain fences, sand barriers, pit wall | `core_barr_*` impact / debris / pit-wall pieces on every collision wall, with end pieces and marshal gates | W2-W10, lessons 40-42 |
| 19 flag stations, static marshals | Bahrain's whole marshal post (hut, panel, marshals, car) | lesson 15 |
| Brake markers `bmarker*` | EA's knock-over boards | W2 |
| Tree cards (TREE1-5, bushes) | EA's broadleaf speedtrees | `ea_trees.py` |
| Crowd cards (`people.kn5`) | EA's 3D crowd members (on open ground: lesson 16, 19) | W1 |
| No start gantry | `bah_dressing_startgantry_a` | lesson 12 |
| No podium | EA's podium in Victory Lane | lesson 13 |
| Pit boxes, no pit building | EA's garage modules with a roof | lesson 30 |
| **9 grandstands** (`objects.0xx`, `Cube.362-363`; 3,740 of his people on them, floating in 1.0.7) | **`bah_building_grandstand_l` × 11 with its own seated crowd (972 people each)** | **W11, lesson 46** |

## Still his: EA equivalents, in the proposed order

| # | His element | Imported triangles | EA stock equivalent | Notes |
|---|---|---|---|---|
| 1 | Speaker poles (`speaker pole1*`, 5 nodes: rows of poles along the straights), power poles (`powerpole*`) | 42.9k + 14.0k | `tannoy_pole_a` (Bahrain lays 58), `antenna_pole_a/b/high_a` | Positions from his pole bases; one EA pole per his pole, same height class |
| 2 | Portable toilets (`portapotty`, 8), bins (`trashcan`, 9), `bathroom` | 0.6k + 9.7k + 0.2k | `bah_dressing_portaloo_a` / `core_dressing_portaloo_a` (55 at Bahrain); no EA bin: bins stay or go | In rows, as Bahrain sets them |
| 3 | TV camera platforms (`cam_tv`, 3) | 6.4k | `camera_stand_a` (7), `cam_catcam_post_a/b` | At his positions, facing the track |
| 4 | Tents (`TENT_022`, `tents.*`: hospitality marquees in the paddock and on the banks) | 128k | `core_dressing_marquee_a_01`, `_b_01..12`, `_c_01..03` (420+ at Bahrain) | Footprints matched by size class; aligned in rows |
| 5 | Parked cars, RVs, semitrailers (`PARKED_CARS`, `SLPcar`, `LPRV1/2`, `Trailer2`) | ~380k | EA's `VehiclePlacement` (52 at Bahrain), `portacabin_*`, `crate_shipping_a`, `core_dressing_container_a` | The campground identity of the Glen: needs the user's call (EA has no RVs) |
| 6 | Portable light towers (`endurance.kn5`) | 40k | `lightpole_lrg_a/d`, `bah_furniture_floodlight_l` | Night use only |
| 7 | Ad signs (`adsignny`, `adsignzippo`, `Sunoco`, `T1BB`, `signwall`, the `Plane.*` boards) | ~4k | `bah_billboard_01`, `bespokebanner_*` | His are Watkins Glen's own brands (identity): ask the user |
| — | His buildings (`tower`, `scoringtower`, `towerBS`, `VL` Victory Lane, `Esses Bridge`), his ground (land.kn5) | | none that fits: `bah_building_*` are Bahrain's desert architecture | Kept, as Dubai kept its pit building and city |

Each replacement is checked as lesson 46's: his piece and everything hanging on it out of the import by exact name
(nothing left floating, Dubai 78), EA's piece in its place by the rule Bahrain lays it, a plan view and renders before
and after, lint and the gates.
