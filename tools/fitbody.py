"""Clean mesh of the player's car (Honda Jazz RS GK5).
A smooth base surface is meshed, then cut exactly along every outline (windows, lamps, grille, shut lines ...), so edges are real geometry
instead of texture pixels.  Relief (raised lamps, recessed grille, panel gaps) moves the surface along its normal with crisp bevels, and
normals are computed from the formulas, so reflections stay smooth.  Car space: x 0 nose -> L tail, y lateral, z up, metres."""
import sys,os,numpy as np
sys.path.insert(0,os.path.dirname(__file__))
from carsdf import Car,poly_sdf,spline,smax,smin,sstep,surface_nets
from carspecs import SPECS
import fitcar as O
from fitcar import rpoly,CREASE,LOWER,DLO,ROOFX,ROOFZ
class Smooth:
    """distance to an outline on a grid, read back with a cubic B-spline (smooth value and slope)"""
    def __init__(s,poly,x0,x1,z0,z1,h):
        s.x0,s.z0,s.h=x0,z0,h; X,Z=np.meshgrid(np.arange(x0,x1+h,h),np.arange(z0,z1+h,h),indexing='ij'); s.g=poly_sdf(poly,X,Z)
    def __call__(s,x,z):
        n,m=s.g.shape; a=np.clip((x-s.x0)/s.h,1,n-2.001); b=np.clip((z-s.z0)/s.h,1,m-2.001); i=a.astype(int); j=b.astype(int); a=a-i; b=b-j
        def w(t): t2=t*t; t3=t2*t; return (1-3*t+3*t2-t3)/6,(3*t3-6*t2+4)/6,(-3*t3+3*t2+3*t+1)/6,t3/6
        A,B=w(a),w(b); o=0; g=s.g.ravel(); k=(i-1)*m+j-1
        for p in range(4): o=o+A[p]*(B[0]*g.take(k)+B[1]*g.take(k+1)+B[2]*g.take(k+2)+B[3]*g.take(k+3)); k=k+m
        return o
def outline(p,n=24): return rpoly(p,n)
class Lin:
    """smooth curve through points, as a function of the first coordinate"""
    def __init__(s,*p): q=spline(p,60); o=np.argsort(q[:,0]); s.x,s.y=q[o,0],q[o,1]
    def __call__(s,x): return np.interp(x,s.x,s.y)
