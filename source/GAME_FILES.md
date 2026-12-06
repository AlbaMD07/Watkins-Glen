# The user's F1 25 files (EA data: never in git)

| | |
|---|---|
| File | `Dubai_game_files.zip` from Dubai's `tools/collect/COLLECT_FOR_DUBAI.bat` (the user's Drive, 27 Nov 2026 collection) |
| Size | 881,848,171 bytes; 136 files |
| sha256 | `9a4cf336e3a2e17d936ee45eda1e0a30873c1ca297ac6ec8e136c1307862ef5c` (a later collection than Dubai's recorded `f71efffb…`) |
| Contents | Bahrain's archives (batch1-6), the AI library (28 stock tracks' splines and McLaren 2026 tables, team laps), `gamedatabases.2025.bin` (17 Nov 2026, sha256 `2db2c235…bdce5e0cf`, 19,341,847 bytes) |

Unpacked under `/home/user/dl/game/x` (outside every repository), linked into `third_party_private/`.

## Still needed (the build cannot be assembled without one of these)

KMT's package chain (route4 onwards, which Aragón's `build_all.sh` runs) copies six shared EA resources (time-of-day
sequence data, `vfx_package/particles/default.ppkb`) and reads the resource layout of **the user's Autopolis 1.1.5
package** (Sviter's, `autopolis.erp` 493,170,499 bytes, as Aragón received it). It is not in the game-files zip.
Alternative: the user's KMT H86 package (Dubai's base). Either goes to Drive with "anyone with the link".
