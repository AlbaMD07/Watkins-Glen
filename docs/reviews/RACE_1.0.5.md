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
