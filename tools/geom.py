"""Triangle soups (pos, nrm, uv, col) for clutter, pipes, lamps and wheels. three.js axes."""
import numpy as np, math
import layout as L
# label atlas cells: name -> (x,y,w,h) in a 1024x1024 sheet
CELL={'plain':(0,0,64,64),'card':(64,0,192,128),'ply':(256,0,384,192),'bin':(640,0,192,128),'case':(832,0,192,192),'beer':(0,192,256,192),'50':(256,192,256,176),'jp':(512,192,192,128),
 'check':(704,192,128,128),'flower':(832,192,192,140),'nian':(0,384,256,144),'fashion':(256,384,192,256),'lemon':(448,384,256,128),'G':(704,320,128,128),'notice':(832,336,160,240),'warn':(0,640,384,144),
 'arrow':(384,640,256,256),'out':(640,640,256,256),'exit':(0,784,256,96),'door':(896,576,128,276),'reel':(0,880,144,144),'headroom':(144,896,240,48),'pipe':(448,512,128,128),'bag':(576,512,128,128),'lamp':(576,448,64,64),'scuff':(384,896,128,128)}
class Soup:
    def __init__(s): s.P=[];s.N=[];s.U=[];s.C=[];s.T=[];s.n=0
    def add(s,P,N,U,C,T):
        P=np.asarray(P,float);s.P.append(P);s.N.append(np.broadcast_to(np.asarray(N,float),P.shape));s.U.append(np.asarray(U,float));s.C.append(np.broadcast_to(np.asarray(C,float),P.shape));s.T.append(np.asarray(T,int)+s.n);s.n+=len(P)
    def out(s): return [np.concatenate(a) for a in(s.P,s.N,s.U,s.C,s.T)]
def cell(l,u,v,ins=1.5):
    x,y,w,h=CELL[l]; return np.stack([(x+ins+np.asarray(u)*(w-2*ins))/1024,(y+ins+(1-np.asarray(v))*(h-2*ins))/1024],-1)
def grid(s,o,u,v,c,l,nu=1,nv=1):
    o,u,v=(np.asarray(q,float) for q in(o,u,v)); a,b=np.meshgrid(np.linspace(0,1,nu+1),np.linspace(0,1,nv+1),indexing='ij');a=a.ravel();b=b.ravel()
    n=np.cross(u,v);n/=np.linalg.norm(n); T=[]
    for i in range(nu):
        for j in range(nv):
            k=i*(nv+1)+j; T+=[(k,k+nv+1,k+nv+2),(k,k+nv+2,k+1)]
    s.add(o+a[:,None]*u+b[:,None]*v,n,cell(l,a,b),c,T)
def rot(P,a): c,q=math.cos(a),math.sin(a); return np.stack([P[:,0]*c+P[:,2]*q,P[:,1],-P[:,0]*q+P[:,2]*c],-1)
def bx(s,sx,sy,sz,c,l,taper=1.0,sub=1,top=None):
    x,z=sx/2,sz/2; X,Z=x*taper,z*taper
    f=[((-X,0,Z),(2*X,0,0),(0,sy,0)),((X,0,-Z),(-2*X,0,0),(0,sy,0)),((X,0,Z),(0,0,-2*Z),(0,sy,0)),((-X,0,-Z),(0,0,2*Z),(0,sy,0)),((-x,sy,z),(2*x,0,0),(0,0,-2*z))]
    for i,(o,u,v) in enumerate(f): grid(s,o,u,v,c,(top or l) if i==4 else l,sub,sub)
def lathe(s,prof,c,l,n=12,ax='y'):
    prof=np.array(prof,float); a=np.linspace(0,2*np.pi,n+1); P=[];U=[];N=[];m=len(prof)
    t=np.gradient(prof,axis=0); nr=np.stack([t[:,1],-t[:,0]],-1); nr/=np.linalg.norm(nr,axis=1,keepdims=True)+1e-9
    for i in range(n+1):
        cs,sn=math.cos(a[i]),math.sin(a[i])
        P.append(np.stack([prof[:,0]*cs,prof[:,1],prof[:,0]*sn],-1));N.append(np.stack([nr[:,0]*cs,nr[:,1],nr[:,0]*sn],-1));U.append(cell(l,np.full(m,i/n),np.linspace(0,1,m)))
    T=[]
    for i in range(n):
        for j in range(m-1): k=i*m+j; T+=[(k,k+1,k+m+1),(k,k+m+1,k+m)]
    s.add(np.concatenate(P),np.concatenate(N),np.concatenate(U),c,T)
