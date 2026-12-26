"""Single source of truth for the car park. three.js axes: +X along the aisle (bay 70 -> 68 -> 66),
+Y up, +Z from my bay across the aisle. Bay 68 (mine) is X 0..2.337, Z -4.699..0. Metres.
Measured on site: bay 92 x 185 in, white pillar 18 x 31.5 in.  Everything else was solved from the photos while the bay was
assumed to be 2.5 x 5 m, so those "photo" numbers are kept as they were and scaled here: K for z / heights / object sizes, fx() along the aisle."""
import math, random, numpy as np
IN=.0254
BAYW,BAYD=92*IN,185*IN; PW,PL=18*IN,31.5*IN      # measured
S=3*BAYW+PW; PX0,PX1=-PW,0.0                      # pillar module; pillar extent along X (module 0)
K=BAYD/5.0
def fx(x):
    """photo x -> real x, piecewise so that pillars, lines and what stands next to them keep their relation"""
    k=math.floor((x+.47)/7.93); return S*k+float(np.interp(x-7.93*k,[-.47,-.01,2.5,5.0,7.46],[PX0,PX1,BAYW,2*BAYW,3*BAYW]))
AISLE=6.16*K
XW,XE,ZN,ZS=fx(-28.2),fx(27.7),-21.2*K,22.5*K
SLAB,SOF,SOF2=2.79*K,2.31*K,2.36*K
ROWZ=[z*K for z in(-16.80,-9.13,-0.74,6.90,15.43)]     # pillar row centres
KS=range(-3,4)
FRONT={'A':0.0,'B':-9.90*K,'C':AISLE,'D':16.16*K,'E':-16.06*K}   # front (aisle side) line of each bay row
DIRZ={'A':-1,'B':1,'C':1,'D':-1,'E':-1}  # direction from front line into the bay
rnd=random.Random(68)

quads=[]     # (pts4, mat, uv-metres origin/axes, density px/m, atlas)
def quad(p,u,v,mat='wall',dens=26,atlas='rest'):
    """p corner, u,v edge vectors; normal = u x v"""
    quads.append(dict(p=np.array(p,float),u=np.array(u,float),v=np.array(v,float),mat=mat,dens=dens,atlas=atlas))
def box(x0,x1,y0,y1,z0,z1,faces='xXzZyY',mat='wall',dens=26):
    dx,dy,dz=x1-x0,y1-y0,z1-z0
    if 'x' in faces: quad((x0,y0,z0),(0,0,dz),(0,dy,0),mat,dens)
    if 'X' in faces: quad((x1,y0,z1),(0,0,-dz),(0,dy,0),mat,dens)
    if 'z' in faces: quad((x1,y0,z0),(-dx,0,0),(0,dy,0),mat,dens)
    if 'Z' in faces: quad((x0,y0,z1),(dx,0,0),(0,dy,0),mat,dens)
    if 'y' in faces: quad((x0,y0,z0),(dx,0,0),(0,0,dz),mat,dens)
    if 'Y' in faces: quad((x0,y1,z1),(dx,0,0),(0,0,-dz),mat,dens)
colliders=[]  # dict(type,x0..)/obb
def solid(x0,x1,z0,z1,h,kind): colliders.append(dict(x=(x0+x1)/2,z=(z0+z1)/2,hx=(x1-x0)/2,hz=(z1-z0)/2,a=0,h=h,kind=kind))
def collide(x0,x1,z0,z1,h,kind): solid(fx(x0),fx(x1),z0*K,z1*K,h*K,kind)      # photo units

