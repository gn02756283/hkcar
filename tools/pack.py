"""Collect baked light + meshes -> assets/world.bin/json, lightmaps, car textures"""
import sys,os,json,math,numpy as np
sys.path.insert(0,'tools'); import layout as L, geom as G; from cabin import cabin
from carspecs import SPECS
from PIL import Image
from textures import blur,noise,rng
R=float(os.environ.get('LMR','1.4'))      # lightmap range (value = R*texel^2)
blob=bytearray(); J=dict(range=R,mesh={})
def put(a,t):
    a=np.ascontiguousarray(a.astype(t)); 
    while len(blob)%4: blob.append(0)
    o=len(blob); blob.extend(a.tobytes()); return [o,int(a.size),{'f4':'f32','u2':'u16','u4':'u32','u1':'u8','i2':'i16'}[t]]
def mesh(name,attrs,idx,**k):
    d={n:put(a,t)+[a.shape[1],norm] for n,(a,t,norm) in attrs.items()}; n=len(next(iter(attrs.values()))[0]); d['index']=put(idx.reshape(-1),'u2' if n<65536 else 'u4'); J['mesh'][name]=dict(a=d,**k)
enc=lambda l:np.sqrt(np.clip(l/R,0,1))
def lightmaps():
    f=np.load('build/lm_floor.npy').astype(np.float32); r=np.load('build/lm_rest.npy').astype(np.float32)
    print('floor lm mean',f.mean((0,1)),'max',f.max(),'p99',np.percentile(f,99),'rest p99',np.percentile(r,99.5),r.max())
    n=f.shape[0]; W,H=L.XE-L.XW,L.ZS-L.ZN
    # fireflies / residual noise
    g=np.pad(f,((8,8),(8,8),(0,0)),'edge'); f=blur(g,.6)[8:-8,8:-8]
    # large scale dirt: oily parking bays, lighter driven lanes, drips
    X,Z=np.meshgrid(L.XW+(np.arange(n)+.5)/n*W,L.ZN+(np.arange(n)+.5)/n*H)
    m=lambda s,k:np.asarray(Image.fromarray(noise(512,s).astype(np.float32)).resize((n,n),Image.BICUBIC))*k
    d=np.ones((n,n),np.float32); N1=m(16,1);N2=m(5,1);N3=m(2,1); st=np.zeros((n,n),np.float32)
    for b in L.bay:
        cx=(b['x0']+b['x1'])/2; t=(Z-b['f'])*b['d']; e=np.clip(1-np.abs(X-cx)/1.36,0,1)**.35*np.clip(t/.5+.3,0,1)*np.clip((5.6*L.K-t)/.8,0,1); st=np.maximum(st,e)
        oil=.55+.45*rng.random() if b['n']!=68 else 1.0
        d*=1-oil*np.clip(np.clip(1.15-np.abs(X-cx)/.99,0,1)*np.clip(t/.5,0,1)*np.clip((4.9*L.K-t)/.9,0,1)*(.34+.32*N2+.17*N3+.17*N1),0,.55)
        for sx in(-.78,.78): w=np.exp(-((X-cx-sx)/.16)**2)*np.clip(t/.4+1,0,1)*np.clip((4.8*L.K-t),0,1)*(.6+.4*rng.random()); d*=1-.13*w*(1+.6*N2.clip(-1,1))
        if rng.random()<.7: ox,ot=cx+rng.normal(0,.25),1.0+rng.random()*.7; q=np.hypot(X-ox,(t-ot)*.8); d*=1-.42*np.clip(1.1-q/(.22+.14*rng.random())+.35*N3,0,1)
    d*=1-st*(.34+.11*N1+.10*N2); d*=1+.045*N1+.035*N2
    for zz in(3.08*L.K,-13.0*L.K,19.2*L.K): d*=1+.07*np.exp(-((Z-zz)/2.1)**4)
    for k in range(260): x,z=rng.uniform(L.XW,L.XE),rng.uniform(L.ZN,L.ZS); s=rng.uniform(.03,.10); i0,i1=int((z-L.ZN-.3)/H*n),int((z-L.ZN+.3)/H*n);j0,j1=int((x-L.XW-.3)/W*n),int((x-L.XW+.3)/W*n); a=slice(max(i0,0),i1),slice(max(j0,0),j1); d[a]*=1-.30*np.clip(1.4-np.hypot(X[a]-x,Z[a]-z)/s,0,1)*rng.random()
    wh=np.clip((m(3,1)+.8*m(9,1)-1.35),0,1)*st; d*=1+.30*wh           # efflorescence in the bays
    J['floorMean']=float(f.mean()); ff=f*np.clip(d,.26,1.28)[...,None]
    Image.fromarray((enc(ff)*255+rng.random((n,n,1))-.0).clip(0,255).astype(np.uint8)).save('assets/lm_floor.webp',quality=90,method=6)
    # charts: slight blur inside each chart only
    L.pack(2048,3,.9)
    for q in L.quads:
        if 'lm' not in q: continue
        x,y,w,h,_=q['lm']; c=r[y:y+h,x:x+w]; p=np.pad(c,((6,6),(6,6),(0,0)),'edge'); c=blur(p,.8)[6:-6,6:-6]; e=np.pad(c,((3,3),(3,3),(0,0)),'edge'); y0,x0=max(y-3,0),max(x-3,0); t=r[y0:y+h+3,x0:x+w+3]; t[:]=e[3-(y-y0):3-(y-y0)+t.shape[0],3-(x-x0):3-(x-x0)+t.shape[1]]
    Image.fromarray((enc(r)*255+rng.random((2048,2048,1))).clip(0,255).astype(np.uint8)).save('assets/lm_rest.webp',quality=90,method=6)
    for a in('lm_floor','lm_rest'): print(a,os.path.getsize(f'assets/{a}.webp')//1024,'KB')
    return f
def world(f):
    KIND=dict(wall=0,ceil=1,beam=2,pillar=3,conc=4,floor=5)
    for at in('rest','floor'):
        P=[];U=[];M=[];K=[];T=[]
        for q in L.flat_quads(at):
            n=len(P);p,u,v=q['p'],q['u'],q['v'];lu,lv=np.linalg.norm(u),np.linalg.norm(v);P+=[p,p+u,p+u+v,p+v]
            if 'lm' in q: x,y,w,h,r=q['lm'];c=[(x,y+h),(x+w,y+h),(x+w,y),(x,y)] if not r else [(x,y),(x,y+h),(x+w,y+h),(x+w,y)]
            else: c=[(0,2048),(2048,2048),(2048,0),(0,0)]
            o=(n*37%101)*.13; U+=[(o,p[1]),(o+lu,p[1]),(o+lu,p[1]+lv),(o,p[1]+lv)]; M+=[(a/2048,b/2048) for a,b in c]; K+=[(KIND[q['mat']],)]*4; T+=[(n,n+1,n+2),(n,n+2,n+3)]
        mesh(at,dict(position=(np.array(P),'f4',0),uv=(np.array(U),'f4',0),uv1=(np.array(M)*65535,'u2',1),kind=(np.array(K),'f4',0)),np.array(T))
    # floor paint
    C=json.load(open('build/paint.json'));P=[];U=[];T=[]
    def dec(cx,cz,w,h,c,rot,y,crop=None):
        n=len(P);s=-1 if rot else 1
        for a,b in((-1,1),(1,1),(1,-1),(-1,-1)): P.append((cx+s*a*w/2,y,cz+s*b*h/2))
        x,Y,W,H=c; x+=1.2;Y+=1.2;W-=2.4;H-=2.4
        U.extend([(x/2048,(Y+H)/1024),((x+W)/2048,(Y+H)/1024),((x+W)/2048,Y/1024),(x/2048,Y/1024)]); T.extend([(n,n+1,n+2),(n,n+2,n+3)])
    lc=C['line:']
    for x0,x1,z0,z1 in L.lines:
        ln=max(x1-x0,z1-z0); m=max(1,int(round(ln/1.7)))
        for i in range(m):
            o=rng.integers(0,lc[2]-540); c=(lc[0]+int(o),lc[1],int(540*ln/m/1.7) if ln/m<1.7 else 540,lc[3]); n=len(P)
            if x1-x0>z1-z0: a=x0+(x1-x0)*i/m;b=x0+(x1-x0)*(i+1)/m; dec((a+b)/2,(z0+z1)/2,b-a,z1-z0,c,0,.004)
            else:
                a=z0+(z1-z0)*i/m;b=z0+(z1-z0)*(i+1)/m; k=len(P); dec(0,0,b-a,x1-x0,c,0,.004)
                for q in range(k,k+4): px,_,pz=P[q]; P[q]=((x0+x1)/2-pz,.004,(a+b)/2+px)
                T[-2:]=[t for t in T[-2:]]
    for k,t,x,z,w,h,r in L.marks: dec(x,z,w,h,C[f'{k}:{t}'],r,.006)
    P=np.array(P);T=np.array(T); nn=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]])[:,1]; T[nn<0]=T[nn<0][:,::-1]
    mesh('marks',dict(position=(P,'f4',0),uv=(np.array(U),'f4',0)),T)
    # clutter and signs with baked per-corner light
    for nm,S in(('clutter',G.clutter()),('signs',G.signs())):
        P,N,U,C,T=S; lit=np.load(f'build/vc_{nm}.npy'); I=T.reshape(-1); lt=lit.reshape(-1,3); acc=np.zeros((len(P),3));w=np.zeros((len(P),1)); np.add.at(acc,I,lt);np.add.at(w,I,1); acc/=np.maximum(w,1)
        c=np.concatenate([np.clip(C,0,1),np.ones((len(C),1))],1)
        mesh(nm,dict(position=(P,'f4',0),uv=(U*65535,'u2',1),color=(np.sqrt(c)*255,'u1',1),lit=(np.concatenate([enc(acc),np.ones((len(acc),1))],1)*255,'u1',1)),T)
    P,N,U,C,T=G.lamps(); mesh('lamps',dict(position=(P,'f4',0),color=(np.concatenate([C,np.ones((len(C),1))],1)*255,'u1',1)),T)
