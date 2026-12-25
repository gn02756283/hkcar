import numpy as np
from carsdf import *
MAT=dict(black=((.035,.035,.038),.62),gloss=((.012,.012,.014),.12),chrome=((.80,.81,.82),.16),glass=((.028,.033,.034),.04),
 white=((.8,.8,.8),.4),amber=((.75,.33,.05),.2),red=((.55,.02,.03),.3),gap=((.012,.012,.012),.7))
def cov(d,px): return np.clip(.5-d/px,0,1)
def seg(x,z,a,b):
    ax,az=a;bx,bz=b; t=np.clip(((x-ax)*(bx-ax)+(z-az)*(bz-az))/((bx-ax)**2+(bz-az)**2),0,1)
    return np.hypot(x-ax-t*(bx-ax),z-az-t*(bz-az))
def paint(c,x,y,z,n,px):
    """-> rgb(linear-ish sRGB values), alpha(1=not body paint), rough"""
    y=np.abs(y); rgb=np.zeros(x.shape+(3,)); al=np.zeros(x.shape); ro=np.full(x.shape,.24)
    def over(col,r,k):
        nonlocal rgb,al,ro
        k=np.clip(k,0,1); col=np.asarray(col); rgb=rgb*(1-k[...,None])+col*k[...,None]; al=al*(1-k)+k; ro=ro*(1-k)+r*k
    def mat(m,k): over(*MAT[m],k)
    _,a1,b1,a2,b2=c.terms(x,y,z); bz=np.maximum(np.maximum(c.belt(x),np.where(x<c.gh[0][0]+.1,9,0)),np.where(x>c.L*.8,c.gh[-1][1],0)); w=c.halfw(x)
    up=z>bz+.01; gh=(np.maximum(a2,b2)<np.maximum(a1,b1)+.015)|(z>bz+.05)
    side=(b1>-.045)&(n[...,1]>.45); gside=(b2>-.03)&(a2<-.02)
    bz_=c.belt(x); line=lambda d,wd=.0035: cov(d-wd,px*1.1)
    # --- lower body
    if c.p.get('roof'): mat('gloss',np.where(z>bz-.01,cov(-(z-(bz+.0)),px),0))
    if c.clad: 
        k=cov(z-(c.gc+c.clad+.05),px*2)
        for cx in(c.xf,c.xr): k=np.maximum(k,cov(np.hypot(x-cx,z-c.rw)-(c.rw+c.arch+.055),px*2)*(y>w-.16))
        mat('black',k*(z<bz-.1))
    mat('black',cov(z-(c.gc+.035),px*3)*.9)
    for q in c.p.get('doors',[]):
        xb,xt=q[0],q[0]
        zt=c.belt(np.array([xb]))[0]
        dx=q[1]-q[0]
        d=seg(x,z,(q[0],zt+.01),(q[1],c.gc+.16)); 
        for cx in(c.xf,c.xr): d=np.where(np.hypot(x-cx,z-c.rw)<c.rw+c.arch+.03,1,d)
        mat('gap',line(d)*side)
    ds=c.p.get('doors',[])
    if ds:
        mat('gap',line(seg(x,z,(ds[0][1],c.gc+.16),(min(ds[-1][1],c.xr-c.rw-.06),c.gc+.16)))*side)
        mat('gap',line(seg(x,z,(ds[0][0]-.35,bz.max() if 0 else c.belt(np.array([ds[0][0]]))[0]-.03),(ds[0][0],c.belt(np.array([ds[0][0]]))[0]-.01)))*side)
    if c.p.get('rail'): mat('gap',line(seg(x,z,(ds[1][0]+.1,c.rail),(c.L-.35,c.rail)),.007)*side)
    for hx,hz in c.p.get('handles',[]):
        qx=np.abs(x-hx)-.085;qz=np.abs(z-hz)-.006; d=np.hypot(np.maximum(qx,0),np.maximum(qz,0))-.012
        sh=np.hypot((x-hx)/.075,(z-hz+.004)/.034)-1
        over((.02,.02,.02),.4,.55*np.clip(-sh*1.6,0,1)*side); k=cov(d,px)*side
        rgb=rgb*(1-k[...,None]);al=al*(1-k);ro=ro*(1-k)+.2*k
        mat('gap',cov(seg(x,z,(hx-.085,hz-.02),(hx+.085,hz-.02))-.003,px)*side*.8)
    # hood shut lines
    cow=c.gh[1][0]; top=(a1>-.09)&(n[...,2]>.08)&(z>bz_-.16)&(x<cow+.15)
    mat('gap',.75*line(np.abs(y-(w-.115-.10*(1-x/cow))),.005)*top*(x>.20))
    mat('gap',line(np.abs(x-(.20+.35*(y/w)**2.5)))*(n[...,2]>.02)*(y<w-.2)*(x<cow)*(z>bz_-.10))
    mat('black',cov(np.abs(x-(cow-.02+.10*(y/w)**2))-.07,px)*top*(y<w-.10))      # wiper cowl
    # trunk/hatch lines
    rr=(n[...,0]>.25)&(x>c.L-.9)&~up
    if c.p.get('split'): mat('gap',line(y,.004)*(n[...,0]>.4)*(z>.45)*(x>c.L-.6))
    mat('gap',line(np.abs(y-(w-.17)))*rr*(z>.5)); mat('gap',line(np.abs(z-.5))*rr*(y<w-.17))
    if c.p.get('stripe'): mat('gloss',cov(np.abs(z-sum(c.stripe)/2)-(c.stripe[1]-c.stripe[0])/2,px)*side)
    # --- lamps, grilles
    for end,sgn in(('front',-1),('rear',1)):
        s=c.scoord(x,y,'f' if sgn<0 else 'r'); face=(n[...,0]*sgn>-.12)&((x<1.05) if sgn<0 else (x>c.L-1.05))
        for ft in c.p.get(end,[]):
            m,pg,r=ft[:3]; ex=ft[3] if len(ft)>3 else None
            if m in('fog','pipes') or ex=='round':
                for q in pg:
                    d=np.hypot(s-q[0],z-q[1])-r
                    if m=='pipes': mat('chrome',cov(d,px)*face); mat('gap',cov(d+.010,px)*face)
                    else:
                        mat('chrome',cov(d-.008,px)*face); t=np.hypot(s-q[0],z-q[1])/r
                        over((.10,.10,.11),.05,cov(d,px)*face); over((.85,.86,.88),.06,np.clip(1.1-np.abs(t-.45)*4,0,1)*cov(d,px)*face*.8)
                        over((1,1,1),.06,np.clip(1-t*4.5,0,1)*face)
                continue
            P=np.array(pg,float); cen=P.mean(0); d=poly_sdf(P,s,z)-r*.6; k=cov(d,px)*face
            u=(s-P[:,0].min())/np.ptp(P[:,0]); v=(z-P[:,1].min())/np.ptp(P[:,1])
            if m in('slats','mesh'):
                over(*MAT['gap'],k)
                if ex=='v': q=np.abs((s/.030)%1-.5)*2
                elif m=='mesh': q=np.minimum(np.abs(((s+z*.6)/.026)%1-.5),np.abs(((s-z*.6)/.026)%1-.5))*2; q=1-q
                else: q=np.abs((z/.034)%1-.5)*2
                over((.10,.10,.105),.28,k*np.clip((q-.45)*3,0,1))
            elif m=='lamp':
                over((.045,.047,.05),.05,k); over((.012,.012,.012),.1,k*np.clip(1+d/.010,0,1))
                kk=k*np.clip(-d/.012-.6,0,1)
                over((.33,.34,.36),.06,kk*(.25+.55*np.clip(v*1.3-.25,0,1)))
                span=np.ptp(P[:,0]); hz=np.ptp(P[:,1])
                for i,t0 in enumerate((.26,.52)):
                    cz=np.interp(P[:,0].min()+t0*span,np.sort(P[:,0]),P[np.argsort(P[:,0]),1])*.35+cen[1]*.65
                    t=np.hypot(s-(P[:,0].min()+t0*span),z-cz)/(hz*.27)
                    over((.02,.02,.025),.03,kk*np.clip((1-t)*6,0,1)); over((.75,.78,.82),.03,kk*np.clip(1-np.abs(t-.95)*7,0,1)*.9); over((.55,.62,.75),.02,kk*np.clip(1-t*2.2,0,1)*.8)
                over((.93,.95,1),.05,kk*np.clip(1-np.abs(d+.026)/.006,0,1)*(z<cen[1]+.01)*.75)
                over((.62,.30,.06),.1,kk*np.clip((u-.80)*8,0,1)*.65)
            elif m=='tail':
                over((.36,.012,.018),.06,k); over((.10,.0,.004),.06,k*np.clip(1+d/.012,0,1))
                over((.72,.05,.045),.06,k*np.clip(1-np.abs(((s*1.0+z*.8)/.05)%1-.5)*3.2,0,1)*.35)
                over((.78,.70,.68),.08,k*np.clip(1-np.abs(v-.38)*7,0,1)*(u>.15)*(u<.55)*.55)
            else: mat(m,k)
    # --- greenhouse
    pw=.0
    dl=c.p.get('winr',(0,99)); edge=np.maximum(a2+.060,bz+.030-z)        # side glass outline
    A=c.gh[1][0]
    edge=np.maximum(edge,np.maximum(dl[0]-x,x-dl[1])); 
    edge=np.where(c.ghp[-1][0]-x<.0,1,edge)
    zz=np.clip((z-bz)/.5,0,1)
    mat('gloss',cov(edge-.022,px)*gside*(z>bz)*(n[...,1]>.3))
    k=cov(edge,px)*gside*(n[...,1]>.3)
    for pb,pt,hw in c.p.get('pil',[]):
        k=k*cov(-(np.abs(x-(pb+(pt-pb)*zz))-hw*.55),px)
    gl=np.array(MAT['glass'][0]); grad=1+1.6*np.clip((z-bz)/.45,0,1)[...,None]
    over(gl*grad,.04,k)
    gm=k.copy()
    # hint of seats / far windows behind side glass
    # windscreen and rear glass
    crown=c.ghp[np.argmax(c.ghp[:,1])]; 
    prof=c.ghp; ang=np.arctan2(np.gradient(prof[:,1]),np.gradient(prof[:,0]))
    f=prof[:,0]<crown[0]; steep=f&(ang>np.radians(17)); xw1=prof[steep,0].max(); zw1=prof[steep,1].max()
    hwz=w*c.ghw-c.th*np.maximum(z-bz,0)
    dw=np.maximum(np.maximum(y-(hwz-.075),x-xw1+.02-.06*(y/w)**2),bz+.035-z-.02)
    fw=(a2>-.035)&(a2<.03)&(n[...,0]<-.12)&(x<xw1+.1)&(z>bz)
    mat('gloss',cov(dw-.03,px)*fw); kw=cov(dw,px)*fw; over(gl*(1.0+1.2*np.clip((z-bz)/.5,0,1)[...,None]),.03,kw)
    gm=np.maximum(gm,kw)
    over((.02,.02,.022),.03,cov(np.hypot(y/.11,(z-(zw1-.06))/.028)*.028-.028,px*2)*kw); gm=gm*(1-cov(np.hypot(y/.11,(z-(zw1-.06))/.028)*.028-.028,px*2))
    if c.p.get('rglass'):
        z0,z1,yw=c.rglass; d=np.maximum(np.maximum(z0-z,z-z1),y-yw+.12*np.clip((z-z0)/(z1-z0),0,1)); fr=(n[...,0]>.4)&(x>c.L*.75)
        q=np.hypot(np.maximum(d+.05,0),0)-.05
    else:
        r=(prof[:,0]>crown[0])&(ang<np.radians(-16)); xr0=prof[r,0].min()
        d=np.maximum(np.maximum(y-(hwz-.085),xr0+.05-x+.05*(y/w)**2),bz+.03-z); fr=(a2>-.035)&(a2<.03)&(n[...,0]>.10)&(x>xr0-.1)&(z>bz)
        q=d
    mat('gloss',cov(q-.025,px)*fr); over(gl*1.4,.05,cov(q,px)*fr); gm=np.maximum(gm,cov(q,px)*fr)
    if c.p.get('brake3'): over((.4,.02,.02),.1,cov(np.maximum(np.abs(z-c.brake3)-.018,y-.22),px)*(n[...,0]>.2)*(x>c.L*.8)); gm=gm*(1-cov(np.maximum(np.abs(z-c.brake3)-.018,y-.22),px)*(x>c.L*.8))
    # mirrors in black/paint: lower half dark
    if 'mirror' in c.p:
        my=c.halfw(np.array([c.mirror[0]]))[0]*c.ghw
        mr=y>my+.055; mr&=(np.abs(x-c.mirror[0])<.16)&(z>c.mirror[1]-.14); gm=gm*(1-mr)
        mat('gloss',cov(-(x-c.mirror[0]-.045),px)*mr); mat('black',cov(z-(c.mirror[1]-.035),px)*mr)
    # arch interior
    for cx in(c.xf,c.xr):
        r=np.hypot(x-cx,z-c.rw); mat('gap',cov(r-(c.rw+c.arch-.002),px)*(z<c.rw+c.rw+.1)*(y<w-.12))
    ao=.45+.55*sstep(.05,.55,z)
    ao=ao*np.where(n[...,2]<-.2,.6,1)
    return rgb,al,ro,ao,gm
