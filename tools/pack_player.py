"""player's car only -> assets/fit.bin/.json + textures (fast, no light maps)"""
import json,os,math,numpy as np,pack,geom as G
from PIL import Image
from pack import SPECS
from fitcar import make
def rs_wheel():
    """16 in RS alloy: five pairs of machined spokes on a dark barrel, four nuts; radii in tyre radii, width in metres, axle along +y (outside)"""
    S=G.Soup(); K=[]; W=.192
    def add(fn,k,face=None):
        a=len(S.P); fn(); K.extend([k]*sum(len(p) for p in S.P[a:]))
        if face:                                     # turn the lathe's normals to the visible side
            for i in range(a,len(S.P)): d=(S.N[i]*face(S.P[i])).sum(1,keepdims=True); S.N[i]=np.where(d<0,-S.N[i],S.N[i])
    def away(p): r=np.hypot(p[:,0],p[:,2])[:,None]+1e-9; u=np.stack([p[:,0],p[:,0]*0,p[:,2]],-1)/r; return u*(r-.80)*1.0+np.array([0,1.,0])*p[:,1:2]*1.2
    def inward(p): r=np.hypot(p[:,0],p[:,2])[:,None]+1e-9; u=np.stack([p[:,0],p[:,0]*0,p[:,2]],-1)/r; return np.array([0,1.,0])-u*.8
    def outer(p): r=np.hypot(p[:,0],p[:,2])[:,None]+1e-9; return np.array([0,1.,0])+np.stack([p[:,0],p[:,0]*0,p[:,2]],-1)/r*.5
    w=W/2; rim=.668
    add(lambda:G.lathe(S,[(rim-.012,w*.80),(rim+.02,w*.93),(.74,w*1.0),(.86,w*1.01),(.945,w*.95),(.985,w*.80),(1.0,w*.62),(1.0,-w*.62),(.985,-w*.8),(.93,-w),(.7,-w)],(1,1,1),'plain',48),0,away)
    add(lambda:G.lathe(S,[(.0,-w*.10),(.30,-w*.12),(.575,-w*.30),(.60,w*.30),(.630,w*.74)],(1,1,1),'plain',40),3,inward)
    add(lambda:G.lathe(S,[(.628,w*.72),(.640,w*.80),(.662,w*.83),(.670,w*.77)],(1,1,1),'plain',48),1,outer)
    def slab(pts,dep,front=1):
        """pts: [(r, a0, a1, height)] outline of one spoke, a in radians"""
        v=lambda r,a,h:np.array([math.cos(a)*r,h,math.sin(a)*r])
        for (r0,a0,b0,h0),(r1,a1,b1,h1) in zip(pts[:-1],pts[1:]):
            A,B,C,D=v(r0,a0,h0),v(r1,a1,h1),v(r1,b1,h1),v(r0,b0,h0); d=np.array([0,dep,0]); up=np.array([0,1.,0])
            S.add([A,B,C,D],up,[(0,0)]*4,(1,1,1),[(0,1,2),(0,2,3)])
            for p,q,sg in((A,B,-1),(D,C,1)): m=(a0+a1)/2; t=np.array([-math.sin(m),0,math.cos(m)])*sg; S.add([p-d,q-d,q,p],t,[(0,0)]*4,(1,1,1),[(0,1,2),(0,2,3)])
    H=lambda r:w*(.50+.30*(r/.65)**1.5)
    def outline(c,s,grow=0.):
        # one spoke of a pair (s = side): slim at the hub, a step outwards two thirds of the way, wide at the rim
        o=[]
        for r,i,e in((.115,.030,.085),(.20,.040,.105),(.30,.054,.122),(.39,.070,.142),(.425,.076,.182),(.47,.083,.188),(.56,.100,.198),(.645,.118,.212)):
            a,b=c+s*(i-grow)/max(r,.2)*1.0,c+s*(e+grow)/max(r,.2); o.append((r,min(a,b),max(a,b),H(r)))
        return o
    for i in range(5):
        c=2*math.pi*i/5+.3
        for s in(1,-1):
            add(lambda:slab(outline(c,s),.012),1); add(lambda:slab([(r,a,b,h-.003) for r,a,b,h in outline(c,s,.010)],.045),3)
        m=c+math.pi/5; add(lambda:slab([(r,m-e/r,m+e/r,H(r)-.022) for r,e in((.12,.030),(.35,.034),(.64,.050))],.035),3)
    add(lambda:G.lathe(S,[(0,w*.60),(.082,w*.60),(.100,w*.55),(.104,w*.2)],(1,1,1),'plain',20),2,outer)
    for a,b,c_,d in((-.040,-.050,-.024,.050),(.024,-.050,.040,.050),(-.03,-.010,.03,.010)): add(lambda:S.add([(a,w*.62,b),(c_,w*.62,b),(c_,w*.62,d),(a,w*.62,d)],(0,1,0),[(0,0)]*4,(1,1,1),[(0,1,2),(0,2,3)]),1)
    for i in range(4):
        a=math.pi/4+math.pi/2*i; o=np.array([math.cos(a)*.165,0,math.sin(a)*.165]); T=G.Soup(); G.lathe(T,[(0,w*.60),(.020,w*.59),(.027,w*.52),(.027,w*.3)],(1,1,1),'plain',8); P,N,U,C,I=T.out(); N=np.where((N*outer(P)).sum(1,keepdims=True)<0,-N,N); add(lambda:S.add(P+o,N,U,C,I),1)
    P,N,U,C,T=S.out(); g=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); f=(g*N[T].sum(1)).sum(1)<0; T[f]=T[f][:,::-1]; return (P,N,U,C,T),np.array(K,float)
