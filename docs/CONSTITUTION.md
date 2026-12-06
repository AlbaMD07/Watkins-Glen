# The constitution: building, porting and auditing a track for F1 25

Written after Kuwait Motor Town (KMT), six community-track reviews and Dubai Autodrome (32 builds, 68 lessons:
`docs/REPORT_LESSONS.md`). It has three parts:
1. **Articles:** the binding rules.
2. **Phases:** the order of work, each step with its tool and pass mark.
3. **Audit mode:** the same checks run on a track that already exists (MotorLand Aragón, a community port), without
   building anything.

Tool paths:
- `D/` = `Dubai-Autodrome/tools/dubai/`.
- `KA/` = `kuwait-f1-mod/tools/audit/community/audit/`.
- `kuwaitpkg.*` = KMT's `tools/package`.

Every tool reads the track from `TRACK_JSON`. For one built on Dubai's package, wrap rather than edit (Article 12).

---

## Part I. Articles

1. **EA is the yardstick.**
   - Every level, count and convention is judged against EA's stock tracks and EA's own files: the 28-track AI
     library, Bahrain's full archives, the game database.
   - Never against what a source author did.
   - Never against "it looks fine".
2. **The game's behaviour is measured in the game.**
   - A rule about what the game does at run time (the braking cue, race AI speeds, the line's colour) is accepted
     only when in-game drives confirm it. Use one lever per corner, with controls, sized above the user's spread.
   - Theories derived from files alone are hypotheses.
3. **No fix for a felt problem ships until a measurement:**
   - differs from stock;
   - predicts the symptom's direction;
   - ranks the places as the user does.

   Otherwise ask for a recording, or offer an A/B.
4. **One build answers one question.** Diagnostic builds are cheap; stacked untested changes are not.
5. **Gates run every build; a failed gate means no zip.** Every lesson that can be measured becomes a gate (Part II
   §10). The rest go into the project's CLAUDE.md, which is read at every session start.
6. **When the user says an earlier build was good, diff that build's data against the current one first**, every
   resource type with a number per type, before any theory.
7. **Look before believing a number, either way.**
   - Every probe value that matters (floating, holes, coverage) gets a render or a reason.
   - Every scenery build gets the lap survey and the off-track survey.
8. **Check what the package holds**, not the generator's inputs or a tool's assumptions.
9. **Drawn and collision geometry are compared both ways** after any change to either: walls, ground, surfaces.
10. **Anything carried by lap fraction from a donor belongs to the donor until rebuilt on the new track.** This covers
    markup zones, placements, scenes and cameras.
11. **Ship safely:**
    - under a free existing track code (a new code crashes career weekends);
    - private art stays private (`*_PRIVATE.zip`, never committed);
    - zips over 400 MiB are split;
    - every build has a recorded sha256 and the Windows `copy /b` and `certutil` commands;
    - the base track file is kept by the user.
12. **Wrap other projects' tools; never edit them.** Builds are reproducible: no `hash()`, no unseeded random. A
    shortcut is proven by an identical result.
13. **The user's taste rules are standing law:** never desaturate colours; cars 1.5 m from the white lines; flags the
    right way round; no mesh simplification.
14. **Every lesson is written down in the same commit as its fix.**

---

## Part II. Phases

Each step lists:
- **do:** the action;
- **tool:** what to run;
- **pass:** the mark;
- **audit:** the question to ask of an existing track.

### Phase 0. Day 0: get and size up

| Do | Tool | Pass | Audit |
|---|---|---|---|
| Ask the user for: the database copy, the donor track's files, `ui_package`, the source's files and the author's permission, photos and onboards, taste rules | `PORTING_PLAYBOOK` §0 | everything on disk, sha256 recorded | Is the source's licence recorded, and is the build private if it must be? |
| `df`; each download in its own folder | `df -h` | ≥ 8 GB free for a build chain | — |
| Choose the track code (a free existing code) and the donor (closest stock track) | `track_to_code.py` (career kit), `dbcheck` | `dbcheck` 0 problems on the user's database | Is the code a stock code that is free in the user's database? Does every database value a new code would break come from the copy slot? |
| Write `track.json` and the project's CLAUDE.md with the standing rules | — | — | Does a CLAUDE.md with the rules exist? |

### Phase 1. Geometry (the drivable track)

| Do | Tool | Pass | Audit |
|---|---|---|---|
| Check every source against the AI line, the timing line, imagery: direction, position, mirroring, geotag | `D/prepare_inputs.py`, imagery crops | AC kerbs land ≤ 0.5 m median from ours | Does the drawn track match imagery at a dozen places? |
| Edges: keep the source's, correct only where crops show it off the painted lines; tie fixes in on straights | `D/snap_edges.py` | trackgen's corner list = the official turns; pit entry and exit where real | Are the limits on the painted lines (lint `visual.line_jogs`)? |
| Kerbs: read unrolled imagery strips; one width (1.5 m) | `D/kerb_strips.py`, `D/kerb_compare.py` | every real kerb run present, ends ≤ 5 m | Does every kerb on imagery exist in the build, and no extra ones? |
| trackgen build; measure the road mesh's triangle size | `trackgen` | median edge ≤ 1.5 m; length within 0.5% | Is the road coarse (bumps on crests)? `KA/roughness.py`, `surface_rough.py` |
| Pit lane: limit 2 m inside the wall, measured half-widths, wall coverage | trackgen config | pit wall along every box | Does the pit wall cover the boxes and nothing else? |

### Phase 2. Collision and ground

| Do | Tool | Pass | Audit |
|---|---|---|---|
| Build the collision; procedural run-off bands until a traced mesh's seams close | `D/collision_dubai.py` (wraps `kuwaitpkg.collision`) | cells ≤ ~1,000 (game limit ~1,024); 0 holes; steps ≤ 0.15 m | lint `collision.*`: cells, holes, steps |
| Fills and additions in their own objects; check the TRN | `D/pitwall_col.py`, `D/sand_col.py` | the addition survives in the TRN | List every object; is anything added later thinned by decimation? |
| Drawn against collision walls, both ways | `D/barrier_gaps.py` | no gap run ≥ 6 m | Invisible walls? Guardrails without collision? |
| Drawn ground against collision ground: patches of one surface over another | `D/sand_islands.py`, `D/sand_fix.py` (twice) | patches ≤ 100 m², no holes, collision surface = drawn surface | Do the run-off and paddock show the surface the car drives on? |
| Test single subsystems fast (collision alone ~3–5 min) | `builds/steps_test.sh` | — | — |

### Phase 3. Package, layers, relayout

| Do | Tool | Pass | Audit |
|---|---|---|---|
| Relayout the donor; then list **every** per-corner markup and placement carried by lap fraction and rebuild each | `D/relayout_dubai.py`, `D/transfer_layers.py` | none left at the donor's corners | Are the line-display (drl), suggested-gear, lockup, turn-assist zones and marshal posts at this track's corners? |
| Garages: EA's set per mode (2026 My Team: the player's garage open and branded) | `kuwaitpkg.f1garages`, `D/mode_garages.py` | each mode world lists its own set, as Bahrain's | 24 grid slots, 12 boxes, 12 garages in the **package**? A garage set per mode? |
| Package audit: donor and earlier-track names, orphans pruned to a fixed point | `D/pkg_audit.py`, `D/prune_dead.py` | PASS | Is the intro flag, a banner or menu art from another track? |

