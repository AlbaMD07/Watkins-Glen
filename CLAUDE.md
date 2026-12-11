# Watkins Glen for F1 25 (2026 season pack): standing rules

A port of LilSki's Assetto Corsa "Watkins Glen" 1.1, layout **boot** (the Grand Prix course with the Inner Loop),
to F1 25, to EA's stock-track standard, by the method of Road America (the most recent LilSki port, 6 Dec 2026),
Dubai-Autodrome and MotorLand Aragón. The sibling repositories are checked out next to this one (`../Road-America`,
`../kuwait-f1-mod`, `../Dubai-Autodrome`, `../MotorLand-Aragon`, `../Buddh-F1`, `../BRNO`, `../Chang-Circuit`,
`../Korea`, `../Hockenheim`).
- **Never change anything in those repositories.** Run their tools in place, or copy them here (Article 12).
  `tools/wglen/` is a copy of Road America's `tools/roadam/` (RA commit `7248efa`), adapted file by file
  (`tools/wglen/README.md` says which are adapted).
- KMT's toolchain is `vendor/kuwait-f1-mod`: an export of KMT commit `d5e2433` (the one Aragón 0.55 and Road America
  pin), outside git; KMT HEAD is exported beside it as `vendor/kuwait-f1-mod-head` for the newer audits.

- **The method:** `docs/CONSTITUTION.md` (articles, phases with pass marks, the gates) and
  `docs/DUBAI_REPORT_LESSONS.md`. Road America's `LESSONS_RA.md` (copied as `docs/LESSONS_RA.md`), Aragón's
  `LESSONS_ARAGON.md` and `PITLANE_CHECKLIST.md`, Dubai's `LESSONS.md`, KMT's `LESSONS_LEARNED.md` /
  `LESSONS_COMMUNITY_TRACKS.md`, Brno's and Chang's lessons and Delhi's `LESSONS_CHECKLIST.md` are read before every
  build. **When lessons conflict, the most recent wins, or the one with evidence** (the user, 6 Dec 2026). A finding
  counts only if it agrees with EA's stock tracks and files, or rests on a measurement or an in-game drive.
- **Ship code: `watkins_glen`, its own code** (the user, 6 Dec 2026), as Road America's `road_america` and Delhi's
  `delhi`. A deliberate exception to KMT lesson 1 (a new code crashed career weekends): the risk is known and accepted;
  if a career weekend crashes, the code is the first suspect and the fallback is a free stock code checked against the
  user's database. Being new, every database row is cloned from the copy slot (`bahrain`), so every inherited value is
  set from Watkins Glen's own data. Build code `watkins` (7 letters = `bahrain`, KMT's builder renames byte for byte);
  `tools/wglen/shipcode.py` moves the code-bound resources to `watkins_glen`. Codes the user's other tracks hold:
  `imola24` KMT, `miami24` Dubai, `paul_ricard` Aragón, `melbourne24` Mugello, `imola_prototype` Istanbul, `suzuka24`
  Autopolis, `bahrain24` Sepang, `portimao` / `sochi`, `delhi`, `road_america`.
- **Names** (the user, 6 Dec 2026): Watkins Glen International / **Watkins Glen Grand Prix** (not "United States
  Grand Prix", which is Austin's) / Watkins Glen / United States / WGI. 11 corners, 5.472 km (3.4 mi, IMSA's figure;
  measured 5,470 m), clockwise.
- **Race distance: at most 305 km** (the user, Road America, 6 Dec): 55 laps of 5.472 km (301.0 km).
- **A private build, for the user's own use only**: `*_PRIVATE.zip`, never published. LilSki's archive has no licence;
  "release to the public" is the quality bar, not permission. Publishing needs LilSki's permission first.
- **Deliverables:** the Swofty addon only, with Watkins Glen's own names. EGO only on request.
- **Third-party source.** LilSki's files and everything made from them stay out of git and out of public builds.
  Only scripts, measurements and docs are committed. The source is in `third_party_private/` (git-ignored); its sha256
  is in `data/source.json`.
- **Colours: never desaturate.** Keep the track's colours (kerbs, run-off paint, edge bands, logos, seats) as vivid as
  the source, or brighter.
- **Wear the hat of an OCD architect:** every off-track shape neat and deliberate.
- **EA's elements in place of the author's wherever EA's stock has one** (the user, 11 Dec 2026: "replace all original
  creator's elements with EA's if there are available in stock tracks"). LilSki's model says what and where; EA's assets
  are the material (Dubai lesson 38). One family per build, in `docs/reviews/EA_REPLACEMENTS.md`'s order; his piece and
  everything hanging on it leave the import, nothing left floating. His buildings stay where EA has nothing that fits.
- Cars stay 1.5 m from the white lines (`SHRINK_M = 1.5`).
- **The US flag:** 13 horizontal stripes, red at top and bottom; the blue canton with 50 white stars at the hoist,
  top left as the flag flies to the viewer's right.
- Split zips over 400 MiB, with the manifest at the zip root and a sha256 for every build. Always give the Windows
  `copy /b` join and `certutil` commands.
- No mesh simplification of the drawn world (the collision's own decimation is KMT's and is not scenery).
- **Never make a drastic change without confirming it first and explaining its implications** (walls, collision,
  layout, stands, removals). One build answers one question.
- Judge everything against EA's stock tracks and EA's own data, not against what the author did.
- AI pace records are laid out from the **timing line** (`vporigin.py`). Gate: `origin_test.py` median within ±10 m,
  every package including `fom_car` (Aragón 48, RA 23).
- The AI car model is EA's (all seven table types), checked byte for byte before the line is solved.
- Don't ship a fix for a felt problem until a measurement differs from stock, predicts the symptom's direction and
  ranks the tracks as the user does; otherwise ask for a recording or offer an A/B.
- The braking cue is set by `cue_auto.py`; the user's in-game verdicts win over the sim. `pace_gate.py` passes before
  any zip.
- **Race pace comes from the AI records and brake lines, not the slider or `lb_min_time`** (Dubai 116–122, KMT tests
  1–3); `difficulty_ratio` is left alone.
- ERS: race harvest cap 1.42 MJ/km of the AI lap; qualifying at the net-zero rule's cap.
- Every Swofty op and override value is a string; every track value also goes in as a `db.set` (Dubai 114), on a new
  code only once `opcheck` resolves them (RA 12).
- **Inherited values:** every value the copy slot (`bahrain`) brings is set from Watkins Glen's own data or kept with
  a reason: weather (Finger Lakes summer), crowd colours (USA), date, grid side, pit loss, trivia.
- The shipped collision stays at or under 1,000 cells (the game reads ~1,024; KMT H41); camtrack tiles at or under 64.
- **Every lesson learned is documented** in `docs/LESSONS_WG.md`, in the same commit as its fix.
- Every shipped build: its sha256 recorded in the repo, and its base track file kept. Never delete the user's source
  files without asking. No model identifiers in commits.
