"""soft-toy reindeer antler (one side; the game mirrors it): rounded limbs blended into one another, meshed evenly"""
import numpy as np
# limbs: start, end (outward, up, forward in metres) and the two radii
LIMB=[((0,-.030,0),(.012,.035,0),.034,.029),((.012,.035,0),(.075,.082,.004),.029,.027),((.075,.082,.004),(.165,.098,.006),.027,.026),((.165,.098,.006),(.245,.140,.002),.026,.025),((.245,.140,.002),(.272,.225,-.004),.025,.023),
      ((.050,.066,.002),(.030,.178,.010),.026,.023),((.140,.094,.005),(.140,.205,-.006),.025,.022),((.200,.112,.004),(.292,.098,.012),.024,.021)]
def dist(p,k=.016):
    o=None
    for a,b,r0,r1 in LIMB:
        a,b=np.array(a),np.array(b); d=b-a; t=np.clip(((p-a)@d)/(d@d),0,1); v=np.linalg.norm(p-a-t[...,None]*d,axis=-1)-(r0+(r1-r0)*t)
        if o is None: o=v
        else: h=np.clip(.5+.5*(o-v)/k,0,1); o=o*(1-h)+v*h-k*h*(1-h)
    return o
def grad(p,h=5e-4): g=np.stack([dist(p+e)-dist(p-e) for e in np.eye(3)*h],-1); return g/np.linalg.norm(g,axis=-1,keepdims=True)
def antler(h=.0085):
    lo=np.array([-.06,-.09,-.055]); n=np.ceil((np.array([.34,.27,.06])-lo)/h).astype(int); g=np.stack(np.meshgrid(*[np.arange(k) for k in n],indexing='ij'),-1); v=dist(lo+g*h); s=v<0
    c=np.zeros(tuple(n-1),int)
    for i in(0,1):
        for j in(0,1):
            for k in(0,1): c+=s[i:n[0]-1+i,j:n[1]-1+j,k:n[2]-1+k]
    m=(c>0)&(c<8); I=np.full(m.shape,-1); I[m]=np.arange(m.sum()); P=lo+(np.argwhere(m)+.5)*h; T=[]
    for a in range(3):
        b,d=(a+1)%3,(a+2)%3; e=np.argwhere(np.take(s,range(n[a]-1),a)!=np.take(s,range(1,n[a]),a)); f=s[tuple(e.T)]; q=[]
        for x,y in((0,0),(1,0),(1,1),(0,1)): w=e.copy(); w[:,b]-=x; w[:,d]-=y; q.append(I[tuple(w.T)])
        q=np.stack(q,1); q[~f]=q[~f][:,::-1]; T+=[q[:,[0,1,2]],q[:,[0,2,3]]]
    T=np.concatenate(T)
    nb=np.zeros_like(P); ct=np.zeros(len(P)); E=np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]])
    np.add.at(ct,E[:,0],1)
    for _ in range(6):                                          # even out the grid pattern, staying on the surface
        nb[:]=0; np.add.at(nb,E[:,0],P[E[:,1]]); P=P*.5+nb/ct[:,None]*.5
        for _ in range(3): P=P-grad(P)*dist(P)[:,None]
    N=grad(P); f=(np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]])*N[T].sum(1)).sum(1)<0; T[f]=T[f][:,::-1]; return P,N,T
