"""Finishing the player's car: materials per panel, bevelled normals, separate parts (visors, handles, spoiler, badges, wheel wells, wipers),
and the detail texture for lamps, grille mesh and lettering."""
import sys,os,math,numpy as np
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,os.path.dirname(__file__))
from fitbody import *
# material: colour (linear), roughness, metal, kind   (kind 0 body paint, 1 plain, 2 lamp texture, 3 grille texture, 4 lettering)
K=(.0085,.0085,.0095); MATS=dict(paint=((0,0,0),.10,0,0),black=(K,.07,0,1),satin=((.022,.022,.023),.50,0,1),dark=((.010,.010,.011),.85,0,1),chrome=((.72,.73,.75),.10,1,1),smoke=((.36,.36,.37),.09,1,1),pocket=((.008,.008,.009),.42,0,1),lamp=((0,0,0),.05,0,2),grille=((0,0,0),.12,0,3),
  red=((.52,.010,.018),.25,0,1),brake=((.30,.008,.010),.08,0,1),gap=((.006,.006,.006),.9,0,1),glass=(K,.05,0,1),lens=((.24,.25,.27),.05,1,1),text=((0,0,0),.2,1,4),visor=((.006,.006,.007),.06,0,1),rubber=((.012,.012,.012),.7,0,1),amber=((.55,.20,.02),.15,0,1))
MN=list(MATS)
PX=1650.; ZF,ZR,YR=.93,1.40,690           # detail texture: pixels per metre, top of the front and rear strips
def uv_of(s,z,rear): return np.stack([(s*PX+2)/2048,((ZR-z)*PX+YR if rear else (ZF-z)*PX)/2048],-1)
def normalise(v): return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
def smooth_corners(P,T,crease=38.):
    """per-corner normals: smooth, except across edges sharper than the crease angle"""
    g=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); fn=normalise(g); own=[[] for _ in P]; N=np.zeros((len(T),3,3)); c=math.cos(math.radians(crease))
    for t,q in enumerate(T):
        for k in q: own[k].append(t)
    for t,q in enumerate(T):
        for j,k in enumerate(q): o=np.array(own[k]); N[t,j]=g[o][(fn[o]@fn[t])>c].sum(0)
    return normalise(N)
class Bag:
    """collects triangles with per-corner attributes"""
    def __init__(s): s.P=[];s.N=[];s.M=[];s.U=[]
    def add(s,P,N,mat,U=None,flip=None):
        """P,N: (t,3,3); mat: name or array of material numbers; flip: orient triangles by their normals"""
        g=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); b=(g*N.sum(1)).sum(1)<0; P=P.copy();N=N.copy(); P[b]=P[b][:,::-1];N[b]=N[b][:,::-1]; U=np.zeros((len(P),3,2)) if U is None else U.copy(); U[b]=U[b][:,::-1]
        s.P.append(P);s.N.append(N);s.M.append(np.full(len(P),MN.index(mat)) if isinstance(mat,str) else mat);s.U.append(U)
    def part(s,P,T,mat,crease=38.,out=None,U=None):
        """a closed or open little mesh; out: point the surface should face away from"""
        P=np.asarray(P,float);T=np.asarray(T); 
        if out is not None: g=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); b=(g*(P[T].mean(1)-out)).sum(1)<0; T=T.copy();T[b]=T[b][:,::-1]
        s.add(P[T],smooth_corners(P,T,crease),mat,None if U is None else U[T])
    def grid(s,G,mat,crease=38.,closed=False,caps=False,out=None):
        """G: (rows, columns, 3)"""
        n,m=G.shape[:2]; P=G.reshape(-1,3); T=[]
        for i in range(n-1):
            for j in range(m if closed else m-1): a,b=i*m+j,i*m+(j+1)%m; T+=[(a,b,b+m),(a,b+m,a+m)]
        if caps:
            for i in(0,n-1): P=np.vstack([P,G[i].mean(0)]); c=len(P)-1; T+=[(i*m+j,i*m+(j+1)%m,c) if i else (i*m+(j+1)%m,i*m+j,c) for j in range(m)]
        s.part(P,np.array(T),mat,crease,out)