# ------------------------------------------------ shell
EX0,EX1=fx(16.4),fx(22.6)                        # exit opening in the +Z wall
quad((XW,0,ZS),(XE-XW,0,0),(0,0,ZN-ZS),'floor',0,'floor')
quad((XW,SLAB,ZN),(XE-XW,0,0),(0,0,ZS-ZN),'ceil',26)
quad((XW,0,ZS),(0,0,ZN-ZS),(0,SLAB,0),'wall',26); quad((XE,0,ZN),(0,0,ZS-ZN),(0,SLAB,0),'wall',26)
# note: normals point into the hall
quads[-2]=dict(quads[-2],p=np.array([XW,0,ZS]),u=np.array([0,0,ZN-ZS]),v=np.array([0,SLAB,0.]))
quad((XW,0,ZN),(XE-XW,0,0),(0,SLAB,0),'wall',26)
quad((EX0,0,ZS),(XW-EX0,0,0),(0,SLAB,0)); quad((XE,0,ZS),(EX1-XE,0,0),(0,SLAB,0)); quad((EX1,SOF,ZS),(EX0-EX1,0,0),(0,SLAB-SOF,0))
RL=9.0
quad((EX0,0,ZS+RL),(EX1-EX0,0,0),(0,0,-RL),'conc',20); quads[-1]['p'][1]=1.1; quads[-1]['v'][1]=-1.1
quad((EX0,0,ZS+RL),(0,0,-RL),(0,2.6,0),'wall',20); quad((EX1,0,ZS),(0,0,RL),(0,2.6,0),'wall',20); quad((EX1,1.1,ZS+RL),(EX0-EX1,0,0),(0,1.5,0),'wall',20)
for a in((XW-.3,XE+.3,ZN-.3,ZN),(XW-.3,XW,ZN,ZS),(XE,XE+.3,ZN,ZS),(XW,EX0,ZS,ZS+.3),(EX1,XE,ZS,ZS+.3)): solid(a[0],a[1],a[2],a[3],3,'wall')
solid(EX0,EX1,ZS+.6,ZS+.9,1.2,'barrier')
# pillars
for k in KS:
    for i,zc in enumerate(ROWZ):
        x0,x1=PX0+S*k,PX1+S*k; near=(i in(2,3)) 
        box(x0,x1,0,SOF,zc-PL/2,zc+PL/2,'xXzZ','pillar',70 if near else 34)
        solid(x0,x1,zc-PL/2,zc+PL/2,3,'pillar')
# beams: along X over the pillar rows, across at pillar lines and mid span
XC=[(PX0+PX1)/2+S*k/2 for k in range(-6,8)]
XC=[x for x in XC if XW+.3<x<XE-.3]
for zc in ROWZ:
    z0,z1=zc-PL/2,zc+PL/2
    quad((XW,SOF,z0),(XE-XW,0,0),(0,0,PL),'beam',24)
    quad((XE,SOF,z0),(XW-XE,0,0),(0,SLAB-SOF,0),'beam',24); quad((XW,SOF,z1),(XE-XW,0,0),(0,SLAB-SOF,0),'beam',24)
bays=[]; ed=[ZN]+sum([[z-PL/2,z+PL/2] for z in ROWZ],[])+[ZS]
for i,x in enumerate(XC):
    main=min(abs(x-((PX0+PX1)/2+S*k)) for k in KS)<.01; s=SOF+.03 if main else SOF2+.02
    for a,b in zip(ed[::2],ed[1::2]):
        box(x-PW/2,x+PW/2,s,SLAB,a,b,'xXy','beam',24)
# ------------------------------------------------ lights
lamps=[]
xe=[XW]+XC+[XE]
LZ=[(ROWZ[0]+ZN)/2-.1,(ROWZ[0]+ROWZ[1])/2,(ROWZ[1]+ROWZ[2])/2+.35,3.08*K,(ROWZ[3]+ROWZ[4])/2,(ROWZ[4]+ZS)/2]
for zi,z in enumerate(LZ):
    for a,b in zip(xe[:-1],xe[1:]):
        g=1.0
        if zi in(0,5) and rnd.random()<.25: g=.0
        elif rnd.random()<.12: g=.72
        lamps.append(dict(x=(a+b)/2-(.25 if zi==3 else .0),z=z,len=1.2,g=g))
