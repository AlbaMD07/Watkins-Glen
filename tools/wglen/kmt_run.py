"""Run a KMT kuwaitpkg module for Watkins Glen (Aragón's hooks, adapted), with the edits Aragón's inputs need.

    . tools/wglen/env.sh && cd vendor/kuwait-f1-mod/tools/package && $PY <repo>/tools/wglen/kmt_run.py <module> [args...]

The Kuwait toolchain is a pinned submodule, so it is not edited.  Instead an import hook rewrites the source of
the kuwaitpkg modules as they load (also the module run as __main__).  Every edit names the text it replaces,
which must occur in that module (`count` times, or at least once for `"*"`); if the Kuwait repo changes, the
run stops instead of silently doing something else.

Edits:
  * every module: the archive name "kuwaitc.erp" is the build code's (watkins.erp).  15 modules hard-code it.
  * route9 merges corner complexes by KMT's own corner numbers and asserts KMT's 20 corners.  Watkins Glen's 18
    trackgen corners: the Inner Loop (T5-T8) merges into one, T10, T17, T18 (kinks) drop: 12 corner lines (Bahrain 11,
    Autopolis 14).
  * tsreach caps each volume at the half-way line to parts of the lap more than FAR_M (80 m) along it.  At
    Aragón's T13 hairpin (legs 32.7-40 m apart, 167 deg, R 11 m) the sections round the apex are within 80 m of
    both legs, so their volumes fanned over the other leg's ground (tools/wglen/ts_territory.py: 51 points).
    FAR_M = $ARAGON_TS_FAR_M (default 40: the least unreachable ground of 40 / 30 / 25).  Each leg also stops
    SEP_M (1.5 m) short of the half-way line, which left a 3 m strip between the hairpin's legs that no volume
    holds (a car there is reset: 332 m2 at s 4,500 L): SEP_M = $ARAGON_TS_SEP_M (default 0.25).  With Fenryr's
    walls as the barriers (closer to the track), 1.5 m past the wall left ground uncovered (trackspace.reach
    471 m2 FAIL); WALL_MARGIN_M = $ARAGON_TS_WALL_MARGIN_M (default 5: 226 m2 WARN; the extra only reaches ground
    behind a wall).
  * camtrack.cameras anchors the TV cameras on Bahrain's 9 corner-start lines, matched in lap order to 9 corner
    complexes (trackgen labels).  Watkins Glen's: T1 (the 90), T2-T3, T4, T5-T8 (the Inner Loop), T9 (the Outer
    Loop, official T5), T11 (T6), T12 (the Toe, T7), T13-T14 (the Heel and T9), T15-T16 (T10-T11).
  * groundseat.drawn_ground takes the first resource named *_terrain.idf?context=render; in Aragón's archive
    that is the outer terrain (the ring beyond the track), so nothing found the road (stocklayers: "no ground
    under the x-mode marking").  It skips "outer", as lint's own mesh loader does.
  * trackside: marshal posts only behind a wall (require_wall, as KMT's stands2 rebuilt them): the T13
    hairpin's inside has no barrier, and 3 posts stood on drivable run-off there (lint scene.drivable).
  * trackside's grandstands (lesson 46): his_stands.place, EA's large (grandstand_l) and small (grandstand_k) stands
    with their own crowd at the places his_stands.plan cleared of LilSki's objects (KMT's searched for free ground on a
    map that counted his hillside as occupied).
  * sceneaudit / f1garages: Aragón mirrored Bahrain's pit set (its pit lane is on the driver's left); Watkins Glen
    runs clockwise with its pit lane on the driver's right, as Bahrain: no flip, nothing to accept (lesson 7).
  * flags: route3.flag() draws Kuwait's flag into the menu pictures and stocklayers paints it on the race-intro
    waver; both draw the United States flag instead (tools/wglen/us_flags.py), and the intro flag's own
    resources are named for Watkins Glen (context=watkins, *_usa_*), not Kuwait.
  * route7, route10, route11 lay the track-acclimatisation programme (taprogram) on trackgen's 16 corners; they
    read the official corner table instead (11 turns, tracks/watkins_glen/corners_official.csv), so it matches the
    manifest's numberOfCorners 11.  gamedata/corners.csv stays trackgen's (route9 and camtrack number by it).
  * colourfix paints the kerbs (red / yellow 1 m blocks) and the edge band from track.json as KMT's; it also
    turns the pit lane into Kuwait's light concrete, which Aragón's isn't: that step is skipped.  Its names
    follow Aragón's package (tracks/watkins/: assemble renamed Bahrain's terrain textures there).
  * route4: KMT's Autopolis was an earlier release (485,948,086 bytes); the user's is 1.1.5 (493,170,499),
    split into the same 25 MiB parts by tools/wglen/link_game_files.sh.  route4 writes each part into a
    bytearray slice, which grows past its size constant, so the whole archive is read either way; the constant
    is set to the real size anyway.
"""
from __future__ import annotations

