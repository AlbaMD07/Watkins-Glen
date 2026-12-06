"""Every instance in any layer standing within the boxes' stretch of pit_1, on the track side (lat > -1, toward the
pit wall and the track), grouped by name pattern: lateral from pit_1 (+ = towards the track) and height over pit_1."""
import re
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import kmt_run; kmt_run.install()
import numpy as np
from collections import defaultdict
from egoformats.erp import Erp
from egoformats import bxml
from kuwaitpkg.aigen import ts_knots
from kuwaitpkg.pkgfmt import Pkg, get_path
import pit_space as PS
res=[r for p in sys.argv[1:] for r in Erp.read(p).resources]
K=ts_knots(bxml.parse(next(r for r in res if r.name.endswith('_ai_track.trackspacespline')).fragments[0].data()))
pit3=np.array(K['pit_1']); F=PS.PitFrame(pit3[:,[0,2]])
ys=np.interp(F.ss, np.r_[0,np.cumsum(np.linalg.norm(np.diff(pit3[:,[0,2]],axis=0),axis=1))], pit3[:,1])
objs=[]; 
for r in res:
    if not r.name.endswith('.layer') or r.type!='WOInstances': continue
    try: items=get_path(Pkg.parse(r.fragments[0].data()).root,'instances').items
    except Exception: continue
    for it in items:
        try: M=np.array(get_path(it,'overrides.WorldObject.transform').as_floats()).reshape(4,4)
        except Exception: continue
        nm=get_path(it,'name').text().split('$')[-1]
        objs.append((r.name.split('/')[-1],nm,M))
gl=[F.at(M[3,[0,2]])[2] for l,n,M in objs if re.match(r'PitGarage\d',n)]
side=-np.sign(np.mean(gl))   # + toward track
box=[F.at(M[3,[0,2]])[1] for l,n,M in objs if re.match(r'PitBox\d',n)]
s0,s1=min(box)-20,max(box)+20
g=defaultdict(list)
for l,n,M in objs:
    i,s,lat,d=F.at(M[3,[0,2]]); lat*=side
    if s0<=s<=s1 and -1<lat<12:
        key=(l.split('-',1)[-1], re.sub(r'\d+','#',n)[:60]); g[key].append((lat, M[3,1]-ys[i]))
for (l,n),v in sorted(g.items(), key=lambda kv: np.median([a for a,_ in kv[1]])):
    a=np.array(v); print(f"{l[:34]:34s} {n:50s} n{len(a):4d} lat {a[:,0].min():5.1f}..{np.median(a[:,0]):5.1f}..{a[:,0].max():5.1f}  h {np.median(a[:,1]):5.2f}")