D1=Lin((.10,1.150),(.262,1.200),(.30,1.180),(.50,1.150),(.80,1.150),(.975,1.165),(1.1,1.18)); D2=Lin((.10,2.150),(.262,2.150),(.50,2.165),(.80,2.175),(1.03,2.165),(1.2,2.155)); D3=Lin((.10,2.77),(.262,2.785),(.34,2.805),(.50,2.900),(.72,3.020),(.90,3.050),(1.07,3.035),(1.2,3.02))
BON=Lin((.0,.40),(.10,.505),(.20,.578),(.45,.668),(.80,.716),(1.0,.735),(1.2,.75))
TG=[(-.30,.590,1),(.36,.592),(.50,.618),(.585,.680),(.628,.780),(.634,.90),(.634,1.3,1),(-.30,1.3,1)]
GR=[(-.18,.532,1),(.235,.532),(.30,.553),(.425,.650,1),(.452,.690,1),(.418,.82,1),(-.18,.82,1)]
WT=lambda s:.733+.034*np.clip(s/.425,0,1)**1.9       # top and bottom edge of the chrome wing
WB=lambda s:.686+.056*np.clip(s/.425,0,1)**1.6
LAMP=[(.655,.668,1),(.90,.712),(1.02,.775),(1.215,.955,1),(1.19,.985,1),(.90,1.030),(.80,1.052),(.752,1.16),(.728,1.375,1),(.612,1.375,1),(.615,1.20),(.606,1.10),(.600,1.046,1),(.655,1.040,1)]          # whole tail lamp, body and tailgate part together
def rot(x,z,c,a): u,v=x-c[0],z-c[1]; return u*np.cos(a)+v*np.sin(a),-u*np.sin(a)+v*np.cos(a)
class Body(Car):
    def __init__(s,left=False,**k):
        super().__init__('fit',**k); s.left=left
        low=spline(s.low,60); s.g1=Smooth(np.vstack([low,[low[-1][0]-.12,s.gc+.02],[s.xr,s.gc],[s.xf,s.gc],[low[0][0]+.12,s.gc+.02]]),-.4,s.L+.4,-.1,s.H+.25,.012)
        gh=spline(s.gh,60); s.ghp=gh; s.g2=Smooth(np.vstack([gh,[gh[-1][0],gh[-1][1]-.25],[gh[0][0],gh[0][1]-.25]]),-.4,s.L+.4,-.1,s.H+.25,.012)
        s.bx=np.linspace(0,s.L,2000); o=np.argsort(low[:,0]); s.bz=np.interp(s.bx,low[o,0],low[o,1]); w=41; s.bz=np.convolve(np.pad(s.bz,w//2,'edge'),np.ones(w)/w,'valid')
        q=dict(gr=GR,hl=O.HL,fog=O.FOG,chin=O.CHIN,lamp=LAMP,tl=O.TL,ti=O.TI,rg=[(-.18,1.040,1),(.655,1.040,1),(.655,1.375,1),(.600,1.385,1),(-.18,1.395,1)],cl=O.CL,pk=O.PK,diff=O.DIFF,tg=TG)
        for n,p in q.items(): setattr(s,n+'_',Smooth(outline(p),-.35,1.7,0,1.65,.004))
        s.dlo=Smooth(outline([tuple(p) for p in DLO[:-1]],24),.75,3.75,.75,1.65,.005)
    belt=lambda s,x:np.interp(x,s.bx,s.bz)
    # ---------------------------------------------------------------- base surface: only large, smooth shapes
    def faces(s,x,y,z):
        y=np.abs(y); xw=s.warp(x,y); a1=s.g1(xw,z); w=s.halfw(x); mid=sstep(.62,1.05,x)*(1-sstep(3.35,3.75,x)); zc=CREASE(x); zl=LOWER(x)
        up=np.maximum(z-zc,0); dn=np.maximum(zc-z,0)
        inset=.050*np.minimum(up/.30,1.6)**1.7+.012*mid*sstep(-.004,.034,z-zc)
        t=np.clip((zc-z)/np.maximum(zc-zl,.05),0,1); inset=inset+mid*.015*np.sin(np.pi*t)
        lo=np.maximum(zl-z,0); inset=inset+mid*(.050*np.minimum(lo/.30,1.5)**1.35)+(1-mid)*.040*np.minimum(dn/.62,1.2)**2
        b1=(y-w+inset)*.95; a2=s.g2(xw,z); return y,a1,b1,a2,s.b2of(x,y,z)
    def b2of(s,x,y,z): bz=s.belt(x); return (y-s.halfw(x)*s.ghw+s.th*np.maximum(z-bz,-.2)+.10*np.maximum(z-1.30,0)**1.2+.055*sstep(2.5,3.9,x)*np.clip((z-1.03)/.42,0,1.2))*.955
    def f(s,x,y,z):
        x,y,z=np.broadcast_arrays(np.asarray(x,float),np.asarray(y,float),np.asarray(z,float)); y,a1,b1,a2,b2=s.faces(x,y,z); w=s.halfw(x)
        d=smin(smax(a1,b1,s.rs*2),smax(a2,b2,s.rg*2),.045); fr=1-sstep(1.0,1.35,x); rr=sstep(2.9,3.3,x); sf,sr=s.scoord(x,y,'f'),s.scoord(x,y,'r')
        d=d-(.024+.010*sstep(.55,.90,np.abs(x-2.11)))*sstep(.296,.228,z)*sstep(.955,.880,np.abs(x-2.11))*sstep(w-.22,w-.12,y)          # skirts along the sills, a little prouder beside the wheels
        for cx in(s.xf,s.xr): r=np.hypot(x-cx,z-s.rw); d=d-.009*np.exp(-((r-(s.rw+s.arch))/.045)**2)*sstep(w-.20,w-.08,y)*sstep(.16,.28,z)           # arches swell slightly
        d=d+fr*.011*np.exp(-((y-.47-.12*(1-x))/.040)**2)*sstep(.10,.35,x)*(1-sstep(.75,.95,x))*sstep(.68,.74,z)                                        # bonnet flutes
        d=d-fr*.013*np.exp(-((z-(.50+.055*np.clip((sf-.25)/.7,0,1)))/.024)**2)*sstep(.15,.75,sf)*(1-sstep(.45,.62,x))                                    # bumper crease over the fog pocket
        d=d-rr*.020*sstep(.660,.600,z)*sstep(.34,.60,z)*sstep(3.60,3.85,x)                                                                         # rear bumper shelf
        return d
    # ---------------------------------------------------------------- outlines (negative inside)
    NAMES='under arF arR dlo pane ws wsg cowl rs rsg gr wing lip hl fog ring lens chin split tl gb pk diff red cup0 cup1'.split()
    BOX=dict(dlo=(.95,3.5,.93,9),pane=(.95,3.5,.93,9),ws=(.80,1.85,.95,9),wsg=(.80,1.85,.95,9),cowl=(0,1.2,.90,9),rs=(3.45,9,.98,9),rsg=(3.45,9,.98,9),gr=(-1,.75,.4,.80),wing=(-1,.75,.4,.80),lip=(-1,.75,.4,.80),hl=(-1,1.25,.6,.96),
        fog=(-1,1.25,0,.55),ring=(-1,1.25,0,.5),lens=(-1,1.25,0,.5),chin=(-1,1.25,0,.45),split=(-1,1.25,0,9),tl=(2.95,9,.6,9),gb=(2.95,9,.85,1.15),pk=(2.95,9,0,.6),diff=(2.95,9,0,.5),red=(2.95,9,0,.5),cup0=(1.8,2.2,.75,1.0),cup1=(2.65,3.05,.80,1.03))
    def cut(s,n,x,y,z):
        """signed distance to one outline on the surface (negative inside); 1 where it does not apply"""
        o=np.ones(np.shape(x)); b=s.BOX.get(n,(-9,9,-9,9)); m=(x>b[0])&(x<b[1])&(z>b[2])&(z<b[3])
        if n[:2]=='ar': m=m&(np.abs(y)>.45)
        if n in('dlo','pane','cup0','cup1'): m=m&(np.abs(y)>.45)
        if m.any(): o[m]=s._cut(n,x[m],np.abs(y[m]),z[m])
        return o
    def _cut(s,n,x,y,z):
        if n=='under': return z-.150
        if n[:2]=='ar': return np.maximum(np.hypot(x-(s.xf if n=='arF' else s.xr),z-s.rw)-(s.rw+s.arch),(s.halfw(x)-.32-y))
        if n in('dlo','pane'):
            _,_,_,a2,b2=s.faces(x,y,z); d=np.maximum(s.dlo(x,z),(a2-b2)*.7+.006)
            if n=='dlo': return d
            g=d+.020
            for p in(np.abs(x-np.interp(z,[.98,1.30],[1.360,1.420]))-.026,np.abs(x-np.interp(z,[1.03,1.45],[2.160,2.125]))-.050,np.abs(x-np.interp(z,[1.06,1.44],[3.030,2.945]))-.038): g=smax(g,-p,.030)
            return g
        if n in('ws','wsg'):
            _,_,_,a2,b2=s.faces(x,y,z); w=s.halfw(x); hz=w*s.ghw-s.th*np.maximum(z-s.belt(x),0); c=smax(y-(hz-.062),x-1.720+.06*(y/w)**2,.10); c=smax(c,.965+.120*(y/w)**2-x,.05); c=np.maximum(c,(b2-a2)*.7-.02); return c if n=='ws' else np.maximum(c+.022,-(np.hypot(y/.075,(x-1.66)/.13)-1)*.07)
        if n=='cowl': w=s.halfw(x); xc=.965+.120*(y/w)**2; return smax(smax(xc-.120+.045*(y/w)**4-x,y-.648,.05),x-xc-.05,.01)
        if n[:3]=='cup': hx,h=s.handles[int(n[3])]; return (np.hypot((x-hx+.010)/.070,(z-h+.004)/.034)-1)*.034
        if n in('gr','wing','lip','hl','fog','ring','lens','chin','split'):
            sf=s.scoord(x,y,'f')
            if n=='gr': return np.maximum(s.gr_(sf,z),z-WT(sf)-.0045)
            if n=='wing': zt,zb=WT(sf),WB(sf); return np.maximum(np.abs(z-(zt+zb)/2)-(zt-zb)/2,sf-.418)
            if n=='lip': return np.maximum(np.abs(s.gr_(sf,z)+.013)-.0050,np.maximum(z-.655,.20-sf))
            if n=='hl': return s.hl_(sf,z)
            if n=='fog': return s.fog_(sf,z)
            if n=='chin': return np.maximum(s.chin_(sf,z),.150-z)
            if n=='split': return np.maximum(z-.172,sf-1.02)
            r=np.hypot((sf-.865)/1.45,z-.350); return np.abs(r-.040)-.0065 if n=='ring' else r-.034
        sr=s.scoord(x,y,'r')
        if n=='rs': return s.rg_(sr,z)
        if n=='rsg': return smax(np.maximum(1.070-z,z-1.385),sr-np.interp(z,[1.04,1.20,1.375],[.560,.592,.575]),.09)
        if n=='tl': return s.lamp_(sr,z)
        if n=='gb': return np.maximum(np.abs(z-(1.010-.012*np.clip(sr/.6,0,1)))-.021-.018*np.exp(-(sr/.11)**2),sr-.640)
        if n=='pk': return np.maximum(s.pk_(sr,z),z-.365-.10*(sr-.70))
        c=np.maximum(s.diff_(sr,z),.150-z); return c if n=='diff' else np.maximum(np.abs(c+.010)-.0034,.165-z)
    def mid(s,n,x,y,z):
        """centre line of a narrow band"""
        y=np.abs(y); sf,sr=s.scoord(x,y,'f'),s.scoord(x,y,'r'); d=dict(lip=lambda:s.gr_(sf,z)+.013,ring=lambda:np.hypot((sf-.865)/1.45,z-.350)-.040,red=lambda:np.maximum(s.diff_(sr,z),.150-z)+.010,wing=lambda:z-(WT(sf)+WB(sf))/2,gb=lambda:z-(1.010-.012*np.clip(sr/.6,0,1)))[n](); return d
    def cuts(s,x,y,z): return {n:s.cut(n,x,y,z) for n in s.NAMES}
    LINES=dict(d1=(1.0,1.3,.268,1.10,.5),d2=(2.0,2.3,.268,1.10,.5),d3=(2.7,3.15,.268,1.10,.5),sill=(1.0,3.0,.2,.34,.5),bon=(.08,1.02,.72,9,0),bump=(.40,.72,.5,.9,.5),tg=(3.4,9,.5,.995,0),qb=(3.5,3.95,.5,.8,.5),fuel=(3.2,3.5,.7,1.0,.5))
    def line(s,n,x,y,z):
        """panel gap: signed distance to the line, and where it runs"""
        d=np.ones(np.shape(x)); k=np.zeros(np.shape(x),bool)
        if n=='fuel' and not s.left: return d,k
        a,b,c,e,w=s.LINES[n]; m=(x>a)&(x<b)&(z>c)&(z<e)&(np.abs(y)>=w)
        if m.any(): d[m],k[m]=s._line(n,x[m],np.abs(y[m]),z[m])
        return d,k
    def _line(s,n,x,y,z):
        r=lambda cx:np.hypot(x-cx,z-s.rw)>s.rw+s.arch+.002; al=np.ones(len(x),bool)
        if n in('d1','d2','d3'): L=dict(d1=D1,d2=D2,d3=D3)[n]; e=.01; return (x-L(z))/np.sqrt(1+((L(z+e)-L(z-e))/(2*e))**2),(s.dlo(x,z)>.004)&r(s.xr)
        if n=='sill': return z-.268,(x>D1(.268))&(x<D3(.268))
        if n=='fuel': return np.hypot(x-3.345,z-.865)-.078,al
        if n=='bon': sf=s.scoord(x,y,'f'); return (y-BON(x))*.93,(s.hl_(sf,z)>.001)&(s._cut('gr',x,y,z)>.001)&(s._cut('cowl',x,y,z)>.003)
        if n=='bump': sf=s.scoord(x,y,'f'); u,v=rot(x,z,(.475,.745),np.arctan2(.545-.745,.600-.475)); return v,(u>-.06)&(s.hl_(sf,z)>.001)&r(s.xf)
        sr=s.scoord(x,y,'r')
        if n=='tg': return s.tg_(sr,z),s.lamp_(sr,z)>.001
        u,v=rot(x,z,(3.80,.700),np.arctan2(.555-.700,3.655-3.80)); return v,(u>-.08)&(s.lamp_(sr,z)>.001)&r(s.xr)&(sr>.85)
    def lines(s,x,y,z): return {n:s.line(n,x,y,z) for n in s.LINES}
    GAP=.0027
    def relief(s,x,y,z): return s.soft(x,y,z)+s.crisp(x,y,z)
    def soft(s,x,y,z):
        """rounded recesses"""
        t=lambda n,w:sstep(0,1,np.clip(-s.cut(n,x,y,z)/w,0,1)); h=-.028*t('fog',.026)-.030*t('chin',.028)-.024*t('pk',.024)-.024*t('diff',.026)
        sr=s.scoord(x,y,'r'); rp=smax(np.abs(z-.835)-.088,sr-.330-.25*np.maximum(z-.80,0),.03); h=h-(x>3.4)*.018*(1-sstep(-.040,.006,rp))
        for i in range(len(s.handles)): h=h-.016*(1-sstep(-.030,.002,s.cut(f'cup{i}',x,y,z)))
        return h
    def crisp(s,x,y,z):
        """height with bevelled edges"""
        t=lambda n,w:np.clip(-s.cut(n,x,y,z)/w,0,1); rnd=lambda t:np.sin(np.pi/2*t)
        w=t('wing',.020); h=-.014*t('gr',.007)*(w<=0); h=np.where(w>0,-.014+.022*rnd(w),h)+.005*rnd(t('lip',.005))*(w<=0)
        h=h+.006*rnd(t('hl',.008))+.012*rnd(t('ring',.0065))+.012*rnd(t('tl',.014))+.018*rnd(t('gb',.018))-.004*t('pane',.004)
        for d,m in s.lines(x,y,z).values(): h=h-.0045*np.clip((.0047-np.abs(d))/(.0047-s.GAP),0,1)*m
        return h
    def base_normal(s,Q,h=.003): return s.normal(Q[:,0],Q[:,1],Q[:,2],h)
    def put(s,Q,it=6):
        """project onto the base surface"""
        Q=Q.copy()
        for k in range(it):
            if k in(0,2): n=s.base_normal(Q)
            v=s.f(Q[:,0],Q[:,1],Q[:,2]); Q-=n*np.clip(v,-.02,.02)[:,None]*.95
        return Q
# -------------------------------------------------------------------- mesh cutting
def edges(T):
    E=np.sort(np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]]),1); u,inv=np.unique(E,axis=0,return_inverse=True); return u,inv.reshape(3,-1).T