import importlib.abc
import importlib.machinery
import json
import os
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE = json.loads(Path(os.environ.get("TRACK_JSON") or ROOT / "tracks/watkins_glen/build.json").read_text())["code"]

# Watkins Glen (trackgen corners.csv, 1-based; lesson 14): the Inner Loop (T5-T8, s 1,893-2,132: one braking zone, four
# direction changes 15-23 m apart) is one complex (T5's start and brake line, T8's end); T10 (4 deg kink after the
# Outer Loop), T17 and T18 (8 / 17 deg kinks at the pit entry) lose their lines.  18 -> 12 corner lines (Bahrain 11,
# Autopolis 14)
ARAGON_MERGE: list = [(5, 8)]
ARAGON_DROP = [6, 7, 10, 17, 18]


def _autopolis_size() -> int:
    parts = sorted((ROOT / "third_party_private/autopolis_parts").glob("autopolis.erp.part[0-9][0-9][0-9]"))
    return sum(p.stat().st_size for p in parts)


# module -> [(old, new, count)]; count "*" = at least once
EDITS: dict[str, list[tuple[str, str, object]]] = {
    "*": [("kuwaitc.erp", f"{CODE}.erp", "*"),
          # intermediate zips stored, not deflated: nothing reads them but validate_test's namelist check, and
          # 13 deflates of ~360 MB cost ~2.5 min a build (docs/LESSONS_ARAGON.md §23); deliver.py makes the real ones
          ("zipfile.ZIP_DEFLATED, compresslevel=6", "zipfile.ZIP_STORED", "*"),
          ("zipfile.ZIP_DEFLATED, compresslevel=9", "zipfile.ZIP_STORED", "*")],
    "kuwaitpkg.route9": [
        ("MERGE = [(3, 4), (5, 6), (8, 9), (10, 11), (13, 14), (15, 16)]", f"MERGE = {ARAGON_MERGE}", 1),
        ("DROP = [19]", f"DROP = {ARAGON_DROP}", 1),
        ("    assert len(track_cs) == 20 and len(track_bl) == 20, (len(track_cs), len(track_bl))\n",
         "    assert len(track_cs) == len(track_bl) == 18, (len(track_cs), len(track_bl))  # Watkins Glen\n", 1),
    ],
    "kuwaitpkg.tsreach": [
        ("FAR_M = 80.0 ", f"FAR_M = {float(os.environ.get('ARAGON_TS_FAR_M', '40'))} ", 1),
        ("SEP_M = 1.5 ", f"SEP_M = {float(os.environ.get('ARAGON_TS_SEP_M', '0.25'))} ", 1),
        ("WALL_MARGIN_M = 1.5 ", f"WALL_MARGIN_M = {float(os.environ.get('ARAGON_TS_WALL_MARGIN_M', '5'))} ", 1),
    ],
    "camtrack.trackinfo": [
        ("                hf.tiles[(r, c)] = t\n                hf.order.append((r, c))\n    return hf\n",
         "                hf.tiles[(r, c)] = t\n                hf.order.append((r, c))\n"
         "    # Watkins Glen (lesson 27): tile 0 is grid cell (0, 0), as in EA's Bahrain and in Autopolis (whose (0, 0) holds\n"
         "    # no data at all); W2 started at (0, 2) and the game crashed loading it (a 64 MB stack allocation in its reader)\n"
         "    if (0, 0) not in hf.tiles:\n"
         "        hf.tiles[(0, 0)] = np.zeros((TILE, TILE), np.uint16)\n"
         "    hf.order = [(0, 0)] + [rc for rc in hf.order if rc != (0, 0)]\n"
         "    return hf\n", 1),
        ('    xmin, xmax = x0 + ii.min(), x0 + ii.max() + 1\n    zmin, zmax = z0 + jj.min(), z0 + jj.max() + 1\n    sub = h[ii.min():ii.max() + 1, jj.min():jj.max() + 1]\n',
         "    # Road America (RA lesson 17): the tile grid's origin is the one (4 m steps) whose 128 m tiles the data touch fewest;\n    # the heights are the same, only where the tile edges fall moves (6.4 km of track needed 70 tiles from the data's\n    # corner; EA's Bahrain ships 64 and 87 crashed the game on loading, KMT test S1L_T)\n    _bi, _bj = (ii - ii.min()) // 4, (jj - jj.min()) // 4          # 4 m blocks: a block lies in one tile at every shift\n    _blk = np.unique(_bi.astype(np.int64) * 100000 + _bj)\n    _bi, _bj = _blk // 100000, _blk % 100000\n    _best = None\n    for _dx in range(0, TILE, 4):\n        _ti = (_bi * 4 + _dx) // TILE\n        for _dz in range(0, TILE, 4):\n            _n = len(np.unique(_ti * 100000 + (_bj * 4 + _dz) // TILE))\n            if _best is None or _n < _best[0]:\n                _best = (_n, _dx, _dz)\n    _, _dx, _dz = _best\n    h = np.pad(h, ((_dx, 0), (_dz, 0)), constant_values=np.nan)\n    ok = np.isfinite(h)\n    ii, jj = np.nonzero(ok)\n    x0, z0 = x0 - _dx, z0 - _dz\n    i0, j0 = ii.min() - _dx, jj.min() - _dz\n    xmin, xmax = x0 + i0, x0 + ii.max() + 1\n    zmin, zmax = z0 + j0, z0 + jj.max() + 1\n    sub = h[i0:ii.max() + 1, j0:jj.max() + 1]\n", 1),
    ],
    "camtrack.cameras": [
        ('KUWAIT_COMPLEXES = [["T1"], ["T2"], ["T3", "T4", "T5"], ["T6"], ["T7"], ["T10", "T11"], ["T12", "T13"],\n'
         '                    ["T17", "T18"], ["T20"]]',
         'KUWAIT_COMPLEXES = [["T1"], ["T2", "T3"], ["T4"], ["T5", "T6", "T7", "T8"], ["T9"],\n'
         '                    ["T11"], ["T12"], ["T13", "T14"], ["T15", "T16"]]   # Watkins Glen (trackgen labels)', 1),
        # Watkins Glen's official T1, T2-T3, T4, the Inner Loop, the Outer Loop (T5), T6, the Toe (T7), the Heel-T9, T10-T11
    ],
    "kuwaitpkg.groundseat": [
        ('if r.name.endswith("_terrain.idf?context=render")).split(".idf")[0]',
         'if r.name.endswith("_terrain.idf?context=render") and "outer" not in r.name).split(".idf")[0]', 1),
    ],
    "kuwaitpkg.trackside": [
        # lesson 46: EA's grandstands (two sizes) at exactly the places his_stands.plan cleared of LilSki's objects
        ('    gs, gs_crowd = grandstands(W, P, crowd, cfg.get("grandstands", []), rep)',
         '    gs, gs_crowd = __import__("his_stands").place(W, P, crowd, cfg.get("grandstands", []), rep)', 1),
        ('posts = marshal_posts(W, P, crowd, float(cfg.get("marshal_spacing_m", 215.0)), rep)',
         'posts = marshal_posts(W, P, crowd, float(cfg.get("marshal_spacing_m", 215.0)), rep, require_wall=True)\n'
         '    __import__("hut_posts").extend(W, P, crowd, posts, rep)   # Aragon 0.54: flag marshals at Fenryr\'s huts', 1),
        # every piece of a post behind a barrier, as lint's scene.drivable judges it (tools/wglen/post_walled.py)
        ("        self.wall_xz = P[wall].mean(1)[:, [0, 2]]\n",
         "        self.wall_xz = P[wall].mean(1)[:, [0, 2]]\n        self._pw_tris = P[wall][:, :, [0, 2]]\n", 1),
        ("                if not W.free(foot[1:], tol=0.45):\n                    continue\n",
         "                if not W.free(foot[1:], tol=0.45):\n                    continue\n"
         "                if not __import__('post_walled').members_walled(W, mats):\n                    continue\n", 1),
    ],
    "kuwaitpkg.route3": [
        ('    """Kuwait flag: green / white / red bands, black trapezoid at the hoist."""\n',
         '    """The United States flag (Road America: tools/wglen/us_flags.py)."""\n'
         '    return __import__("us_flags").us_image(w, h)\n', 1),
    ],
    "kuwaitpkg.stocklayers": [
        ("SF.paint_kuwait(flag)", '__import__("us_flags").paint_us(flag)', 1),
        ("intro_flag_b_anim.emb?context=kuwaitc", "intro_flag_b_anim.emb?context=watkins", 1),
        ("intro_flag_b_kwt.material", "intro_flag_b_usa.material", 1),
        ("intro_flag_kwt_02_d.tif", "intro_flag_usa_02_d.tif", 1),
    ],
    "kuwaitpkg.route7": [
        ('R6.GAMEDATA / "corners.csv"', f'__import__("pathlib").Path({str(ROOT / "tracks/watkins_glen/corners_official.csv")!r})', 1),
        ("set(nc) == {20}", "set(nc) == {14}", 1),
        ("taprogram: 20 corners per programme = manifest numberOfCorners 20",
         "taprogram: 14 corners per programme = manifest numberOfCorners 14", 1),
    ],
    "kuwaitpkg.route10": [
        ('R6.GAMEDATA / "corners.csv"', f'__import__("pathlib").Path({str(ROOT / "tracks/watkins_glen/corners_official.csv")!r})', 1),
    ],
    "kuwaitpkg.route11": [
        ('R6.GAMEDATA / "corners.csv"', f'__import__("pathlib").Path({str(ROOT / "tracks/watkins_glen/corners_official.csv")!r})', 1),
    ],
    "kuwaitpkg.colourfix": [
        ("tracks/bahrain/terrain/textures/bah_rumble_unique_a_01_dh", "tracks/watkins/terrain/textures/bah_rumble_unique_a_01_dh", 1),
        ("environment_package/tracks/kuwaitc/", "environment_package/tracks/watkins/", "*"),
        ("    res = pit_lane(res, rep)\n", "    rep['pit_lane'] = 'Aragon: asphalt, unchanged'\n", 1),
        # KMT's edge band is Nukedrop's AC texture, which Aragón doesn't have: skipped (Fenryr's bands come with
        # the scenery stage); the report's blocks line follows track.json
        ("    he, esrc = decode(res[idx[EDGE + \".image\"]])\n    edge = vivid_mint(esrc)\n"
         "    surf, srv = texture_resources(EDGE, SurfaceHeader(70, he.width, he.height, he.mips), bc7_chain(edge, he.mips))\n"
         "    res[idx[EDGE + \".image\"]] = surf\n    res[idx[EDGE]] = srv\n",
         "    esrc = edge = np.zeros((1, 1, 4), np.uint8)   # Aragon: no AC edge-band texture\n", 1),
        ('"blocks_per_4m": ["red", "white", "green", "white"]', '"blocks_per_4m": list(CFG["colours"]["kerb_blocks"])', 1),
    ],
    "kuwaitpkg.f1garages": [
        # 0.26: every mode world gets Bahrain's own garage set for that mode (Dubai lesson 68; the Aragon audit
        # section 8: two shared sets, so the 2026 My Team garage was closed and unbranded).  Perches go on the pit
        # wall as before (garage_layer + PIT_WALL_Z).  F2 keeps the F1 sets: one F2 board texture is in none of
        # the user's archives (Dubai's finding); modes Bahrain has no set for take the nearest one.
        ('    "objects_garages_f1": DEC / "pkg" / "bahrain_f1__bahrain-objects_garages_f1.layer",\n}',
         '    "objects_garages_f1": DEC / "pkg" / "bahrain_f1__bahrain-objects_garages_f1.layer",\n'
         + "".join(f'    "objects_garages_{m}": DEC / "pkg" / "bahrain_{m}__bahrain-objects_garages_{m}.layer",\n'
                   for m in ("f1_26_myteam", "f1_myteam", "classic", "f1_previous_story")) + "}", 1),
        ('MODE_GARAGES = {"f1_26": "objects_garages_f1_26", "f1_26_myteam": "objects_garages_f1_26",\n'
         '                "f2_26": "objects_garages_f1_26", "f1": "objects_garages_f1", "f1_myteam": "objects_garages_f1",\n'
         '                "f2": "objects_garages_f1", "classic": "objects_garages_f1"}',
         'MODE_GARAGES = {"f1_26": "objects_garages_f1_26", "f1_26_myteam": "objects_garages_f1_26_myteam",\n'
         '                "f2_26": "objects_garages_f1_26", "f1": "objects_garages_f1", "f1_myteam": "objects_garages_f1_myteam",\n'
         '                "f2": "objects_garages_f1", "classic": "objects_garages_classic",\n'
         '                "f1_previous_story": "objects_garages_f1_previous_story", "f1_story": "objects_garages_f1",\n'
         '                "f2_previous": "objects_garages_f1", "f1_previous_myteam": "objects_garages_f1_myteam"}', 1),
    ],
    "kuwaitpkg.stockbundle": [      # 0.26: the mode archives hold their sets' liveries, boards and decals
        ('           ("batch2", "wep/bahrain_common.erp")]',
         '           ("batch2", "wep/bahrain_common.erp")] + [("batch1", f"wep/bahrain_{m}.erp") for m in\n'
         '           ("f1_26_myteam", "f1_myteam", "classic", "f1_previous_story")]', 1),
    ],
    "trackgen.builder": [                                         # collision road refined where it folds
        ("        v, f, uv = sweep(fr.p[idx], fr.n[idx], profc, fr.s[idx], closed_path=True, period=self.tr.length,\n"
         "                         u_coords=uc)\n",
         "        v, f, uv, _crep = __import__('collision_rows').road(fr, self.hl, self.hr, self.road_h, nseg, stride,\n"
         "            float(self.cfg['collision'].get('fold_tol_m', 0)), sweep, self.tr.length,\n"
         "            int(self.cfg['collision'].get('fold_stride', 1)),\n"
         "            bool(self.cfg['collision'].get('fold_lateral', True)),\n"
         "            int(self.cfg['collision'].get('lateral_strips', 0)),\n"
         "            float(self.cfg['collision'].get('sag_tol_m', 0)))\n"
         "        print('collision road:', _crep, file=__import__('sys').stderr)\n", 1),
        ("        return z + self.camber(d) - self.bank_slope(k) * d\n",
         "        return z + self.camber(d) + k * d      # Aragon: k is the station's EA crossfall (ea_road.py)\n", 1),
        # 0.41 (the user: "the pit entry is sooo tight I can barely squeeze in"): trackgen stood its pit wall wherever the
        # lane is 1.5-25 m off the road, from s_pit 228: 74 m before Fenryr's own pit wall (concwall, s_pit 305), where
        # his layout has paint and lines.  With his entry barrier 3.1-3.7 m on the other side the mouth was 4-5 m
        # (Kyalami's narrowest 7.5 m).  pit.wall_from_s_m / wall_to_s_m: our pit wall only within that stretch
        ('            wall_ok = (gap_road > 1.5) & (gap_road < float(pc.get("wall_max_gap_m", 25.0)))\n',
         '            wall_ok = (gap_road > 1.5) & (gap_road < float(pc.get("wall_max_gap_m", 25.0))) \\\n'
         '                & (seg >= float(pc.get("wall_from_s_m", -1e9))) & (seg <= float(pc.get("wall_to_s_m", 1e9)))\n', 1),
        # 0.43 (the user: "if it's a kerb then there should be a kerb on the other side; if it's a track limit line, a line
        # on the opposite side"): kerbs.mirror_outside: the outside kerb covers exactly the inside kerb's stretch
        ("                                 s1=a + float(ins[\"to_exit_frac\"]) * (x - a)))\n",
         "                                 s1=a + float(ins[\"to_exit_frac\"]) * (x - a)))\n"
         "                if ov.get(\"mirror_outside\", kc.get(\"mirror_outside\")):\n"
         "                    segs.append(dict(base, role=\"outside_mirror\", side=-sin, s0=segs[-1][\"s0\"], s1=segs[-1][\"s1\"], profile=kc.get(\"mirror_profile\", base[\"profile\"])))\n", 1),
        # 1.0.6 (lesson 37; the user: the pit exit "like driving down stairs"): past the garages the pit surface, its
        # collision, lines and wall take the lane's own heights (tools/wglen/pit_height.py), not the nearest road point's
        ("                z = self.ground_z(p2, drop=0.01, slope=0.005, cap=0.5) + lift\n",
         "                z = __import__('pit_height').fix(self, p2, self.ground_z(p2, drop=0.01, slope=0.005, cap=0.5)) + lift\n", 1),
        ("        zf = lambda xy: self.ground_z(xy, drop=0.01, slope=0.005, cap=0.5)\n",
         "        zf = lambda xy: __import__('pit_height').fix(self, xy, self.ground_z(xy, drop=0.01, slope=0.005, cap=0.5))\n", 1),
        ("                z = self.ground_z(p2, drop=0.0, slope=0.0)\n",
         "                z = __import__('pit_height').fix(self, p2, self.ground_z(p2, drop=0.0, slope=0.0))\n", 1),
        # lesson 43: the run-off zones and the terrain apron beside the lane follow it (the paddock's edge stood 1.1 m
        # over the apron), clear of the race road's edge (pit_height.fix_off)
        ("        zf = lambda xy: self.ground_z(xy)\n",
         "        zf = lambda xy: __import__('pit_height').fix_off(self, xy, self.ground_z(xy))\n", 2),
    ],
    "trackgen.gamedata": [          # lesson 37: the game's pit line on the same heights
        ("        zc = builder.ground_z(c, drop=0.01, slope=0.005, cap=0.5)\n",
         "        zc = __import__('pit_height').fix(builder, c, builder.ground_z(c, drop=0.01, slope=0.005, cap=0.5))\n", 1),
    ],
    "kuwaitpkg.dressing": [         # 0.32 (step 4b): Aragón's trees are EA's at Fenryr's tree positions (ea_trees.py), not
        ("TREE_TARGET = 600", "TREE_TARGET = 0", 1),   # dressing's palms and mesquite scattered on open ground
    ],
    "kuwaitpkg.lint": [             # R2 (lesson 26): all 27,482 of LilSki's tree positions are EA trees, in layers of at
        # most 9,600 (EA's largest layer, 9,603): speedtrees, speedtrees_b, _c ...  Lint checks layers by name, so the
        # extra ones join every list speedtrees is in (off-track, soft, grounded): else they would go unmeasured (KMT H102)
        ('"spectator_fences", "speedtrees",\n', '"spectator_fences", "speedtrees", "speedtrees_b", "speedtrees_c", "speedtrees_d",\n', 2),
        ('SOFT_LAYERS = ("speedtrees", "skyline_trees")', 'SOFT_LAYERS = ("speedtrees", "speedtrees_b", "speedtrees_c", "speedtrees_d", "skyline_trees")', 1),
        # Watkins Glen (lesson 23): a step a car cannot reach (a wall or barrier on the line from the centreline to it,
        # away from the pit lane, which is driven behind its wall:
        # the same test as scene.drivable) is not judged.  LilSki's Esses Bridge: the ground behind its parapet
        # (01WALL.006, 5.3 m from the centre) falls 6 m to the underpass, 63 'steps' of -0.31 m from 7 m out
        ('        if abs(dy) > STEP_M:\n            pit = bool(cx.near_pit(g["pts"][k][None], PIT_CLEAR_M)[0])\n',
         '        if abs(dy) > STEP_M:\n            pit = bool(cx.near_pit(g["pts"][k][None], PIT_CLEAR_M)[0])\n'
         '            if not pit and cx.walled(np.asarray(cx.cl["C"][int(i1)], float), np.asarray(g["pts"][k], float)):\n'
         '                continue          # behind a wall, off the pit lane: no car reaches it (lesson 23)\n', 1),
    ],
    "kuwaitpkg.soundzones": [       # 0.30 (step 3): Aragón's trees are Fenryr's (in the terrain), not an EA speedtrees layer:
        # the ambient background counts his (tools/wglen/trees_xz.py -> ARAGON_TREES), as KMT counted its EA trees
        ('    r = by[f"eaid://environment_package/tracks/{CODE}/wep/{CODE}-speedtrees.layer"]',
         '    r = None\n    trees = np.array(__import__("json").load(open(__import__("os").environ["ARAGON_TREES"])))', 1),
        ("    trees = np.array([np.array(get_path(it", "    trees = trees if r is None else np.array([np.array(get_path(it", 1),
    ],
    "kuwaitpkg.collision": [        # 0.27: the road's edges are skirted only where KMT's gap probe finds a slot (as kerbs and
        # run-off already are): trackgen's road and kerbs share their edge, so 10,652 skirt triangles (every 2 m row, both
        # sides) bought nothing but cells; the probe still skirts any edge with no surface within 3 cm past it
        ('WELD_ALL_EDGES = {"COL_Pit", "COL_Road"}', 'WELD_ALL_EDGES = {"COL_Pit"}', 1),
        # the hidden floor 3 cm under the corridor: rows every 10 m, not 8 (995 cells, not 1,004).  Proved: the top surface
        # over the corridor (100,377 points, 1 m x 1 m, +-9 m) matches the 8 m build within 0.5 mm except 2 points where the
        # 8 m floor stood 8 mm proud (s 559, 5 m left); docs/LESSONS_ARAGON.md §27
        ("CORRIDOR_STEP = 8.0 ", "CORRIDOR_STEP = 10.0 ", 1),
    ],
    "kuwaitpkg.route4": [
        ("APO_PART, APO_TOTAL = 26214400, 485948086", None, 1),       # filled in lazily (needs the parts)
    ],
    # 0.27: EA's road cross-section (tools/wglen/ea_road.py): every station carries a crossfall `xf` beside its
    # curvature, and every road height is z + xf * d (the crown's crossfall is set to 0 in watkinsglen.yaml)
    "trackgen.centerline": [
        ("    heading: np.ndarray    # (n,) radians, atan2 of tangent\n",
         "    heading: np.ndarray    # (n,) radians, atan2 of tangent\n    xf: np.ndarray = None  # Aragon: EA crossfall\n", 1),
        ("        return Frames(s=s, p=p, t=cs, n=nrm, k=k, heading=np.arctan2(cs[:, 1], cs[:, 0]))",
         "        xf = _periodic_interp(s, self.s_dense, __import__('ea_road').crossfall(self), self.length)\n"
         "        return Frames(s=s, p=p, t=cs, n=nrm, k=k, heading=np.arctan2(cs[:, 1], cs[:, 0]), xf=xf)", 1),
    ],
}


