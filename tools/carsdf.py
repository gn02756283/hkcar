"""Procedural car bodies: signed-distance sculpt -> mesh + orthographic texture charts.
Car space: x 0(nose)->L(tail), y lateral (0..W/2 modelled, mirrored), z up. Metres."""
import numpy as np

def spline(pts, n=10):
    p=np.array([q[:2] for q in pts],float); sharp=[len(q)>2 for q in pts]
    out=[]; N=len(p)
    for i in range(N-1):
        p0=p[i-1] if i>0 and not sharp[i] else p[i]; p1=p[i]; p2=p[i+1]
        p3=p[i+2] if i+2<N and not sharp[i+1] else p[i+1]
        t=np.linspace(0,1,n,endpoint=False)[:,None]
        d=np.linalg.norm(p2-p1)
        m1=(p2-p0)/(np.linalg.norm(p2-p1)+np.linalg.norm(p1-p0)+1e-9)*d
        m2=(p3-p1)/(np.linalg.norm(p3-p2)+np.linalg.norm(p2-p1)+1e-9)*d
        out.append((2*t**3-3*t**2+1)*p1+(t**3-2*t**2+t)*m1+(-2*t**3+3*t**2)*p2+(t**3-t**2)*m2)
    out.append(p[-1:]); return np.concatenate(out)

def poly_sdf(poly, X, Z):
    """signed distance to a closed polygon (negative inside)"""
    d=np.full(X.shape,1e9); s=np.zeros(X.shape,bool); n=len(poly)
    for i in range(n):
        a=poly[i]; b=poly[(i+1)%n]; e=b-a; L=e@e
        if L<1e-14: continue
        wx=X-a[0]; wz=Z-a[1]; t=np.clip((wx*e[0]+wz*e[1])/L,0,1)
        d=np.minimum(d,(wx-t*e[0])**2+(wz-t*e[1])**2)
        c=((a[1]<=Z)&(b[1]>Z))|((b[1]<=Z)&(a[1]>Z))
        if e[1]!=0: s^=c&(X<a[0]+(Z-a[1])/e[1]*e[0])
    d=np.sqrt(d); return np.where(s,-d,d)

def smax(a,b,r):
    h=np.maximum(r-np.abs(a-b),0)/r; return np.maximum(a,b)+h*h*r*.25
def smin(a,b,r): return -smax(-a,-b,r)
def sstep(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)

class Grid2:
    def __init__(s,poly,x0,x1,z0,z1,h=.008):
        s.x0,s.z0,s.h=x0,z0,h
        xs=np.arange(x0,x1+h,h); zs=np.arange(z0,z1+h,h)
        X,Z=np.meshgrid(xs,zs,indexing='ij'); s.g=poly_sdf(poly,X,Z).astype(np.float32)
    def __call__(s,x,z):
        a=np.clip((x-s.x0)/s.h,0,s.g.shape[0]-1.001); b=np.clip((z-s.z0)/s.h,0,s.g.shape[1]-1.001)
        i=a.astype(int); j=b.astype(int); a=a-i; b=b-j; g=s.g
        return (g[i,j]*(1-a)+g[i+1,j]*a)*(1-b)+(g[i,j+1]*(1-a)+g[i+1,j+1]*a)*b

