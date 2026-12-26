# blender -b --python tools/bl_cars.py : decimate half bodies, choose charts, write compact meshes
import bpy,bmesh,json,sys,os,numpy as np
from mathutils import Vector
names=[f[:-4] for f in sorted(os.listdir('build/cars')) if f.endswith('.npz') and not f.startswith('m_')]
ar=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []; names=[n for n in names if not ar or n in ar]
S=1024; TARGET=3700
for nm in names:
    D=np.load(f'build/cars/{nm}.npz'); P=D['P'];F=D['F'];CH=json.loads(str(D['charts'])); S=2048 if nm=='fit' else 1024
    me=bpy.data.meshes.new(nm); me.from_pydata(P.tolist(),[],F.tolist()); 
    bm=bmesh.new(); bm.from_mesh(me)
    half=lambda b:bmesh.ops.bisect_plane(b,geom=b.verts[:]+b.edges[:]+b.faces[:],plane_co=(0,0,0),plane_no=(0,-1,0),clear_outer=True)
    own=nm=='fit'             # large flat panels: simplify the whole car first, cut afterwards, so the centre line stays closed
    if not own: half(bm)
    # drop hidden floor pan (kept coarse by decimation anyway)
    bm.to_mesh(me); bm.free()
    ob=bpy.data.objects.new(nm,me); bpy.context.scene.collection.objects.link(ob); bpy.context.view_layer.objects.active=ob
    m=ob.modifiers.new('d','DECIMATE'); TARGET=9500 if nm=='fit' else 3700; tris=sum(len(p.vertices)-2 for p in me.polygons); m.ratio=TARGET*(2 if own else 1)/tris; m.use_collapse_triangulate=True
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    if own: bm=bmesh.new(); bm.from_mesh(ev); half(bm); bmesh.ops.triangulate(bm,faces=bm.faces[:]); ev=bpy.data.meshes.new('half'); bm.to_mesh(ev); bm.free()
    V=np.array([v.co[:] for v in ev.vertices]);T=np.array([p.vertices[:] for p in ev.polygons]); V[np.abs(V[:,1])<2e-3,1]=0; V[:,1]=np.maximum(V[:,1],0)
    n=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]); ln=np.linalg.norm(n,axis=1); k=ln>1e-9; T=T[k]; n=n[k]/ln[k][:,None]
    C=V[T].mean(1)
    dirs=dict(side=n[:,1],top=n[:,2]*.95,front=-n[:,0],rear=n[:,0]); order=['side','top','front','rear']
    def uv(ch,Q):
        q=CH[ch];x0,y0,w,h=q['r'];a={'side':Q[...,0],'top':Q[...,0],'front':Q[...,1],'rear':Q[...,1]}[ch];b={'side':Q[...,2],'top':Q[...,1],'front':Q[...,2],'rear':Q[...,2]}[ch]
        return np.stack([x0+np.clip((a-q['u'][0])/q['u'][1],0,1)*w, y0+np.clip((b-q['v'][0])/q['v'][1],0,1)*h],-1)
    score=np.stack([dirs[o] for o in order],-1).copy(); vis=np.zeros(score.shape,bool)
    for i,o in enumerate(order):
        p=uv(o,C); q=CH[o]['r']; ix=np.clip((p[:,0]-q[0]).astype(int),0,q[2]-1); iy=np.clip((p[:,1]-q[1]).astype(int),0,q[3]-1)
        R=D['d_'+o][iy,ix]; vis[:,i]=np.linalg.norm(R-C,axis=1)<.055
    if own:       # keep the nose on its front view, and use the nearest view rather than a flat colour where nothing fits exactly
        d=np.stack([np.linalg.norm(D['d_'+o][np.clip((uv(o,C)[:,1]-CH[o]['r'][1]).astype(int),0,CH[o]['r'][3]-1),np.clip((uv(o,C)[:,0]-CH[o]['r'][0]).astype(int),0,CH[o]['r'][2]-1)]-C,axis=1) for o in order],-1)
        fz=(C[:,0]<.22)&(C[:,2]<.80); score[fz,1]*=.55; near=np.where(score>-.25,-d,-9); alt=near.argmax(1); altok=near.max(1)>-.16
    score=np.where(vis&(score>.12),score,-1); ch=score.argmax(1); bad=score.max(1)<0
    if own: s=bad&altok&~((C[:,2]<.2)|(n[:,2]<-.6)); ch[s]=alt[s]; bad=(bad&~s)|((C[:,0]>3.75)&(C[:,2]>.605)&(C[:,2]<.664)&(n[:,2]>.35))      # top of the rear bumper: plain paint
    UV=np.zeros((len(T),3,2))
    for i,o in enumerate(order):
        s=(ch==i)&~bad; UV[s]=uv(o,V[T[s]])
    dark=((C[:,2]<.75)|(n[:,2]<-.3))&~(own&(C[:,0]>3.75)&(C[:,2]>.605)&(n[:,2]>.35)); UV[bad&dark]=(S-4*S/1024,S-4*S/1024); UV[bad&~dark]=(S-14*S/1024,S-4*S/1024)
    # weld (vertex, uv)
    key=np.concatenate([T.reshape(-1,1),np.round(UV.reshape(-1,2)*16).astype(int)],1); u,ix,inv=np.unique(key,axis=0,return_index=True,return_inverse=True)
    np.savez(f'build/cars/m_{nm}.npz',V=V[u[:,0]],UV=UV.reshape(-1,2)[ix]/S,T=inv.reshape(-1,3))
    print('CAR',nm,len(u),len(T),'bad',int(bad.sum())); bpy.data.objects.remove(ob)