CB={}
def glass_tris(m,U,T):
    """triangles that touch the window mask (drawn again as real glass)"""
    A=np.asarray(Image.open(f'build/cars/{m}_n.png'))[...,3]; hit=np.zeros(len(T),bool); s=A.shape[0]
    for i in range(7):
        for j in range(7-i): a,b=i/6,j/6; q=U[T[:,0]]*a+U[T[:,1]]*b+U[T[:,2]]*(1-a-b); hit|=A[(q[:,1]*s).astype(int).clip(0,s-1),(q[:,0]*s).astype(int).clip(0,s-1)]<247
    return T[hit]
def arches(c,l,P,N,U,T):
    """clean wheel-arch lip and dark liner that hide the decimated edge"""
    ys=np.linspace(c.W/2+.06,.3,500); DK=((1024-4)/1024,)*2; PT=((1024-14)/1024,(1024-4)/1024); P=[P];N=[N];U=[U];T=[T]; n=len(P[0])
    for cx in(c.xf,c.xr):
        R0=c.rw+c.arch; a0=math.asin(np.clip((c.rw-c.gc-.15)/R0,0,.99)); ol=.062 if c.clad else .040; an=np.linspace(-a0,math.pi+a0,30); rows=[]
        def yat(r):
            o=[]
            for a in an: v=c.f(np.full(500,cx+math.cos(a)*r),ys,np.full(500,max(c.rw+math.sin(a)*r,c.gc+.04))); i=np.argmax(v<0); o.append(ys[i] if v[i]<0 else c.W/2-.06)
            o=np.array(o); return np.convolve(np.pad(o,2,'edge'),np.ones(5)/5,'valid')
        y1,y2=yat(R0+.022),yat(R0+ol); ca,sa=np.cos(an),np.sin(an)
        if c.name=='fit': y1=np.maximum(y1,y2-.004)+.009; y2=y2+.009
        for r,y,kind in((R0+ol,y2+.001,0),(R0+.012,y1+.006,0),(R0-.004,y1+.002,0),(R0-.004,y1+.002,1),(R0-.002,y1-.22,1)): rows.append((r,y,kind))
        pairs=((0,1),(1,2),(3,4))
        if c.name=='fit': rows.append((R0+ol+.006,y2-.035,0)); pairs+=((5,0),)       # close the edge so nothing shows behind the lip
        if c.name=='fit': rows=[(R0-.002,y1-.028,1),(R0-.002,y1-.28,1)]; pairs=((0,1),)      # clean-cut opening: only the dark liner behind it
        for sg in(1,-1):
            for a,b in pairs:
                q=[];nn=[]
                for r,y,k in(rows[a],rows[b]):
                    q.append(np.stack([sg*y,c.rw+sa*r,l/2-(cx+ca*r)],-1)); nn.append(np.stack([np.full(30,sg*.3),sa,-ca],-1) if a==5 else np.stack([np.full(30,sg*1.),sa*.25,-ca*.25],-1) if k==0 else np.stack([sa*0,-sa,ca],-1))
                q=np.concatenate(q);nn=np.concatenate(nn);nn/=np.linalg.norm(nn,axis=1,keepdims=True); t=[]
                for i in range(29): t+=[(i,i+1,i+31),(i,i+31,i+30)]
                t=np.array(t); f=np.cross(q[t[0,1]]-q[t[0,0]],q[t[0,2]]-q[t[0,0]]); m=np.array([(np.cross(q[k[1]]-q[k[0]],q[k[2]]-q[k[0]])*nn[k[0]]).sum() for k in t]); t[m<0]=t[m<0][:,::-1]
                dark=rows[a][2]==1 or c.clad>0; P.append(q);N.append(np.concatenate([nn,nn[:,:1]*0],1));U.append(np.tile(DK if dark else PT,(60,1)));T.append(t+n);n+=60
    return np.concatenate(P),np.concatenate(N),np.concatenate(U),np.concatenate(T)
