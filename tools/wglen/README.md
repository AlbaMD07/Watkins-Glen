# tools/wglen: Watkins Glen's build tools

A copy of Road America's `tools/roadam/` (RA commit `7248efa`), adapted file by file; the table "Watkins Glen" below
says what changed.  Road America's own history follows.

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

## Watkins Glen (6 Dec 2026)

| tool | Watkins Glen |
|---|---|
| `shift_source.py` | new: the source moved +115 m in z to fit KMT's terrain grid (lesson 11) |
| `prepare_inputs.py`, `ac_markers.py` | the `boot` layout folder, markers from `pb.kn5` / `lt.kn5`, physics keys case-insensitive, `OFFICIAL_M` 5472 (lessons 1-4) |
| `trackgen/watkinsglen.yaml` | pit wall 0.30 m (lesson 5) |
| `pit_measure.py` values, `pit_shift.py`, garage values in `build_all.sh` | lessons 8-9 |
| `runoff_ra.py` | pieces wrap round the lap (lesson 10) |
| `functional.py` | EA's start gantry (lesson 12), the podium in his Victory Lane (lesson 13) |
| `kmt_run.py` route9 / camtrack | 11 official corners, the Inner Loop one complex, kinks dropped (lesson 14) |
| `hut_posts.py` | EA's whole post at his 19 flag stations (lesson 15) |
| `crowd_seats.py` | EA's crowd at his 10,782 crowd cards (lesson 16) |
| `career/menu_art.py` | menu pictures drawn from the track's data (lesson 17) |
| `career/aragon_values.py`, `manifest_aragon.py`, `make_swofty.py`, `deliver.py`, `pace/*` | Watkins Glen's names, 55 laps, 11 corners, weather (Finger Lakes summer), daylight, ERS (1.42 MJ/km of the AI lap), overtake point at T11 |
| `brakeboards` corners | T1, the Inner Loop, T6, the Toe, the Heel |

`tracks/watkins_glen/manifest_aragon.json`, `career.json` and `values.json` are `aragon_values.py`'s outputs, written
from W1's package: fuel ratio 0.8933 (`kuwaitpkg.fuel`, work/data/fuel_ratio.json), specialist objectives 204 / 124 and
202 / 121 mph (`career/specialist_estimate.py`), pit loss 15.6 s (`career/pitloss_estimate.py`). Run again when the line
or the pit lane changes.

The vendor venv needs, beyond KMT's own requirements, `etcpak` (route4's UI textures) and `texture2ddecoder` (colourfix,
rebrand, route4): `vendor/kuwait-f1-mod/.venv/bin/python -m pip install etcpak texture2ddecoder` (lesson 21).
