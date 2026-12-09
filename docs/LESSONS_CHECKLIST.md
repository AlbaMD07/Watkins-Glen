# Every sibling lesson as a Watkins Glen check

Carried from Brno's checklist (`../BRNO/docs/LESSONS_CHECKLIST.md`, 1.7.8, 9 Dec 2026), itself from Delhi's and a full
read of Dubai's `LESSONS.md` 1–134, KMT's `LESSONS_LEARNED.md` and `LESSONS_COMMUNITY_TRACKS.md`, Aragón's
`LESSONS_ARAGON.md` 1–48 and `PITLANE_CHECKLIST.md`. Rows that only apply to Mapeditor or Pajko packages are left out;
Road America's lessons (`docs/LESSONS_RA.md`) and Watkins Glen's own (`docs/LESSONS_WG.md`) are where this track learned
them. Written 9 Dec 2026 (WG 37) for the fleet gate G29 (`../Dubai-Autodrome/tools/gates/configs/watkins_glen.json`).

Work down this list before every build (Delhi lesson 6). A status is the evidence, with the build that showed it:
- **done** or a build tag (W8: PASS): checked, the result in that build's `NOTES.md` or the review named;
- **open:** a fix or a check still to do on Watkins Glen;
- **needs:** waits on EA's files, the user's database or the user's drive;
- **decided:** the user's ruling, kept with its reason.

## Identity, codes, database