# ------------------------------------------------ pipes (polyline, radius, colour)
RED=(.19,.010,.016); CREAM=(.66,.62,.52); GAL=(.55,.55,.52)
pipes=[]
def pipe(pts,r,c,**k): pipes.append(dict(pts=[(float(p[0]),p[1]*K,min(ZS,max(ZN,p[2]*K))) for p in pts],r=r,c=c,**k))
MX=fx(7.02)
pipe([(XW,2.55,5.72),(MX-.12,2.55,5.72),(MX-.12,2.2,5.72)],.052,RED); pipe([(MX,2.2,-30),(MX,2.2,30)],.062,RED,flange=3.1)
pipe([(MX+.0,2.55,-10.8),(XE,2.55,-10.8)],.045,RED)
for a,b in zip(xe[:-1],xe[1:]):
    m=(a+b)/2+.35
    if m<MX: pipe([(m,2.60,5.72),(m,2.60,-.05),(m,2.52,-.05)],.021,RED,heads=[.33,.66],hang=1)
    else: pipe([(m,2.60,6.3),(m,2.60,.1),(m,2.52,.1)],.021,RED,heads=[.33,.66],hang=1)
    pipe([(m,2.60,-2.4),(m,2.60,-6.6),(m,2.52,-6.6)],.019,RED,heads=[.5],hang=1)
    pipe([(m,2.60,-10.2),(m,2.60,-15.6),(m,2.5,-15.6)],.019,RED,heads=[.5],hang=1)
    pipe([(m,2.60,8.6),(m,2.60,13.6),(m,2.52,13.6)],.019,RED,heads=[.5],hang=1)
pipe([(fx(-16.95),2.24,-19.2),(fx(-16.95),2.24,30)],.062,CREAM,flange=1.3); pipe([(fx(-16.80),2.17,-19.2),(fx(-16.80),2.17,30)],.018,CREAM)
for i,x in enumerate(map(fx,(13.4,13.62,14.2))): pipe([(x,2.18+.03*i,7.4),(x,2.18+.03*i,30)],.055-.012*i,GAL,flange=1.8)
pipe([(fx(15.0),0,7.6),(fx(15.0),2.25,7.6),(fx(15.0),2.25,30)],.055,CREAM,flange=1.6)

# ------------------------------------------------ bays, lines and floor paint
STRIP=.058
lines=[]     # x0,x1,z0,z1
marks=[]     # kind,text,x,z(centre),w,h,rot(0 read from +Z, 1 read from -Z)
bay=[]
PL_TXT=['QU 927/QS 4167','QJ 763/QA 254','QP 2937','QJ 1699','QG 2573','QH 9292','QA 4916','QN 3592','QM 7254','QX 178','QU 6730','QH 284','QS 1960','QL 6727','QE 756','QM 1264','QU 2373','QW 6636','QR 9402','QF 536','QC 9799']
def addrow(row,num0,ks,skip=()):
    f=FRONT[row]; d=DIRZ[row]
    for k in ks:
        for j in range(3):
            if (k,j) in skip: continue
            x0=S*k+BAYW*j; x1=x0+BAYW; n=num0-(3*k+j) if row in 'ACE' else num0+(3*k+j)
            z0,z1=sorted((f,f+d*BAYD)); bay.append(dict(row=row,k=k,j=j,n=n,x0=x0,x1=x1,f=f,d=d))
            lines.append((x0-STRIP/2,x0+STRIP/2,z0,z1)); 
            if j==2 or (k,j+1) in skip: lines.append((x1-STRIP/2,x1+STRIP/2,z0,z1))
            lines.append((x0,x1,f-STRIP/2,f+STRIP/2))
            t=PL_TXT[(n*7)%len(PL_TXT)]
            t={68:'',67:PL_TXT[0],66:PL_TXT[1],65:PL_TXT[2],69:PL_TXT[3],71:PL_TXT[4]}.get(n,t) if row=='A' else t
            lx=(x0+.46*K) if d<0 else (x1-.46*K); s=1 if d<0 else -1
            marks.append(('plate',t,lx,f+d*.215*K,.77*K,.35*K,0 if d<0 else 1))
            marks.append(('rsv','',lx-.01*s,f-d*.265*K,.74*K,.42*K,0 if d<0 else 1))
            marks.append(('num',str(n),(x0+1.36*K) if d<0 else (x1-1.36*K),f+d*.19*K,.46*K,.20*K,0 if d<0 else 1))