def spot(B,end,y,z):
    """point and normal on the finished nose / tail, in the game's car axes"""
    from fitparts import on_end
    X=float(on_end(B,abs(y),z,end=='r')); q=np.array([[X,abs(y),z]]); n=B.normal(*q.T,.02)[0]; h=float(B.relief(*q.T)[0]); n=np.array([n[1]*np.sign(y),n[2],-n[0]]); p=np.array([y,z,B.L/2-X])+n*h; return [round(float(q),4) for q in(*p,*n)]
def seals(P,N,h=.0065,t=.0055):
    """rubber strips along every glass edge; P, N are the corners of the glass triangles"""
    p,ix=np.unique(np.round(P.reshape(-1,3)/4e-5).astype(int),axis=0,return_inverse=True); ix=ix.reshape(-1,3); p=p*4e-5; n=np.zeros_like(p); np.add.at(n,ix.ravel(),N.reshape(-1,3)); n/=np.linalg.norm(n,axis=1,keepdims=True)
    ix=ix[(ix[:,0]!=ix[:,1])&(ix[:,1]!=ix[:,2])&(ix[:,0]!=ix[:,2])]; E=np.concatenate([ix[:,[0,1]],ix[:,[1,2]],ix[:,[2,0]]]); have=set(map(tuple,E)); nx={}
    for a,b in have:
        if (b,a) not in have: nx.setdefault(a,[]).append(b)
    OP,ON,OT=[],[],[]; m=0; seen=[]
    while nx:
        a=next(iter(nx)); L=[a]
        while L[-1] in nx:
            k=L[-1]; b=nx[k].pop(); 
            if not nx[k]: del nx[k]
            if b==a: break
            L.append(b)
        q,w=p[L],n[L]; d=np.linalg.norm(np.roll(q,-1,0)-q,axis=1); S=d.sum()
        if S<.25: seen.append(round(S,3)); continue
        s=np.r_[0,np.cumsum(d)]; k=int(S/.006); u=np.arange(k)*S/k; f=lambda a:np.stack([np.interp(u,s,np.r_[a[:,i],a[0,i]]) for i in range(3)],1); q,w=f(q),f(w)
        for _ in range(2): q=(np.roll(q,1,0)+2*q+np.roll(q,-1,0))/4; w=(np.roll(w,1,0)+2*w+np.roll(w,-1,0))/4
        tg=np.roll(q,-1,0)-np.roll(q,1,0); tg/=np.linalg.norm(tg,axis=1,keepdims=True); keep=[0]; turn=0          # rings only where the edge bends
        for i in range(1,k):
            turn=np.arccos(np.clip(tg[i]@tg[keep[-1]],-1,1))
            if turn>.13 or i-keep[-1]>=14: keep.append(i)
        q,w,tg=q[keep],w[keep],tg[keep]; w=w-tg*(w*tg).sum(1,keepdims=True); w/=np.linalg.norm(w,axis=1,keepdims=True); b=np.cross(w,tg); r=len(q); a=np.arange(7)*2*np.pi/7
        for x in a: OP.append(q-w*.0025+b*np.cos(x)*h+w*np.sin(x)*t); v=b*np.cos(x)/h+w*np.sin(x)/t; ON.append(v/np.linalg.norm(v,axis=1,keepdims=True))
        i=np.arange(r); j=(i+1)%r
        for x in range(7): y=(x+1)%7; OT+=[np.stack([m+x*r+i,m+x*r+j,m+y*r+j],1),np.stack([m+x*r+i,m+y*r+j,m+y*r+i],1)]
        m+=7*r; seen.append(round(S,2))
    print('seal loops (m)',seen,'triangles',sum(map(len,OT))); P,N,T=np.concatenate(OP),np.concatenate(ON),np.concatenate(OT); f=(np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]])*N[T].sum(1)).sum(1)<0; T[f]=T[f][:,::-1]; return P[T],N[T]
