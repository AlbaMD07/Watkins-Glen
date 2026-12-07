# W4: the visuals to a public-release standard (7 Dec 2026): built, not delivered

**Not delivered.** Its after-renders showed two 4.4 m arches at the Boot underpass (his edge strip, raised over the
tunnel: lesson 33). W5 is W4 with that fixed and ships as 1.0.2 (`builds/w5/NOTES.md`). The hashes below are W4's own
zip, deleted unshipped.

**The question:** do the four things the user saw on 1.0.1 look finished now: the objects on the tarmac, the tunnel
portal at the Boot, the ground patchwork and the open garage boxes? Asked (the user, 1.0.1): "A: ground patchwork,
C: tunnel portal at the Boot, D: garages / pit building, and also on the tarmac itself there are some sort of objects
at certain places". The boards (B) are left alone; the AI's crashes and contact come later. Private build, for the
user's own use only (LilSki's art; never published).

Everything else is W3's (1.0.1, which the user said "works perfectly"): the code `watkins_glen`, the names, 55 laps,
the AI line and pace records (pace gate +-0.00 %), the collision (904 cells; lesson 31), the track-info file.

## 1. The files

| File | Bytes | sha256 |
|---|---|---|
| `Watkins Glen - 1.0.2_PRIVATE.swoftyaddon` (joined) | 462,745,497 | `97e6ac04d6c8d9ce49ad1916868a9f82a1f2a94f106c82fa40288c8231b54f32` |
| `.part0` | 419,430,400 | `d7969caafc1d4321d5d4640da3f648523350c44a9d0e03965f08b702549d5e2e` |
| `.part1` | 43,315,097 | `e26b676870ad309194a3853f21ed8fbfac3dcdc27c22f367a56282aaea867c2d` |
| `watkins_glen.erp` inside | 462,685,808 | `f93f9e2e38a668d148f1d182e8260e7f7f093c67b96aa702c9bf58bb56f7ba4c` |

## 2. Join and check (Windows)

    copy /b "Watkins Glen - 1.0.2_PRIVATE.swoftyaddon.part0" + "Watkins Glen - 1.0.2_PRIVATE.swoftyaddon.part1" "Watkins Glen - 1.0.2_PRIVATE.swoftyaddon"
    certutil -hashfile "Watkins Glen - 1.0.2_PRIVATE.swoftyaddon" SHA256

The hash must read `97e6ac04…4f32` (checked here on the joined parts). Remove 1.0.1 from Swofty first (same code).

## 3. What changed

| The user saw | What it was | The fix |
|---|---|---|
| Objects on the tarmac (s ~1,090 and ~4,545) | LilSki's two pedestrian underpasses (`Esses Bridge`, `VISLAND.002`): tunnel shells with their top at road level. Our ground is solid there, so the import lifted them through the road: 17 triangles spanning it edge to edge, up to 2.5 m high | both left out of the import by exact name (lesson 28) |
| Tunnel portal at the Boot | the same shell at s ~4,545, seen from the side | the same |
| Ground patchwork | three grounds in three colours: his verge grey (AC colours it in a shader the import drops), our filler dark olive, his land light green; black wedges where the verge's saw-tooth left gaps down to the backstop | one green from his own grass (132/145/98): his verge tinted, our filler on EA's sand albedo with tints under 1; the backstop 0.25 m below, not 1.5 (lesson 29; materials only) |
| Garages / pit building | EA's twelve garage modules with no building around them (his paddock is open ground): open black boxes from above | one continuous roof over the row, flush on the modules, a fascia on every edge, plain roof grey; 76 triangles, no collision (lesson 30) |

## 4. Gates and checks (all passed before the zip)

| Check | Result |
|---|---|
| Lint | 14 pass, 6 warn, 0 fail |
| Collision | 904 cells; `collision.steps` 86 over 0.15 m, 0 over 0.25 m off the pit lane (W2: 91). The first full build failed here (150 / 21): lesson 31 |
| Seating | 7,493 grounded objects: none floating over 0.35 m, none buried over 1.2 m |
| AI pace gate | top-step lap 71.44 s, median 84.10 s (+-0.00 %) |
| Spike gate | 11.6 km/h (limit 40) |
| Generic car (fom_car) | 0.98 / 0.97 of McLaren's, braking onset within 5 m |
| EA braking by difficulty | worst 1.9 % after the second pass |
| Track info | 63 tiles on a 7 x 15 grid, tile 0 at (0, 0) |
| Timing-line origin | median -5 m (gate +-10) |
| pkg_audit | pass |

Renders before and after (kmtrender, the shipped package, the filler's EA texture and tint patched into the scene:
lesson 32): `work/render/w4_*` (private).

## 5. To check in game

1. The Esses (s ~1,090) and the Boot (s ~4,545): no object on or over the road; the banks plain ground.
2. The ground beside the road: one green from the verge to his land, no grey stripes, no olive wedges, no black gaps.
3. The garage row from the TV cameras and the hill: a grey roof, no open boxes.
4. Anything else that does not look finished goes on the next list.