def on_side(B,x,z,y0=None):
    """y of the body side at (x,z)"""
    x,z=np.broadcast_arrays(np.asarray(x,float),np.asarray(z,float)); lo=np.full(x.shape,.25); hi=np.full(x.shape,.95)
    for _ in range(26): m=(lo+hi)/2; i=B.f(x,m,z)<0; lo=np.where(i,m,lo); hi=np.where(i,hi,m)
    return (lo+hi)/2
def on_top(B,x,y):
    x,y=np.broadcast_arrays(np.asarray(x,float),np.asarray(y,float)); lo=np.full(x.shape,.6); hi=np.full(x.shape,1.7)
    for _ in range(26): m=(lo+hi)/2; i=B.f(x,y,m)<0; lo=np.where(i,m,lo); hi=np.where(i,hi,m)
    return (lo+hi)/2
def on_end(B,y,z,rear):
    y,z=np.broadcast_arrays(np.asarray(y,float),np.asarray(z,float)); a=np.full(y.shape,B.L*.5); b=np.full(y.shape,B.L+.1 if rear else -.1)
    for _ in range(28): m=(a+b)/2; i=B.f(m,y,z)<0; a=np.where(i,m,a); b=np.where(i,b,m)
    return (a+b)/2
def panels(B,M,G):
    """the cut body: relief, bevelled normals, materials"""
    tag=M.side; n=len(M.T); mat=np.full(n,MN.index('paint')); q=M.Q[M.T]; cen=q.mean(1)
    def set_(t,m): mat[t]=MN.index(m)
    set_(tag('under'),'dark'); set_(tag('cowl'),'satin'); set_(tag('ws'),'black'); set_(tag('wsg'),'glass'); set_(tag('dlo'),'black'); set_(tag('pane'),'glass'); set_(tag('rs'),'black'); set_(tag('rsg')&tag('rs'),'glass')
    set_(tag('split'),'black'); set_(tag('gr'),'grille'); set_(tag('lip'),'chrome'); set_(tag('wing'),'smoke'); set_(tag('hl'),'lamp'); set_(tag('fog'),'pocket'); set_(tag('lens'),'lens'); set_(tag('ring'),'chrome'); set_(tag('chin'),'satin')
    set_(tag('tl'),'lamp'); set_(tag('diff'),'satin'); set_(tag('red'),'red'); set_(tag('pk'),'pocket'); set_(tag('gb'),'smoke')
    for k in M.names:
        if k[:4]=='gap_': g=tag(k)&(mat==0); set_(g,'gap')
    drop=tag('arF')|tag('arR'); h=B.relief(*M.Q.T); nb=B.base_normal(M.Q); F=M.Q+nb*h[:,None]
    # normals: base normal tilted by the slope of the relief, sampled just inside each triangle so bevels keep crisp edges
    T=M.T; c=(q+(cen[:,None]-q)*.20).reshape(-1,3); e=1e-4; slope=lambda f,c:np.stack([f(*(c+d).T)-f(*(c-d).T) for d in np.eye(3)*e],-1)/(2*e); gr=slope(B.crisp,c)+slope(B.soft,M.Q)[T.reshape(-1)]; nn=nb[T.reshape(-1)]
    gr-=nn*(gr*nn).sum(1,keepdims=True); l=np.linalg.norm(gr,axis=1,keepdims=True); gr=np.where(l<.03,0,gr*np.minimum(1,2.6/np.maximum(l,1e-9))); N=normalise(nn-gr)
    # corners that meet at a shallow angle share one normal
    v=T.reshape(-1); o=np.argsort(v,kind='stable'); st=np.r_[0,np.nonzero(np.diff(v[o]))[0]+1,len(o)]; flat=(np.abs(gr).max(1)==0)
    for a,b in zip(st[:-1],st[1:]):
        i=o[a:b]
        if flat[i].all(): continue
        r=i.copy(); done=np.zeros(len(r),bool)
        for k in range(len(r)):
            if done[k]: continue
            g=~done&(N[r]@N[r[k]]>.93); done|=g; N[r[g]]=normalise(N[r[g]].sum(0))
    N=N.reshape(-1,3,3); N[np.abs(q[...,1])<1e-7,1]=0; N=normalise(N)
    sf,sr=B.scoord(M.Q[:,0],M.Q[:,1],'f'),B.scoord(M.Q[:,0],M.Q[:,1],'r'); R=cen[:,0]>2; U=np.where(R[:,None,None],uv_of(sr,M.Q[:,2],1)[T],uv_of(sf,M.Q[:,2],0)[T]); keep=~drop
    G.add(F[T][keep],N[keep],mat[keep],U[keep]); return F,drop
