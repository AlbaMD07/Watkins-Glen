# Road America: the source and Phases 0-2, measured (5 Dec 2026)

LilSki's AC Road America 1.0 against the constitution's Phases 0-2. Everything here is reproducible with
`sh tools/roadam/geometry.sh` (outputs in `work/`, private). Nothing has been packaged yet (`docs/PLAN.md` §2).

## Phase 0: identity

| Check | Road America | Pass mark | Verdict |
|---|---|---|---|
| Source on disk, sha256 recorded | `data/source.json` | recorded | PASS |
| Licence recorded | none in the archive | recorded, build private if needed | builds private (`*_PRIVATE.zip`) until LilSki says otherwise |
| Ship code free in the user's database | `texas_nat`: 1 dataset, 0 weekends, no addon on it (`data/code_survey.json`) | a free stock code | PASS on the 17 Nov database; `dbcheck` / `opcheck` at the first build |
| Donor | Bahrain (Aragón's chain reads its files by name) | the closest stock track | Bahrain: clockwise, pit lane on the driver's right, as Road America |
| EA files on disk | Bahrain, AI library (28 tracks), database | everything | **one missing: the user's Autopolis 1.1.5 package** (KMT route4/route5 read it; `source/GAME_FILES.md`) |

## Phase 1: geometry

| Check | Road America | Pass mark | Verdict |
|---|---|---|---|
| Direction | clockwise (AC ui and trackgen) | as real | PASS |
| Length | AI-lap centre of the asphalt 6,438.8 m; LilSki's edge midline 6,452.7 m; official 6,515 m (4.048 mi) | within 0.5 % of the real | **WARN, -1.17 % against the official figure.** The official 4.048 mi is a measured line, not the asphalt's centre; laser-scanned sims list ~4.01 mi (6.46 km), -0.3 %. Without imagery (this environment reaches no map server) the scale can't be settled; the menus say 6.515 km, pace and ERS use the measured lap |
| Asphalt width | median 9.1 m (p5 8.9, p95 11.4) | as source | LilSki's "9m-12m" |
| Timing | finish at the AC_TIME_0 gate; sectors at AC_TIME_1 (s 2,453) and AC_TIME_2 (s 4,609) | as source | PASS |
| Grid | AC's 43 slots behind the finish line (pole 3.3 m back); trackgen's 22 from the line | 22 | PASS |
| Corners | trackgen 16 (two front-straight kinks among them); official 14 (`tracks/road_america/corners_official.csv`, LilSki's section names) | the official turns | PASS (T2, T4 are flat kinks, R ~1 km; T10 = the Carousel's second apex, medium confidence) |
| Kerbs | LilSki's 31 runs, 2,329 m, from his physics kerbs (`land.kn5` 01CURB*); drawn 1.5 m wide | AC kerbs ≤ 0.5 m median from ours | **PASS: 0.39 m median** (p90 0.84 m: his are 0.8 m wide, ours 1.5 m) |
| Kerb profile | flat, 4 cm (his: median 7 mm over the road, p95 4.4 cm, no ridges) | as source | PASS (also the collision's cell budget, below) |
| Pit lane | AC pit AI line, 1,654.6 m; it rides the race road for its first 310 m and after the merge. Separate pit road from track s 5,988 (entry) to 394 (exit, before T1); limiter pit s 390-1,161 | entry and exit where real | PASS (by the source; the user's eye in game) |
| Pit wall | LilSki's `VISWALL.074` + `armco.PIT`, lane face 4.1 m median, pit s 529-1,129 (`pit_wall_follow_ac.py`; his physics wall `01WALL.075` agrees) | along every box | PASS |
| Pit boxes | his 43 at 7.7 m (pit s 745-1,102); EA's garage set will stand at 15 m in their middle (pit s 848-998) | 12 boxes and garages | set at assembly (`garage_boxes.py`) |

## Phase 2: collision (the ground collision, before the AC walls)

| Check | Road America | Pass mark | Verdict |
|---|---|---|---|
| Cells | 969 (flat kerbs) | ≤ ~1,000 shipped | PASS so far; the AC walls still to add (without any walls: 884) |
| Holes on the track / pit lane | 0 / 0 (84,886 samples) | 0 | PASS |
| Steps over 25 cm | 0 | 0 | PASS |
| AI gates on collision | 490 / 490, max dy 7 cm | all | PASS |
| Spots with ground | grid 22/22, garages 22/22, F1 garages 11/11, boxes 11/11 | all | PASS |

**The cell budget is tight here.** With sawtooth kerbs (KMT's default, Aragón's) the ground collision was 1,179 cells,
and 1,057 even with no walls at all: Road America is 20 % longer than Aragón and spreads over 1.4 × 1.8 km. Flat kerbs
(as LilSki's) take it to 969. The walls stage must be measured against 1,000 before anything ships.

## The scenery (inventory only; nothing imported yet)

`work/scenery/inventory.txt`: 16 + 19 + 21 + 5 + 4 materials in the five main files. What Aragón's method does with
each kind (to be confirmed per material when the stage is adapted):

| LilSki's | triangles | Aragón's treatment |
|---|---|---|
| tyre stacks, walls, armco, catch fences, SAFER (`TIRES`, `WALLS`, `ARMCO`, `catchfence*`, `FENCE`, `safer*`, …) | 2.19 M | EA's barriers on every collision wall (`eabarriers.py`); his left out of the import |
| ground (`LAND1`, `GRASSInside/Outside`, `GRASSTALL*`, `OUTERLAND`, `ROCKS`, `SANDTRAP`) | ~55 k | his ground kept beyond trackgen's, one ground (`tg_run.py`) |
| road visuals, kerbs, lines, rubber (`ROAD`, `LTROAD`, `DRKROAD`, `CURBS*`, `groove.kn5`) | ~160 k | trackgen draws them; his cut by the keep-out |
| buildings, bridges, bleachers, victory circle, huts, signage (`objects.kn5`) | 259 k | kept (the circuit's identity); EA's crowd in his bleachers (`crowd_seats.py`) |
| trees (`trees.kn5`) | 123 k | Aragón: EA's trees at his positions. **Open:** Bahrain's EA trees are palms, mesquite and one broadleaf; Wisconsin's woods may be better left as his |
| parked cars, tents, RVs (`veh.kn5`) | 189 k | kept, or EA's vehicles (Dubai's `eadress.py`) |
| AC crew, people cards, animated marshals, blimp, plane | — | left out (AC-only) |
