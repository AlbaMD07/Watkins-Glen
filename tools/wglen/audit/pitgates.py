import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import kmt_run; kmt_run.install()
import numpy as np
from egoformats.erp import Erp
from egoformats import bxml
from kuwaitpkg.aigen import ts_knots, load_spline
from scipy.spatial import cKDTree
ers=[Erp.read(p) for p in sys.argv[1:]]
res=[r for e in ers for r in e.resources]
r=next(r for r in res if r.type=='AISplineData'); d=bxml.parse(r.fragments[0].data()); sp=load_spline(d)
K=ts_knots(bxml.parse(next(r for r in res if r.name.endswith('_ai_track.trackspacespline')).fragments[0].data()))
pit=np.array(K['pit_1'])[:,[0,2]]; s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pit,axis=0),axis=1))]
t=np.gradient(pit,axis=0); t/=np.linalg.norm(t,axis=1,keepdims=True); nrm=np.c_[-t[:,1],t[:,0]]; tree=cKDTree(pit)
G={int(g.get('id')):g for g in d.root.find('gates').elements('gate')}
print('pit route gates:', len(sp.pit.gates), 'first/last', sp.pit.gates[:3], sp.pit.gates[-3:], 'route len', round(sp.pit.L))
for rt in d.root.find('routes').elements('route'): print('  route', dict(rt.attrs))
side=float(sys.argv[-1]) if False else None
for gid in sp.pit.gates:
    g=G[gid]; p=sp.pos[gid][[0,2]]; dd,i=tree.query(p)
    nx=np.array([float(g.find('normal').get('x')),float(g.find('normal').get('z'))])
    wp={w.get('type'):float(w.get('length')) for w in g.find('waypoints').elements()}
    # gate lateral axis: perpendicular to normal; its sign vs pit_1 normal
    ax=np.array([-nx[1],nx[0]]); sg=np.sign(np.dot(ax,nrm[i]))
    lat0=float(np.dot(p-pit[i],nrm[i]))
    print(f"g{gid:4d} s {s[i]:7.1f} lat {lat0:+6.2f} ax*n {sg:+.0f} " + ' '.join(f"{k[:9]}={v*sg+lat0:+6.1f}" for k,v in wp.items() if 'limit' in k or 'white' in k))