addrow('A',68,range(-3,3)); addrow('C',95,range(-3,2)); addrow('B',110,range(-3,3)); addrow('D',140,range(-3,2)); addrow('E',178,range(-3,3))
lines.append((fx(-8.6),fx(-7.9),-5.04*K,-4.96*K)); 
n_arrow=len(marks)
marks.append(('arrow','',-11.4,3.0,2.6,1.15,0)); marks.append(('arrow','',10.5,-13.0,2.6,1.15,1)); marks.append(('arrow','',-13.0,19.2,2.6,1.15,0))
marks.append(('drain','',-12.35,5.55,.62,.42,0)); marks.append(('drain','',4.0,-10.6,.62,.42,0))
marks[n_arrow:]=[(k,t,fx(x),z*K,w*K,h*K,q) for k,t,x,z,w,h,q in marks[n_arrow:]]

# ------------------------------------------------ cars: model, colour, nose x,z and heading (deg, 0 = nose toward +Z)
cars=[]
CAR_L=dict(x3=(4.648,1.881),vito=(5.14,1.928),wrx=(4.595,1.795),noah=(4.70,1.70),spade=(4.0,1.69),cla=(4.63,1.777),odyssey=(4.83,1.82),zio=(4.70,1.785),fiat=(3.57,1.627),bydsuv=(4.78,1.90),sorento=(4.81,1.90),a4=(4.73,1.842),civic=(4.39,1.878),xv=(4.48,1.80),bmw5=(4.94,1.868),hiace=(4.695,1.695))
WHITE=(.52,.525,.52); PEARL=(.56,.56,.535); BLACK=(.012,.012,.014); GREY=(.020,.022,.027); SILV=(.42,.43,.44); DGREY=(.012,.013,.017)
def put(m,c,x,z,h=0,plate='',tail=None,rim=(.55,.55,.56),rimt=0,bake=True):
    """x,z = nose centre, or tail centre if tail=True (photo units); cars themselves keep their real size"""
    x,z=fx(x),z*K
    L,W=CAR_L[m]; a=math.radians(h); ux,uz=math.sin(a),math.cos(a)
    if tail: cx,cz=x+ux*L/2,z+uz*L/2
    else: cx,cz=x-ux*L/2,z-uz*L/2
    if abs(uz)>.9: cz=min(max(cz,ZN+L/2+.12),ZS-L/2-.12)
    cars.append(dict(m=m,c=c,x=round(cx,3),z=round(cz,3),h=h,plate=plate,rim=rim,rt=rimt)); colliders.append(dict(x=cx,z=cz,hx=W/2-.02,hz=L/2-.02,a=a,h=1.5,kind='car',m=m))
