# The user's race on 1.0.5 (9 Dec 2026): AI pace and ERS

The user: "the AI seemed too quick but I'm sure the ERS is not optimised as it needs a lot of LICOing".
Recording `watkins.kmtrec` (private); kmttelemetry analyse / energy against W8's package. 5 laps, 22 cars, the user
from P7 to P1, 6.16 s ahead of Hamilton.

## T10 (lesson 35): confirmed fixed
81 AI laps: T10 slowest 236 km/h (target 228), 0 offs, edge -1.6 m (1.0.3: 14 four-wheels-off laps, 25 near-stops).
0 offs anywhere on the lap.

## Pace
| | best | median |
|---|---|---|
| The user | 1:26.596 | 1:27.37 (laps 2-5) |
| Fastest AI (Leclerc) | 1:27.779 | 1:29.33 |
AI best / user best 1.0137. At Bahrain the user's races gave 1.026-1.027 (Dubai lesson 121, as an observation; its rule
was withdrawn as a lever): the AI sits ~1.2 % nearer the user here. By section the user is faster in every corner
complex (+8 to +38 km/h at the maxima) and 6-13 km/h slower at the ends of the long straights (back straight s
1,000-2,000; s 3,500-4,000), where the user's battery was 1-1.5 MJ lower than the AI's.

## ERS
| lap | you: store at start / min (MJ) | harvested | deployed | overtake mode | AI median: start / min | harvested | deployed |
|---|---|---|---|---|---|---|---|
| 1 | 4.00 / 1.87 | 7.54 | 9.24 | 18 % | 4.00 / 2.61 | 5.50 | 6.73 |
| 2 | 2.01 / 0.39 | 6.69 | 7.97 | 13 % | 2.73 / 2.40 | 6.98 | 7.18 |
| 3 | 0.73 / **0.00** | 7.56 | 6.35 | 5 % | 2.60 / 2.39 | 7.32 | 7.29 |
| 4 | 1.93 / 1.12 | 6.95 | 6.62 | 8 % | 2.65 / 2.49 | 7.20 | 7.14 |
| 5 | 2.25 / 1.74 | 6.68 | 6.77 | 8 % | 3.11 / 2.17 | 6.64 | 6.32 |

- The flat battery on lap 3 came from laps 1-2: 17.2 MJ deployed against 14.2 harvested, overtake mode 13-18 % of the
  time (through the field from P7). From lap 3 the user's energy balanced at ~6.7 MJ a lap each way.
- The LICO lap (3) harvested 7.56 MJ: 97 % of the race cap (7.77 MJ, 1.42 MJ/km). The cap is nearly reached when
  lifting, so lifting can't recover a deficit much faster.
- The settings against EA's own (Hockenheim's `ers_neighbours`, 1 Dec, the most recent ERS lesson): the stock tracks
  nearest Watkins Glen in energy are Abu Dhabi, Austria and Melbourne, giving deploy 0.75, derate 0.25, harvest torque
  0.9; 1.0.5 ships 0.70 / 0.30 / 0.9. Watkins Glen is power-hungry: at Bahrain's settings it could harvest 1.08 MJ/km
  against 1.37 MJ/km deployed (net -1.6 MJ a lap). EA's neighbours would deploy slightly more, not less.

## Open
- The AI difficulty used (not in the session packet as decoded).
- A recording at the same difficulty on a stock track the user calls right (Abu Dhabi, Austria or Melbourne: the
  energy neighbours), to measure whether this AI/user ratio and the LICO differ from stock before any change.

## At difficulty 60 against the user's other tracks (the user, 9 Dec: "I raced AI diff 60 ... see my preference in KMT and MotorLand")

| race at 60 | AI best / user best | user's win |
|---|---|---|
| stock Bahrain (29 Oct; Dubai 127: 1.027) | 1.026 | 9.6 s |
| MotorLand (Dubai 127) | 1.026 | |
| KMT, its last builds (0.91.5-0.92, 18 Nov) | 1.019-1.022 | 10.7-12.6 s |
| **Watkins Glen 1.0.5** | **1.014** | 6.2 s (from P7) |

One race's ratio has sd 0.0053 (KMT AI_BENCH): 1.014 is 2.3 sd under Bahrain/MotorLand, 1.1-1.5 sd under KMT. And the
user's best lap (lap 2) ran 13 % in overtake mode before the battery emptied, which flatters it: the true gap is if
anything smaller. So the AI is nearer the user here than on the tracks they call right, by ~1-1.2 %.

But the AI's own plan is not fast by EA's yardstick (Dubai `ai_difficulty`, records / physics lap on the track's own
line): top step 1.129, at EA's slow end (28 tracks p10-p90 1.101-1.130; Bahrain 1.104, Abu Dhabi 1.113).

Where the user gains, best lap against the fastest AI (Dubai `race_phases`): braking -0.46 s, mid-corner -0.61, exits
+0.10, straights -0.23 (Bahrain: braking -2.81; MotorLand: braking -1.26, mid-corner -0.7). The user's usual margin is
won under braking, and Watkins Glen has few heavy stops. And the user's tyres ran cold (Dubai `setup_analysis`):
surface 66-68 C front, 75 C rear (Bahrain ~90; track 36 C, air 24 C), on rear wing 22 / front 50: the long
full-throttle stretches cool them, while the AI's tyres are not simulated. Both are the track's character, not the
AI's level.

So a slower AI here would be a preference beyond EA's range (records above every EA track's level), as KMT's 12-15 s
target was a preference above stock. Lever, if wanted: the records' corner speeds (Dubai 122, `ai_corner_slow.py`;
Dubai 127: the records' shape moves the race AI), ~1.2 % of the lap, one change, confirmed by a race at 60 on laps 2-5.