| Mistake (source) | Check on Watkins Glen | Status |
|---|---|---|
| A new code crashed career weekends (KMT 1) | ship under a free stock code, checked on the user's database | decided: `watkins_glen`, its own code (the user, 6 Dec 2026, as Road America); suspect the code first if a career weekend crashes |
| The planned code was already taken in the user's database (Aragón 1) | the code against every installed addon's | needs the user's database: confirm nothing else adds `watkins_glen` |
| The copy slot's values said wrong things: direction, pole side, tyres, date, weather, crowd colours (KMT H98; Dubai 104, 125, 132; RA 32) | every value the copy slot (`bahrain`) brings set from Watkins Glen's data or kept with a reason (RA R7's `own_values_ra.py`) | open: no Watkins Glen own-values step yet (WG 37); the career tables, AI difficulty, fuel, date, trophy and trivia are Bahrain's clone |
| The slider and `lb_min_time` were the copy slot's (Dubai 66–67; Aragón 25) | slider ÷ own records −0.5..+0.8 % (`slider_check.py`) | open: not checked on a shipped build |
| Swofty refused number values (Dubai 114; KMT 16) | every op and override value a string | done: `make_swofty.py` writes strings (gate G26 `addon_values` checks every build) |
| Swofty didn't apply `track_overrides` (Dubai 75, 104; Aragón 28) | every value also as a `db.set`, once `opcheck` resolves it (RA 12) | open: `ship_gates.sh` never ran before WG 37 (`ship.sh` now runs it); the `db.set`s wait on the own-values step |
| A new code's `db.set` matches no row before activation (RA R7; Brno 37) | `opcheck` resolves each select on the copy slot's row | done: RA R7's `opcheck.py` copied (WG 37); not yet run on the user's database (needs it) |
| Swofty addon shape (Dubai 70; Aragón 26) | x.y.z version, `track.<name>` id, minimal `swofty.json`, README inside | W2: shape as Road America's; G27 checks it |
| The addon README's changelog empty (WG 37) | the readme reads this track's `builds/w*` | done: fixed in WG 37 |
| One install per code (community §2) | the README and NOTES say: remove the earlier build first | W8: NOTES §2 says remove 1.0.4 first |
| Missing mode worlds crashed a career weekend (KMT H84) | a world for every TrackLayer row | open: not listed in a build's NOTES |
| Garage set per mode (Dubai 68; Aragón 25) | a set per mode world | open: not listed in a build's NOTES |
| Names (the user, 6 Dec) | Watkins Glen International, Watkins Glen Grand Prix, Watkins Glen, United States, WGI; 11 corners; 5.472 km | done: WG 4, WG 14 |

## Package contents

| Mistake (source) | Check on Watkins Glen | Status |
|---|---|---|
| Another track's identity shipped unseen: an intro flag, banners (Dubai 61) | `pkg_audit.py`; the intro flag | W8: pkg_audit PASS; the intro flag is the US flag (`us_flags.py`) |
| A material named a texture the package lacked: no terrain in game (WG 34) | `tex_gate.py`: 0 textures missing | W8: PASS (0 missing) |
| Track-info tile 0 not at (0, 0) crashed loading (WG 27) | `trackinfo_gate.py` | W8: PASS (63 tiles) |
| Placeholder menu art shipped (Dubai 70; Aragón 41; Brno 39) | decode and look at every UI picture | done: drawn from the track's data (WG 17); look again on each build that changes them |
| Duplicate crowd ids crashed the loading screen (Dubai 41; RA 26) | unique ids, ≤ 120 a zone, ≤ 9,600 a layer | open: not recorded in a build's NOTES (WG 16 placed one member per card) |
| Completeness against EA's stock track (Dubai 69; Aragón 28; Brno 31) | `kuwaitpkg.completeness` against Bahrain; every carried model placed by something | open: not run on a shipped build |
| Markup type by type against EA (KMT 26 Nov; Dubai 132, 134; Brno 38) | type counts against Bahrain's | open: not run on a shipped build |
| Lint on the package as shipped (Brno 42) | lint the addon's `track/` folder | open: W8's lint ran on the build package (14 pass, 6 warn, 0 fail), before the ship code |

## AI

| Mistake (source) | Check on Watkins Glen | Status |
|---|---|---|
| Records laid out from gate 0 (community 1; Aragón 48) | `origin_test` ±10 m, every package including `fom_car` | W8: PASS (median −5 m) |
| A generated car model (community 3) | byte compare of the seven table types with EA's | open: no recorded byte compare (G8 manual) |
| One braking factor for every speed and difficulty (community 12; WG 22) | braking by difficulty × speed band within 5 % of EA's | done: WG 22, 25 (worst 1.9 % after the second pass) |
| A calibration lost in a rebuild (Dubai 47) | `pace_gate.py` against `tracks/watkins_glen/ai_pace_reference.json` | W8: PASS (±0.00 %) |
| Level judged by lint only (Dubai 17, 65) | `ai_difficulty` against EA's 28 tracks, every step inside p10–p90 | open: the level step held McLaren at the stock ratio (WG 25); the p10–p90 test not recorded |
| Spikes (Dubai 66) | no one-sample step > 40 km/h | W8: PASS (11.6 km/h) |
| The generic car faster than McLaren, or braking late (Dubai 73; Aragón 48) | `fom_gate` | W8: PASS (0.98 / 0.97) |
| A corner zone with no brake line (Dubai 64; WG 26) | `lines_per_corner`: no zone at 0 | done: WG 26 |
| A corner a human brakes for left nearly flat (WG 35) | its brake line on its own tightest gate | W7: T10 (lesson 35); confirm in a recorded race |
| Slider shifts and `lb_min_time` taken for pace levers (Dubai 116–122; KMT 18–21) | change race pace only through the records, confirmed by a race | rule: no slider or `lb_min_time` pace change on Watkins Glen |
| One race judged a lever (KMT 17, 21) | laps 2–5, the AI's own laps, against the user's stock-track gap | needs a recorded race on 1.0.5 |
| Assess the race before the pace (Brno 15; Dubai 107) | AI best and winner's median ÷ the user's, against ~1.027 | needs a recorded race on 1.0.5 (no ratio on record) |
| A new line left the pit route on the old one (community §2) | the pit route after the line solve | done: PIT_AUDIT_1.0.4 §7.2 (route 0 m off asphalt) |
| Kerb margins measured on paint (community 5) | `margin3` on the solved line | open: not recorded (G9 manual) |

## The cue and line

| Mistake (source) | Check on Watkins Glen | Status |
|---|---|---|
| The cue set by theory, not the user's braking (Dubai 42–52; Brno 29, 30) | the red from the user's braking at red (`cue_race`); `data/cue_confirmed.json` wins | needs the user's recorded drive |
| A cue shift took in another corner (Dubai 50) | every unmoved apex at its unshifted speed (`cue_check`) | open: not recorded |
| Line display late (Dubai 18) | `drl` ahead of every braking zone; none across the line | open: markupfix's gate line not recorded in NOTES |
| Gear shown mid-corner (Dubai 53; Aragón 25) | gear zones ~150 m before braking | open: as above |
| Overtake point (Hockenheim 10; Korea 11) | at the last corner onto the main straight, as EA's | open: not recorded |
| The practice programme on the official corners (Brno 34) | 2 programmes × `numberOfCorners`, fractions increasing | done: the official 11 turns (kmt_run route7/10/11 hook, WG 14) |

## Pit lane (Aragón's `PITLANE_CHECKLIST.md`; Dubai 115–130)

| Mistake (source) | Check on Watkins Glen | Status |
|---|---|---|
| The car in the pit and main lists at once (Aragón 42; Dubai 129; Brno 40; WG 36) | `pitvol`: every pit object in the pit list only | W8: PASS (41 pit objects, 0 in the main list) |
| Main volumes over the walled pit lane (Brno 40; Chang 37) | none from the garages to the wall | W8: PASS (the main list stops at the pit wall) |
| Safety car parked at the exit (checklist §2) | in the box row, inside the limiter | done: PIT_AUDIT_1.0.4 §2 |
| F1Garage facing (Aragón 40) | +11.5° with garages on the right, as Bahrain | done: PIT_AUDIT_1.0.4 §3 |
| Walls across garage mouths and paths (Dubai 118, 123; Aragón 46) | every garage → box → lane path clear | done: PIT_AUDIT_1.0.4 §3b (25 paths clear) |
| Pit entry zone on the race road (Aragón 45) | the zone starts where pit_1 leaves the road | done: PIT_AUDIT_1.0.4 §4b |
| Pit gates off the ground (Dubai 119; Brno 11) | every pit gate within 0.1 m of the lane's top surface | open: 10 of 66 off by more than 0.1 m (PIT_AUDIT_1.0.4 KMT 4), to confirm on the top surface |
| Crew in the wall, perches over the line (Dubai 130; checklist §6) | perches clear of the lane, in front of the wall | done: PIT_AUDIT_1.0.4 §6 |
| Pit lane width (checklist §7) | narrowest asphalt against Kyalami's 7.5 m | open: 4.5 m at the merge, to inspect (PIT_AUDIT_1.0.4 §7.1) |
| The drive out, the return and a stop in game | the user's practice and race | needs the user's drive on 1.0.5 (W8 NOTES §5) |

## Collision, ground, scenery

| Mistake (source) | Check on Watkins Glen | Status |
|---|---|---|
| Invisible walls; barriers without collision (Dubai 58, 60) | `barrier_gaps` both ways, filtered by reach | open: not recorded |
| Holes and steps (KMT 3–4; Dubai 13, 59; WG 23, 31) | lint `collision.*`; a step behind a wall is not judged | W8: lint 0 fail |
| More than ~1,000 collision cells (KMT H41) | ≤ 1,000 | done: 912 cells (Phase 2) |
| A lint check passed on nothing (KMT H102) | count what each check measured | open: W8's 6 warns not listed by what they measured; G6 checks it on the next run |
| Start lights left at the donor's place (Dubai 113) | 25–35 m ahead of pole, on a gantry | done: EA's gantry at Bahrain's relation to pole (WG 12) |
| The podium inside a building (Dubai 117; Aragón 33–34) | in the author's own celebration place | done: Victory Lane (WG 13) |
| Crowd on roofs; crowd facing (Dubai 131; Aragón 34) | seated on his cards, facing the track | done: WG 16, 19 |
| Country flags dull, wrong or missing (Dubai 49, 79; Brno 25) | US flags trackside, full colours, the right way up | done: `us_flags.py` |
| Working objects by EA's rule: marshals, pit boards, pit-exit light (Brno 32) | each against Bahrain's rule | open: marshal posts at his flag stations (WG 15); the rest not recorded |
| A structure that needs a hole in the ground imported over solid ground (WG 28, 33) | drop it, and the ground that rested on it | done: WG 28, 33 |
| Ground patchwork (WG 29) | one target colour from his own data | done: WG 29; the user to confirm 1.0.5's ground in game |
| A metric that read the track's shape as a defect (Dubai 133) | test a metric on a known case first | rule |

## Process

| Mistake (source) | Check on Watkins Glen | Status |
|---|---|---|
| A copied tool still carrying the source's names or paths (community 16; WG 10, 37) | grep the source's names, build prefix and sibling paths on copying | done: WG 37 swept `tools/wglen` |
| Ship gates never run (RA 32; WG 37) | `tools/wglen/ship.sh`: shipcode → deliver → ship gates | done: WG 37; first run on the next build |
| Sources gone after a container restart (Dubai 4) | sha256 recorded (`data/source.json`) | done |
| Disk filled mid-build (Dubai 39; Aragón 11, 23) | `df` first; bound every cache | rule |
| An edited running script (Dubai 94) | never edit a build script while it runs | rule |
| A change that changed nothing (Dubai 36, 92, 99) | the same numbers after a change is a bug until shown otherwise | rule |
| A drastic change unasked (Aragón 44) | propose with what it changes and costs; wait for a yes | rule |
| A shortcut not proved (Aragón 20, 23; RA 16) | the same checks and numbers before relying on it; the cache key not the empty hash | rule |
| A build path never run for this track (WG 31) | a reused stage is not proven for a new build path | rule |
| Every shipped build's sha256 recorded | `builds/README.md` | done (W2–W8) |
