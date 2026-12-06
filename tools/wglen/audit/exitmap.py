import json
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import kmt_run; kmt_run.install()
import numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.path import Path as MP
from egoformats.erp import Erp
from egoformats import bxml
from egoformats.trn import TrackCollision, WALL_MATERIALS
from kuwaitpkg.aigen import ts_knots, load_spline
import pit_space as PS
pkg=sys.argv[1]; s0,s1=float(sys.argv[2]),float(sys.argv[3]); out=sys.argv[4]
e=Erp.read(pkg); res=e.resources
K=ts_knots(bxml.parse(next(r for r in res if r.name.endswith('_ai_track.trackspacespline')).fragments[0].data()))
pit=np.array(K['pit_1'])[:,[0,2]]; main=np.array(K['maintrack'])[:,[0,2]]
F=PS.PitFrame(pit)
doc=bxml.parse(next(r for r in res if r.name.endswith('.trackspacedata')).fragments[0].data())
vols=[]
for vl in doc.root.elements('VolumeList'):
    for v in vl.elements():
        g=v.find('Gates').elements(); pt=lambda a,k: PS.P3(g[a].get(f'point{k}'))[[0,2]]
        vols.append((np.array([pt(0,1),pt(0,4),pt(1,4),pt(1,1)]),vl.get('type')))
sp=load_spline(bxml.parse(next(r for r in res if r.type=='AISplineData').fragments[0].data()))
route=np.array([sp.pos[g][[0,2]] for g in sp.pit.gates])
tc=TrackCollision.parse(next(r for r in res if r.name.endswith('terrain.idf?context=physics_terrain')).fragments[0].data())
P,ids,names=tc.all_triangles()
i0,i1=np.searchsorted(F.ss,s0),np.searchsorted(F.ss,s1)
ctr=F.P[i0:i1]; lo=ctr.min(0)-45; hi=ctr.max(0)+45
cen=P[:,:,[0,2]].mean(1); sel=(cen>=lo).all(1)&(cen<=hi).all(1)
fig,ax=plt.subplots(figsize=(14,14))
from collections import Counter
mat=np.asarray(ids)[sel]
cols={}
import matplotlib.colors as mc
for k,(tri,m) in enumerate(zip(P[sel][:,:,[0,2]],mat)):
    c='#555' if m in WALL_MATERIALS else None
    nm=str(m)
    if c is None:
        c = {'SDT+':'#9a9a9a','DDT+':'#9a9a9a','PDT+':'#b0b0b0','CON+':'#a8a8a8','RMBL':'#d33'}.get(nm,'#d8cfa8')
    ax.fill(tri[:,0],tri[:,1],color=c,lw=0)
# volume classification on a grid
gx,gy=np.meshgrid(np.arange(lo[0],hi[0],1.0),np.arange(lo[1],hi[1],1.0)); G=np.c_[gx.ravel(),gy.ravel()]
inpit=np.zeros(len(G),bool); inmain=np.zeros(len(G),bool)
for q,k in vols:
    if (q.max(0)<lo).any() or (q.min(0)>hi).any(): continue
    m=MP(q).contains_points(G)
    if k=='pit': inpit|=m
    else: inmain|=m
for msk,c,lab in ((inpit&~inmain,'#2a7fff','pit only'),(inmain&~inpit,'#ff9f1a','main only'),(inpit&inmain,'#b84dff','both'),(~inpit&~inmain,'#000','neither')):
    ax.scatter(G[msk,0],G[msk,1],s=4,c=c,alpha=0.35,label=lab)
for q,k in vols:
    if k=='pit': ax.plot(*np.vstack([q,q[:1]]).T,color='#0040c0',lw=1)
ax.plot(*pit.T,'b-',lw=2,label='pit_1 (track space)')
ax.plot(*route.T,'g.-',lw=1.5,label='AI pit route')
ax.plot(*main.T,'k--',lw=1,label='main centre')
for s in range(int(s0),int(s1),20):
    i=np.searchsorted(F.ss,s); ax.annotate(str(s),F.P[i],color='blue',fontsize=9)
ax.set_xlim(lo[0],hi[0]); ax.set_ylim(lo[1],hi[1]); ax.set_aspect('equal'); ax.legend(loc='upper right',markerscale=4)
mats=Counter(map(str,mat)); print(mats.most_common(12))
plt.savefig(out,dpi=70,bbox_inches='tight')