def holes(P,N,Q,black,special):
    """close pin-holes in the skin: small open loops get a patch in the colour next to them"""
    p,ix=np.unique(np.round(P.reshape(-1,3)/2e-5).astype(int),axis=0,return_inverse=True); ix=ix.reshape(-1,3); p=p*2e-5; n=np.zeros_like(p); np.add.at(n,ix.ravel(),N.reshape(-1,3)); n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-9)
    g=(ix[:,0]!=ix[:,1])&(ix[:,1]!=ix[:,2])&(ix[:,0]!=ix[:,2]); ix=ix[g]; E=np.concatenate([ix[:,[0,1]],ix[:,[1,2]],ix[:,[2,0]]]); k=E[:,0]*len(p)+E[:,1]; o=~np.isin(k,E[:,1]*len(p)+E[:,0]); B=E[o]; mt={(b,a):int(q) for (a,b),q in zip(B,np.tile(Q[g],3)[o])}; nx={}; OP,ON,OQ=[],[],[]; c=0
    for a,b in B: nx.setdefault(b,[]).append(a)
    while nx:
        a=next(iter(nx)); L=[a]; closed=False
        while L[-1] in nx:
            k=L[-1]; b=nx[k].pop()
            if not nx[k]: del nx[k]
            if b in L: closed=True; L=L[L.index(b):]; break
            L.append(b)
        if not closed or len(L)<3 or np.linalg.norm(np.roll(p[L],-1,0)-p[L],axis=1).sum()>.16: continue
        c+=1; m=p[L].mean(0); mn=n[L].mean(0); qs=[mt[e] for e in zip(L,L[1:]+L[:1]) if e in mt and mt[e] not in special]; q=max(set(qs),key=qs.count) if qs else black
        for u,v in zip(L,L[1:]+L[:1]): OP.append([p[u],p[v],m]); ON.append([n[u],n[v],mn]); OQ.append(q)
    print('pin-holes closed',c,'triangles',len(OP))
    return (np.concatenate([P,OP]),np.concatenate([N,ON]),np.r_[Q,OQ].astype(Q.dtype),len(OP)) if OP else (P,N,Q,0)