### Phase 4. AI line and pace

| Do | Tool | Pass | Audit |
|---|---|---|---|
| The AI car model is EA's, all seven table types | byte compare with EA (`KA/grip.py`, `ea_audit` 2) | identical to EA's | Are the AI tables EA's? |
| Solve the line on this road; brake lines at every corner where a fast human lifts or brakes | `D/reline_dubai.py`, `D/t6_brakeline.py` | `margin3` clean (KMT `tools/audit/community/sochi/margin3.py`); no corner without a line | Is there a corner the AI takes flat that a human brakes for? |
| Re-time the records from the timing line; close the lap | `kuwaitpkg.aicalib` (`D/aicalib_dubai.py`), `D/vp_endfix.py`, `vpshift` | `KA/origin_test.py` median within ±10 m | Records from the timing line or from gate 0? |
| Pace and braking against EA | `KA/ea_audit.py` | pace within 0.2% of the stock ratio; braking within 5% per difficulty; overtake gain +9.5..+27 | Run `ea_audit`: all OK? |
| AI level against 28 EA tracks; set by one factor | `D/ai_difficulty.py`, `D/ai_level.py` | top difficulty records ÷ physics within EA's p10–p90 (1.101–1.130) | Faster or slower than every EA track? |
| Records' shape per condition (not one trace), no spikes | `D/method_audit.py`, `D/pace_gate.py` (spike) | shape spread ~4.5% as EA's; no step > 40 km/h | One trace × constant? Spikes? |
| Pace reference recorded | `data/ai_pace_reference.json` | change only with a written reason | — |

### Phase 5. The braking cue and the line