def wells(B,M,F,drop,G):
    """wheel openings: body-coloured return edge, then a dark liner"""
    for n,cx in(('arF',B.xf),('arR',B.xr)):
        t=M.side(n); E=np.concatenate([M.T[t][:,[0,1]],M.T[t][:,[1,2]],M.T[t][:,[2,0]]]); S=np.sort(E,1); u,i,c=np.unique(S,axis=0,return_index=True,return_counts=True); E=E[i[c==1]]; A=F[E]; r=np.hypot(A[...,0]-cx,A[...,2]-B.rw); R0=B.rw+B.arch; k=(np.abs(r-R0)<.012).all(1); ctr=np.array([cx,0,B.rw])
        a,b=A[k,0],A[k,1]; yi=.50
        def strip(ya,yb,shrink,mat):
            p=a.copy();q=b.copy();p2=a.copy();q2=b.copy(); p[:,1]=ya(a);q[:,1]=ya(b);p2[:,1]=yb(a);q2[:,1]=yb(b); P=np.stack([np.stack([p,q,q2],1),np.stack([p,q2,p2],1)],1).reshape(-1,3,3); nr=ctr-P; nr[...,1]=0; G.add(P,normalise(nr),mat)
        strip(lambda p:p[:,1],lambda p:np.maximum(p[:,1]-.016,yi),0,'paint'); strip(lambda p:np.maximum(p[:,1]-.016,yi),lambda p:p[:,1]*0+yi,0,'dark')
        P=np.stack([np.c_[a[:,0],a[:,0]*0+yi,a[:,2]],np.c_[b[:,0],b[:,0]*0+yi,b[:,2]],np.tile([cx,yi,B.rw],(len(a),1))],1); G.add(P,np.tile([0,1.,0],(len(P),3,1)),'dark')
def visors(B,G):
    """rain visors over the door windows, standing a little off the glass"""
    c=np.stack([ROOFX,ROOFZ],-1); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(c,axis=0),axis=1))]; at=lambda x0,x1,n:np.stack([np.interp(np.linspace(np.interp(x0,ROOFX,s),np.interp(x1,ROOFX,s),n),s,ROOFX),np.interp(np.linspace(np.interp(x0,ROOFX,s),np.interp(x1,ROOFX,s),n),s,ROOFZ)],-1)
    for x0,x1,n in((1.33,2.150,34),(2.158,3.02,34)):
        p=at(x0,x1,n); t=normalise(np.gradient(p,axis=0)); dn=np.stack([t[:,1],-t[:,0]],-1); dn=np.where(dn[:,1:]>0,-dn,dn); u=np.linspace(0,1,n); wd=.056*np.minimum(1,np.minimum(.30+u*7,(1-u)*12+.62)); rows=[]
        for v,o in((-.10,-.002),(-.08,.006),(.10,.010),(.55,.014),(.93,.0165),(1.0,.0150),(1.0,.0115),(.5,.010),(.0,.004)):
            q=p+dn*(wd*v)[:,None]; y=on_side(B,q[:,0],q[:,1]); n_=B.base_normal(np.stack([q[:,0],y,q[:,1]],-1)); rows.append(np.stack([q[:,0],y,q[:,1]],-1)+n_*o)
        G.grid(np.stack(rows,1),'visor',50.,closed=True,caps=True)
def handles(B,G):
    for hx,hz in B.handles:
        n=19; u=np.linspace(-1,1,n); x=hx+u*.088; z=np.full(n,hz+.005+0*u)-.003*u*u; yb=on_side(B,x,z); st=.021*(1-np.abs(u)**5)-.005; hh=.0125*(1-.28*np.abs(u)**4); a=np.arange(14)/14*2*np.pi; e=.7
        cy=np.sign(np.cos(a))*np.abs(np.cos(a))**e*.0078; cz=np.sign(np.sin(a))*np.abs(np.sin(a))**e
        G.grid(np.stack([np.stack([x[i]+0*a,yb[i]+st[i]+cy,z[i]+cz*hh[i]],-1) for i in range(n)]),'paint',60.,closed=True,caps=True)
