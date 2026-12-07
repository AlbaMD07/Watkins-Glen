import json, sys
from pathlib import Path
from kmtrender import views as V
vs = V.drive_views(Path(sys.argv[1]), float(sys.argv[2]), 0.0, False)
for v in vs: v["radius"] = 260.0
Path(sys.argv[3]).write_text(json.dumps(vs, indent=1))
print(len(vs))