| Do | Tool | Pass | Audit |
|---|---|---|---|
| Targets: lap-sim braking points on EA's car tables (human braking 85%) | `D/lapsim.py` | — | — |
| Place the red: per-corner shifts of the records; the user's verdicts win; exits put back; unmoved apexes unchanged | `D/cue_auto.py`, `D/cue_shift.py` (`EXIT_RESTORE`), `data/cue_confirmed.json` | every unmoved apex at its unshifted speed | Does any shift take in another corner? |
| Measure each corner's red against EA's convention and the user's preferred lead | `D/cue_rule.py`, `D/stock_cue.py`, `D/cue_check.py` | inside EA's band for its entry speed, or at the user's confirmed lead | Where does the rule put the red at each corner, against EA? |
| Line display and suggested gear on this track's corners | `D/drlfix_dubai.py`, `D/gearzones.py` | every braking zone shows the line before it; gear zones ~150 m before braking | Does a zone cross the timing line? Gear shown mid-corner? |
| The line's colour against the user's speed (green where they lift) | `D/line_audit.py`, `D/t6user.py` | no green where the user brakes | Lay records over a user lap: holds or gains where they slow? |

### Phase 6. Race AI

| Do | Tool | Pass | Audit |
|---|---|---|---|
| A recorded race at difficulty 60 | the user's recorder | all AI finish; nobody stopped away from the pits | Retirements? The same place every lap? |
| Per car: drops under 60 km/h and stops away from the pits | recording analysis (lessons 56, 58) | none | — |
| AI ÷ the user at 60 against the user's stock-track benchmark | `KA/quali_vs_race.py` | as on stock tracks (Bahrain ~1.02 median ÷ best) | Too strong or too weak only here? |
| One corner wrong in races: that brake line's curvature modifier, A/B'd in a race | `D/corner_mod.py` | inside EA's 0.81–1.50; braking modifiers stay 1.0 | Braking modifiers ≠ 1.0 (non-EA)? |

### Phase 7. Scenery