def spoiler(B,G):
    """roof spoiler: continues the roof line and wraps down beside the rear screen"""
    ny,nv=26,9; t=np.linspace(0,1,ny); W=.600; y=W*t; drop=.012*t**2+.105*np.clip((t-.70)/.30,0,1)**2.0; y=y+.012*np.clip((t-.8)/.2,0,1)**2
    x0=3.545+.055*t**2+0*t; x1=3.930-.040*t**3-.150*np.clip((t-.74)/.26,0,1)**2; V=np.linspace(0,1,nv); top=[];bot=[]; zc=on_top(B,3.50,0.)
    zl=on_top(B,x0,np.minimum(y,.60)); q=zl[0]
    for v in V:
        x=x0+(x1-x0)*v; z=(q+.004-.118*(x-x0[0])-.10*np.clip(x-x0[0]-.2,0,1)**2)-drop+.006*np.sin(np.pi*v); k=sstep(0,.30,v); z=np.where(v==0,np.minimum(zl-.004,z-.004),z*k+(1-k)*np.maximum(np.minimum(z,zl+.008),zl+.003)); th=.030*(1-.55*v); top.append(np.stack([x,y,z],-1)); bot.append(np.stack([x-.004-.010*v,y-.014*sstep(.75,1,t),z-th*(1-.25*sstep(.85,1,t))],-1))
    top=np.stack(top); bot=np.stack(bot); r=top[-1]+(bot[-1]-top[-1])*.5+np.array([.006,0,0]); sec=np.concatenate([top,r[None],bot[::-1]])
    m=len(sec); P=sec.reshape(-1,3); T=np.array([t for i in range(m-1) for j in range(ny-1) for t in((i*ny+j,i*ny+j+1,i*ny+ny+j+1),(i*ny+j,i*ny+ny+j+1,i*ny+ny+j))]); g=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); T=T if g[:2*(nv-1)*(ny-1),2].sum()>0 else T[:,::-1]; G.part(P,T,'paint',46.); e=sec[:,-1]; c=e.mean(0); P=np.vstack([e,c]); G.part(P,np.array([(i,i+1,m) for i in range(m-1)]),'paint',10.,out=c-np.array([0,.1,0]))
    a=top[-1]; b=bot[-1]; f=lambda t_,p:np.array([np.interp(t_,t,a[:,i]*(1-p)+b[:,i]*p) for i in range(3)])+np.array([.0062*(1-abs(2*p-1))+.0008,0,0]); T=np.linspace(0,.26,8); G.grid(np.stack([np.stack([f(u,p) for p in(.25,.5,.78)]) for u in T]),'brake',60.,out=np.array([3.5,.05,1.4]))