BR=(.012,.012,.013)
put('x3',WHITE,4.70,.14,0.6,'QL 268',rim=BR,rimt=1)
put('spade',(.42,.60,.012),-6.72,-.50,0,'QG 2573',rim=BR,rimt=2)
put('vito',WHITE,1.10,-5.28,180,'QF 2828',tail=True,rim=BR,rimt=2)
put('wrx',GREY,-1.78,-5.45,181,'QS 5210',tail=True,rim=BR,rimt=1)
put('bmw5',DGREY,-4.35,-5.35,180,'QU 4079',tail=True,rimt=1)
put('bmw5',WHITE,9.22,-5.95,180,'QT 904',tail=True,rimt=1)
put('noah',PEARL,11.75,-5.35,180,'QT 862',tail=True)
put('bydsuv',BLACK,14.2,-5.5,180,'QD 6527',tail=True)
put('odyssey',SILV,-9.6,-5.4,180,'QP 1472',tail=True); put('a4',BLACK,-12.2,-5.3,180,'QZ 6234',tail=True)
put('zio',GREY,-17.32,-5.7,180,'QB 8966',tail=True); put('hiace',WHITE,-19.9,-5.2,180,'QZ 4138',tail=True); put('cla',BLACK,17.1,-5.3,180,'QH 712',tail=True)
put('sorento',GREY,-17.4,-.35,0,'QD 8306',rimt=1); put('fiat',WHITE,-22.4,-.4,0,'QJ 85')
put('a4',(.10,.012,.012),19.6,-.4,0,'QJ 324',rimt=1)
# row C (noses to the aisle, facing -Z)
put('zio',PEARL,1.18,6.36,180,'QA 4916',rimt=1); put('cla',WHITE,3.72,6.38,180,'QH 9292',rimt=1); put('odyssey',PEARL,6.18,6.42,180.5,'QN 3592',rimt=2)
put('a4',SILV,11.75,6.30,0,'QF 3483',tail=True,rimt=1)
put('a4',GREY,-1.7,6.75,180,'QF 2477',rimt=1); put('bydsuv',BLACK,-4.2,6.40,180,'QS 4742',rimt=1); put('fiat',(.44,.012,.025),-6.70,6.45,180,'QX 178')
put('sorento',(.010,.028,.066),-9.6,6.28,180,'QM 7254',rimt=1); put('civic',BLACK,-12.15,6.35,180,'QT 848',rimt=1,rim=BR); put('a4',BLACK,-14.6,6.30,180,'QX 1667',rimt=1)
put('noah',PEARL,-17.5,6.5,180,'QL 4537'); put('wrx',(.02,.05,.20),-22.6,6.5,180,'QN 723',rimt=1)
# east wall
put('noah',SILV,22.65,3.35,90,'QE 984',tail=True); put('xv',(.075,.16,.125),22.7,5.45,91,'QH 739',tail=True,rimt=1)
put('zio',GREY,24.9,-3.4,0,'QM 7665')
# row E (against the far wall) and D
put('hiace',BLACK,4.15,-16.4,0,'QP 6528'); put('sorento',BLACK,9.2,-16.5,0,'QA 334',rimt=1); put('civic',GREY,-6.7,-16.5,0,'QJ 501'); put('noah',WHITE,-14.9,-16.4,0,'QV 1674'); put('xv',SILV,14.2,-16.5,0,'QU 942'); put('spade',WHITE,-1.7,-16.5,0,'QP 4674'); put('bmw5',BLACK,-20,-16.4,0,'QH 34',rimt=1); put('odyssey',WHITE,19.5,-16.4,0,'QU 6780')
put('wrx',(.40,.02,.02),-9.6,11.6,0,'QE 8608',tail=True); put('hiace',WHITE,3.75,11.5,0,'QV 3492',tail=True); put('cla',SILV,-14.6,11.6,0,'QL 82',tail=True); put('x3',BLACK,9.2,11.5,0,'QE 6519',tail=True,rimt=1); put('xv',WHITE,-1.75,12.0,0,'QF 950',tail=True); put('sorento',WHITE,-20,11.5,0,'QX 7671',tail=True)

