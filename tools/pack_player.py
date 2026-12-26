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
def spot(c,end,y,z):
    """point and normal on the nose / tail, in the game's car axes"""
    x=np.linspace(0,.9,3600) if end=='f' else np.linspace(c.L,c.L-.9,3600); v=c.f(x,np.full_like(x,abs(y)),np.full_like(x,z)); X=x[np.argmax(v<.0005)]
    n=c.normal(np.array([X]),np.array([abs(y)]),np.array([z]),.02)[0]; n=np.array([n[1]*np.sign(y),n[2],-n[0]]); p=np.array([y,z,c.L/2-X])+n*.004; return [round(float(q),4) for q in(*p,*n)]
if __name__=='__main__':
    pack.car_mesh('fit'); s=SPECS['fit']; c=make('fit',s); (P,N,U,C,T),K=rs_wheel()
    pack.mesh('wheel_rs',dict(position=(P,'f4',0),normal=(N,'f4',0),k=(K[:,None],'f4',0)),T)
    o='assets/cars/fit_o.webp'; Image.open('build/cars/fit_o.png').save(o,quality=90,method=5,use_sharp_yuv=True)
    decals=dict(rsF=spot(c,'f',.235,.672),jazz=spot(c,'r',.435,.925),rsR=spot(c,'r',-.455,.925),plateF=spot(c,'f',.001,.41),plateR=spot(c,'r',.001,.835),wiper=spot(c,'r',.02,1.075),wiperE=spot(c,'r',.40,1.105))
    open('assets/fit.bin','wb').write(pack.blob); json.dump(dict(mesh=pack.J['mesh'],cb=pack.CB['fit'],decals=decals,w=[s['rw'],s['L']/2-s['fo'],s['L']/2-s['fo']-s['wb'],s['W']/2-.16,c.rw+c.arch]),open('assets/fit.json','w'),separators=(',',':'))
    print('fit.bin',len(pack.blob)//1024,'KB','textures',[os.path.getsize(f'assets/cars/fit_{q}.webp')//1024 for q in 'cno'],'KB','wheel',len(T),decals)
