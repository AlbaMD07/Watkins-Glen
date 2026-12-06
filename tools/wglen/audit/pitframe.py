"""Every pit object in the pit lane's frame: s along track-space pit_1, lateral (+ = towards the garages), heading
against travel (0 = along travel, +90 = turned towards the garages).  python pitframe.py <erp with trackspace> [<erp with vehicles layer>]"""
import re
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import kmt_run; kmt_run.install()
import numpy as np
from egoformats.erp import Erp
from egoformats import bxml
from kuwaitpkg.aigen import ts_knots
from kuwaitpkg.pkgfmt import Pkg, get_path
from scipy.spatial import cKDTree
ers=[Erp.read(p) for p in sys.argv[1:]]
by={}
for e in ers:
    for r in e.resources: by.setdefault(r.name,r)
ts=next(r for n,r in by.items() if n.endswith('_ai_track.trackspacespline'))
K=ts_knots(bxml.parse(ts.fragments[0].data()))
pit=np.array(K['pit_1'])[:,[0,2]]; main=np.array(K['maintrack'])[:,[0,2]]
s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pit,axis=0),axis=1))]
t=np.gradient(pit,axis=0); t/=np.linalg.norm(t,axis=1,keepdims=True); nrm=np.c_[-t[:,1],t[:,0]]
tree=cKDTree(pit)
objs=[]
for n,r in by.items():
    nm=n.split('/')[-1]
    if not (nm.endswith('-vehicles.layer') or nm.endswith('safety_car.layer')): continue
    for it in get_path(Pkg.parse(r.fragments[0].data()).root,'instances').items:
        on=get_path(it,'name').text().split('$')[-1]
        try: M=np.array(get_path(it,'overrides.WorldObject.transform').as_floats()).reshape(4,4)
        except Exception: continue
        objs.append((on,M))
# garage side: sign of mean lateral of PitGarage
def frame(M):
    p=M[3,[0,2]]; d,i=tree.query(p); lat=float(np.dot(p-pit[i],nrm[i])); fw=M[2,[0,2]]; fw=fw/np.linalg.norm(fw)
    ang=np.degrees(np.arctan2(np.dot(fw,nrm[i]),np.dot(fw,t[i]))); return s[i],lat,ang,d
side=np.sign(np.mean([frame(M)[1] for on,M in objs if on.startswith('PitGarage')]))
print(f"pit_1 {s[-1]:.0f} m; garages on side {side:+.0f}; main-track nearest to pit start/end: {cKDTree(main).query(pit[0])[0]:.1f} / {cKDTree(main).query(pit[-1])[0]:.1f} m")
rows=[]
for on,M in objs:
    if on.startswith('GridSlot'): continue
    a,lat,ang,d=frame(M); rows.append((a,on,lat*side,ang*side))
for a,on,lat,ang in sorted(rows):
    if re.match(r'(PitBox|F1Garage|VehiclePlacement|PitGarage)(\d*)$',on) and (on.startswith('PitGarage') and int(re.sub(r'\D','',on) or 0)>3): continue
    print(f"{on:28s} s {a:7.1f}  lat {lat:+6.2f}  heading {ang:+7.1f}")
