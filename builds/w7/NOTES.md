# W7 / Swofty 1.0.4: T10's brake line on its corner; the green ground with its texture carried (8 Dec 2026)

**The questions** (the user, 7 Dec: "yes go ahead"), each one change:
1. Does the AI stop running wide and nearly stopping at T10's exit? (lesson 35)
2. Does the ground draw in one green, with the sand texture now in the package? (lesson 34)

Everything else is 1.0.3's (W6): the code `watkins_glen`, the names, 55 laps, the solved AI line (cached on the same
road edges), the pace records (pace gate +-0.00 %), the collision, the visuals of 1.0.2. Private build, for the
user's own use only (LilSki's art; never published).

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Watkins Glen - 1.0.4_PRIVATE.swoftyaddon` (joined) | 462,728,407 | `ff6ea8b3db7993e880172bb0d3db64d76e6a4e08044b017ea6748477a248c8c5` |
| `.part0` | 419,430,400 | `9da26fb8482ca241cbc9b68160ccf6e45eb2b7258e29d0ee6ab0d5689af973d5` |
| `.part1` | 43,298,007 | `3bb59b051bc35fc140e9c73fedbea3ea1dff8f4dcbe7ad74974e0a058a1bb311` |
| `watkins_glen.erp` inside | 462,668,718 | `c5cf1a978c80587514fbd016a58dc1ece6a0dcc1cda937379fb4898d0361ec45` |

## 2. Join and check (Windows)

    copy /b "Watkins Glen - 1.0.4_PRIVATE.swoftyaddon.part0" + "Watkins Glen - 1.0.4_PRIVATE.swoftyaddon.part1" "Watkins Glen - 1.0.4_PRIVATE.swoftyaddon"
    certutil -hashfile "Watkins Glen - 1.0.4_PRIVATE.swoftyaddon" SHA256

The hash must read `ff6ea8b3…c8c5` (checked here on the joined parts). Remove 1.0.3 from Swofty first (same code).

## 3. What changed

| The user saw | What it was | The fix |
|---|---|---|
| The race on 1.0.3: at T10's exit 14 laps four wheels off and 25 near-stops (20-31 km/h), the same cars lap after lap | T10's brake line (100) on gate 347, R 999 m, 150 m before the corner: the solved line drops only 15 km/h there (under reline's 25 km/h apex rule), so the race AI saw T10 as straight and arrived at 255-260 km/h | line 100 on T10's tightest gate, 357 (R 122.6 m); zone 10 stretched to 343-358 (T11's starts at 369). Only this line moved (`tracks/watkins_glen/brake_seat.json`; lesson 35) |
| 1.0.3's olive filler wedges (1.0.2's green drew no terrain) | 1.0.2's filler named EA's sand texture without carrying it | the green fillers again, with the sand's two resources bundled from Bahrain (KMT `stockbundle`; lesson 34) |

## 4. Gates and checks (all passed before the zip)

| Check | Result |
|---|---|
| Lint | 14 pass, 6 warn, 0 fail |
| Texture gate (new, lesson 34) | 4,294 texture references in materials, 0 missing (1.0.2: 1); also on the shipped erp |
| Brake-seat gate (new, lesson 35) | line 100: gate 357, R 122.6 m (from 347, R 999.3 m) |
| AI pace gate | top-step lap 71.44 s, median 84.10 s (+-0.00 %) |
| Spike gate | 11.6 km/h (limit 40) |
| Generic car (fom_car) | 0.98 / 0.97 of McLaren's, braking onset within 5 m |
| EA braking by difficulty | worst 1.9 % after the second pass |
| Track info | 63 tiles on a 7 x 15 grid, tile 0 at (0, 0) |
| Timing-line origin | median -5 m (gate +-10) |
| pkg_audit | pass |

The build was killed twice by worker restarts in the pace stage; it was resumed from the step it stopped at, with
the same inputs (pass 2 of the pace chain from step 6, then the build from the sound zones on).

## 5. To check in game

1. A race: at T10's exit (after the long back straight, before the last corner), the AI holds the road: no
   four-wheels-off, no slow-downs to 20-30 km/h. A recording, please: the AI's laps 2-5 are the proof (lesson 35).
2. The ground beside the road draws, in one green: no void, no olive wedges.