def subdivide(T,te,mid,tags):
    """split marked edges (mid[e] = new vertex or -1); every triangle keeps its tags"""
    m=mid[te]; k=(m>=0).sum(1); out=[T[k==0]]; tg=[tags[k==0]]
    for r in range(3):
        a,b,c=T[:,r],T[:,(r+1)%3],T[:,(r+2)%3]; p,q,s=m[:,r],m[:,(r+1)%3],m[:,(r+2)%3]
        i=(k==1)&(p>=0); out+=[np.stack([a[i],p[i],c[i]],1),np.stack([p[i],b[i],c[i]],1)]; tg+=[tags[i]]*2
        i=(k==2)&(s<0); out+=[np.stack([p[i],b[i],q[i]],1),np.stack([a[i],p[i],q[i]],1),np.stack([a[i],q[i],c[i]],1)]; tg+=[tags[i]]*3
    i=k==3; out+=[np.stack([T[i,0],m[i,0],m[i,2]],1),np.stack([m[i,0],T[i,1],m[i,1]],1),np.stack([m[i,2],m[i,1],T[i,2]],1),m[i]]; tg+=[tags[i]]*4
    return np.concatenate(out),np.concatenate(tg)
class Mesh:
    def __init__(s,surf,Q,T): s.S=surf; s.Q=Q; s.T=T; s.tag=np.zeros((len(T),0),bool); s.names=[]; s.lock=np.zeros(len(Q),bool)
    def add(s,P): n=len(s.Q); s.Q=np.concatenate([s.Q,P]); s.lock=np.concatenate([s.lock,np.zeros(len(P),bool)]); return np.arange(n,len(s.Q))
    fine=.028
    def refine(s,size,rounds=8):
        """halve edges longer than the wanted size at their middle"""
        for _ in range(rounds):
            E,te=edges(s.T); a,b=s.Q[E[:,0]],s.Q[E[:,1]]; L=np.linalg.norm(a-b,axis=1); i=np.nonzero(L>.009)[0]; i=i[L[i]>size(a[i],b[i],(a[i]+b[i])/2)]
            log('  split',len(i),len(s.T))
            if not len(i): break
            lng=np.zeros(len(E),bool); lng[i]=True; far=L[te].argmax(1); big=te[np.arange(len(te)),far]; need=lng[te].any(1); lng[big[need]]=True        # always split the longest side too: keeps triangles well shaped
            i=np.nonzero(lng)[0]; mid=np.full(len(E),-1); P=s.S.put((s.Q[E[i,0]]+s.Q[E[i,1]])/2); z=(np.abs(s.Q[E[i,0],1])<1e-7)&(np.abs(s.Q[E[i,1],1])<1e-7); P[z,1]=0; mid[i]=s.add(P); s.T,s.tag=subdivide(s.T,te,mid,s.tag)
    def cut(s,fn,name=None,snap=.18,where=None,tol=2.5e-4,lock=True):
        """split triangles along fn=0; name: remember which side is inside.  where: only cut at points that satisfy it"""
        v=fn(s.Q); v[np.abs(v)<1e-6]=0
        def near_line(): w=v[s.T]; k=((w.min(1)<=0)&(w.max(1)>=0)&(np.abs(w).min(1)<.9)); rest=(s.T[~k],s.tag[~k]); s.T,s.tag=s.T[k],s.tag[k]; return rest
        rest=near_line()
        for step in(0,1):
            E,te=edges(s.T); va,vb=v[E[:,0]],v[E[:,1]]; i=np.nonzero((va*vb<0)&(np.abs(va)<.9)&(np.abs(vb)<.9))[0]
            if where is not None and len(i): i=i[where(s.Q[E[i,0]])|where(s.Q[E[i,1]])]
            if not len(i): break
            a,b=s.Q[E[i,0]],s.Q[E[i,1]]; lo,hi=np.zeros(len(i)),np.ones(len(i)); fa=va[i]; t=va[i]/(va[i]-vb[i])
            for _ in range(14):
                p=a+(b-a)*t[:,None]; q=fn(p); m=q*fa>0; lo=np.where(m,t,lo); hi=np.where(m,hi,t); t=(lo+hi)/2
            p=s.S.put(a+(b-a)*t[:,None],4)
            if step==0:                                            # move a near vertex onto the line instead of leaving a sliver
                near=np.where(t<.5,E[i,0],E[i,1]); d=np.minimum(t,1-t); ok=(d<snap)&~s.lock[near]; o=np.argsort(-d[ok]); old=s.Q.copy(); ov=v.copy(); s.Q[near[ok][o]]=p[ok][o]; v[near[ok]]=0; nt=lambda Q:np.cross(Q[s.T[:,1]]-Q[s.T[:,0]],Q[s.T[:,2]]-Q[s.T[:,0]])
                for _ in range(6):                                 # undo moves that would fold a triangle over
                    g0,g1=nt(old),nt(s.Q); bad=((g0*g1).sum(1)<.12*(g0*g0).sum(1))&(s.Q[s.T]!=old[s.T]).any((1,2)); 
                    if not bad.any(): break
                    b_=np.unique(s.T[bad]); s.Q[b_]=old[b_]; v[b_]=ov[b_]
                continue
            mid=np.full(len(E),-1); z=(np.abs(a[:,1])<1e-7)&(np.abs(b[:,1])<1e-7); p[z,1]=0; mid[i]=s.add(p); v=np.concatenate([v,np.zeros(len(p))]); s.T,s.tag=subdivide(s.T,te,mid,s.tag)
        for _ in range(3):                                          # follow tight curves: add points where the straight edge leaves the outline
            E,te=edges(s.T); all0=np.zeros(len(E),bool); all0[te[(v[s.T]==0).all(1)].ravel()]=True; i=np.nonzero((v[E[:,0]]==0)&(v[E[:,1]]==0)&~all0)[0]; a,b=s.Q[E[i,0]],s.Q[E[i,1]]; p=(a+b)/2; e=np.abs(fn(p)); L=np.linalg.norm(a-b,axis=1); k=(e>tol)&(e<.25*L)&(L>.0025)
            if where is not None: k&=where(p)
            i,p=i[k],p[k]
            if not len(i): break
            for _ in range(3):
                h=1e-4; g=np.stack([fn(p+d)-fn(p-d) for d in np.eye(3)*h],-1)/(2*h); n=s.S.base_normal(p); g-=n*(g*n).sum(1,keepdims=True); p=s.S.put(p-g*(np.clip(fn(p),-.01,.01)/np.maximum((g*g).sum(1),.05))[:,None],2)
            mid=np.full(len(E),-1); mid[i]=s.add(p); v=np.concatenate([v,np.zeros(len(p))]); s.T,s.tag=subdivide(s.T,te,mid,s.tag)
        s.T=np.concatenate([rest[0],s.T]); s.tag=np.concatenate([rest[1],s.tag]); s.lock|=(v==0)&lock
        if name: s.names.append(name); s.tag=np.concatenate([s.tag,(v[s.T].sum(1)<0)[:,None]],1)
        return v
    def side(s,n): return s.tag[:,s.names.index(n)]
    def drop(s,m): s.T=s.T[~m]; s.tag=s.tag[~m]