| Do | Tool | Pass | Audit |
|---|---|---|---|
| Import with a written frame alignment; props on our ground (drape on AC's whole ground); AC's ground cut inside the first wall; whole pieces dropped at 20% cut | terraingen acprops (`D/tg_run_dubai.py`, `drape_dubai.py`, `inside_walls.py`) | AC kerbs within 0.5 m of ours; 0 coplanar decals (layers 6 cm apart) | Flicker? Patchwork beside the track? |
| EA treatment: for each kind of thing, EA's piece; AC's only where EA has none | `D/eabarriers.py`, `D/eacrowd.py`, `kuwaitpkg.brakeboards`, `D/eadress.py`, `D/trackside_dubai.py` | — | AC walls, crowd cards, adverts still drawn? |
| Placed things take the import's own lift; remove every material of a replaced object and what hung on it | `D/scenery_lift.py`, `D/eadress.py` DROP, cut boxes | no floaters (lint `scene.seating`) | Floating cameras, crane tops, people inside stands? |
| Bulk content against EA's files | `D/eacrowd.py` asserts | unique ids; ≤ 120 per zone; totals in EA's range | Duplicate ids (a loading-screen crash)? |
| Nothing a car can reach | `D/drop_reachable.py` | lint `scene.drivable` PASS | — |
| Off-track survey: driver height, 15 m up left and right every 250 m, aerials; TV cameras | `kmtrender`, `data/views_lap.json`, `data/views_offtrack.json`, `D/camaudit_dubai.py`, `kuwaitpkg.camfix` | looked at; cameras ≥ Bahrain (median seen, cameras under half) | Empty plains, wrong-surface patches, blind cameras? |
| Dressing against EA's counts | `D/desert_dress.py` (seeded) | trees ~ the donor's; lint seating clean; one-off tests in renders | Too sparse or 4× too dense? |
| Colours never desaturated; flags right way round | `D/uae_flags.py`, `D/introflag_uae.py` | — | Dull or mirrored flags? |

### Phase 8. Database, career, packaging

| Do | Tool | Pass | Audit |
|---|---|---|---|
| Every value inherited from the copy slot: set from this track's data or kept with a reason (slider and `lb_min_time` from own records, ERS, fuel, tyres, wear, names, trivia, specialist objectives) | `D/slider.py`, `kuwaitpkg.fuel`, `ersaudit`, KMT `sep_db.py` pattern | `dbcheck` 0 problems | Does the slider still hold the copy slot's times? |
| ERS: race cap 1.42 MJ/km (the user's margin); qualifying at net zero | `ersaudit`, `D/ers_value.py` | cap ≈ 1.42 MJ/km × length | Cap per km against 1.42? |
| Career-safe build: the dormant code | `addons/kuwait-career/track_to_code.py` | RESULT PASS, `dbcheck` 0 | — |
| Swofty edition with the track's own names, stats, trivia, README | `D/make_swofty_dubai.py` (or `aragon/make_swofty.py`) | `opcheck`: every op resolves, or its row is made at activation | Do Swofty ops resolve? Both editions enabled at once? |

### Phase 9. Ship

1. Gates (§10) pass.
2. Zip with the manifest at the root; split over 400 MiB; sha256 of the joined file.
3. `builds/<tag>/NOTES.md`: what changed and why, the checks, what the user should look at, the sha256s, the base
   file.
4. The reply gives the Windows `copy /b` and `certutil` commands for every file.
5. Commit the scripts, measurements, notes and lessons; never the private files.

### 10. The gates (every build, before any zip)

| Gate | Tool | Fails the build when |
|---|---|---|
| Lint | `kuwaitpkg.lint` | any FAIL (WARNs read and explained against the last build) |
| AI pace and spikes | `D/pace_gate.py` | top or median lap > 0.3% off the reference; any step > 40 km/h |
| Package | `D/pkg_audit.py` | an unreferenced foreign resource; another track's identity |
| Records origin | `KA/origin_test.py` | median outside ±10 m (report in the build) |
| Cue | `D/cue_auto.py`, `D/cue_check.py` | an unmoved apex changed (report: leads against EA) |
| Database | `kuwaitpkg.dbcheck`, `opcheck` | any problem |
| Renders | `D/builds/survey.sh` | not looked at (scenery builds) |

---

## Part III. Audit mode (an existing track, e.g. MotorLand Aragón)

Run in this order, writing every result into `docs/reviews/<TRACK>.md` as a table: the check, the track, EA (range),
the verdict. Change nothing until the review is written (KMT action plan step 3).

1. **Identity and safety.**
   - The track code and copy slot (Aragón: `paul_ricard`, donor `bahrain`): is the code free, and `dbcheck` clean on
     the user's database?
   - `pkg_audit.py`: foreign names, orphans, intro flag, banners.
   - Private-art rule respected (`*_PRIVATE.zip`, nothing licensed committed).
   - Both editions (EGO and Swofty) from one package, each with its sha256.
2. **Lint**, the whole report, every WARN explained (`kuwaitpkg.lint --pkg <pkg> --gamedata <gd>`).
3. **Collision and ground.**
   - Lint `collision.*`.
   - `barrier_gaps.py` (drawn against collision walls).
   - `sand_islands.py`-style surface check (a drawn surface over another, and the collision under it).
4. **AI.**
   - `ea_audit.py`: overtake gain, acceleration tables, pace, braking by difficulty, line smoothness, packages, team
     gaps.
   - `origin_test.py`.
   - `method_audit.py`: shape per condition, spikes, low-grip split, slider against records, brake modifiers, lines
     per corner, gate density.
   - `ai_difficulty.py`: level against 28 EA tracks.
   - `pace_gate.py` against the track's recorded reference, if it has one.
5. **Cue and line.**
   - `stock_cue.py <lib> <out> <name>=<pkg>`: each corner's predicted red against EA's band.
   - `cue_check.py`.
   - With a user recording: `rec_vs_ai.py`, `line_audit.py`, `corner_table.py`.
6. **Race AI** (needs a race recording at 60): retirements, stops, drops under 60 km/h, AI ÷ user against the user's
   stock benchmark.
7. **Markup carried over:** the drl, suggested-gear and lockup zones and marshal posts at this track's corners? Any zone
   crossing the timing line?
8. **Packaging per mode:** grid slots, boxes, garages in the package; a garage set per mode world.
9. **Database:**
   - Slider and `lb_min_time` from own records?
   - ERS cap per km?
   - Fuel and tyres by EA's rules?
   - Swofty `opcheck`.
10. **Scenery:**
    - Lap survey and off-track survey renders.
    - `camaudit` against Bahrain.
    - Lint `scene.*`.
    - Bulk content ids and counts against EA's files.
    - Tree and crowd totals against the donor.
11. **The verdict table**, then fixes in priority order, each as its own build or with its own gate.

**Speed:** steps 1–5 and 7–9 read files only (about 1–2 hours with the AI library on disk). Steps 6 and 10 need a
recording and renders.

---

## Part IV. The drive protocol (for the user)

- Install only the current build; keep the previous zip until the new one is confirmed.
- Record telemetry for every session that tests something.
- For the braking cue: brake at the start of red. That turns every lap into a measurement.
- Report the turn, the direction (early or late, fast or slow) and the setting (corners only or full line). A
  screenshot or clip beats an adjective.
- For the AI: a race at difficulty 60, 5 laps or more, recorded, with the setup noted.

## Part V. Templates

**Lesson row** (`docs/LESSONS.md`): `| n | what happened, with numbers | the rule, with the tool that enforces it |`.

**NOTES.md:**
1. The files with bytes and sha256.
2. The join and `certutil` commands.
3. The base file.
4. What changed and why (lesson numbers).
5. The gates' results.
6. What the user should test.
