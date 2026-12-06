"""kuwaitpkg.lint's collision checks on a TRN file instead of the package's own (collision_quick.sh).
    python lint_trn.py <package dir> <gamedata dir> <trn file>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kmt_run  # noqa: E402

kmt_run.install()
from kuwaitpkg import lint  # noqa: E402

pkg, gd, trn = sys.argv[1:4]
data = Path(trn).read_bytes()
lint.Ctx.trn = property(lambda self: data)          # the only change: the TRN the checks read
cx = lint.Ctx(Path(pkg), Path(gd), 2.0)
for r in lint.run(cx, ["collision.cells", "collision.holes", "collision.steps", "surface.drawn"]):
    print(f"{r.name} {r.status}: {r.summary}")
    if r.name == "collision.steps":
        print("   ", [w for w in r.where if "pit lane" not in w[2]][:10])