# ------------------------------------------------ clutter: (shape, x,y,z centre-bottom, size, yaw, colour, label)
props=[]
PZ=0      # extra shift of the pile that is being placed
def prop(kind,x,z,sx,sy,sz,c,y=0,yaw=0,label=None,**k): props.append(dict(kind=kind,x=fx(x),y=y*K,z=z*K+PZ,s=(sx*K,sy*K,sz*K),c=c,yaw=yaw,label=label,**k))
CARD=(.42,.27,.14); PLY=(.50,.34,.19); BIN=(.50,.53,.55)
# pile behind bay 67 (bay is shallower than first assumed, so the pile sits a little further back to stay clear of the car)
PZ=-.34
prop('box',4.05,-5.75,2.35,1.12,.55,PLY,label='ply'); solid(fx(2.9),fx(5.2),-6.05*K+PZ,-4.54,1.0,'junk')
prop('ladder',3.22,-5.33,.52,1.52,.30,(.42,.24,.10),yaw=4)
prop('box',3.05,-4.62,.40,.24,.30,(.55,.36,.10),label='jp'); prop('box',3.55,-4.66,.52,.36,.36,CARD,label='50'); prop('box',4.25,-4.70,.62,.34,.40,(.20,.20,.24),label='check'); prop('box',3.75,-5.1,.9,.34,.5,(.03,.05,.12)); prop('box',3.0,-5.08,.5,.45,.5,(.02,.02,.025))
prop('bag',2.98,-4.85,.62,.50,.50,(.018,.018,.022),y=.22); prop('bag',3.36,-4.8,.36,.22,.34,(.02,.08,.30),y=.33); prop('box',3.72,-5.02,.42,.30,.30,(.06,.26,.42),y=.36,yaw=18,label='flower',tilt=14); prop('box',4.12,-4.98,.46,.26,.36,(.55,.03,.04),y=.36,yaw=-10,label='nian',tilt=-8)
prop('bag',4.32,-5.15,.42,.32,.36,(.62,.62,.64),y=.60); prop('bag',4.0,-5.2,.36,.28,.3,(.30,.34,.50),y=.66); prop('box',4.62,-5.2,.45,.26,.35,CARD,y=.62,yaw=12); prop('bag',4.7,-4.95,.40,.34,.36,(.20,.20,.21),y=.3)
PZ=0
prop('jug',2.62,-4.28,.20,.33,.20,(.70,.72,.70)); prop('jug',2.80,-4.12,.24,.36,.22,(.72,.73,.70))
# red beer cartons by pillar G and storage in bay 65/64
prop('box',8.17,-.56,.46,.35,.30,(.55,.015,.02),label='beer'); prop('box',8.17,-.56,.46,.35,.30,(.55,.015,.02),y=.35,label='beer'); collide(7.93,8.41,-.72,-.40,.7,'junk')
xx=8.35
for i,(w,h,c) in enumerate([(.6,.42,BIN),(.62,.44,(.45,.50,.60)),(.7,.40,(.50,.52,.53)),(.62,.44,(.16,.24,.50)),(.66,.40,(.55,.40,.45)),(.6,.42,BIN)]):
    prop('bin',xx+w/2,-3.05+.12*i,w,h,.46,c); prop('bin' if i%2 else 'box',xx+w/2,-3.1+.12*i,w*.92,h*.85,.42,[(.03,.03,.035),(.50,.18,.16),(.45,.46,.47),(.03,.03,.035),(.35,.36,.38),(.40,.27,.14)][i],y=h+.01); xx+=w+.03
