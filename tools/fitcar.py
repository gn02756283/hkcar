"""The player's car: Honda Jazz / Fit RS (GK5, facelift).  Shape and paint follow photos of the real car; overall size is the maker's
published one (4.045 x 1.695 x 1.525 m, wheelbase 2.53 m).  x 0 nose -> 4.045 tail, y lateral (half car), z up."""
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from carsdf import Car,Grid2,poly_sdf,spline,smax,smin,sstep
from carpaint import MAT,cov,seg
P=lambda *a:np.array(a,float)
def rpoly(pts,n=9): return spline([*pts,pts[0]],n)            # closed smooth outline; a third value marks a sharp corner
class Line:
    """height (or depth) as a smooth function of one coordinate"""
    def __init__(s,*p): q=spline(p,12); o=np.argsort(q[:,0]); s.x,s.y=q[o,0],q[o,1]
    def __call__(s,x): return np.interp(x,s.x,s.y)
# ---- outlines on the side (x,z)
BELT=Line((.90,.955),(1.02,.972),(1.6,.995),(2.2,1.022),(3.0,1.058),(3.5,1.085))
ROOFL=[(1.085,1.03),(1.30,1.168),(1.55,1.300),(1.80,1.392),(2.10,1.442),(2.50,1.456),(2.95,1.438),(3.22,1.408),(3.315,1.385,1)]
DLO=np.array([(1.00,.985),*[q[:2] for q in ROOFL],(3.375,1.290),(3.415,1.205),(3.395,1.130),(3.330,1.088),(3.0,1.075),(2.2,1.038),(1.6,1.012),(1.0,.985)])
CREASE=Line((.62,.80),(1.0,.835),(1.6,.875),(2.4,.925),(3.1,.965),(3.6,.985))
LOWER=Line((1.0,.40),(1.4,.445),(2.0,.50),(2.6,.565),(3.0,.63),(3.5,.70))
# ---- outlines on the ends: s = y wrapped round the corner, z
GR=[(-.18,.532,1),(.235,.532),(.30,.553),(.425,.650,1),(.452,.690,1),(.405,.772,1),(.25,.742),(-.18,.730,1)]
HL=[(.445,.660,1),(.70,.672),(.98,.722),(1.10,.775),(1.215,.895,1),(1.19,.910,1),(1.0,.866),(.72,.812),(.405,.766,1)]
FOG=[(.500,.372,1),(.60,.430),(.66,.458),(.90,.462),(.955,.440),(1.045,.330),(1.03,.292),(.985,.280),(.72,.283),(.665,.300)]
CHIN=[(-.18,.140,1),(.80,.130,1),(.84,.158,1),(.66,.180),(.52,.235),(.46,.330),(.43,.350,1),(-.18,.350,1)]
TL=[(.655,.668,1),(.90,.712),(1.02,.775),(1.215,.955,1),(1.19,.985,1),(.90,1.030),(.80,1.052),(.752,1.16),(.728,1.375,1),(.655,1.375,1),(.665,1.20),(.640,1.040,1),(.655,.99,1)]
TI=[(.640,.985,1),(.655,1.05),(.665,1.20),(.655,1.375,1),(.612,1.375,1),(.615,1.20),(.600,1.05),(.585,.985,1)]
RG=[(-.18,1.040,1),(.585,1.040,1),(.618,1.20),(.600,1.375,1),(-.18,1.395,1)]
CL=[(.668,.775,1),(.775,.745),(.80,.77),(.775,.865),(.690,.925),(.668,.925,1)]
PK=[(.700,.295,1),(.985,.312),(1.015,.335),(1.02,.440,1),(.90,.425),(.82,.392),(.60,.295,1)]
DIFF=[(-.18,.150,1),(.80,.150,1),(.70,.225),(.55,.292),(.42,.300),(-.18,.300,1)]
class FitCar(Car):
    grid=.0150; tris=9500; tex=2048
    def __init__(s,name,**k):
        super().__init__(name,**k)
        ax=(-.2,1.6,0,1.65,.004); sd=lambda q,sharp=True:Grid2(rpoly(q),*ax)
        s.dlo=Grid2(rpoly([tuple(p) for p in DLO[:-1]],8),.8,3.7,.8,1.6,.004)
        for n,q in dict(gr=GR,hl=HL,fog=FOG,chin=CHIN,tl=TL,ti=TI,rg=RG,cl=CL,pk=PK,diff=DIFF).items(): setattr(s,n+'_',sd(q))
        # distance to the door edges, looked up instead of evaluated for every sample
        s.door=Grid2(np.array([(0,0),(1,0),(0,1.)]),.95,3.25,.15,1.20,.003); g=s.door.g; X,Z=np.meshgrid(.95+np.arange(g.shape[0])*.003,.15+np.arange(g.shape[1])*.003,indexing='ij'); d=np.full(g.shape,1.)
        for q in s.DOORS:
            q=spline(q,6)
            for a,b in zip(q[:-1],q[1:]): d=np.minimum(d,seg(X,Z,a,b))
        s.door.g=d.astype(np.float32)
    def sfront(s,x,y): return s.scoord(x,y,'f')
    def srear(s,x,y): return s.scoord(x,y,'r')
    def terms(s,x,y,z):
        y=np.abs(y); xw=s.warp(x,y); a1=s.g1(xw,z); w=s.halfw(x); mid=sstep(.62,1.05,x)*(1-sstep(3.35,3.75,x))
        zc=CREASE(x); zl=LOWER(x)
        # flank: shoulder that turns in above the crease, shallow scoop below it, second ridge low on the doors, tucked sill
        up=np.maximum(z-zc,0); dn=np.maximum(zc-z,0)
        inset=.050*np.minimum(up/.30,1.6)**1.7+(.006+.007*mid)*sstep(.0,.022,up)
        t=np.clip((zc-z)/np.maximum(zc-zl,.05),0,1); inset=inset+mid*.015*np.sin(np.pi*t**.8)*(z>zl-.001)
        lo=np.maximum(zl-z,0); inset=inset+mid*(.050*np.minimum(lo/.30,1.5)**1.35)+(1-mid)*.040*np.minimum(dn/.62,1.2)**2
        b1=(y-w+inset)*.95
        a2=s.g2(xw,z); bz=s.belt(x); gw=w*s.ghw; b2=(y-gw+s.th*np.maximum(z-bz,-.2)+.10*np.maximum(z-1.30,0)**1.2+s.lean(x,z))*.955
        return y,a1,b1,a2,b2
    def f(s,x,y,z):
        x,y,z=np.broadcast_arrays(np.asarray(x,float),np.asarray(y,float),np.asarray(z,float))
        y,a1,b1,a2,b2=s.terms(x,y,z); w=s.halfw(x)
        d=smin(smax(a1,b1,s.rs*2),smax(a2,b2,s.rg*2),.045)
        fr=x<1.35; rr=x>2.75; sf=s.sfront(x,y); sr=s.srear(x,y)
        # skirts along the sills, ending in small flicks beside the wheels
        q=np.maximum(np.abs(x-2.11)-.93,np.abs(z-.205)-.055); k=sstep(.55,.95,np.abs(x-2.11)); d=smin(d,np.maximum(np.maximum(q,y-w+.030-.012*k+.25*np.maximum(.17-z,0)),w-.14-y),.012)
        # wheel openings: clean cut
        for cx in(s.xf,s.xr):
            r=np.hypot(x-cx,z-s.rw); d=smin(d,np.maximum(np.maximum(np.abs(r-(s.rw+s.arch+.012))-.016,np.abs(y-(w-.045))-.036),.23-z),.030)
            d=np.maximum(d,-np.maximum(r-(s.rw+s.arch),(w-.30)-y))
        # nose: bonnet flutes, grille and fog pockets, splitter
        d=d+fr*.010*np.exp(-((y-.47-.12*(1-x))/.035)**2)*sstep(.10,.35,x)*(1-sstep(.75,.95,x))*(z>.7)
        g=s.gr_(sf,z); off=.012*(1-sstep(-.020,.002,g))
        bar=np.maximum(np.abs(z-(.722+.050*np.clip(sf/.42,0,1)**1.8-.004))-.020,sf-.425); off=off-.013*(1-sstep(-.006,.004,bar)); bm=1-sstep(-.004,.006,np.maximum(y-.068,np.abs(z-.642)-.060)); d=d+fr*(x<.55)*(off*(1-bm)+.002*bm)
        d=d+fr*(x<.9)*.030*(1-sstep(-.030,.002,s.fog_(sf,z)))+fr*(x<.5)*.034*(1-sstep(-.030,.002,np.maximum(s.chin_(sf,z),.165-z)))
        d=d-fr*(x<1.0)*.012*np.exp(-((z-(.50+.055*np.clip((sf-.25)/.7,0,1)))/.020)**2)*sstep(.15,.75,sf)          # crease over the fog pocket
        d=d-fr*(x<.75)*.006*(1-sstep(-.006,.004,s.hl_(sf,z)))
        # tail: lamps stand proud, garnish bar, plate recess, bumper shelf and corner pockets, diffuser
        T=rr*(x>3.1); d=d-T*.012*(1-sstep(-.012,.004,np.minimum(s.tl_(sr,z),s.ti_(sr,z))))
        gb=np.maximum(np.abs(z-(1.010-.012*np.clip(sr/.6,0,1)))-.021-.016*np.exp(-(sr/.11)**2),sr-.640); d=d-T*.017*(1-sstep(-.007,.004,gb))
        rp=np.maximum(np.abs(z-.835)-.085,sr-.335-.25*np.maximum(z-.80,0)); d=d+T*.020*(1-sstep(-.045,.006,rp))
        d=d-T*.020*sstep(.655,.615,z)*sstep(.36,.60,z)*sstep(3.60,3.85,x)
        d=d+T*.022*(1-sstep(-.028,.002,s.pk_(sr,z)))*sstep(3.70,3.78,x)+T*.026*(1-sstep(-.03,.002,np.maximum(s.diff_(sr,z),.16-z)))
        # roof spoiler with drooping ends
        zs=1.436-.10*(x-3.60)-.075*sstep(.40,.60,y); e=np.maximum(np.maximum(np.abs(z-zs)-.010-.022*sstep(.50,.59,y)*sstep(3.95,3.6,x),np.abs(x-3.735)-.180+.05*(y/.58)**4),y-.585+.03*sstep(3.7,3.95,x)); d=smin(d,e-.007,.045)
        # shut lines as real grooves, door handles
        G=s.gaps(x,y,z,sf,sr); d=d+.0045*(1-sstep(.0012,.0042,G))
        for hx,hz in s.handles:
            cup=np.hypot((x-hx+.012)/.062,(z-hz+.002)/.030); on=(x>1.2)&(x<3.2); d=d+on*.017*(1-sstep(.55,1.05,cup))
            yb=w-.0135-.004; e=np.maximum(np.hypot(np.maximum(np.abs(x-hx)-.082,0),z-hz-.004)-.0125,np.abs(y-yb-.012)-.012); d=np.where(on,smin(d,e,.006),d)
        # window visors
        v=np.maximum(np.abs(s.dlo(x,z)+.022)-.024,np.maximum(1.30-.35*np.clip(1.62-x,0,1)*1.0-z,np.maximum(1.33-x,x-3.00))); on=(z>1.10)&(y>.45); d=np.where(on,np.minimum(d,np.maximum(v,np.maximum(s.b2of(x,y,z)-.007,-.03-s.b2of(x,y,z)))),d)
        return d
    def b2of(s,x,y,z): bz=s.belt(x); return (y-s.halfw(x)*s.ghw+s.th*np.maximum(z-bz,-.2)+.10*np.maximum(z-1.30,0)**1.2+s.lean(x,z))*.955
    def lean(s,x,z): return .055*sstep(2.5,3.9,x)*np.clip((z-1.03)/.42,0,1.2)          # the cabin narrows towards the tail
    DOORS=[[(1.165,.975),(1.150,.80),(1.150,.50),(1.175,.30),(1.20,.262)],[(2.165,1.03),(2.175,.80),(2.165,.50),(2.150,.262)],[(3.035,1.07),(3.050,.90),(3.020,.72),(2.900,.50),(2.800,.34),(2.775,.262)]]
    def gaps(s,x,y,z,sf,sr):
        """distance to the nearest shut line"""
        side=(y>.55); g=np.full(x.shape,1.)
        g=np.where(side&(x>1)&(x<3.2)&(z>.2),s.door(x,z),1.); g=np.minimum(g,np.where(side&(x>1.2)&(x<2.78),np.abs(z-.268),1))
        # bonnet edge runs from the lamp back to the corner of the windscreen
        top=(z>.70)&(x<1.05); yb=np.interp(x,[.05,.20,.45,.80,1.0],[.47,.575,.665,.715,.735]); g=np.minimum(g,np.where(top&(x>.16),np.abs(y-yb)*.93,1))
        g=np.minimum(g,np.where(top&(x<.35)&(y<.405),np.abs(z-(.7435+.034*np.clip(y/.42,0,1)**1.8)),1))
        # front bumper / wing, tailgate, rear bumper
        g=np.minimum(g,np.where((x<.62)&(x>.40)&side,seg(x,z,(.42,.800),(.56,.655)),1))
        T=x>3.2; yt=np.interp(z,[.60,.66,.98,1.02],[.545,.630,.632,.632]); g=np.minimum(g,np.where(T&(z>.600)&(z<.99),np.abs(sr-yt),1)); g=np.minimum(g,np.where(T&(sr<.55),np.abs(z-.600+.02*np.clip((.35-sr)/.35,0,1)),1))
        g=np.minimum(g,np.where(T&side&(sr>.655),np.where(sr<.92,np.abs(z-.668-.045*np.clip((sr-.66)/.26,0,1)),seg(x,z,(3.80,.712),(3.665,.560))),1))
        return g