def body_mesh(l):
    """corner lists -> shared vertices, plus the cabin; colours are stored as square roots"""
    import fitparts as FP; from cabin import cabin
    P,N,Q,U=FP.make_all(); cv=lambda a:np.stack([a[...,1],a[...,2],-a[...,0]],-1); P=cv(P)+[0,0,l/2]; N=cv(N); 
    for _ in range(3): P,N,Q,k=holes(P,N,Q,FP.MN.index('black'),[FP.MN.index(m) for m in('glass','lamp','grille','text')]); U=np.concatenate([U,np.zeros((k,3,2))])
    gl=Q==FP.MN.index('glass'); sp,sn=seals(P[gl],N[gl]); P,N,U=np.concatenate([P,sp[:,::-1]]),np.concatenate([N,sn[:,::-1]]),np.concatenate([U,np.zeros((len(sp),3,2))]); Q=np.r_[Q,np.full(len(sp),FP.MN.index('rubber'))]; gl=Q==FP.MN.index('glass')
    n=len(P); q=np.repeat(Q,3)
    V=np.concatenate([np.round(P.reshape(-1,3)/3*32767),np.round(N.reshape(-1,3)*2000),q[:,None],np.round(U.reshape(-1,2)*65535)*np.isin(q,[FP.MN.index(m) for m in('lamp','grille','text')])[:,None]],1).astype(np.int32)
    v,ix=np.unique(V,axis=0,return_inverse=True); T=ix.reshape(-1,3)[:,::-1]; T,g=T[~gl],T[gl]; T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; q=v[:,6]; nb=len(v)
    c=make('fit',SPECS['fit']); cp,cn,cc,ct,cb=cabin(c); w=len(cp); z=lambda a,b:np.concatenate([a,b])
    pos=z(v[:,:3],(cv(cp)+[0,0,l/2])/3*32767); nrm=z(v[:,3:6]/2000,cv(cn)); nrm=nrm/np.maximum(np.linalg.norm(nrm,axis=1,keepdims=True),1e-9); f0=lambda a,w=0:np.concatenate([a,np.zeros((len(a),1))+w],1); ids=np.concatenate([q+1,np.zeros(w)])[:,None]
    # vertex order that suits the graphics chip: by position along the car, in small blocks
    pack.mesh('car_fit',dict(cab=(z(np.zeros((nb,4)),np.concatenate([np.sqrt(cc[:,:3]),cc[:,3:]],1))*255+.5,'u1',1),normal=(f0(nrm)*32767,'i2',1),position=(f0(pos,ids),'i2',1),uv=(z(v[:,7:9],np.zeros((w,2))),'u2',1)),z(T,ct+nb))
    pack.J['mesh']['car_fit']['g']=pack.put(g.reshape(-1),'u2' if nb+w<65536 else 'u4'); return cb,len(T)+len(g),nb,[[round(float(a),4) for a in(*c,r,m,k)] for n_,(c,r,m,k) in FP.MATS.items() for k in[1.3 if n_ in('visor','rubber') else k]]
if __name__=='__main__':
    from fitbody import body
    s=SPECS['fit']; cb,nt,nv,mats=body_mesh(s['L']); c=body(); (P,N,U,C,T),K=rs_wheel()
    pack.mesh('wheel_rs',dict(position=(P,'f4',0),normal=(N,'f4',0),k=(K[:,None],'f4',0)),T)
    from antler import antler; AP,AN,AT=antler(); pack.mesh('antler',dict(position=(AP,'f4',0),normal=(AN,'f4',0)),AT); print('antler triangles',len(AT))
    from fitparts import on_top
    ax,ay=1.86,.565; az=float(on_top(c,ax,ay))
    decals=dict(antler=[ay,round(az,4),round(c.L/2-ax,4)],plateF=spot(c,'f',.001,.41),plateR=spot(c,'r',.001,.835),wiper=spot(c,'r',.02,1.075),wiperE=spot(c,'r',.40,1.105))
    open('assets/fit.bin','wb').write(pack.blob); json.dump(dict(mesh=pack.J['mesh'],mats=mats,cb=cb,decals=decals,w=[s['rw'],s['L']/2-s['fo'],s['L']/2-s['fo']-s['wb'],s['W']/2-.16]),open('assets/fit.json','w'),separators=(',',':'))
    print('fit.bin',len(pack.blob)//1024,'KB','textures',[os.path.getsize(f'assets/cars/fit_{q}.webp')//1024 for q in 'cn'],'KB','body triangles',nt,'vertices',nv,'wheel',len(T))