prop('bag',8.55,-2.62,.42,.34,.36,(.02,.07,.40)); prop('bag',8.86,-2.5,.36,.28,.34,(.55,.07,.04)); prop('bag',9.2,-2.42,.40,.32,.34,(.03,.28,.07)); prop('bag',9.7,-3.0,1.3,.22,.6,(.55,.56,.50),y=.80); prop('bag',11.0,-2.7,1.0,.35,.6,(.60,.60,.58),y=.80)
collide(8.35,12.3,-3.45,-2.2,1,'junk')
prop('case',11.2,-.95,.78,.30,.52,(.02,.02,.024)); prop('case',11.2,-.95,.74,.28,.50,(.03,.03,.035),y=.31); prop('case',11.95,-1.0,.62,.30,.48,(.05,.05,.06)); prop('box',12.45,-1.0,.40,.55,.4,(.55,.55,.54)); prop('bag',11.1,-1.1,.7,.35,.5,(.45,.02,.05),y=.60); prop('bag',11.9,-1.2,1.0,.9,.7,(.20,.21,.22),y=.32); prop('bag',12.2,-1.3,.6,.4,.5,(.04,.04,.045),y=.9)
collide(10.8,12.7,-1.6,-.6,1,'junk')
# behind pillar G, back corner of bay 66
prop('tyre',7.72,-3.95,.62,.21,.62,(.02,.02,.02)); prop('box',7.70,-3.95,.30,.24,.24,(.05,.05,.07),y=.21,label='jp'); prop('box',7.72,-3.95,.24,.20,.22,(.70,.70,.68),y=.45); prop('box',6.98,-4.95,.52,.24,.32,(.66,.66,.64),label='lemon',yaw=6); prop('bin',7.6,-4.75,.42,.36,.36,BIN); prop('box',7.62,-4.75,.40,.24,.34,(.60,.60,.55),y=.37); prop('box',8.25,-4.7,.44,.62,.4,(.60,.05,.03),y=.45,label='fashion'); prop('box',8.25,-4.7,.46,.45,.42,CARD)
collide(6.75,8.5,-5.1,-3.65,.9,'junk')
# far bays on the left (photo 6312)
prop('case',-12.55,-4.75,.44,.66,.27,(.02,.10,.15)); prop('case',-12.05,-4.75,.50,.70,.30,(.045,.012,.07)); collide(-12.8,-11.8,-4.95,-4.55,.7,'junk')
prop('bin',-14.7,-3.3,.7,.24,.45,(.35,.38,.42)); prop('jug',-14.9,-3.3,.2,.3,.2,(.70,.72,.74),y=.24); prop('jug',-14.6,-3.3,.22,.28,.2,(.72,.70,.68),y=.24); prop('box',-15.25,-3.4,.6,.03,.4,(.75,.75,.74),y=.5); prop('box',-15.25,-3.4,.6,.03,.4,(.75,.75,.74),y=.1); prop('bag',-15.3,-3.4,.35,.32,.3,(.60,.16,.03),y=.53); prop('jug',-15.05,-3.4,.24,.3,.22,(.75,.73,.68),y=.53); prop('box',-15.2,-3.4,.5,.3,.3,(.03,.05,.20),y=.13); prop('jug',-15.6,-3.2,.22,.3,.2,(.55,.45,.25)); prop('bag',-15.2,-3.45,.45,.3,.3,(.60,.52,.45),y=.85); prop('box',-13.9,-3.2,.5,.07,.12,(.45,.02,.03))
collide(-15.75,-14.3,-3.65,-3.0,1.1,'junk')
prop('bin',26.9,.2,.62,.78,.62,(.012,.012,.013)); collide(26.6,27.2,-.1,.5,.8,'junk')
prop('bag',25.9,.3,.9,.4,.6,(.04,.045,.05)); prop('box',25.2,.35,.5,.3,.4,(.08,.12,.2))
prop('box',-27.2,-13,1.2,1.0,.8,CARD); prop('box',-27.2,-11.8,1.0,.8,.8,PLY,label='ply'); collide(-28,-26.4,-13.6,-11.3,1,'junk')