REGEX_EDITS = {   # module -> [(pattern, replacement, minimum matches)]
    "trackgen.builder": [(r"(road_h\([^\n]*?\b(?:fr|f|f1|fx))\.k\b", r"\1.xf", 9)],
    "trackgen.gamedata": [(r"(road_h\([^\n]*?\bf)\.k\b", r"\1.xf", 1)],
}


def edit_source(name: str, src: str) -> str:
    import re as _re
    for pat, rep, least in REGEX_EDITS.get(name, []):
        src, n = _re.subn(pat, rep, src)
        if n < least:
            raise RuntimeError(f"{name}: expected >= {least} x {pat!r}, found {n}: review tools/wglen/kmt_run.py")
    for mod in ("*", name):
        for old, new, count in EDITS.get(mod, []):
            n = src.count(old)
            if mod == "*" and n == 0:
                continue
            if count != "*" and n != count:
                raise RuntimeError(f"{name}: expected {count} x {old!r}, found {n}: the Kuwait repo changed, "
                                   "review tools/wglen/kmt_run.py")
            if new is None and name == "kuwaitpkg.route4":
                new = f"APO_PART, APO_TOTAL = 26214400, {_autopolis_size()}"
            src = src.replace(old, new)
    return src


class _Loader(importlib.machinery.SourceFileLoader):
    def get_data(self, path):
        data = super().get_data(path)
        if str(path).endswith(".py"):
            return edit_source(self.name, data.decode("utf-8")).encode("utf-8")
        return data

    def path_stats(self, path):            # no bytecode cache for edited sources
        raise OSError


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if not fullname.startswith(("kuwaitpkg.", "camtrack.", "trackgen.")) and fullname != "bakes_gen":
            return None
        spec = importlib.machinery.PathFinder.find_spec(fullname, path)
        if spec is None or not str(spec.origin).endswith(".py"):
            return spec
        spec.loader = _Loader(fullname, spec.origin)
        return spec


def install() -> None:
    if not any(isinstance(f, _Finder) for f in sys.meta_path):
        sys.meta_path.insert(0, _Finder())
    sys.dont_write_bytecode = True


def main():
    install()
    mod = sys.argv[1]
    sys.argv = [mod] + sys.argv[2:]
    runpy.run_module(mod, run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    main()
