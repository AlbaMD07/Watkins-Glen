import json, sys
from pathlib import Path
from kmtrender import views as V
out=[]
for s in (1000,1040,1070,4440,4480,4510):
    v=V.drive_views(Path(sys.argv[1]), 10000, float(s), False)[0]; v["radius"]=200.0; v["name"]=f"near_{s:05d}"; out.append(v)
Path(sys.argv[2]).write_text(json.dumps(out,indent=1))