def car_mesh(m):
    from fitcar import make
    D=np.load(f'build/cars/m_{m}.npz');V=D['V'];U=D['UV'];T=D['T'];l=SPECS[m]['L']; P=np.stack([V[:,1],V[:,2],l/2-V[:,0]],-1); Q=P*np.array([-1,1,1]); PP=np.concatenate([P,Q]); TT=np.concatenate([T[:,::-1],T+len(P)])
    # make sure triangles face outwards
    a=PP[TT];nn=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]); c=a.mean(1)-np.array([0,.7,0]); 
    if (nn*c).sum()<0: TT=TT[:,::-1]
    car=make(m,SPECS[m]); nn=car.normal(V[:,0],V[:,1]+1e-4,V[:,2],.012); gm=np.asarray(Image.open(f'build/cars/{m}_n.png'))[...,3]; sz=gm.shape[0]; gv=gm[(U[:,1]*sz).astype(int).clip(0,sz-1),(U[:,0]*sz).astype(int).clip(0,sz-1)]<130; nn[gv]=car.normal(V[gv,0],V[gv,1]+1e-4,V[gv,2],.07); nn[V[:,1]<1e-3,1]=0
    if 'rglass' in SPECS[m]:                     # near-flat tailgate glass: gentle analytic curvature instead of noisy normals
        rg=gv&(V[:,0]>car.L*.8)&(nn[:,0]>.75); a=nn[rg].mean(0); nn[rg]=np.stack([np.full(rg.sum(),a[0]),.16*V[rg,1]/(car.W/2),np.full(rg.sum(),a[2])],-1)
    nn/=np.linalg.norm(nn,axis=1,keepdims=True)+1e-9; nt=np.stack([nn[:,1],nn[:,2],-nn[:,0]],-1); NN=np.concatenate([nt,nt*np.array([-1,1,1])]); NN=np.concatenate([NN,np.zeros((len(NN),1))],1)
    PP,NN,UU,TT=arches(car,l,PP,NN,np.concatenate([U,U]),TT)
    cp,cn,cc,ct,CB[m]=cabin(car); gt=glass_tris(m,UU,TT); nb=len(PP); cv=lambda a:np.stack([a[:,1],a[:,2],-a[:,0]],-1)
    PP=np.concatenate([PP,cv(cp)+np.array([0,0,l/2])]); NN=np.concatenate([NN,np.concatenate([cv(cn),np.zeros((len(cn),1))],1)]); UU=np.concatenate([UU,np.zeros((len(cp),2))]); TT=np.concatenate([TT,ct+nb])
    CC=np.concatenate([np.zeros((nb,4)),np.concatenate([np.sqrt(cc[:,:3]),cc[:,3:]],1)])
    mesh('car_'+m,dict(cab=(CC*255+.5,'u1',1),normal=(NN*32767,'i2',1),position=(np.concatenate([PP,np.ones((len(PP),1))*0],1)/3*32767,'i2',1),uv=(UU*65535,'u2',1)),TT)
    J['mesh']['car_'+m]['g']=put(gt.reshape(-1),'u2')
    for s in'cn':
        o=f'assets/cars/{m}_{s}.webp'; i=f'build/cars/{m}_{s}.png'
        if not os.path.exists(o) or os.path.getmtime(o)<os.path.getmtime(i): Image.open(i).save(f'assets/cars/{m}_{s}.webp',quality=86 if s=='c' else 88,alpha_quality=90,exact=True,method=5)
