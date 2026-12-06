# Dubai Autodrome for F1 25: what the port taught (report, 15 Nov 2026)

This report gathers every lesson learned building Dubai Autodrome, grouped by subject. The full record, one row
per lesson with its numbers, is `docs/LESSONS.md` (lessons 1–68). The rules that follow from it, as a step-by-step
method for the next track or for auditing an existing one, are in `docs/CONSTITUTION.md`.

## 1. The port in brief

| | |
|---|---|
| Source | Reboot Team's Assetto Corsa `rt_dubai` v1.2, GP layout (private builds only) |
| Base | the user's Kuwait Motor Town (KMT) H86 package, recoded to `dubaigp`; Bahrain as the EA donor |
| Builds | 32 in six days: D1 (10 Nov) → G16 (15 Nov), including 5 diagnostic builds (DIAG1–3, DIAG3-EA, cue_rule) |
| Shipped as | EGO zip (`dubaigp`), career-safe EGO zip (`miami24`), Swofty addon with Dubai's own names (`miami24`) |
| State at G16 | AI pace at EA's level (records ÷ physics 1.115, EA median); braking cue confirmed by the user's drives; all 21 AI finish a race; TV cameras better than Bahrain's; 24-car ready; light desert dressing |

**Where the time went:**

| Subject | Builds | Drives | What it was |
|---|---|---|---|
| Braking cue | ~14 | ~8 | Four wrong theories before the game's rule was measured from the user's own drives |
| AI pace level | 4 | 2 | A calibration silently lost in a rebuild (K2), found only by diffing builds |
| Race AI at T6–T7 | 3 | 3 | Fixed in the wrong file twice; the brake line was the lever |
| Scenery import | ~10 | 3 | Each fix was right, but each needed a render nobody had looked at |
| Collision and walls | 4 | 1 | Drawn and collision geometry came from different sources and disagreed |

## 2. The ten most expensive lessons

1. **Measure the game's rule in the game before theorising (lessons 35, 42–48, 63).** The red braking cue was "late"
   on D1. Over five builds, four mechanisms were assumed: the AI's braking-run length, its braking shape, a cue gate
   built on that shape, and the pace level. Each was fixed and each changed nothing the user could feel. Two
   diagnostic drives settled it: one lever per corner, braking at the start of red (DIAG1, DIAG2). The game draws red
   from where the AI pace records put each corner's slowest point. Later the rule was fitted on four builds of
   drives and held out: red = slowest point − braking at 3.8 g − 26 m, with 13.6 m error.
2. **When the user says an earlier build was good, diff the data first (lesson 47).** "D2 drove fine, then it
   deteriorated." K2 had been rebuilt from D1's chain and carried D1's AI records: 4.4% too fast, braking 20–30% too
   hard. Every build after inherited them, and three builds chased a cue mechanism meanwhile. Result: the pace gate
   (`pace_gate.py`) runs before every zip.
3. **A race is the only test of the race AI (lessons 56, 64).** Time Trial never shows AI. At T6–T7, 9–12 of 21 AI
   retired. G7 capped the AI records there and the next race was unchanged: in a race the AI takes corner speeds from
   the brake lines, and T6 had none. A brake line fixed it (G13: all 21 finished).
4. **Everything carried by lap fraction is the donor's until rebuilt (lessons 18, 19, 25, 53).** Relayout moves
   markup and placements by lap fraction from Kuwait. So the line-display zones, the suggested-gear zones and the
   marshal posts all sat at Kuwait's corners. Each was found separately, by a user complaint.
5. **Look at it before believing a number (lessons 30, 37, 54, 55).** Float probes dismissed real floating walls,
   missed crane tops, and listed every tall building. One render showed each problem at once. Every scenery build
   now gets a lap survey render.
6. **Drawn and collision geometry must be checked against each other (lessons 58–60, 68).**
   - An invisible collision wall (120 m) stopped damaged cars at the pit entry.
   - Pit-lane guardrails had no collision.
   - Barriers stood in front of garage doors.
   - Sand was drawn over paving, and the collision there was sand too.

   Each came from two sources (trackgen, AC, EA) never compared.
