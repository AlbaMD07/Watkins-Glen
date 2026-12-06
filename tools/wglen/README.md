# tools/wglen: Road America's build tools

A copy of MotorLand Aragón's `tools/aragon/` at 0.55 (Aragón commit `3d2a3b6`), renamed mechanically
(`aragonm` → `watkins`, `paul_ricard` → `texas_nat`, `fn_aragon` → `wg_ac`, `tools/aragon` → `tools/wglen`), plus
Road America's own tools. **A renamed tool is not an adapted one** (docs/LESSONS_RA.md 7): each is read, its Aragón
values replaced by Road America's measured ones, and moved to the "adapted" list before a build relies on it.

## Adapted or new (5 Dec 2026)

| tool | what | state |
|---|---|---|
| `geometry.sh` | Phases 1-2 in one run: inputs, kerbs, pit wall, trackgen, ground collision | new; runs clean (969 cells, 0 holes) |
| `prepare_inputs.py` | LilSki's layout at the track root, `phy.kn5`, `spawns.kn5`; edges parsed either way, z sign measured, unequal sides paired; kerbs from `land.kn5` | adapted |
| `kerbs_ac.py` | LilSki's kerb runs → trackgen traced kerbs (1.5 m) | new |
| `pit_wall_follow_ac.py` | LilSki's pit wall (`VISWALL.074`, `armco.PIT`) → trackgen `wall_follow_csv` | new (Aragón's is `visual/pit_wall_follow_ac.py`) |
| `plan_view.py` | plan-view drawing of the inputs (no renders needed) | new |
| `ac_markers.py`, `env.sh` | paths only | adapted |
| `kmt_run.py` | trackgen hooks (EA crossfall, collision rows, pit-wall window) used as they are | **partly**: the hooks below are still Aragón's |

## Adapted since (6 Dec 2026)

| tool | Road America |
|---|---|
| `kmt_run.py` route7/9/10/11, camtrack, flags, f1garages / sceneaudit | 14 official corners, T1/T10/T11/T16 lines dropped, Road America's camera complexes, the US flag (`us_flags.py`); the mirror hooks are out (pits on the right, as Bahrain) |
| `build.json` / `track.json` colours | LilSki's `curbs.dds` red / yellow, brighter |
| `scenery/*`, `visual/*`, `eabarriers.py`, `hut_posts.py`, `ea_trees.py`, `trees_xz.py`, `crowd_seats.py` | LilSki's files and material names (lessons 8-9) |
| `pit_shift.py`, `functional.py`, garage values in `build_all.sh` | lessons 10-11 |
| `scenery/hybrid_walls.py` / `build_walls.sh` | 8 m ribbon pieces (lesson 14) |
| `career/aragon_values.py`, `career/menu_art.py`, `make_swofty.py`, `manifest_aragon.py`, `pace/ar_common.py`, `pace/ar_race.py` | Road America's names, laps (46), weather, sessions, ERS (9.14 MJ), own code (lessons 12-13) |
| `brakeboards` corners, `crowd_colours.py` row | T1, T5, T8, T12, T14; `texas` (EA's Austin; there is no `austin` row) |

The rest (`markupfix`, `pit_merge`, `pit_space`, `prune_aragon`, `refill.py`) measure each track's own data and are used as they are.