def cars(f):
    from carsdf import Car
    n=f.shape[0]
    for m in sorted({c['m'] for c in L.cars}): car_mesh(m)
    PJ=json.load(open('build/plates.json')); A=[]
    zf={}
    for m in {c['m'] for c in L.cars}:
        c=Car(m,**SPECS[m]); g=lambda z,s:(lambda x:x[np.argmax(c.f(x,np.zeros_like(x)+.0,np.zeros_like(x)+z)<.004)])(np.linspace(0,1.2,600) if s<0 else np.linspace(c.L,c.L-1.2,600))
        a,b=c.plateF,c.plateR; F=[g(a-.05,-1),g(a+.05,-1)];Rr=[g(b-.05,1),g(b+.05,1)]; zf[m]=[c.L/2-min(F)+.012,a,math.atan2(F[1]-F[0],.10),c.L/2-max(Rr)-.012,b,math.atan2(Rr[1]-Rr[0],.10)]
    for c in L.cars:
        s=SPECS[c['m']]; x=int((c['x']-L.XW)/(L.XE-L.XW)*n);y=int((c['z']-L.ZN)/(L.ZS-L.ZN)*n); w=int(3.2/(L.XE-L.XW)*n); q=f[max(0,y-w):y+w,max(0,x-w):x+w].mean(-1); li=float(np.percentile(q,80)/np.percentile(f.mean(-1),80))
        A.append(dict(cb=CB[c['m']],m=c['m'],c=c['c'],x=c['x'],z=c['z'],h=c['h'],rim=c['rim'],rt=c['rt'],li=round(max(.55,min(1.2,li)),3),pl=[round(v,5) for v in PJ[c['plate']]],pf=[round(float(v),4) for v in zf[c['m']]],w=[s['rw'],s['L']/2-s['fo'],s['L']/2-s['fo']-s['wb'],s['W']/2-.16]))
    J['cars']=A