def badge(B,G,rear,z0,h,stand):
    """raised H in a rounded frame"""
    X=on_end(B,0.,z0,rear); n=B.base_normal(np.array([[float(X),0.,z0]]))[0]; n[1]=0; n/=np.linalg.norm(n); up=np.array([-n[2]*n[0],0,1-n[2]*n[2]]); up/=np.linalg.norm(up); O_=np.array([float(X),0,z0])+n*stand
    def solid(o,mat,w=.0022,hgt=.006,bow=0):
        """closed outline (u,v) -> bevelled raised shape; u lateral"""
        o=np.asarray(o,float); d1=normalise(o-np.roll(o,1,0)); d2=normalise(np.roll(o,-1,0)-o); a=((np.roll(o,-1,0)-np.roll(o,1,0))[:,0]*0+1); area=(o[:,0]*np.roll(o[:,1],-1)-np.roll(o[:,0],-1)*o[:,1]).sum(); sg=1 if area>0 else -1
        nr=normalise(np.stack([-(d1+d2)[:,1],(d1+d2)[:,0]],-1))*sg; k=1/np.clip((nr*np.stack([-d2[:,1],d2[:,0]],-1)*sg).sum(1),.5,1); i=o+nr*(w*k)[:,None]; to=lambda q,l:O_+up*q[:,1:]+np.array([0,1.,0])*q[:,:1]+n*l
        G.grid(np.stack([to(o,-.004),to(o,hgt*.45),to(i,hgt)]),mat,30.,closed=True,out=to(o.mean(0,keepdims=True),-.02)[0])
        # fill the top by ear clipping
        p=list(range(len(i))); T=[]; cr=lambda a,b,c:((b-a)[0]*(c-a)[1]-(b-a)[1]*(c-a)[0])*sg
        while len(p)>3:
            for j in range(len(p)):
                a,b,c=p[j-1],p[j],p[(j+1)%len(p)]
                if cr(i[a],i[b],i[c])<=1e-14: continue
                if any(cr(i[a],i[b],i[k])>=0 and cr(i[b],i[c],i[k])>=0 and cr(i[c],i[a],i[k])>=0 for k in p if k not in(a,b,c)): continue
                T.append((a,b,c)); p.pop(j); break
            else: break
        T.append(tuple(p[:3])); P=to(i,hgt); G.add(P[np.array(T)],np.tile(n,(len(T),3,1)),mat)
    mir=lambda pts:[(-u,v) for u,v in pts[::-1]]; S=lambda q:[(u*h,v*h) for u,v in q]
    fr=[(1.02,-1.0),(1.10,-.93),(1.24,.88),(1.17,1.0)]; full=spline([(*p,1) for p in(fr+mir(fr)+[fr[0]])],2)[:-1]
    solid(S(full),'black',.001,.002); ro=np.array(S(fr+mir(fr))); ri=ro*np.array([.875,.865])
    # frame as four mitred bars
    for a in range(len(ro)): b=(a+1)%len(ro); solid([ro[a],ro[b],ri[b],ri[a]],'chrome',.0012,.007)
    leg=[(.40,-.80),(.74,-.80),(.77,-.30),(.80,.10),(.98,.80),(.62,.80),(.47,.18),(-0.0,.18),(-0.0,-.14),(.42,-.14)]          # right half of the H
    H=leg[:7]+[(-u,v) for u,v in leg[:7][::-1]]+[(-.42,-.14),(.42,-.14)]; solid(S(H),'chrome',.0020,.0105)
def wipers(B,G):
    """windscreen wipers resting on the lower edge of the glass; both sweep the same way, so they are not mirrored"""
    for a,b,arm in(((-.60,.018),(.02,.055),(-.12,-.030)),((.04,.020),(.60,.050),(.50,-.030))):
        def pt(y,e): y=np.asarray(y,float); xc=.965+.120*(np.abs(y)/.80)**2; x=xc+.028+np.asarray(e); return np.stack([x,y,on_top(B,x,np.abs(y))],-1)
        y=np.linspace(a[0],b[0],16); e=np.linspace(a[1],b[1],16); p=pt(y,e); n=B.base_normal(p*[1,0,1]+np.abs(p)*[0,1,0]); n[:,1]*=np.sign(p[:,1]+1e-9); t=normalise(np.gradient(p,axis=0)); w=normalise(np.cross(t,n)); sec=((-.004,.001),(-.007,.010),(-.003,.016),(.003,.016),(.007,.010),(.004,.001))
        G.grid(np.stack([p+w*u+n*(v+.001) for u,v in sec],1),'rubber',40.,closed=True,caps=True)
        m=p[8]+n[8]*.018; f=pt(np.array([arm[0]]),np.array([arm[1]]))[0]+np.array([0,0,.012]); u=np.linspace(0,1,8)[:,None]; q=f+(m-f)*u+np.array([0,0,.016])*np.sin(np.pi*u); t=normalise(m-f); w=normalise(np.cross(t,[0,0,1.])); G.grid(np.stack([q+w*a_*(1-.35*u)+np.array([0,0,b_]) for a_,b_ in((-.011,-.004),(-.009,.006),(.009,.006),(.011,-.004))],1),'rubber',40.,closed=True,caps=True)