7. **Bulk placement must match EA's own files (lesson 41).** E1 crashed at the loading screen: 26 crowd zone ids
   were used twice, and some zones held 1,493 people where EA's largest holds 124. Lint and renders can't see that.
8. **Check what the package holds, not the generator's inputs (lesson 68).** "Dubai supports 22 cars" came from
   trackgen's gamedata. The package already had 24 grid slots and 12 garages. The real gap was each mode's garage set.
9. **Judge levels against EA with one yardstick (lessons 17, 65, 67).** Lint passed while the AI was 4.4% fast.
   Later the user "smoked the AI at 60 everywhere but here": records ÷ physics put Dubai faster than all 28 EA tracks.
   The difficulty slider was still Bahrain's, because nobody had set it.
10. **Learn from other ports by measuring them (lessons 66–67).** Kyalami's clever single-trace AI made its cue easy
    to tune and its wet or damaged AI wrong. Take the method only after measuring what it costs.

## 3. All lessons, by subject

Lesson numbers refer to `docs/LESSONS.md`.

### 3.1 Sources and geometry
- **Assetto Corsa data is not ground truth.**
  - Its side lines are AI guide lines, mirrored in z (1, 10).
  - Its geotag was 25 km off (5).
  - Its kerb meshes mix several corners and layouts (3).
  - Check direction, position and limits against the AI line, the timing line and imagery before use.
- **Measure the road mesh's triangle size on day 1 (2).** Coarse AC roads feel bumpy. Build the drivable road with
  trackgen from the edges; take walls and scenery from AC.
- **Imagery work:**
  - Calibrate colour classes on known pixels (7).
  - Fit edges by keeping the road off what can't be road (6).
  - Detectors fail on painted run-off; reading unrolled strips by eye was quicker for kerbs, and the table is the
    record (8, 32).
- **Fix along a whole feature and tie it in on straights (11).** A 30 m partial shift became a corner. After every
  input change, re-read trackgen's corner list and pit entry and exit.
- **Pit lane:**
  - The limit sits 2 m inside the pit wall.
  - Use measured half-widths.
  - Check pit-wall coverage after every trackgen run (14).
- **Kerbs:**
  - One width everywhere (1.5 m) is what a neat track looks like and what trackgen's bands need; width changes fold
    the run-off (33).
  - Test kerb changes on the collision alone (~3 min) before a full build (33).
  - Measure an edge change as distance to the old polyline (34).

### 3.2 Collision and ground
- **The collision cell budget:** the game reads about 1,024 cells. A traced run-off with open seams made 2,900; use
  procedural bands until a mesh's seams close (12).
- **Holes:**
  - Plot the collision at lint's worst positions before changing settings (13).
  - Every ground step lint reports is a gap until shown otherwise; trace the triangle to its builder group (59).
- **Fills and additions:**
  - Added geometry goes in its own object, so decimation can't thin it (59, 60).
  - Check the TRN, not the OBJ (60).
- **Visual fixes:**
  - Check both parts are actually drawn; a byte-identical output means the fix touched nothing (21).
  - Two ground meshes at the same height flicker and interleave: put AC's ground at ours, ours as the backstop, and
    keep decals 6 cm apart (22, 24).
- **Drawn against collision:**
  - Compare every collision wall with what is drawn, both ways (`barrier_gaps.py`): no gap run of 6 m or more (58, 60).
  - Ground fixes are verified on both meshes, with a no-hole check (68).

### 3.3 Scenery import (AC → game)
- **Frames:** AC's frame is not the game's. Write the alignment once and check AC's kerbs land on ours (median
  0.32 m) (20).
- **Ground for props:** give the drape AC's whole ground (physics, else visual) so props stand on ours (27). Inside
  the first wall our ground rules and AC's is cut (28).
- **Keep-out:** a connected piece loses all of it when 20% is cut (29).
- **Floating checks:**
  - Measure floating both ways per 0.5 m cell against the nearest drawn ground (30).
  - Every float over 1 m gets a render or a reason (37).
- **EA treatment (38):** AC says where, EA's assets are the material. For each kind of thing, use EA's piece (barriers,
  crowd, boards, trees, vehicles); keep AC's model only where EA has nothing (pit building, towers, city).
