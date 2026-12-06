"""Which track-space volumes (main / pit) hold each pit object, and how far the pit volumes reach to the garage side."""
import re
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import kmt_run; kmt_run.install()
import numpy as np
from matplotlib.path import Path as MP
from egoformats.erp import Erp
from egoformats import bxml
from kuwaitpkg.aigen import ts_knots
from kuwaitpkg.pkgfmt import Pkg, get_path
from scipy.spatial import cKDTree
res=[r for p in sys.argv[1:] for r in Erp.read(p).resources]
K=ts_knots(bxml.parse(next(r for r in res if r.name.endswith('_ai_track.trackspacespline')).fragments[0].data()))
pit=np.array(K['pit_1'])[:,[0,2]]; s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pit,axis=0),axis=1))]
t=np.gradient(pit,axis=0); t/=np.linalg.norm(t,axis=1,keepdims=True); nrm=np.c_[-t[:,1],t[:,0]]; tree=cKDTree(pit)
doc=bxml.parse(next(r for r in res if r.name.endswith('.trackspacedata')).fragments[0].data())
vols=[]
for vl in doc.root.elements("VolumeList"):
    for v in vl.elements():
        g=v.find("Gates").elements()
        pt=lambda a,k: np.array([float(c) for c in g[a].get(f"point{k}").split(",")])[[0,2]]
        vols.append((np.array([pt(0,1),pt(0,4),pt(1,4),pt(1,1)]), vl.get("type")))
print('volumes:', {k:sum(1 for _,x in vols if x==k) for k in {x for _,x in vols}})
def frame(p):
    d,i=tree.query(p); return s[i], float(np.dot(p-pit[i],nrm[i]))
objs=[]
for r in res:
    nm=r.name.split('/')[-1]
    if not (nm.endswith('-vehicles.layer') or nm.endswith('safety_car.layer')): continue
    for it in get_path(Pkg.parse(r.fragments[0].data()).root,'instances').items:
        on=get_path(it,'name').text().split('$')[-1]
        if on.startswith('GridSlot'): continue
        M=np.array(get_path(it,'overrides.WorldObject.transform').as_floats()).reshape(4,4); objs.append((on,M[3,[0,2]]))
side=np.sign(np.mean([frame(p)[1] for on,p in objs if on.startswith('PitGarage')]))
def holders(p):
    return sorted({k for q,k in vols if MP(q).contains_point(p)})
for on,p in sorted(objs,key=lambda o:frame(o[1])[0]):
    if not re.match(r'(PitBox|F1Garage|PitGarage|Vehicle)',on): continue
    a,lat=frame(p); print(f"  {on:27s} s {a:6.1f} lat {lat*side:+6.2f}  in {holders(p)}")
# pit volume reach to garage side, sampled along pit_1 every 20 m
print('  pit-volume reach (garage side / far side) and main reach, every 20 m:')
out=[]
for ss in np.arange(0,s[-1],20):
    i=np.searchsorted(s,ss); i=min(i,len(pit)-1)
    def reach(kind,sg):
        last=None
        for l in np.arange(0,40.01,0.5):
            if kind in holders(pit[i]+nrm[i]*side*sg*l): last=l
            elif last is not None and l-last>2: break
        return last
    out.append(f"{ss:5.0f}: pit {reach('pit',1)}/{reach('pit',-1)} main {reach('main',1)}")
print('   '+' | '.join(out))