def letters(B,G,side,rear,s0,z0,w,h,box):
    """flat patch that follows the body, carrying RS / JAZZ from the detail texture; side: +1 car's left"""
    n,m=9,4; u=np.linspace(-.5,.5,n); v=np.linspace(-.5,.5,m); P=[];U=[]; read=1 if rear else -1            # reading direction seen from outside, along +y / -y
    for b in v:
        for a in u:
            y=side*s0-read*a*w; X=float(on_end(B,abs(y),z0+b*h,rear)); q=np.array([[X,abs(y),z0+b*h]]); nn=B.base_normal(q)[0]; nn=nn*np.array([1,np.sign(y),1]); P.append(np.array([X,y,z0+b*h])+nn*(float(B.relief(*q.T)[0])+.0022)); U.append((box[0]+(a+.5)*box[2],box[1]+(.5-b)*box[3]))
    P=np.array(P);U=np.array(U)/2048; T=np.array([t for i in range(m-1) for j in range(n-1) for t in((i*n+j,i*n+j+1,i*n+n+j+1),(i*n+j,i*n+n+j+1,i*n+n+j))]); G.part(P,T,'text',60.,out=np.array([2.,0,z0]),U=U)
def texture(B):
    """lamps, grille mesh and lettering at about .6 mm per pixel"""
    S=2048; C=np.zeros((S,S,3)); A=np.ones((S,S)); R=np.full((S,S),.08); Mt=np.zeros((S,S)); px=1/PX
    cov=lambda d:np.clip(.5-d/(px*1.25),0,1)
    def lay(sl,col,r,k,metal=0):
        k=np.clip(k,0,1); C[sl]=C[sl]*(1-k[...,None])+np.asarray(col,float)*k[...,None]; R[sl]=R[sl]*(1-k)+r*k; Mt[sl]=Mt[sl]*(1-k)+metal*k
    u=(np.arange(S)+.5-2)/PX
    # ---- front strip
    sl=slice(0,680); z=ZF-(np.arange(680)+.5)/PX; sf,z=np.meshgrid(u,z); L=lambda *a,**k:lay(sl,*a,**k); one=np.ones_like(z); L(K,.10,one)
    d=B.gr_(sf,z); gx,gz=.0205,.0118; i=np.round(z/gz); xx=(sf/gx+(i%2)*.5+.5)%1-.5; cell=np.maximum(np.abs(xx)*gx+np.abs(z-i*gz)*.55,np.abs(z-i*gz)*1.0)-gz*.40; low=(z<.700)*(sf<.455); L((.013,.013,.014),.22,low*one); L((.0022,.0022,.0024),.6,low*cov(cell)*cov(d+.022))
    # headlamp: dark bowl, three lit blades with projector lenses, ribbed turn lamp and side cell, light pipe
    d=B.hl_(sf,z); lo=np.interp(sf,[.445,.70,.98,1.10,1.215],[.660,.672,.722,.775,.905]); hi=np.interp(sf,[.405,.72,1.0,1.19],[.766,.812,.866,.910]); v=(z-lo)/np.maximum(hi-lo,.01); I=(z>lo-.03)*(sf>.44)*(z<hi+.03)*one
    L((.012,.0125,.014),.05,(sf>.43)*one); L((.050,.052,.057),.10,I*np.clip(.15+.7*v,0,1)*.8)
    a=np.maximum(np.abs(sf-.512-.10*(v-.5))-.058,np.abs(v-.58)*.11-.040); L((.50,.50,.51),.12,cov(a)*I,.6); rib=np.abs(((sf-.10*v)/.0115)%1-.5)*2; L((.10,.10,.105),.1,cov(a)*I*np.clip(rib*2.2-1.1,0,1),.6); L((.20,.075,.014),.1,cov(np.maximum(a+.012,np.abs(v-.60)*.11-.017))*I*.75)
    L((.30,.30,.31),.12,cov(np.abs(a)-.0016)*I,1)
    for s0,b in((.662,1.),(.775,.92),(.874,.78)):
        t=sf-s0-.115*(v-.5); L((.0045,.0045,.005),.05,cov(np.abs(t)-.044)*I*np.clip((v-.10)*12,0,1)); w=.0120; bl=np.maximum(np.abs(t+.018)-w,np.abs(v-.62)*.11-.040); L((.80*b,.82*b,.85*b),.08,cov(bl)*I,.35); L((.40,.41,.43),.1,cov(np.abs(bl)-.0010)*I,1)
        r=np.hypot(t-.017,(v-.56)*.105); L((.20,.205,.215),.10,cov(np.abs(r-.0205)-.0022)*I,1); L((.015,.020,.034),.03,cov(r-.0185)*I); L((.11,.15,.24),.03,np.exp(-(np.hypot(t-.012,(v-.64)*.105)/.0075)**2)*cov(r-.0185)*I); L((.55,.60,.70),.03,np.exp(-(np.hypot(t-.010,(v-.70)*.105)/.0026)**2)*cov(r-.0185)*I)
    e=np.maximum(np.abs(sf-1.055-.13*(v-.5))-.052,np.abs(v-.54)*.11-.047); L((.42,.43,.45),.10,cov(e)*I,.6); rb=np.abs(((sf*.55-v*.055)/.0088)%1-.5)*2; L((.13,.135,.145),.08,cov(e)*I*np.clip(rb*2-1,0,1),.6); L((.32,.32,.33),.1,cov(np.abs(e)-.0014)*I,1)
    L((.90,.92,.95),.10,cov(np.abs(d+.0170)-.0034)*(z<lo+.055)*(sf>.585)); L((.0040,.0040,.0045),.08,cov(np.abs(d+.004)-.0050)*(sf>.40))
    # ---- rear strip
    n=S-YR-98; sl=slice(YR,YR+n); z=ZR-(np.arange(n)+.5)/PX; sr,z=np.meshgrid(u,z); one=np.ones_like(z); t=B.tl_(sr,z); ti=B.ti_(sr,z); L((.12,.0028,.005),.06,one)
    fac=np.abs(((sr*.9+z*.5)/.030)%1-.5)*2; br=np.maximum(np.abs(z-.945-.10*(sr-.80))-.050,np.maximum(.748-sr,sr-1.125)); mid=cov(t+.012)*(z>.760)*(z<1.06); L((.255,.006,.010),.07,mid); L((.40,.016,.018),.07,mid*cov(br)); L((.56,.035,.032),.07,mid*cov(br+.006)*np.clip(fac*1.6-.75,0,1)*.65)
    for k in range(3): L((.62,.05,.045),.06,cov(np.maximum(np.abs(z-.925-.10*(sr-.80)-(k-1)*.030)-.0028,np.maximum(.775-sr,sr-1.085+.03*k)))*mid*.85)          # light bars
    up=np.clip((z-1.03)/.03,0,1)*cov(t+.010); L((.27,.007,.011),.07,up); L((.56,.030,.030),.06,up*cov(np.abs(sr-(.700+.010*np.sin((z-1.05)*8)))-.011)); L((.30,.008,.010),.07,up*cov(np.abs(sr-.700)-.011)*np.clip((np.abs((z/.0085)%1-.5)*2-.55)*4,0,1)); L((.055,.0018,.003),.06,cov(t+.012)*(z<.757))
    q=B.cl_(sr,z); L((.045,.006,.007),.06,cov(q-.006)); L((.55,.54,.54),.10,cov(q),.45); rb=np.abs(((sr-z*.25)/.0125)%1-.5)*2; L((.20,.195,.195),.08,cov(q)*np.clip(rb*2.2-1.1,0,1),.45); L((.34,.33,.33),.1,cov(np.abs(q)-.0014),1)
    a=np.interp(z,[1.04,1.20,1.375],[.648,.665,.655]); L((.27,.007,.011),.07,cov(sr-a+.004)*(z>1.03)); L((.42,.018,.018),.07,cov(np.abs(sr-a+.026)-.007)*(z>1.06)); L((.010,.001,.0012),.3,cov(np.abs(sr-a)-.0022)*(z>1.03)); L((.020,.001,.002),.10,cov(np.abs(B.lamp_(sr,z)+.002)-.0030))
    q=slice(YR,YR+n); red=np.clip((C[q][...,0]-C[q][...,1]*3)*20,0,1)[...,None]; C[q]=C[q]*(1-red)+C[q]*np.array([.17,.13,.13])*red
    # ---- lettering
    y0=S-96; A[y0-2:]=0; C[y0-2:]=(.10,.10,.10); boxes={}
    def word(tx,x0,w,h,face,edge,ew,shear=.22):
        F=8; im=Image.new('L',(w*F//2,h*F//2),0); f=ImageFont.truetype('C:/Windows/Fonts/ariblk.ttf',int(h*F*.60)); D=ImageDraw.Draw(im); b=D.textbbox((0,0),tx,font=f,stroke_width=0); g=Image.new('L',(b[2]-b[0]+8,b[3]-b[1]+8),0); ImageDraw.Draw(g).text((4-b[0],4-b[1]),tx,font=f,fill=255)
        W,H=im.size; ph=int(H*.70); pw=int(W*.86-ph*shear); g=g.resize((pw,ph),Image.LANCZOS); im.paste(g,(int(W*.07),int(H*.15))); im=im.transform(im.size,Image.AFFINE,(1,shear,-shear*H*.85,0,1,0),Image.BICUBIC); a=np.asarray(im)/255.
        dl=lambda m,r:np.max([np.roll(m,(int(round(r*math.sin(q))),int(round(r*math.cos(q)))),(0,1)) for q in np.arange(16)/16*2*np.pi]+[m],0); out=dl(a,ew*F/2); sm=lambda m:np.asarray(Image.fromarray((m*255).astype(np.uint8)).resize((w,h),Image.BOX))/255.
        o,i=sm(out),sm(a); q=(slice(y0,y0+h),slice(x0,x0+w)); A[q]=o; k=np.clip(i,0,1)[...,None]; C[q]=np.asarray(edge)*(1-k)+np.asarray(face)*k; R[q]=.22; Mt[q]=i; boxes[tx+str(x0)]=(x0,y0,w,h)
    word('RS',8,300,92,(.62,.62,.64),(.42,.012,.028),3.2); word('RS',330,300,92,(.030,.030,.034),(.50,.014,.030),3.2); word('JAZZ',660,400,92,(.34,.34,.35),(.030,.030,.032),1.8)
    Mt=np.clip(Mt,0,1); srgb=lambda c:np.where(c<=.0031308,c*12.92,1.055*np.clip(c,1e-9,1)**(1/2.4)-.055); im=np.concatenate([srgb(np.clip(C,0,1)),A[...,None]],-1); os.makedirs('assets/cars',exist_ok=True)
    Image.fromarray((im*255+.5).astype(np.uint8),'RGBA').save('assets/cars/fit_c.webp',quality=92,alpha_quality=100,exact=True,method=5); n=np.stack([R,Mt,R*0],-1); Image.fromarray((n*255+.5).clip(0,255).astype(np.uint8)).resize((1024,1024),Image.BOX).save('assets/cars/fit_n.webp',quality=92,method=5); return boxes
def half(left):
    """one side of the car, as corner lists"""
    B=body(left); M=shell(B); log('cut',len(M.T)); G=Bag(); F,drop=panels(B,M,G); wells(B,M,F,drop,G); visors(B,G); handles(B,G); spoiler(B,G); log('parts')
    P,N,Q,U=(np.concatenate(q) for q in(G.P,G.N,G.M,G.U)); 
    if not left: P=P*[1,-1,1]; N=N*[1,-1,1]; P,N,U=P[:,::-1],N[:,::-1],U[:,::-1]
    return P,N,Q,U
def middle(boxes):
    """parts that belong to the whole car"""
    B=body(); G=Bag(); badge(B,G,0,.638,.052,-.006); badge(B,G,1,1.013,.041,.018); wipers(B,G); b=list(boxes.values()); letters(B,G,1,0,.235,.660,.100,.0307,b[0]); letters(B,G,-1,1,.455,.925,.104,.0319,b[1]); letters(B,G,1,1,.435,.925,.140,.0322,b[2]); return tuple(np.concatenate(q) for q in(G.P,G.N,G.M,G.U))
def job(k): return half(k==0) if k<2 else texture(body())
def make_all():
    from multiprocessing import Pool
    body()
    with Pool(3) as p: a,b,boxes=p.map(job,range(3),1)
    c=middle(boxes); log('all parts'); return [np.concatenate(q) for q in zip(a,b,c)]
