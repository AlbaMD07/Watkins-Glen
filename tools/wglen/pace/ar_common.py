"""Aragón's AI-pace chain: paths and parameters (import first).

Environment (all optional):
  PACE_PKG    the package to read (default $PACE_WORK/base/package: run_pace.sh snapshots the build's package there
              first, so a concurrent build_all.sh, which deletes work/a1/h, can't pull it away mid-run)
  PACE_WORK   where outputs go (default work/pace)
  AI_LIBRARY  the stock AI library (default KMT's game_files/ai_library/KMT_ai_library, aicalib.LIBRARY);
              one folder per stock track: <t>_ai_common.erp + <t>_mclaren_2026.erp
  TEAM_LAPS   KMT_team_laps.csv.gz (default: next to the library, ../KMT_team_laps.csv.gz)
  GAMEDATA    trackgen's gamedata (default $PACE_WORK/inputs/gamedata, a copy of work/wg_v1/gamedata)

The KMT modules load through tools/wglen/kmt_run.py's import hook (kuwaitc.erp -> watkins.erp in every module:
corneratlas.load_ours, lint.Ctx, ...); vporigin and origin_test come from tools/audit/community/audit."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
KMT = ROOT / "vendor/kuwait-f1-mod"
sys.path.insert(0, str(ROOT / "tools/wglen"))
sys.path.insert(0, str(KMT / "tools/audit/community/audit"))
sys.path.append(str(Path(os.environ.get("PACE_PYLIB", ROOT / "work/pace/pylib"))))   # casadi (the line solver), not in .venv
import kmt_run  # noqa: E402
kmt_run.install()

WORK = Path(os.environ.get("PACE_WORK", ROOT / "work/pace"))
PKG = Path(os.environ.get("PACE_PKG", WORK / "base/package"))
GAMEDATA = Path(os.environ.get("GAMEDATA", WORK / "inputs/gamedata"))   # copied from work/wg_v1/gamedata
WORK.mkdir(parents=True, exist_ok=True)

from kuwaitpkg import aicalib as AC  # noqa: E402
LIBRARY = Path(os.environ.get("AI_LIBRARY", AC.LIBRARY))
AC.LIBRARY = LIBRARY
TEAM_LAPS = Path(os.environ.get("TEAM_LAPS", LIBRARY.parent / "KMT_team_laps.csv.gz"))
from egoformats.track import CODE  # noqa: E402,F401   watkins (TRACK_JSON)

LAP_KM = 5.470                       # Watkins Glen: the lap measured (5,470.1 m; official 5.472 km): the ERS caps per km
                                     # on the distance the cars drive (1.42 x 5.470 = 7.77 MJ race cap); checked
                                     # against the AI route's length when the line is built (pace notes)
ERS_RACE_MJ_PER_KM = 1.42            # the user's margin (Singapore's)


def stock_tracks():
    """The library's stock tracks (reverse layouts left out, as brkcurve / similar)."""
    return sorted(p for p in LIBRARY.iterdir() if p.is_dir() and not p.name.endswith("_reverse"))


def ai_res(res):
    from egoformats import bxml
    from kuwaitpkg import aigen as A
    return A.load_spline(bxml.parse(next(r for r in res if r.type == "AISplineData").fragments[0].data()))
