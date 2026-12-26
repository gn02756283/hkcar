import sys,os,json,numpy as np
from PIL import Image
sys.path.insert(0,os.path.dirname(__file__))
from carsdf import *; from carspecs import SPECS; from carpaint import paint as paint0; import fitcar; from fitcar import make
OUT='build/cars'; os.makedirs(OUT,exist_ok=True); os.makedirs('assets/cars',exist_ok=True)
S=1024; GP=10
def march(c,o,d,tmax,steps=70):
    P=o.copy(); t=np.zeros(len(o)); live=np.ones(len(o),bool); hit=np.zeros(len(o),bool)
    for _ in range(steps):
        i=np.nonzero(live)[0]
        if not len(i): break
        v=c.f(P[i,0],P[i,1],P[i,2]); h=v<.0012; hit[i[h]]=True
        st=np.where(h,0,np.maximum(v*.75,.0012)); t[i]+=st; P[i]+=d*st[:,None]; live[i[h|(t[i]>tmax)]]=False
    return P,hit
def shade(a):
    """march one block of chart texels"""
    name,k,o,d,tm,px=a; c=make(name,SPECS[name]); R,hit=march(c,o,d,tm); n=c.normal(R[:,0],R[:,1],R[:,2],.0018 if name=='fit' else .003); return R,hit,n,(fitcar.paint if name=='fit' else paint0)(c,R[:,0],R[:,1],R[:,2],n,px)
