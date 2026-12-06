# W2 / Swofty 1.0.0: Watkins Glen's first delivered build (6 Dec 2026)

**The question:** does Watkins Glen load and drive in game as a stock track does: the track, the AI's pace and ERS,
the pit lane (in, box, garage, out), the start and the podium? Private build, for the user's own use only (LilSki's
art; never published).

Code `watkins_glen` (its own code, the user, 6 Dec). Names: Watkins Glen International / Watkins Glen Grand Prix /
Watkins Glen / United States / WGI; 11 corners, 5.472 km (3.400 mi), clockwise; LilSki's layout `boot` (the Grand
Prix course with the Inner Loop); 55 laps (301.0 km, the 305 km cap). W1 was built and gated but not delivered: one
AI corner zone had no brake line (lesson 26); W2 is W1 with that fixed, every other byte of the method the same.

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Watkins Glen - 1.0.0_PRIVATE.swoftyaddon` (joined) | 462,733,352 | `ff908577d446c4a5abe8ab1f50221a1f2cafea3406696be02d547fd8b0f0f9f9` |
| `.part0` | 419,430,400 | `8a6d3e5cc288d3c3887ba652b7dbaad964d4227dc69acfcd343fced44606a834` |
| `.part1` | 43,302,952 | `948332331319f86ee2901ee357c1d54153cd403b09b33c1d6108ed4a40b3cab2` |
| `watkins_glen.erp` inside | 462,673,663 | `614d2602a126dfa813c687dd0d94790b4c44d0a06243eb00fd10c0e5dfb2d53f` |

## 2. Join and check (Windows)

    copy /b "Watkins Glen - 1.0.0_PRIVATE.swoftyaddon.part0" + "Watkins Glen - 1.0.0_PRIVATE.swoftyaddon.part1" "Watkins Glen - 1.0.0_PRIVATE.swoftyaddon"
    certutil -hashfile "Watkins Glen - 1.0.0_PRIVATE.swoftyaddon" SHA256

The hash must read `ff908577…f9f9` (checked here on the joined parts).

## 3. The base

- LilSki's Watkins Glen 1.1: `lilski_watkins_glen_1.1.7z` `72e2ed2e…4423`, layout `boot`.
- The user's game files `Dubai_game_files.zip` `9a4cf336…ef5c`; database `gamedatabases.2025.bin` (17 Nov) `2db2c235…e0cf`.
- Autopolis (KMT fixes) 1.2.1 `0a42503b…6b67` (shared EA resources only; lesson 20).

## 4. Gates and checks (all passed before the zip)

| Check | Result |
|---|---|
| Lint | 14 pass, 6 warn, 0 fail |
| Collision | 904 cells (limit 1,000); no holes on the track or pit lane |
| Seating | 7,493 grounded objects: none floating over 0.35 m, none buried over 1.2 m |
| AI pace gate | top-step lap 71.44 s, median 84.10 s (reference w1, +-0.00 %; level = the stock tracks' median ratio, 1.0025 / 0.9976) |
| Spike gate | largest one-sample step 11.6 km/h (limit 40) |
| Generic car (fom_car) | corner speed at most 0.98 / 0.97 of McLaren's, braking onset within 5 m (both packages) |
| Timing-line origin | median -5 m (gate +-10) |
| EA braking by difficulty | worst 1.9 % (pass mark 5 %) after the second pass (lesson 22) |
| AI corner zones | 12 zones, one brake line each (EA's 28 tracks: 1-6, never 0; lesson 26) |
| AI brake/curvature modifiers | 1.0 / 1.0-1.19 (EA 1.0 / 0.81-1.50) |
| pkg_audit | pass |
| Ship-code rename | 597 resources, 12 worlds, 0 broken references |
| Swofty ops on the user's database | 15 ops, 0 problems, no db.set on the new code (RA lesson 12: the values ride in the manifest) |

ERS: race harvest cap 7.77 MJ (1.42 MJ/km x 5.47 km), qualifying 6.5 MJ (the net-zero rule's cap); overtake detection
0.9192, activation 0.94 of the lap (onto the main straight, as EA's). Pit loss 15.6 s (Bahrain 18.4); pit stop times
22 / 27 s. Downforce text Low-Medium.

## 5. Lint warnings, as they stand

- `collision.steps`: 91 steps over 0.15 m, none over 0.25 m away from the pit lane; the largest (0.35-0.66 m) are at
  the pit lane's outer edge, 19-24 m right of the centre at s 220-442 (garage apron side). The AI pit route stays on
  the surface (`pit_system.py`).
- `trackspace.reach` 200 m2 within 25 m; 3 hairline cracks; `surface.drawn` 0.6 % / 1.8 %; 69.7 m2 drawn over kerbs;
  1 m of edge-line jog.

## 6. What this build fixed on the way (lessons 18-26)

Lamp-file reference always written; crowd lifted onto LilSki's stands; EA braking second pass; walled-off steps not
judged; race-intro flag camera at Bahrain's range; pace reference; each brake line in its own corner zone.

## 7. To test in game

1. A race weekend in career (the new code is the known risk: if it crashes, the fallback is a free stock code).
2. Pit in during a race: entry, box, out; drive out of the garage in practice (watch the pit lane's edge near the
   garages, s 220-442).
3. The start lights and gantry, the race-intro flag shot, the podium.
4. The AI's pace on laps 2-5 of a race, above all into the Inner Loop (lesson 26), and ERS.
5. The crowd in the stands.