def body(left=False):
    """the outline grids take a few seconds: keep them on disk, keyed by the source"""
    import hashlib,pickle
    d=os.path.dirname(__file__); key=hashlib.md5((open(f'{d}/fitcar.py',encoding='utf8').read()+open(f'{d}/fitbody.py',encoding='utf8').read().split('# ---------------------------------------------------------------- base surface')[0]+repr(SPECS['fit'])).encode()).hexdigest()[:12]; fn=f'build/cars/_body_{key}.pkl'
    if os.path.exists(fn): g=pickle.load(open(fn,'rb'))
    else: g=Body(**SPECS['fit']).__dict__; pickle.dump(g,open(fn,'wb'))
    B=Body.__new__(Body); B.__dict__.update(g); B.left=left; return B
def log(*a):
    import time; print(f'{time.perf_counter()-log.t:6.1f}s',*a,flush=True)
import time as _t; log.t=_t.perf_counter()
MID=('lip','ring','red','wing','gb')
def shell(B):
    """triangle mesh of one half (y>=0) with a tag per outline"""
    P,F=surface_nets(B,.044); T=np.concatenate([F[:,[0,1,2]],F[:,[0,2,3]]]); P=B.put(P,8)
    log('nets',len(P))
    # even out the triangles along the surface
    E,_=edges(T); 
    for _ in range(6):
        a=np.zeros_like(P); n=np.zeros(len(P))
        for i,j in((0,1),(1,0)): np.add.at(a,E[:,i],P[E[:,j]]); np.add.at(n,E[:,i],1)
        d=a/n[:,None]-P; nn=B.base_normal(P); d-=nn*(d*nn).sum(1,keepdims=True); P=B.put(P+d*.6,3)
    g=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); T=T if (g*B.base_normal(P[T].mean(1))).sum()>0 else T[:,::-1]
    M=Mesh(B,P,T); M.cut(lambda q:-q[:,1],'mid',.35); M.drop(~M.side('mid')); M.Q[np.abs(M.Q[:,1])<1e-6,1]=0
    log('even'); C=lambda q:B.cuts(q[:,0],q[:,1],q[:,2])
    SZ=dict(ring=.007,lens=.008,lip=.012,fog=.010,pk=.011,hl=.017,wing=.015,gr=.017,gb=.016,cup0=.008,cup1=.008,red=.013,tl=.018,pane=.020,cowl=.018,ws=.018,wsg=.018,rsg=.018,cup=.01)
    def feat(q):
        c=C(q); d=np.min([np.abs(v)+(SZ.get(k,M.fine)-.009)/1.5 for k,v in c.items() if k not in('under',)],0); 
        for v,m in B.lines(q[:,0],q[:,1],q[:,2]).values(): d=np.minimum(d,np.where(m,np.abs(v)+(M.fine-.009)/1.5,1))
        return d
    def size(a,b,m):
        d=feat(m); s=.009+2.0*d; na,nb=B.base_normal(a,.004),B.base_normal(b,.004); bend=(na*nb).sum(1); s=np.where((bend<np.cos(np.radians(12)))&(m[:,2]>.16),np.minimum(s,.020),s); return np.where(m[:,2]<.13,1,s)
    M.refine(size,7); log('refined',len(M.T))
    # creases: line the triangles up with them
    y_=lambda q:np.abs(q[:,1]); sf=lambda q:B.scoord(q[:,0],y_(q),'f'); X=lambda q:q[:,0]; Z=lambda q:q[:,2]
    for fn,levels,w in((lambda q:Z(q)-CREASE(X(q)),(-.004,.006,.020,.030),lambda q:(X(q)>.66)&(X(q)<3.75)&(y_(q)>.6)),(lambda q:Z(q)-LOWER(X(q)),(0,),lambda q:(X(q)>1.15)&(X(q)<3.1)&(y_(q)>.6)),
        (lambda q:Z(q)-(.50+.055*np.clip((sf(q)-.25)/.7,0,1)),(-.036,-.016,0,.016,.036),lambda q:(X(q)<.62)&(sf(q)>.12)),(lambda q:y_(q)-.47-.12*(1-X(q)),(-.05,-.022,0,.022,.05),lambda q:(X(q)>.12)&(X(q)<.95)&(Z(q)>.70)&(y_(q)<.66)),
        (Z,(.600,.630,.660),lambda q:X(q)>3.62),(Z,(.228,.246,.280,.296),lambda q:(X(q)>1.18)&(X(q)<3.03)&(y_(q)>.6))):
        for l in levels: M.cut(lambda q:fn(q)-l,None,.2,w)
    log('creases',len(M.T)); order=B.NAMES; c1=lambda n:lambda q:B.cut(n,q[:,0],q[:,1],q[:,2]); lev=dict(gr=(.007,),wing=(.004,.011),lip=(),hl=(.003,.008),fog=(.005,.010,.016,.021,.026),chin=(.014,.028),tl=(.004,.014),gb=(.005,.014),pk=(.005,.010,.014,.019,.024),diff=(.013,.026),pane=(.004,),cup0=(.014,.028),cup1=(.014,.028),dlo=())
    for n in order:
        if n in MID: M.cut(lambda q:B.mid(n,q[:,0],q[:,1],q[:,2]),None,.3,lambda q:np.abs(c1(n)(q))<.05)          # narrow bands: centre line first, so no triangle straddles them
        M.cut(c1(n),n,where=(lambda q:c1(n)(q)<.9) if n in MID else None)
        for l in lev.get(n,()): M.cut(lambda q:(lambda v:np.where(v>.9,1,v+l))(c1(n)(q)))
    for n in B.LINES:
        if n=='fuel' and not B.left: continue
        ln=lambda q:B.line(n,q[:,0],q[:,1],q[:,2]); w=lambda q:ln(q)[1]
        M.cut(lambda q:ln(q)[0],None,.25,w)
        for l in(.0047,B.GAP):
            for sg in(1,-1): M.cut(lambda q:sg*ln(q)[0]-l,f'{n}{l}{sg}',.12,w)
        c=M.Q[M.T].mean(1); v,m=ln(c); M.names.append('gap_'+n); r0=M.Q[M.T].reshape(-1,3); a=np.abs(ln((r0+(np.repeat(c,3,0)-r0)*.02))[0]).reshape(-1,3).max(1)<B.GAP+4e-4; M.tag=np.concatenate([M.tag,(m&a)[:,None]],1)
    return M