def charts(c,S=S):
    """orthographic charts: name,(px rect),axes origin/scale.  half car only (y>=0)"""
    m=.03; Lx=c.L+2*m+.1; W2=c.W/2+.30; Hz=c.H+.06
    hs=int(S*Hz/Lx)+1                                  # side
    ht=int(S*W2/Lx*.62)+1                              # top, squashed
    he=S-hs-ht-2*GP; 
    return dict(side=dict(r=(0,0,S,hs),u=(-m-.05,Lx),v=(c.H+.03,-Hz)), top=dict(r=(0,hs+GP,S,ht),u=(-m-.05,Lx),v=(0,W2)),
      front=dict(r=(0,hs+ht+2*GP,S//2-GP//2,he),u=(0,W2),v=(c.H+.03,-Hz)), rear=dict(r=(S//2+GP//2,hs+ht+2*GP,S//2-GP//2,he),u=(0,W2),v=(c.H+.03,-Hz)))
def build(name,pool=None):
    c=make(name,SPECS[name]); S=getattr(c,'tex',1024); P,F=surface_nets(c,getattr(c,'grid',.02),pool); rn=np.zeros((S,S,3),np.float32)+.5
    col=np.zeros((S,S,4),np.float32); nrm=np.zeros((S,S,4),np.float32); nrm[...]=(.5,.5,.6,0); depth={}
    CH=charts(c,S)
    for k,q in CH.items():
        x0,y0,w,h=q['r']; uu=q['u'][0]+(np.arange(w)+.5)/w*q['u'][1]; vv=q['v'][0]+(np.arange(h)+.5)/h*q['v'][1]
        U,V=np.meshgrid(uu,vv); U=U.ravel();V=V.ravel(); one=np.ones_like(U)
        if k=='side': o=np.stack([U,one*1.35,V],-1);d=np.array([0,-1.,0]);tm=1.35;px=c.L/w
        if k=='top': o=np.stack([U,V,one*2.2],-1);d=np.array([0,0,-1.]);tm=2.1;px=c.L/w*1.3
        if k=='front': o=np.stack([-.3*one,U,V],-1);d=np.array([1.,0,0]);tm=3;px=q['u'][1]/w*1.3
        if k=='rear': o=np.stack([(c.L+.3)*one,U,V],-1);d=np.array([-1.,0,0]);tm=3;px=q['u'][1]/w*1.3
        if pool: q=pool.map(shade,[(name,k,b,d,tm,px) for b in np.array_split(o,24)]); R,hit,n=(np.concatenate([a[i] for a in q]) for i in range(3)); rgb,al,ro,ao,gm=(np.concatenate([a[3][i] for a in q]) for i in range(5))
        else: R,hit,n,(rgb,al,ro,ao,gm)=shade((name,k,o,d,tm,px))
        # push colours outward over misses
        A=np.concatenate([rgb,al[:,None]],-1).reshape(h,w,4); N=np.concatenate([n[:,[0,2]]*.5+.5,ro[:,None],gm[:,None]],-1).reshape(h,w,4); O=(n*.5+.5).reshape(h,w,3); H=hit.reshape(h,w)
        for _ in range(10):
            for ax,sh in((0,1),(0,-1),(1,1),(1,-1)):
                Hs=np.roll(H,sh,ax); g=(~H)&Hs; A[g]=np.roll(A,sh,ax)[g]; N[g]=np.roll(N,sh,ax)[g]; O[g]=np.roll(O,sh,ax)[g]; H=H|g
        # anti-alias window edges: smooth contours survive the alpha test and grazing views
        def gb(a,s):
            r=int(3*s+1); g=np.exp(-.5*(np.arange(-r,r+1)/s)**2); g/=g.sum()
            for ax in(0,1): p=np.pad(a,[(r,r) if i==ax else (0,0) for i in range(a.ndim)],'edge'); a=sum(np.take(p,range(i,i+a.shape[ax]),ax)*k for i,k in enumerate(g))
            return a
        up=gb((R.reshape(h,w,3)[...,2]>c.belt(R[:,0]).reshape(h,w)+.01).astype(float),2.)[...,None]; A=A*(1-up)+gb(A,1.3)*up; N[...,3]=gb(N[...,3],2.2)
        col[y0:y0+h,x0:x0+w]=A; nrm[y0:y0+h,x0:x0+w]=N; rn[y0:y0+h,x0:x0+w]=O
        depth[k]=R.reshape(h,w,3)
        for im in(col,nrm,rn):                                   # replicate chart borders into the gutter
            for g in range(1,GP//2+1):
                if y0-g>=0: im[y0-g,x0:x0+w]=im[y0,x0:x0+w]
                if y0+h-1+g<S: im[y0+h-1+g,x0:x0+w]=im[y0+h-1,x0:x0+w]
                if x0-g>=0: im[y0:y0+h,x0-g]=im[y0:y0+h,x0]
                if x0+w-1+g<S: im[y0:y0+h,x0+w-1+g]=im[y0:y0+h,x0+w-1]
    np.savez(f'{OUT}/{name}.npz',P=P,F=F,charts=json.dumps(CH),**{'d_'+k:v.astype(np.float32) for k,v in depth.items()})
    q=S//1024; col[-8*q:,-8*q:]=(.012,.012,.013,1); nrm[-8*q:,-8*q:]=(.5,.5,.8,0); col[-8*q:,-18*q:-10*q]=0; nrm[-8*q:,-18*q:-10*q]=(.5,.5,.25,0)
    if S>1024: Image.fromarray(np.clip(rn*255+.5,0,255).astype(np.uint8)).save(f'{OUT}/{name}_o.png')
    # paint (alpha 0) texels: rgb unused -> dilate nearby is irrelevant
    im=np.clip(col*255+.5,0,255).astype(np.uint8); Image.fromarray(im,'RGBA').save(f'{OUT}/{name}_c.png')
    nrm[...,3]=1-.75*nrm[...,3]; Image.fromarray(np.clip(nrm[...,[2,2,2,3]]*255+.5,0,255).astype(np.uint8),'RGBA').resize((S//2,S//2),Image.BOX).save(f'{OUT}/{name}_n.png')
    # quick preview: body colour + fake light
    a=col[...,3:]; N=nrm[...,:2]*2-1; ny=np.sqrt(np.clip(1-(N**2).sum(-1),0,1)); l=np.clip(.62+.38*N[...,1]+.12*ny,.05,1.3)[...,None]
    pv=(col[...,:3]*a+np.array([.62,.63,.65])*(1-a))*l
    Image.fromarray(np.clip(pv*255,0,255).astype(np.uint8)).save(f'{OUT}/{name}_pv.jpg')
    print(name,len(P),len(F),flush=True)
if __name__=='__main__':
    names=sys.argv[1:] or list(SPECS)
    if len(names)==1:
        from multiprocessing import Pool
        make(names[0],SPECS[names[0]])
        with Pool(12) as p: build(names[0],p)
    else:
        from multiprocessing import Pool
        with Pool(8) as p: p.map(build,names)