def hbadge(u,v,h):
    """signed distance of a Honda-like H inside its frame; u lateral (>=0), v up from the centre, h half height"""
    k=v/h; hw=h*(1.12+.10*k); fr=np.abs(np.maximum(np.abs(u)-hw,np.abs(v)-h))-h*.075
    legc=h*(.62+.17*np.abs(k)**1.3*np.sign(k)+.08*np.abs(k)); leg=np.maximum(np.abs(np.abs(u)-legc)-h*.17,np.abs(v)-h*.80); bar=np.maximum(np.abs(v+.02*h)-h*.13,np.abs(u)-legc); return np.minimum(fr,np.minimum(leg,bar))
def paint(c,x,y,z,n,px):
    y=np.abs(y); rgb=np.zeros(x.shape+(3,)); al=np.zeros(x.shape); ro=np.full(x.shape,.24)
    def over(col,r,k):
        nonlocal rgb,al,ro
        k=np.clip(np.asarray(k,float),0,1); col=np.asarray(col,float); rgb=rgb*(1-k[...,None])+col*k[...,None]; al=al*(1-k)+k; ro=ro*(1-k)+r*k
    def mat(m,k): over(*MAT[m],k)
    def body(k): nonlocal rgb,al,ro; k=np.clip(k,0,1); rgb=rgb*(1-k[...,None]); al=al*(1-k); ro=ro*(1-k)+.2*k
    w=c.halfw(x); sf=c.sfront(x,y); sr=c.srear(x,y); F=(x<1.05)&(n[...,0]<.25); R=(x>3.05)&(n[...,0]>-.25); side=n[...,1]>.35
    ch=((.80,.81,.82),.13); smoke=((.50,.50,.51),.13); K=((.010,.010,.012),.10); dark=((.018,.018,.020),.55)
    _,a1,b1,a2,b2=c.terms(x,y,z); bz=c.belt(x)
    # ---------------- underside and lower black trim
    mat('black',cov(z-.150,px*2)*.95)
    # ---------------- nose
    g=c.gr_(sf,z); k=cov(g,px)*F*(x<.62); over(*K,k)
    q=np.minimum(np.abs(((sf+z*1.9)/.052)%1-.5),np.abs(((sf-z*1.9)/.052)%1-.5))*2; low=np.clip((.678-z)/.004,0,1)
    over((.045,.045,.048),.35,k*low*cov(g+.014,px)*np.clip((.42-q)*4,0,1)*0+k*low*cov(g+.014,px)*np.clip((q-.62)*4,0,1)*.0+k*low*cov(g+.014,px)*np.clip((np.minimum(np.abs((sf/.042+np.floor(z/.0135)*.5)%1-.5)*2,1)*.6+np.abs((z/.0135)%1-.5)*.8-.62)*5,0,1))
    bz0=.722+.050*np.clip(sf/.42,0,1)**1.8-.004; bar=np.maximum(np.abs(z-bz0)-.0205+.006*np.clip(sf/.42,0,1),sf-.425); over(*smoke,cov(bar,px)*F*(x<.6)); over((.22,.22,.23),.10,cov(np.abs(z-bz0+.012)-.004,px)*cov(bar,px)*F*(x<.6)*.8)
    over((.62,.62,.63),.14,cov(np.abs(g+.012)-.0042,px)*F*(x<.6)*(z<.70)*(z<.66+.0*sf)*(sf>.20))          # bright line along the lower grille edge
    h=hbadge(y,z-.642,.051); over(*K,cov(np.maximum(y-.066,np.abs(z-.642)-.058),px)*F*(x<.3)); over(*ch,cov(h,px)*F*(x<.3))
    # ---------------- headlamps
    d=c.hl_(sf,z); k=cov(d,px)*F; over((.020,.021,.024),.05,k); I=cov(d+.012,px)*F
    lo=np.interp(sf,[.445,.70,.98,1.10,1.215],[.660,.672,.722,.775,.905]); hi=np.interp(sf,[.405,.72,1.0,1.19],[.766,.812,.866,.910]); v=np.clip((z-lo)/np.maximum(hi-lo,.01),0,1)
    over((.075,.078,.085),.08,I*(.35+.65*v))
    a=np.maximum(np.abs(sf-.505-.10*(v-.5))-.062,np.abs(v-.60)*.12-.043)                                     # turn lamp: clear ribbed cell
    over((.60,.60,.61),.07,cov(a,px)*I); over((.20,.20,.21),.08,cov(a,px)*I*np.clip(1.4-np.abs(((sf-.10*v)/.0125)%1-.5)*5,0,1)*.8); over((.60,.28,.06),.1,cov(a+.018,px)*I*np.clip(1-np.abs(v-.62)*5,0,1)*.55)
    for s0,b in((.655,.95),(.765,.80),(.862,.55)):                                                            # projector cells behind slanted blades
        t=sf-s0-.115*(v-.5); over((.012,.012,.014),.04,cov(np.abs(t)-.040,px)*I*(v>.20)); over((.78*b,.80*b,.83*b),.05,cov(np.abs(t+.016)-.0125,px)*I*np.clip((v-.24)*9,0,1)*np.clip((1.02-v)*9,0,1)); over((.30*b,.34*b,.42*b),.03,cov(np.hypot(t-.014,(v-.50)*.10)-.018,px)*I)
    e=np.maximum(np.abs(sf-1.06-.13*(v-.5))-.055,np.abs(v-.52)*.12-.055); over((.55,.56,.58),.07,cov(e,px)*I*.9); over((.86,.88,.90),.06,cov(e,px)*I*np.clip(1.5-np.abs((v*9)%1-.5)*5,0,1)*.7)      # ribbed outer panel
    over((.93,.95,.97),.06,cov(np.abs(d+.0165)-.0035,px)*F*(z<lo+.045)*(sf>.60))                                 # light pipe
    over(*K,cov(np.abs(d+.003)-.004,px)*F)
    # ---------------- lower bumper
    f=c.fog_(sf,z); over(*K,cov(f,px)*F); over((.05,.05,.052),.3,cov(f+.008,px)*F*(z<.375)*np.clip((np.abs((z/.016)%1-.5)-.22)*6,0,1))
    r=np.hypot((sf-.865)/1.45,z-.345); over(*ch,cov(np.abs(r-.044)-.0065,px)*F); over((.16,.17,.18),.05,cov(r-.034,px)*F); over((.72,.74,.76),.05,cov(np.abs(r-.021)-.004,px)*F*.7); over((.60,.62,.66),.04,cov(r-.010,px)*F)
    h=c.chin_(sf,z); over(*K,cov(h,px)*F); over((.05,.05,.052),.4,cov(h+.02,px)*F*(z>.20)*np.clip((np.abs((z/.020)%1-.5)-.20)*6,0,1)); over((.62,.015,.03),.3,cov(np.abs(z-.163+.0*sf)-.0032,px)*F*(sf<.80))
    # ---------------- tail
    t=c.tl_(sr,z); o=c.ti_(sr,z); k=cov(np.minimum(t,o),px)*R; over((.20,.004,.008),.05,k)
    j=cov(t+.012,px)*R; over((.31,.008,.012),.05,j*(z>.76)*(z<1.06)); br=cov(np.maximum(np.abs(z-.945-.10*(sr-.80))-.050,np.maximum(.745-sr,sr-1.13)),px); over((.46,.016,.018),.05,j*br*.8)
    over((.40,.012,.015),.05,j*(z>1.03)*np.clip(1-np.abs(sr-.700)/.022,0,1)*.9); over((.10,.002,.004),.05,j*(z<.755)*.85)
    over((.70,.08,.07),.05,j*br*np.clip(1.4-np.abs(((sr*.8+z)/.017)%1-.5)*5,0,1)*.25)
    q=c.cl_(sr,z); over((.10,.02,.02),.05,cov(q-.004,px)*R); over((.70,.68,.67),.06,cov(q,px)*R); over((.36,.34,.34),.07,cov(q,px)*R*np.clip(1.5-np.abs(((sr-z*.25)/.014)%1-.5)*5,0,1)*.75)
    over((.05,.004,.006),.05,cov(np.abs(np.minimum(t,9))-.003,px)*R*(sr<1.2))
    b=np.maximum(np.abs(z-(1.010-.012*np.clip(sr/.6,0,1)))-.021-.016*np.exp(-(sr/.11)**2),sr-.640); over((.66,.66,.67),.11,cov(b,px)*R); over((.24,.24,.25),.10,cov(np.abs(z-1.001)-.0035,px)*cov(b+.003,px)*R*.8)
    h=hbadge(y,z-1.013,.040); over(*K,cov(np.maximum(y-.051,np.abs(z-1.013)-.044),px)*R); over(*ch,cov(h,px)*R)
    over(*K,cov(np.maximum(sr-.10,np.abs(z-.955)-.010),px)*R*(sr<.2)*.9)                                        # tailgate handle
    f=c.pk_(sr,z); over(*K,cov(np.maximum(f,z-.372-.10*(sr-.70)),px)*R); over((.06,.06,.063),.3,cov(f+.006,px)*R*(z<.36)*np.clip((np.abs((z/.017)%1-.5)-.2)*6,0,1))
    f=c.diff_(sr,z); over(*K,cov(f,px)*R); over(*dark,cov(f+.028,px)*R); over((.62,.015,.03),.3,cov(np.abs(f+.006)-.0032,px)*R*(z>.16)); over((.35,.35,.36),.3,cov(np.abs(np.abs(((sr+.085)/.17)%1-.5)*.17-0)-.006,px)*0*R)
    for s0,z0 in((.30,.545),(.72,.560)): r=np.hypot(sr-s0,z-z0); mat('gap',cov(np.abs(r-.0125)-.0012,px)*R*.8)                     # parking sensors
    # ---------------- roof line, cowl
    gh=(z>bz+.012)
    cow=c.gh[1][0]; top=(n[...,2]>.10)&(x<1.12)&(x>.62)&(z>.90)&(z<1.08); xc=.965+.120*(y/w)**2; over((.030,.030,.032),.55,cov(np.maximum(xc-.115+.03*(y/w)**4-x,y-.700),px)*top*(a2>-.02))
    # ---------------- windows
    gm=np.zeros(x.shape); dl=c.dlo(x,z); S=(y>.40)&side; SV=(y>.40)&(z>.97)&((n[...,1]>.2)|(c.b2of(x,y,z)>.0015))
    over(*K,cov(dl-.004,px)*SV)
    pil=np.minimum.reduce([np.abs(x-np.interp(z,[.98,1.30],[1.360,1.420]))-.030,np.abs(x-np.interp(z,[1.03,1.45],[2.160,2.125]))-.052,np.abs(x-np.interp(z,[1.06,1.44],[3.030,2.945]))-.040])
    gl=np.maximum(dl+.020,-pil); vis=(z>np.interp(x,ROOFX,ROOFZ)-.052)&(x>1.40)&(x<3.00); edge=np.maximum(gl,np.where((x>1.40)&(x<3.0),z-(np.interp(x,ROOFX,ROOFZ)-.050),-1))
    k=cov(edge,px)*S; G=np.array(MAT['glass'][0]); over(G*1.6,.04,k); gm=np.maximum(gm,k)
    over((.045,.045,.048),.5,cov(np.abs(dl+.009)-.004,px)*S*(z<bz+.03))
    # windscreen
    prof=c.ghp; crown=prof[np.argmax(prof[:,1])]; ang=np.arctan2(np.gradient(prof[:,1]),np.gradient(prof[:,0])); st=(prof[:,0]<crown[0])&(ang>np.radians(17)); xw1=prof[st,0].max(); zw1=prof[st,1].max()
    hz=w*c.ghw-c.th*np.maximum(z-bz,0); d=np.maximum(np.maximum(y-(hz-.070),x-xw1+.02-.06*(y/w)**2),xc+.012-x); fw=(a2>-.035)&(a2<.04)&(n[...,0]<-.12)&(x<xw1+.1)&(z>bz-.03)
    over(*K,cov(d-.012,px)*fw); k=cov(d,px)*fw; over(G*1.7,.03,k); q=np.hypot(y/.11,(z-(zw1-.06))/.028)*.028-.028; over((.02,.02,.022),.03,cov(q,px*2)*k); gm=np.maximum(gm,k*(1-cov(q,px*2)))
    # rear screen
    d=c.rg_(sr,z); k=(x>3.45)&(n[...,0]>.25)&(z>1.0); over(*K,cov(d-.004,px)*k); k=cov(d+.028,px)*k; over(G*1.5,.05,k); gm=np.maximum(gm,k)
    over((.42,.02,.02),.1,cov(np.maximum(np.abs(z-1.405)-.009,y-.17),px)*(n[...,0]>.2)*(x>3.7))
    # wipers sit on the glass edge
    w1=seg(y,z,(.02,1.030),(.60,1.045))-.006
    # ---------------- shut lines, sills, arches
    g=c.gaps(x,y,z,sf,sr); keep=(al<.5); mat('gap',cov(g-.0021,px)*keep*.92)
    for hx,hz_ in c.handles: over((.35,.35,.35),.3,.35*np.clip(1-np.hypot((x-hx+.012)/.062,(z-hz_+.012)/.030),0,1)*side*(al<.3)*(np.abs(z-hz_-.004)>.0125)*(x>1.2)*(x<3.2))
    for cx in(c.xf,c.xr): r=np.hypot(x-cx,z-c.rw); mat('gap',cov(r-(c.rw+c.arch-.001),px)*(z<c.rw+c.rw+.1)*(y<w-.10))
    ao=.45+.55*sstep(.05,.55,z); return rgb,al,ro,ao*np.where(n[...,2]<-.2,.6,1),gm
_r=spline(ROOFL,10); ROOFX,ROOFZ=_r[:,0],_r[:,1]
_made={}
def make(name,spec):
    """build a car model; the player's one is cached on disk (keyed by its source) so parallel workers share it"""
    if name!='fit': return Car(name,**spec)
    import hashlib,os,pickle
    key=hashlib.md5((open(__file__,encoding='utf8').read()+repr(spec)).encode()).hexdigest()[:12]
    if key in _made: return _made[key]
    fn=f'build/cars/_fit_{key}.pkl'
    if os.path.exists(fn): c=pickle.load(open(fn,'rb'))
    else:
        c=FitCar(name,**spec)
        for q in list(c.__dict__.values()):
            if isinstance(q,Grid2): q.g=q.g.astype(np.float32)
        t=fn+f'.{os.getpid()}'; pickle.dump(c,open(t,'wb')); os.replace(t,fn)
    _made[key]=c; return c