def wheels():
    for d in range(3):
        S=G.Soup(); K=[]
        def add(fn,k): a=len(S.P); fn(); K.extend([k]*sum(len(p) for p in S.P[a:]))
        W=.205
        add(lambda:G.lathe(S,[(.62,W*.42),(.70,W/2),(.93,W/2),(1.0,W*.36),(1.0,-W*.36),(.93,-W/2),(.7,-W/2)],(1,1,1),'plain',28),0)      # tyre (x=radius 1)
        add(lambda:G.lathe(S,[(.0,W*.02),(.58,W*.0),(.635,W*.34),(.65,W*.40)],(1,1,1),'plain',28),2)                         # barrel / lip
        add(lambda:G.lathe(S,[(.645,W*.36),(.655,W*.44),(.690,W*.47),(.70,W*.43)],(1,1,1),'plain',28),1)      # rim lip
        ns=[10,5,8][d]
        def spokes():
            for i in range(ns):
                for tw in((-.0,) if d!=1 else(-.17,.17)):
                    a=2*math.pi*i/ns; w0,w1=[(.040,.026),(.036,.024),(.050,.040)][d]; y0,y1=W*.24,W*.40; p0=np.array([math.cos(a),0,math.sin(a)]);p1=np.array([math.cos(a+tw),0,math.sin(a+tw)]);t=np.array([-math.sin(a),0,math.cos(a)])
                    A,B=p0*.10,p1*.665; up=np.array([0,1.,0]); top=[A-t*w0+up*y0,B-t*w1+up*y1,B+t*w1+up*y1,A+t*w0+up*y0]; bot=[q-up*W*.16 for q in top]
                    for q,nr in((top,up),([bot[0],bot[1],top[1],top[0]],-t),([top[3],top[2],bot[2],bot[3]],t)): S.add(q,nr,[(0,0)]*4,(1,1,1),[(0,1,2),(0,2,3)])
        add(spokes,1); add(lambda:G.lathe(S,[(0,W*.31),(.09,W*.31),(.135,W*.25),(.14,W*.0)],(1,1,1),'plain',14),1)
        P,N,U,C,T=S.out(); mesh(f'wheel{d}',dict(position=(P,'f4',0),normal=(np.concatenate([N,N[:,:1]*0],1)*127,'i2',0) if 0 else (N,'f4',0),k=(np.array(K,float)[:,None],'f4',0)),T)