class Car:
    D=dict(gc=.17, bowf=.20, bowr=.12, th=.30, ghw=.93, rs=.12, rg=.10, bulge=.05, crease=.72, creaseH=.012,
           clad=0, rails=False, arch=.045, flare=.012, bpow=2.6)
    def __init__(s,name,**k):
        s.name=name; s.p={**s.D,**k}
        for a,b in s.p.items(): setattr(s,a,b)
        s.xf=s.fo; s.xr=s.fo+s.wb
        top=spline(s.low); s.top=top
        low=np.vstack([top,[top[-1][0]-.12,s.gc+.02],[s.xr,s.gc-.0],[s.xf,s.gc],[top[0][0]+.12,s.gc+.02]])
        s.g1=Grid2(low,-.35,s.L+.35,-.1,s.H+.25)
        gh=spline(s.gh); s.ghp=gh
        s.g2=Grid2(np.vstack([gh,[gh[-1][0],gh[-1][1]-.25],[gh[0][0],gh[0][1]-.25]]),-.35,s.L+.35,-.1,s.H+.25)
        # belt height lookup (upper outline of lower body)
        xs=np.linspace(0,s.L,400); o=np.argsort(top[:,0]); s.bx=xs; s.bz=np.interp(xs,top[o,0],top[o,1])
    def belt(s,x): return np.interp(x,s.bx,s.bz)
    def warp(s,x,y):
        w=s.W/2; t=np.clip(np.abs(y)/w,0,1.2)**s.bpow
        f=sstep(1.35,0,x)*s.bowf*t; r=sstep(s.L-1.1,s.L,x)*s.bowr*t
        return x-f+r
    def halfw(s,x):
        """plan-view half width: slight taper to both ends"""
        w=s.W/2; u=(x-s.L*.5)/(s.L*.5)
        return w*(1-.055*np.abs(u)**3)
    def terms(s,x,y,z):
        y=np.abs(y); xw=s.warp(x,y)
        a1=s.g1(xw,z)
        zm=s.crease
        inset=s.bulge*np.where(z>zm,((z-zm)/.45)**2,((zm-z)/.55)**2*.9)
        inset=inset+s.creaseH*(1-sstep(-.012,.03,z-(zm+.03*(x-s.L*.5)/s.L)))
        sill=.018*(1-sstep(.0,.05,np.abs(z-(s.gc+.17))))
        w=s.halfw(x)
        b1=(y-w+inset+sill)*.97
        a2=s.g2(xw,z)
        bz=s.belt(x)
        gw=w*s.ghw
        b2=(y-gw+s.th*np.maximum(z-bz,-.2)+.0*x)*.955
        return y,a1,b1,a2,b2
    def f(s,x,y,z):
        y,a1,b1,a2,b2=s.terms(x,y,z)
        d=smin(smax(a1,b1,s.rs*2),smax(a2,b2,s.rg*2),.06)
        w=s.halfw(x)
        for cx in(s.xf,s.xr):
            r=np.hypot(x-cx,z-s.rw)
            # flare lip
            lip=np.maximum(np.abs(r-(s.rw+s.arch+.02))-.03, np.abs(y-(w-.06))-.06-s.flare)
            d=smin(d,np.maximum(lip,-(z-s.gc-.13)),.03)
            cut=np.maximum(r-(s.rw+s.arch),(w-.30)-y); d=np.maximum(d,-cut)
        for rec in s.p.get('recess',[]):     # (end, s0,s1,z0,z1,depth,round)
            e,s0,s1,z0,z1,dep,rr=rec
            q=s.scoord(x,y,e); qx=np.abs(q-(s0+s1)/2)-(s1-s0)/2+rr; qz=np.abs(z-(z0+z1)/2)-(z1-z0)/2+rr
            m=np.hypot(np.maximum(qx,0),np.maximum(qz,0))+np.minimum(np.maximum(qx,qz),0)-rr
            d=d+dep*(1-sstep(-.018,.006,m))*(1-sstep(.6,.75,x if e=='f' else s.L-x))
        if 'mirror' in s.p:
            mx,mz=s.mirror; my=s.halfw(mx)*s.ghw+.13
            e=(np.sqrt(((x-mx)/.085)**2+((y-my)/.125)**2+((z-mz)/.08)**2)-1)*.08
            arm=np.maximum(np.maximum(np.abs(x-mx-.02)-.03,np.abs(z-mz+.05)-.015),np.abs(y-my+.10)-.12)
            d=np.minimum(d,np.minimum(e,arm))
        if s.p.get('lip'):
            lx,lz,ll,lw=s.lip
            e=np.maximum(np.maximum(np.abs(z-lz-.10*(x-lx))-.014,np.abs(x-lx)-ll),y-lw); d=smin(d,e-.006,.03)
        return d
    def scoord(s,x,y,e):
        y=np.abs(y)
        return y+np.maximum((x if e=='f' else s.L-x)-.12,0)*.85
    def normal(s,x,y,z,h=.004):
        g=np.stack([s.f(x+h,y,z)-s.f(x-h,y,z),s.f(x,y+h,z)-s.f(x,y-h,z),s.f(x,y,z+h)-s.f(x,y,z-h)],-1)
        return g/np.maximum(np.linalg.norm(g,axis=-1,keepdims=True),1e-9)

def field_slice(a):
    name,x,Y,Z=a; from fitcar import make; from carspecs import SPECS; return make(name,SPECS[name]).f(np.full(Y.shape,x),Y,Z).astype(np.float32)
def surface_nets(car,h=.02,pool=None):
    xs=np.arange(-.12,car.L+.14,h); ys=np.arange(-car.W/2-.34,car.W/2+.34+h,h); ys=ys-ys[np.argmin(np.abs(ys))]+h/2
    zs=np.arange(.02,car.H+.12,h)
    V=np.empty((len(xs),len(ys),len(zs)),np.float32)
    Y,Z=np.meshgrid(ys,zs,indexing='ij')
    if pool:
        for i,v in enumerate(pool.imap(field_slice,[(car.name,x,Y,Z) for x in xs],4)): V[i]=v
    else:
        for i,x in enumerate(xs): V[i]=car.f(np.full(Y.shape,x),Y,Z)
    ins=V<0; nx,ny,nz=V.shape
    S=np.zeros((nx-1,ny-1,nz-1),int)
    for a in(0,1):
        for b in(0,1):
            for c in(0,1): S+=ins[a:nx-1+a,b:ny-1+b,c:nz-1+c]
    act=(S>0)&(S<8); idx=-np.ones(S.shape,int); idx[act]=np.arange(act.sum())
    I,J,K=np.nonzero(act); P=np.stack([xs[I]+h/2,ys[J]+h/2,zs[K]+h/2],-1)
    for _ in range(6):
        v=car.f(P[:,0],P[:,1],P[:,2]); n=car.normal(P[:,0],P[:,1],P[:,2],.006); P-=n*np.clip(v,-h,h)[:,None]*.9
        c=np.stack([xs[I]+h/2,ys[J]+h/2,zs[K]+h/2],-1); P=np.clip(P,c-h*.75,c+h*.75)
    F=[]
    def quads(ax):
        a=ins.take(range(0,V.shape[ax]-1),ax); b=ins.take(range(1,V.shape[ax]),ax); A,B,C=np.nonzero(a!=b); s=a[A,B,C]
        o=[A,B,C]; u,v=[(1,2),(2,0),(0,1)][ax]
        ok=np.ones(len(A),bool)
        for t in(u,v): ok&=(o[t]>0)&(o[t]<V.shape[t]-1)
        for t in range(3): ok&=o[t]<S.shape[t]
        o=[q[ok] for q in o]; s=s[ok]
        def g(du,dv):
            q=[t.copy() for t in o]; q[u]-=du; q[v]-=dv; return idx[q[0],q[1],q[2]]
        Q=np.stack([g(1,1),g(0,1),g(0,0),g(1,0)],-1); Q[~s]=Q[~s][:,::-1]; F.append(Q)
    for ax in range(3): quads(ax)
    F=np.concatenate(F); F=F[(F>=0).all(1)]
    return P,F
