"""Low-poly car interiors (car space: x nose->tail, y lateral with +y = car's left, z up)."""
import numpy as np, math
SEAT=dict(x3=(.085,.08,.075),noah=(.13,.125,.12),odyssey=(.22,.20,.175),vito=(.07,.07,.075),hiace=(.10,.10,.11),fiat=(.20,.18,.16),spade=(.09,.09,.09))
ROWS=dict(noah=3,odyssey=3,hiace=3,vito=1)
def bpillar(c):
    q=[p[0] for p in c.p.get('pil',[]) if p[0]>c.gh[1][0]+.9]; return min(q) if q else c.gh[1][0]+1.25
def cabin(c):
    P=[];N=[];C=[];T=[]; n=[0]
    def add(p,nr,col,ao,t):
        p=np.asarray(p,float); k=len(p); P.append(p); nr=np.broadcast_to(np.asarray(nr,float),(k,3)); N.append(nr/np.maximum(np.linalg.norm(nr,axis=1,keepdims=True),1e-9))
        C.append(np.concatenate([np.broadcast_to(np.asarray(col,float),(k,3)),np.broadcast_to(np.asarray(ao,float).reshape(-1,1) if np.ndim(ao) else ao,(k,1))],1))
        t=np.asarray(t); f=np.cross(p[t[:,1]]-p[t[:,0]],p[t[:,2]]-p[t[:,0]]); s=(f*nr[t[:,0]]).sum(1)<0; t[s]=t[s][:,::-1]; T.append(t+n[0]); n[0]+=k
    def quad(a,b,d,e,nr,col,ao): add([a,b,d,e],nr,col,ao,[(0,1,2),(0,2,3)])
    belt=float(c.belt(np.array([c.L*.5]))[0]); roof=float(c.ghp[:,1].max()); B=bpillar(c); hw=c.W/2*c.ghw
    top=min(belt+(.31 if roof<1.6 else .36),roof-.16)
    aoz=lambda z:np.clip(.30+.42*(z-(belt-.45))/.6,.22,.72)
    def loft(secs,cy,col,m=12):
        """stack of rounded rectangles: (x,z,half depth,half width)"""
        a=np.arange(m)/m*2*np.pi+np.pi/m; e=.55; ux=np.sign(np.cos(a))*np.abs(np.cos(a))**e; uy=np.sign(np.sin(a))*np.abs(np.sin(a))**e
        p=[];nn=[]; k=len(secs)
        for i,(x,z,d,w) in enumerate(secs):
            p.append(np.stack([x+ux*d,cy+uy*w,np.full(m,z)],-1)); tz=(-.8 if i==0 else .8 if i==k-1 else 0); nn.append(np.stack([np.cos(a),np.sin(a),np.full(m,tz)],-1))
        t=[]
        for i in range(k-1):
            for j in range(m): q=(j+1)%m; t+=[(i*m+j,i*m+q,(i+1)*m+q),(i*m+j,(i+1)*m+q,(i+1)*m+j)]
        p=np.concatenate(p); add(p,np.concatenate(nn),col,aoz(p[:,2]),t)
        x,z,d,w=secs[-1]; b=(k-1)*m; add(p[b:b+m],(0,0,1),col,float(aoz(z)),[(0,j,j+1) for j in range(1,m-1)])
    S=SEAT.get(c.name,(.045,.045,.048)); D=(.030,.030,.032); z0=belt-.46
    def seat(xs,cy,w,heads):
        r=lambda z:xs+.24*(z-z0); s=top-.19
        loft([(r(z0)+.06,z0-.05,.075,w*.86),(r(z0+.2)+.06,z0+.2,.075,w),(r(s-.12)+.06,s-.12,.062,w*.98),(r(s-.03)+.06,s-.03,.050,w*.80),(r(s)+.06,s,.030,w*.66)],cy,S)
        for h in heads:
            loft([(r(s)+.055,top-.185,.035,.085),(r(s)+.045,top-.14,.052,.128),(r(s)+.045,top-.04,.050,.122),(r(s)+.05,top,.028,.095)],cy+h,S,10)
        loft([(xs-.24,z0-.20,.29,w*.95),(xs-.24,z0-.06,.29,w),(xs-.25,z0-.02,.24,w*.85)],cy,S)
    xs=B-(.13 if c.name=='fit' else .42); off=hw*.46
    for y in(-off,off): seat(xs,y,.245,(0,))
    R=ROWS.get(c.name,2); xr=xs
    for i in range(1,R):
        xr=min(xs+.88*i,c.L-.62 if R>2 else c.xr-.12)
        if R==3 and i==1:
            for y in(-off,off): seat(xr,y,.25,(0,))
        else: seat(xr,0,hw-.22,(-off,0,off) if R==2 else(-off,off))
    # floor, load area, bulkhead
    xc=c.gh[1][0]; f=c.gc+.17; x1=c.L-.28
    quad((xc,-hw+.08,f),(x1,-hw+.08,f),(x1,hw-.08,f),(xc,hw-.08,f),(0,0,1),D,.25)
    if c.name=='vito': quad((B+.10,-hw+.05,f),(B+.10,hw-.05,f),(B+.10,hw-.05,roof-.06),(B+.10,-hw+.05,roof-.06),(1,0,0),(.12,.12,.12),.35); quad((B+.09,-hw+.05,f),(B+.09,hw-.05,f),(B+.09,hw-.05,roof-.06),(B+.09,-hw+.05,roof-.06),(-1,0,0),(.10,.10,.10),.35)
    if R==2:
        xa=xr+.24*(top-.25-z0)+.07; zb=belt-.035; xe=max(xa+.05,min(c.gh[-1][0]-.06,c.L-.22)); quad((xa,-hw+.09,zb),(xe,-hw+.13,zb),(xe,hw-.13,zb),(xa,hw-.09,zb),(0,0,1),D,.55)
    if c.name=='fit': return np.concatenate(P),np.concatenate(N),np.concatenate(C),np.concatenate(T),dict(b=round(belt,3),z=round(c.L/2-B,3))      # detailed cockpit is built in js/cockpit.js
    # dashboard: extruded profile, binnacle, screen, wheel
    zc=float(c.belt(np.array([xc]))[0]); xd=max(B-.98,xc+.30); w=hw-.06
    pr=[(c.gh[0][0]+.10,zc-.05),(xc+.10,zc-.005),(xd-.12,zc+.015),(xd-.03,zc-.02),(xd,zc-.10),(xd-.02,zc-.26),(xd-.16,zc-.46)]
    for a,b in zip(pr[:-1],pr[1:]):
        nr=(-(b[1]-a[1]),0,b[0]-a[0]); nr=nr if nr[2]>=0 else (abs(nr[0]),0,nr[2]); wa=w-.05
        quad((a[0],-wa,a[1]),(b[0],-wa,b[1]),(b[0],wa,b[1]),(a[0],wa,a[1]),nr,(.034,.034,.036),.62 if nr[2]>.05 else .38)
    dy=-off          # right-hand drive
    loft([(xd-.13,zc-.02,.12,.19),(xd-.13,zc+.045,.115,.18),(xd-.14,zc+.065,.07,.14)],dy,(.028,.028,.030))
    quad((xd+.004,-.13,zc-.10),(xd+.004,.13,zc-.10),(xd-.03,.13,zc+.07),(xd-.03,-.13,zc+.07),(1,0,.2),(.02,.021,.024),.6); quad((xd-.004,-.13,zc-.10),(xd-.004,.13,zc-.10),(xd-.038,.13,zc+.07),(xd-.038,-.13,zc+.07),(-1,0,.2),D,.6)
    quad((xc+.14,.30,zc+.006),(xc+.24,.30,zc+.012),(xc+.24,.45,zc+.012),(xc+.14,.45,zc+.006),(0,0,1),(.62,.62,.58),.8)      # permit / receipt on the dash
    cx,cz=xd+.13,zc-.055; tl=math.radians(26); e1=np.array([0,1.,0]); e2=np.array([math.sin(tl),0,math.cos(tl)]); ax=np.cross(e1,e2); m,k=20,6; p=[];nn=[];t=[]
    for i in range(m):
        a=2*math.pi*i/m; d=e1*math.cos(a)+e2*math.sin(a)
        for j in range(k): b=2*math.pi*j/k; v=d*math.cos(b)+ax*math.sin(b); p.append(np.array([cx,dy,cz])+d*.182+v*.017); nn.append(v)
    for i in range(m):
        for j in range(k): a,b=i*k+j,i*k+(j+1)%k; q,s=((i+1)%m)*k+j,((i+1)%m)*k+(j+1)%k; t+=[(a,b,s),(a,s,q)]
    add(p,nn,(.026,.026,.028),.7,t)
    o=np.array([cx-.02,dy,cz])
    for s in(1,-1):
        for u,v in((e1,e2),(-e1,e2),(-e2,e1)): quad(o+v*.030,o+u*.175+v*.018,o+u*.175-v*.018,o-v*.030,ax*s,(.03,.03,.032),.6)
        q=[o+ax*s*.02+(e1*math.cos(a)+e2*math.sin(a))*.068 for a in np.arange(10)/10*2*np.pi]; add(q,ax*s,(.03,.03,.032),.65,[(0,j,j+1) for j in range(1,9)])
    # rear-view mirror
    pf=c.ghp; i=np.argmax(pf[:,1]); f=pf[:i+1]; an=np.arctan2(np.gradient(f[:,1]),np.gradient(f[:,0])); st=f[an>np.radians(17)]; xm,zm=st[:,0].max(),st[:,1].max()
    loft([(xm+.05,zm-.135,.014,.10),(xm+.05,zm-.10,.018,.115),(xm+.05,zm-.07,.014,.10)],0,(.02,.02,.021),10)
    return np.concatenate(P),np.concatenate(N),np.concatenate(C),np.concatenate(T),dict(b=round(belt,3),z=round(c.L/2-B,3))