def blob(s,sx,sy,sz,c,seed,nu=14,nv=9):
    r=np.random.default_rng(seed); a=np.linspace(0,2*np.pi,nu+1);b=np.linspace(0,np.pi,nv+1);A,B=np.meshgrid(a,b,indexing='ij')
    ph=r.uniform(0,6.28,6); w=1+.10*np.sin(3*A+ph[0]+2*B)+.08*np.sin(5*A+ph[1]-3*B)*np.sin(B)+.06*np.sin(7*B+ph[2]+A)
    w[-1]=w[0]; X=np.sin(B)**.8*np.cos(A)*w;Y=-np.cos(B)*w;Z=np.sin(B)**.8*np.sin(A)*w
    P=np.stack([X*sx/2,(np.maximum(Y,-.72)+.72)/1.72*sy,Z*sz/2],-1); 
    du=np.gradient(P,axis=0);dv=np.gradient(P,axis=1);N=np.cross(dv,du);N/=np.linalg.norm(N,axis=-1,keepdims=True)+1e-9
    T=[];m=nv+1
    for i in range(nu):
        for j in range(nv): k=i*m+j;T+=[(k,k+1,k+m+1),(k,k+m+1,k+m)]
    s.add(P.reshape(-1,3),N.reshape(-1,3),cell('bag',(A/6.2832).ravel(),(B/3.1416).ravel()),c,T)
def tube(s,pts,r,c,n=8,l='pipe'):
    pts=np.array(pts,float)
    for a,b in zip(pts[:-1],pts[1:]):
        d=b-a;Ln=np.linalg.norm(d);d/=Ln;h=np.array([0,1.,0]) if abs(d[1])<.9 else np.array([1.,0,0]);u=np.cross(d,h);u/=np.linalg.norm(u);v=np.cross(d,u)
        a=a-d*r*.7;b=b+d*r*.7;Ln+=1.4*r; seg=max(1,int(Ln/1.3)); an=np.linspace(0,2*np.pi,n+1);P=[];N=[];U=[]
        for i in range(seg+1):
            q=a+(b-a)*i/seg; e=np.cos(an)[:,None]*u+np.sin(an)[:,None]*v; P.append(q+e*r);N.append(e);U.append(cell(l,an/6.2832,np.full(n+1,float(i%2))))
        T=[];m=n+1
        for i in range(seg):
            for j in range(n):k=i*m+j;T+=[(k,k+1,k+m+1),(k,k+m+1,k+m)]
        s.add(np.concatenate(P),np.concatenate(N),np.concatenate(U),c,T)
def lerp(p,t):
    p=np.array(p,float);d=np.linalg.norm(np.diff(p,axis=0),axis=1);q=t*d.sum()
    for i,e in enumerate(d):
        if q<=e: return p[i]+(p[i+1]-p[i])*q/e
        q-=e
    return p[-1]
