# Source: LilSki's Watkins Glen for Assetto Corsa

| | |
|---|---|
| File | `lilski_watkins_glen_1.1.7z` (the user's Google Drive link, downloaded 6 Dec 2026) |
| Size | 297,749,616 bytes; 786 MiB unpacked |
| sha256 | `72e2ed2e4909a8a329387779d26e4f94862f1ecef48424580fc7125609d04423` |
| Track | `lilski_watkins_glen` 1.1, LilSki (ui_track.json: year 2017) |
| Layouts | `boot` (5,430 m in ui_track.json; the Grand Prix course with the Inner Loop) **used**; `boot_classic` (no Inner Loop); `short` / `short_classic` (3,950 m) |
| Location | 42°20′25″ N, 76°56′36″ W; clockwise, 43 pit boxes, width "9m-12m" |
| Licence | **none in the archive** (no readme or licence file). Treated as private: personal use only until LilSki's permission is recorded |

**Private use only.** These are LilSki's files. They stay out of git (`.gitignore`), and anything built from them
ships only as a private build for the user. Ask LilSki before sharing anything made from them.

## What is in it (the boot layout: `models_boot.ini`)

| kn5 | what |
|---|---|
| `lilski_watkins_glen.kn5` | walls, tyre walls, armco, catch fences, sand barriers, buildings and signs; **also physics**: the pit wall `01WALL.001` and the garage-side wall `01WALL.030` |
| `land.kn5` | the visible ground (`VISLAND*`), blends, the painted edge line (`line`), pit lines, decals, drains |
| `phy.kn5` | physics: `01road` (the road, lower case, 729,433 triangles), `02ROAD`/`03ROAD`, `01CURB*`/`01CURBT`, `01PITS`, `01PADDOCK`, `01GRASS`, `01SAND`, `02OUT`, `01classic` (the Classic layout's straight, invalid in boot), `0nWALL` (44) |
| `pb.kn5` | `AC_START_0..42`, `AC_PIT_0..42`, `AC_HOTLAP_START_0`, audio emitters |
| `lt.kn5` / `st.kn5` | timing gates `AC_TIME_0..2` for the long (boot) / short courses |
| `groove_b.kn5` | the boot layout's rubber; two physics walls `04WALL*` closing the Classic straight beside the Inner Loop |
| `trees.kn5`, `grass.kn5` | tree cards, grass |
| `pitobjects.kn5`, `veh.kn5`, `people.kn5`, `cf.kn5`, `lights.kn5`, `endurance.kn5` | pit equipment, parked vehicles, spectators, camera-facing people, lights, endurance dressing |
| `blimp.kn5`, `scout_plane.kn5`, `bannerplane.kn5` | animated extras (CSP `.ksanim`; not used) |

Physics surface keys (`boot/data/surfaces.ini`): ROAD 1.01, PITS 0.98, SAND 0.80 (invalid), CURB 0.98, GRASS 0.60
(invalid), CLASSIC 0.99 (invalid), OUT 0.95 (invalid), PADDOCK 0.98.