if __name__=='__main__':
    f=lightmaps(); world(f); wheels(); cars(f)
    J.update(bounds=[L.XW,L.XE,L.ZN,L.ZS],colliders=[{k:(round(float(v),4) if not isinstance(v,str) else v) for k,v in c.items()} for c in L.colliders],lamps=[[m['x'],m['z'],m['g']] for m in L.lamps])
    try: J['cams']=json.load(open('build/photos/calib.json'))['cams']
    except Exception: J['cams']=json.load(open('assets/world.json')).get('cams',{})
    else: J['cams']={k:[L.fx(c[0]),c[1]*L.K,c[2]*L.K,*c[3:]] for k,c in J['cams'].items()}      # photo units -> measured scale
    J['bay']=dict(w=L.BAYW,d=L.BAYD,s=L.S,aisle=L.AISLE,slab=L.SLAB)
    open('assets/world.bin','wb').write(blob); json.dump(J,open('assets/world.json','w'),separators=(',',':'))
    tot=sum(os.path.getsize(os.path.join(a,b)) for a,_,c in os.walk('assets') for b in c); print('world.bin',len(blob)//1024,'KB; all assets',tot//1024,'KB; tris',{k:v['a']['index'][1]//3 for k,v in J['mesh'].items() if not k.startswith('car_')})
