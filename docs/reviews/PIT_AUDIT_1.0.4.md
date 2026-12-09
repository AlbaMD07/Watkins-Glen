# Pit lane audit of 1.0.4 (W7) against the sibling checklists (9 Dec 2026)

Asked by the user: "Have you looked at my documented issues with Brno, Motorland and Dubai and KMT regarding pitlane
entry/exit, garage entry/exit, the width of the pitlane, the presence of the pit wall [perches]?"

Honest answer first: Aragón's pit tools were carried (`pit_shift`, `pit_merge`, `pit_space`), but Aragón's
`PITLANE_CHECKLIST.md` and KMT's `pit_system.py` were not run on any shipped build (W1-W7). Run now on W7's package
(`work/a1/h_w7/reach/package`), with EA's Bahrain as the yardstick. Tools: `tools/wglen/audit/` (Aragón's, copied),
KMT HEAD `pit_system.py`.

| # | Check (checklist section) | Watkins Glen 1.0.4 | EA Bahrain / pass mark | Verdict |
|---|---|---|---|---|
| 1.1 | Garages, boxes, safety car in the pit list only | all 41 in **main and pit** | all in pit only | **FAIL** |
| 1.4 | No main volume over the pit lane where a wall separates it | main volumes at the start line run from 38 m behind the garages to 30 m past the track (s 404-567 of pit_1) | none | **FAIL** |
| 2.1-2.2 | Safety car in the box row, past the last box, inside the limiter | lat 7.94 (boxes 7.94), 57 m past the last box, limiter to s 864 | 96 m past | pass |
| 3.1-3.2 | Box heading 0, F1Garage between box and garage, facing | box 7.9 m, F1Garage 10.7-11.4 m, garage 15.2 m; F1Garage +11.5 deg (garages on the right, as Bahrain) | 9.7 / 13 / 17 m; +11.5 deg | pass |
| 3b.1 | No wall across a garage's drive in/out | 25 garage -> box -> lane paths checked: all clear | | pass |
| 4.1 | Takeover / exit zones end at the merge, not at pit_1's end | `plr_pit_trgr` ends at 900 of 1,288 m (merge ~880) | before the merge | pass |
| 4.3 | Limiter before the first box with room to brake | from 264 m, first box 413 m | Kyalami 132 m of room | pass |
| 4b | Entry zone starts where pit_1 leaves the race road | leaves at 216 m, zone from 218 m; 371 m2 of race road inside it | Bahrain 1,474 m2, Kyalami 0 | pass |
| 6.1-6.2 | Perches clear of the lane, in front of the wall; crew in the perch | perches 3.7-5.9 m from pit_1, 0.15-0.35 m in front of the wall's face all along (wall 6.1 m at the first box, 5.0 m at the last); crew 4.8-5.1 m | perches 4.0-5.6 m, face 6.0 m | pass (the last three stand 0.3 m nearer the lane than Bahrain's: the wall closes in) |
| 6.4 | Facing as Bahrain's | perches and seated crew towards the track, board crew side-on | | pass |
| 7.1 | Narrowest asphalt along the pit route | 4.5 m at s 880 (the merge); p10 11.2 m | Kyalami narrowest 7.5 m | **to inspect** (at the merge, where the lane meets the road) |
| 7.2 | Route on asphalt all the way | 0 m off | 0 | pass |
| KMT 4 | AI pit gates on the lane's top surface | 10 of 66 off by more than 0.1 m (one 0.33 m under); grade up to 15.6 % | within 0.1 m | **to confirm** on the top surface first (Brno lesson 11: the tool's ground reads low on a slope) |

## The cause of 1.1 / 1.4

`pit_space.py` (Aragón 0.47) clips a main section at the pit wall only if the section's track-limit point lies more
than 0.5 m beyond the wall. At Aragón the wall stands 4-5 m off the track; at Watkins Glen it stands right on the
track's edge (lesson 5): the boundary is 5.0-6.1 m from pit_1 and the track's edge 0.3-0.4 m further. No section
along the boxes qualified ("main_clipped": 10, all at the entry and exit). So a car at its garage or in the fast lane is
on the main straight and the pit lane at once: the state that, at Aragón 0.46, handed the car back on leaving the
garage, spun it 360 degrees into the garage and confused the way in.

Not fixed in 1.0.4. Proposed for the next build: the 0.5 m margin to "beyond the wall" (any amount), so the main list
stops at the pit wall as at Bahrain; checked with `pitvol.py` (every pit object in the pit list only) and lint
`trackspace.reach`.