- **Height:** anything placed where an AC object stood takes the import's own lift (residual field), or it sits inside
  the structure (40).
- **Bulk content against EA's files:** unique ids, at most about 120 per container, totals per layer (41).
- **AC objects are many small pieces:**
  - Group them across materials.
  - When replacing one, remove every material of it (crane tops) (49, 54).
  - Find what was attached to replaced supports (CCTV on fence posts) (55).
- **Package audit:** search for donor and earlier-track names; the intro flag stayed Kuwait's through 60 builds.
  Prune orphans to a fixed point (61).
- **Off-track survey (68):**
  - Render from above as well as from the car.
  - The TV view is where emptiness shows.
  - Dress against EA's counts (Bahrain's 1,542 trees), lint `scene.seating` after placing, sink small plants 0.6 m.

### 3.4 AI pace and level
- **Origin:** records are laid out from the timing line (EA's convention): `vporigin`, with `origin_test` within
  ±10 m (16).
- **Lap closure:** the route is shorter than the lap; close each record into its own first speed (16).
- **Audit before shipping:**
  - `ea_audit` (pace 0.2%, braking within 5% per difficulty) beyond lint (17).
  - `pace_gate.py` (0.3%) before every zip, with a recorded reason for any change to the reference (47).
- **Level against EA:** records ÷ the physics lap on each track's own line, against 28 EA tracks; set it with one
  factor (`ai_level.py`) (65).
- **Slider:** the difficulty slider and `lb_min_time` come from the track's own records, EA's way (ERS 0, efficiency
  1.294, 773 kg), never the copy slot's (67).
- **Never reshape braking to move a cue;** never scale braking force down to lengthen a zone (43, 47).
- **Spikes:** reject any record with a one-sample speed step over 40 km/h (66).

### 3.5 The braking cue (red)
- **Rule and level:**
  - The game draws red from where the records put each corner's slowest point, not from the records' braking shape,
    the brake lines or their modifiers (42, 45, 46, 48).
  - Rule: slowest point − braking at 3.8 g from the records' approach speed − 26 m (13.6 m error on held-out builds)
    (63).
  - EA's red sits a median 22 m after a human's braking point. This user prefers EA's convention, confirmed by an A/B
    (63, 64).
- **Method:**
  - Lap-sim braking points as targets (`lapsim.py`) (51).
  - Per-corner shifts of the records (`cue_shift.py`, `cue_auto.py`) (48, 52).
  - The user's verdicts override the sim (`data/cue_confirmed.json`) (52).
- **Shift safety:**
  - A cue shift must never take in another corner: pin every unmoved apex and check its speed (50).
  - The exit side of a shift is fictional; put it back (`EXIT_RESTORE`) (62).
- **The line's colour:**
  - It compares the player's speed with the records' top step (64).
  - Where the user slows on green, the records hold speed there (57).
  - To bring yellow forward, cap the records just under the user's speed (`t6user.py`) (64).
- **Reading records:** use the lap axis through the route (route point → centreline station), never x = lap metres;
  that drifted 65 m (62).
- **Gates:** a gate is only as good as the quantity it measures; confirm in game that the quantity drives the symptom
  (44, 45).

### 3.6 Race AI
- **Read every race recording for the AI.**
  - Where it drops under 60 km/h, or stops, away from the pits; the same place every lap is the track (56, 58).
  - An `ai.pace` lint warning over 1.0× the car's braking is a corner the AI can't make (56).
- **Brake lines:**
  - Every corner where a fast human lifts or brakes needs a brake line, whatever the line solver says (64).
  - EA puts 2–6 lines in some complexes (66).
- **Per-corner lever:** a brake line's curvature modifier (EA 0.81–1.50), A/B'd in a race. Braking modifiers stay at
  1.0 (EA never changes them) (66).
- **Proof:** never ship an AI fix without a race showing the behaviour changed (64).

### 3.7 Markup, HUD and cameras
- **Rebuild per-corner markup after a relayout:** line display (`drlfix`), suggested gear (`gearzones.py`), lockup,
  turn assist, marshal lights (18, 19, 53).
- **Telemetry:** the game's suggested gear is in the telemetry; read it rather than the user's shifts (53).
- **TV cameras:** measure against Bahrain (`camaudit`) and fix blocked ones (`camfix`); G16: median 100% seen, Bahrain
  93% (68).

### 3.8 Database, career, packaging
- **Track code:** ship under a free existing code; a new code crashes career weekends (KMT). Dubai: `miami24` for
  career, after a byte-for-byte rename, `dbcheck` with 0 problems.
- **Inherited values:** list every value inherited from the copy slot, and set it or keep it with a reason (67).
- **Swofty:**
  - Ops only where `opcheck` resolves them or where Swofty makes the row at activation (67).
  - Never the EGO zip and the Swofty addon together.
  - A README with credits, install, known issues and changelog travels inside the addon.
- **Mode garage sets:** each mode needs its own (2026 My Team: the player's garage open and branded) (68).
- **Shipping:**
  - Split over 400 MiB.
  - sha256 of the joined file.
  - Windows `copy /b` and `certutil` in every reply.
  - The base track file kept by the user.

### 3.9 Process and environment
- **Day-1 setup:**
  - Ask for the donor game files on day 1 (containers are ephemeral) (4).
  - Anything the user runs on Windows is a `.bat` that finds the game, asks when it can't, and waits for Enter (9).
- **Other projects' tools:** wrap KMT's tools, never edit them (15).
- **Caches and disk:**
  - Know what a cache key holds (23).
  - `df` before every build; keep only the last good package of each stage (39).
- **Reproducibility:** builds are reproducible (no `hash()` or unseeded random); prove a shortcut by diffing every
  resource (60).
- **Lessons become checks:** every lesson that can be measured becomes a check in the build; the rest go into
  CLAUDE.md (44).
- **Bug suspicion:** a change that changes nothing is a bug until shown otherwise (36).

### 3.10 Working with the user
- **Measurements:**
  - A user who brakes at the start of red turns every recording into a measurement (45).
  - Ask for recordings, not adjectives.
  - Answer the user's exact words with a number: "two gears down on a green line" → records laid over telemetry (57).
- **Testing:**
  - One build answers one question.
  - Diagnostic builds test one lever per corner, with controls (46).
  - Settle preferences with an A/B of the user's own drives, not one old build (64).
- **Questions to ask:** the direction (early or late), the setting (corners only or full line) and the place (which
  turn).
- **Felt problems:** don't ship a fix until a measurement differs from stock, predicts the symptom's direction and ranks
  the corners as the user does.

### 3.11 Learning from other ports (66–67)
- **Kyalami (ryangrobf1):**
  - One reference trace × constant for all AI; per-corner braking modifiers; slider by hand; records from gate 0.
  - The single trace made the cue tunable by feel, and made low-grip AI 11% too fast into corners.
  - Taken: own slider, spike gate, own-names Swofty edition, README.
  - Not taken: the single trace, braking modifiers, gate-0 origin.

## 4. What paid off

- **Fast single-subsystem tests:** collision alone (~3–5 min), kerbs alone (~3 min).
- **Gates that run every build:**
  - `pace_gate.py` (pace and spike);
  - `pkg_audit.py`;
  - `cue_check.py` (report);
  - lint;
  - `origin_test`;
  - `dbcheck` and `opcheck`.
- **The cue toolchain:** `lapsim.py`, `cue_rule.py`, `stock_cue.py`, `cue_auto.py`.
- **Diagnostic builds:**
  - DIAG1 and DIAG2 ended four builds of theory.
  - DIAG3 against DIAG3-EA settled the user's cue preference.
- **Renders:** `kmtrender` lap survey and off-track survey; they found what probes missed.
- **EA as the yardstick:**
  - the 28-track AI library;
  - Bahrain's full files;
  - `ea_audit`, `ai_difficulty`, `method_audit`.

## 5. Still open

- The real race AI pace responds only about 20% to the records' level; brake lines and curvature modifiers dominate.
  Needs a stock-track race at 60 for an exact benchmark.
- The pit-exit rejoin and pit-stop behaviour have only been seen in short races with no stops.
- F2 mode garage sets: one F2 board texture is missing from the user's archives.
- A public release needs Reboot Team's permission, or AC's tier-A props replaced (`docs/RELEASE.md`).