# ------------------------------------------------ signs: (label, centre x,y,z, normal dir, w,h)
signs=[]
zfA=ROWZ[2]+PL/2; zfC=ROWZ[3]-PL/2
def sign(l,x,y,z,n,w,h): signs.append(dict(l=l,p=(x,y*K,z),n=n,w=w*K,h=h*K))
for k in KS:
    xm=(PX0+PX1)/2+S*k
    if k in(0,): sign('arrow',xm,1.80,zfA+.012,'+z',.455,.455); sign('scuff',PX1+.004,.34,ROWZ[2]+.22,'+x',.40,.62); sign('scuff',xm+.12,.42,zfA+.004,'+z',.20,.55)
    elif k==3: sign('out',xm,1.80,zfA+.012,'+z',.46,.46)
    else: sign('G',xm+.0,1.80,zfA+.004,'+z',.20,.22); sign('notice',xm+.02,1.36,zfA+.006,'+z',.24,.36 if k!=-1 else .20)
    sign('G',xm,1.80,zfC-.004,'-z',.20,.22); sign('notice',xm,1.36,zfC-.006,'-z',.22,.33)
    sign('G',xm,1.80,ROWZ[1]-PL/2-.004,'-z',.20,.22); sign('G',xm,1.8,ROWZ[0]+PL/2+.004,'+z',.20,.22)
    if k in(-1,1,2): sign('warn',PX0+S*k-.004,1.62,ROWZ[2]-.02,'-x',.62,.24)
    if k in(-2,0,1): sign('warn',PX0+S*k-.004,1.62,ROWZ[1],'-x',.62,.24)
sign('arrow',(PX0+PX1)/2-2*S,1.80,ROWZ[1]+PL/2+.012,'+z',.46,.46)
for x in(-22,-14,-3.2,6.0,12.5): sign('warn',fx(x),1.75,ZN+.004,'+z',.9,.34)
sign('exit',fx(18.4),2.17,ZN+.05,'+z',.52,.2); sign('door',fx(18.4),1.02,ZN+.03,'+z',.95,2.04); sign('reel',fx(20.0),1.35,ZN+.12,'+z',.62,.62)
sign('exit',(EX0+EX1)/2,2.16,ZS-.03,'-z',.6,.2)
sign('warn',XE-.004,1.7,-6,'-x',.9,.34); sign('headroom',(EX0+EX1)/2,2.55,ZS-.02,'-z',2.0,.3)
def flat_quads(atlas): return [q for q in quads if q['atlas']==atlas]
def pack(size=2048,pad=3,scale=1.0):
    """shelf-pack lightmap charts (atlas 'rest')"""
    L=[]
    for i,q in enumerate(quads):
        if q['atlas']!='rest': continue
        w=max(4,int(round(np.linalg.norm(q['u'])*q['dens']*scale))); h=max(4,int(round(np.linalg.norm(q['v'])*q['dens']*scale)))
        rot=h>w; L.append((min(w,h),max(w,h),i,rot))
    L.sort(key=lambda t:(-t[0],-t[1])); x=y=pad; sh=0
    for h,w,i,rot in L:
        w=min(w,size-2*pad)
        if x+w+pad>size: x=pad; y+=sh+pad; sh=0
        quads[i]['lm']=(x,y,w,h,rot); x+=w+pad; sh=max(sh,h)
    return y+sh+pad
if __name__=='__main__':
    for s in(1.0,.95,.9,.85,.8,.75,.7): 
        h=pack(scale=s); print('scale',s,'height',h)
    print(len(quads),'quads',len(cars),'cars',len(props),'props',len(bay),'bays',len(lamps),'lamps',len(colliders))
    # nothing may stand inside something else after a change of scale
    def corners(c): a=c['a'];u=np.array([math.cos(a),-math.sin(a)]);v=np.array([math.sin(a),math.cos(a)]);o=np.array([c['x'],c['z']]);return u,v,np.array([o+u*i*c['hx']+v*j*c['hz'] for i,j in((1,1),(1,-1),(-1,-1),(-1,1))])
    def depth(a,b):
        ua,va,A=corners(a);ub,vb,B=corners(b); return min(min((A@n).max(),(B@n).max())-max((A@n).min(),(B@n).min()) for n in(ua,va,ub,vb))
    bad=[(a.get('m',a['kind']),b.get('m',b['kind']),round(a['x'],2),round(a['z'],2),round(depth(a,b),2)) for i,a in enumerate(colliders) for b in colliders[i+1:] if 'car' in(a['kind'],b['kind']) and depth(a,b)>.02]
    print('overlaps:',bad or 'none')
