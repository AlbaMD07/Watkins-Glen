# Watkins Glen: plan

## 1. Where we are (6 Dec 2026)

- **Received:** LilSki's AC Watkins Glen 1.1 and the user's game files (`data/source.json`).
- **Decided (the user, 6 Dec):** own code `watkins_glen` (build code `watkins`), layout `boot`, names Watkins Glen
  International / Watkins Glen Grand Prix / Watkins Glen / United States / WGI, at most 305 km (55 laps). Donor
  Bahrain; Road America's tools (the most recent LilSki port).
- **Done (Phases 0-2):** geometry from LilSki's boot layout (5,470 m measured; IMSA 3.4 mi = 5,472 m), his 24 kerb runs
  (3,017 m), his pit wall; trackgen road; the ground collision at 912 cells, 0 holes, 0 steps.
- **Waiting:** the user's Autopolis 1.1.5 package (KMT route4/route5 read it; RA lesson 4): the user will share it.

## 2. Build order (each build runs the constitution's gates, §10)

1. **W1, "a stock-standard Watkins Glen":** scenery import (his ground, buildings, stands; EA barriers on every
   collision wall), walls with the shipped collision ≤ 1,000 cells, assembly through KMT's routes, worlds for every
   mode, EA garages in his boxes, start lights and podium, US flags, AI at EA's standard (EA's car model, line at
   1.5 m, records from the timing line, EA braking, pace reference), ERS (race cap 1.42 MJ/km; qualifying net zero),
   pit loss, the cue (`cue_auto`), menu texts and art, the Swofty addon with every value a string. Gates: lint,
   pkg_audit, origin_test, pace_gate, fom_gate, dbcheck/opcheck, pit_system.
2. **W2+**, from the user's drive: what the in-game look and a recorded race say.