def clutter():
    s=Soup()
    for i,p in enumerate(L.props):
        q=Soup();sx,sy,sz=p['s'];c=p['c'];k=p['kind'];l=p['label']
        if k=='box': bx(q,sx,sy,sz,c if l in(None,) else (1,1,1) if l not in('ply',) else (1,1,1),l or 'card' if c==L.CARD else (l or 'plain'),sub=2 if sx>1 else 1,top='card' if l in('50','beer','jp','fashion') else None)
        elif k=='bin': bx(q,sx*.98,sy*.9,sz*.98,c,'bin',.93); r=Soup(); bx(q,0.001,.001,.001,c,'plain'); r2=Soup(); bx(r2,sx,sy*.12,sz,[min(1,a*1.15) for a in c],'plain'); a=r2.out(); a[0][:,1]+=sy*.88; q.add(*a)
        elif k=='case': bx(q,sx,sy,sz,[a*3 for a in c],'case'); 
        elif k=='bag': blob(q,sx,sy,sz,c,i)
        elif k=='jug': lathe(q,[(0,0),(sx*.48,0),(sx*.5,.02),(sx*.5,sy*.68),(sx*.40,sy*.80),(sx*.15,sy*.88),(sx*.15,sy),(0,sy)],c,'plain',10)
        elif k=='tyre': R=sx/2; lathe(q,[(R*.58,0),(R*.9,0),(R,.03),(R,sy-.03),(R*.9,sy),(R*.58,sy),(R*.56,sy*.5),(R*.58,0)],c,'plain',20)
        elif k=='ladder':
            for sg in(-1,1):
                r=Soup();bx(r,.045,sy,.07,c,'plain');a=r.out();a[0][:,0]+=sg*(sx/2-.02)-sg*a[0][:,1]*.05;a[0][:,2]+=.18-a[0][:,1]*.12;q.add(*a)
                r=Soup();bx(r,.04,sy*.97,.05,c,'plain');a=r.out();a[0][:,0]+=sg*(sx/2-.02)-sg*a[0][:,1]*.05;a[0][:,2]+=-.22+a[0][:,1]*.12;q.add(*a)
            for j in range(5): r=Soup();bx(r,sx-.05-j*.03,.03,.09,c,'plain');a=r.out();a[0][:,1]+=.22+j*.27;a[0][:,2]+=.18-(.22+j*.27)*.12;q.add(*a)
        P,N,U,C,T=q.out()
        if p.get('tilt'): t=math.radians(p['tilt']);R=np.array([[1,0,0],[0,math.cos(t),-math.sin(t)],[0,math.sin(t),math.cos(t)]]);P=P@R.T;N=N@R.T
        a=math.radians(p['yaw']);P=rot(P,a)+np.array([p['x'],p['y'],p['z']]);N=rot(N,a);s.add(P,N,U,C,T)
    # pipes
    for p in L.pipes:
        n=14 if p['r']>.04 else 7; tube(s,p['pts'],p['r'],p['c'],n)
        A=np.array(p['pts']);tot=np.linalg.norm(np.diff(A,axis=0),axis=1).sum()
        for t in p.get('heads',[]):
            q=lerp(p['pts'],t);tube(s,[q,q-np.array([0,.055,0])],.014,p['c'],6);tube(s,[q-np.array([0,.07,0]),q-np.array([0,.095,0])],.009,(.5,.5,.5),6);r=Soup();lathe(r,[(0,0),(.022,0),(.022,.004),(0,.004)],(.55,.55,.55),'plain',8);a=r.out();a[0]+=q-np.array([0,.112,0]);s.add(*a)
        if p.get('hang'):
            for t in(.2,.55,.9): q=lerp(p['pts'],t*.95);tube(s,[q,(q[0],L.SLAB,q[2])],.010,p['c'],5)
        if p.get('flange'):
            l0=np.linalg.norm(A[1]-A[0]); ns=max(1,int((l0+1.4*p['r'])/1.3)); sl=(l0+1.4*p['r'])/ns      # keep couplings between vertex rings
            for i in range(0,ns,2 if p['flange']>2 else 1):
                t=((i+.5)*sl-.7*p['r'])/tot
                if t<.995: q=lerp(p['pts'],t);w=lerp(p['pts'],min(1,t+.001))-q;w/=np.linalg.norm(w)+1e-9;tube(s,[q-w*.05,q+w*.05],p['r']*1.28,p['c'],10)
    # lamp housings
    for m in L.lamps:
        r=Soup();bx(r,1.26,.045,.05,(.72,.72,.70),'plain');a=r.out();a[0][:,1]=L.SLAB-(.045-a[0][:,1])*1.0-.0;a[0]+=np.array([m['x'],0,m['z']]);a[0][:,1]-=0;s.add(*a)
        # underside
        grid(s,(m['x']-.63,L.SLAB-.045,m['z']-.025),(1.26,0,0),(0,0,.05),(.72,.72,.70),'plain')
    # door/hose boxes on the wall, exit barrier
    r=Soup();bx(r,L.EX1-L.EX0-.2,.10,.05,(1,1,1),'plain');a=r.out();a[0]+=np.array([(L.EX0+L.EX1)/2,.92,L.ZS+.7]);
    s.add(a[0],a[1],a[2],(.75,.55,.02),a[4]);r=Soup();bx(r,.34,1.05,.34,(.75,.55,.02),'plain');a=r.out();a[0]+=np.array([L.EX0+.35,0,L.ZS+.7]);s.add(*a)
    return s.out()
def signs():
    s=Soup()
    ax={'+z':((1,0,0),(0,0,1)),'-z':((-1,0,0),(0,0,-1)),'-x':((0,0,1),(-1,0,0)),'+x':((0,0,-1),(1,0,0))}
    for g in L.signs:
        u,n=(np.array(a,float) for a in ax[g['n']]);p=np.array(g['p'],float);o=p-u*g['w']/2-np.array([0,g['h']/2,0]);grid(s,o,u*g['w'],(0,g['h'],0),(1,1,1),g['l'])
    return s.out()
def lamps():
    s=Soup()
    for m in L.lamps: tube(s,[(m['x']-.59,L.SLAB-.072,m['z']),(m['x']+.59,L.SLAB-.072,m['z'])],.019,(m['g'],)*3,7,'lamp')
    return s.out()
