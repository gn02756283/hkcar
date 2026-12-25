import sys,os,json,random,numpy as np
sys.path.insert(0,'tools'); import layout as L, geom as G
from PIL import Image,ImageDraw,ImageFont,ImageFilter
SP='build/photos/'      # local only, never published
FN='C:/Windows/Fonts/'; cjk=lambda s:ImageFont.truetype(FN+'msjhbd.ttc',s); bold=lambda s:ImageFont.truetype(FN+'arialbd.ttf',s)
rng=np.random.default_rng(5)
def blur(a,s):
    """periodic gaussian blur"""
    f=np.fft.rfft2(a,axes=(0,1)); h,w=a.shape[:2]; y=np.fft.fftfreq(h)[:,None];x=np.fft.rfftfreq(w)[None]
    g=np.exp(-2*(np.pi*s)**2*(x*x+y*y)); g=g[...,None] if a.ndim==3 else g; return np.fft.irfft2(f*g,s=(h,w),axes=(0,1))
def noise(n,s): a=blur(rng.standard_normal((n,n)),s); return a/a.std()
def save(a,p,q=88): Image.fromarray(np.clip(a,0,255).astype(np.uint8)).save(p,quality=q); print(p,os.path.getsize(p)//1024,'KB')
def floor():
    """rectify two clean strips of the real floor (photos) into one seamless 2.4 m tile"""
    sys.path.insert(0,SP); import solve
    cal=json.load(open(SP+'calib.json')); N=1024; PM=N/2.4; ov=int(.1*PM); tw=N+int(.3*PM); th=N//2+ov
    def patch(n,x0,z0):
        im=np.asarray(Image.open(SP+f'full/{n}.jpg')).astype(np.float32); k=im.shape[1]/1500
        X,Z=np.meshgrid(x0+(np.arange(tw)+.5)/PM,z0+(np.arange(th)+.5)/PM); cam=np.array(cal['cams'][n]); f,r,u=solve.basis(*cam[3:])
        d=np.stack([X-cam[0],np.full_like(X,-cam[2]),Z-cam[1]],-1); w=d@f; U=(solve.C[0]+solve.F*(d@r)/w)*k; V=(solve.C[1]-solve.F*(d@u)/w)*k
        print(n,'inside',((U>0)&(U<im.shape[1]-2)&(V>0)&(V<im.shape[0]-2)).mean())
        U=np.clip(U,0,im.shape[1]-2);V=np.clip(V,0,im.shape[0]-2);i=V.astype(int);j=U.astype(int);a=(V-i)[...,None];b=(U-j)[...,None]
        a=(im[i,j]*(1-b)+im[i,j+1]*b)*(1-a)+(im[i+1,j]*(1-b)+im[i+1,j+1]*b)*a
        q=np.pad(a,((200,200),(200,200),(0,0)),'reflect'); a=a/np.maximum(blur(q,45)[200:-200,200:-200],1)
        g=a.mean(-1,keepdims=True); q=np.pad((g-1)**2,((200,200),(200,200),(0,0)),'reflect'); sd=np.sqrt(np.maximum(blur(q,70)[200:-200,200:-200],1e-6)); t=1+(a/g-1)*.5
        return np.clip((1+(g-1)*np.clip(.135/sd,.6,2.4))*t,.25,1.7)
    acc=np.zeros((N,N,3)); ws=np.zeros((N,N,1)); sm=lambda n:(lambda r:r*r*(3-2*r))((np.arange(n)+.5)/n)
    wx=np.ones(tw); o=tw-N; wx[:o]=sm(o); wx[-o:]=1-sm(o); wz=np.ones(th); wz[:ov]=sm(ov); wz[-ov:]=1-sm(ov); W=(wz[:,None]*wx[None])[...,None]
    for A,z in((patch('named_1',3.95,.72),0),(patch('named_2',.75,.70),N//2)):
        I,J=np.meshgrid((np.arange(th)+z)%N,np.arange(tw)%N,indexing='ij'); np.add.at(acc,(I,J),A*W); np.add.at(ws,(I,J),W)
    a=acc/ws; Image.fromarray(np.clip(a*150,0,255).astype(np.uint8)).save('assets/floor.webp',quality=80); print('floor',a.std(),os.path.getsize('assets/floor.webp')//1024,'KB')
def macro():
    """large soft noise + wall grime, RGBA-free grey tiles packed in RGB: R wall detail, G macro noise, B chips"""
    n=512; b=noise(n,1.2)*.35+noise(n,4)*.5+noise(n,14)*.8; f=noise(n,40)+.6*noise(n,18); ch=noise(n,3)+.7*noise(n,9)
    st=np.repeat(blur(rng.standard_normal((n,n)),2.),1,0); 
    R=128+b*7; Gc=128+f*34; B=255*np.clip((ch-2.6)*3,0,1); save(np.stack([R,Gc,B],-1),'assets/detail.webp',90)
def fit(d,xy,wh,t,font,fill,sx=1.0):
    x,y=xy;w,h=wh; s=int(h*1.4)
    f=font(s); bb=f.getbbox(t); im=Image.new('L',(bb[2]-bb[0]+4,bb[3]-bb[1]+4),0); ImageDraw.Draw(im).text((2-bb[0],2-bb[1]),t,font=f,fill=255); im=im.resize((max(1,int(w)),max(1,int(h))),Image.LANCZOS); d.paste(Image.new('RGBA',im.size,fill),(int(x),int(y)),im)
def stencil(im,x,y,w,h,step,gap=3):
    """cut thin bridges like spray stencils"""
    return
def paint_atlas():
    W,H=2048,1024; im=Image.new('RGBA',(W,H),(0,0,0,0)); cw,chh=252,114; cells={}; pl=sorted({m[1] for m in L.marks if m[0]=='plate'}); Y=(236,176,18,255); R=(168,38,22,255); i=0
    for t in pl:
        x=(i%8)*256+2;y=(i//8)*118+2;i+=1; c=Image.new('RGBA',(cw,chh),Y)
        ls=t.split('/') if t else []
        for j,l in enumerate(ls):
            hh=(chh-22)/2 if len(ls)==2 else 56; yy=8+j*(hh+7) if len(ls)==2 else 28; n=len(l)
            for q,chr_ in enumerate(l):
                if chr_!=' ': fit(c,(12+q*(cw-24)/n+2,yy),((cw-24)/n*.70,hh),chr_,bold,R)
            d=ImageDraw.Draw(c)
        im.paste(c,(x,y)); cells['plate:'+t]=(x,y,cw,chh)
    y0=(i//8+1)*118+4; c=Image.new('RGBA',(300,170),(38,42,38,255)); fit(c,(40,16),(220,62),'專用車位',cjk,(196,180,40,255)); fit(c,(14,92),(272,58),'RESERVED',bold,(196,180,40,255))
    for q in range(1,8): ImageDraw.Draw(c).rectangle([14+q*34-2,92,14+q*34+1,150],fill=(38,42,38,255))
    im.paste(c,(2,y0)); cells['rsv:']=(2,y0,300,170)
    nx,ny=310,y0
    for n in sorted({m[1] for m in L.marks if m[0]=='num'},key=int):
        c=Image.new('RGBA',(100,44),(34,36,37,255)); k=len(n)
        for q,chr_ in enumerate(n): fit(c,(50-k*13+q*26+3,8),(17,28),chr_,bold,(205,205,200,255))
        if nx+104>W: nx=310;ny+=48
        im.paste(c,(nx,ny)); cells['num:'+n]=(nx,ny,100,44); nx+=104
    yb=ny+52; d=ImageDraw.Draw(im); d.rectangle([2,yb,1022,yb+15],fill=(222,190,34,255)); cells['line:']=(4,yb+1,1016,13)
    a=Image.new('RGBA',(420,190),(0,0,0,0)); ImageDraw.Draw(a).polygon([(0,70),(260,70),(260,10),(418,95),(260,180),(260,120),(0,120)],fill=(232,205,20,255)); im.paste(a,(2,yb+22)); cells['arrow:']=(2,yb+22,420,190)
    a=Image.new('RGBA',(200,136),(70,68,64,255)); e=ImageDraw.Draw(a); e.rectangle([5,5,194,130],fill=(38,37,35,255))
    for q in range(9):
        for r in range(6): e.rounded_rectangle([12+q*20,12+r*20,25+q*20,25+r*20],3,fill=(82,79,74,255))
    im.paste(a,(430,yb+22)); cells['drain:']=(430,yb+22,200,136); assert yb+215<H,yb
    A=np.asarray(im).astype(np.float32).copy(); n1=np.tile(noise(1024,1.3),(1,2)); n2=np.tile(noise(1024,9),(1,2)); n3=np.tile(noise(1024,3),(1,2))
    gro=np.tile(blur(rng.standard_normal((1024,1024)),0.1),(1,2)); gro=np.repeat(gro[:1],1024,0); gro=np.tile(blur(np.tile(rng.standard_normal((1,1024)),(1024,1)),1.6),(1,2)); gro/=gro.std()
    wear=.50*n1+.55*n2+.45*n3+.55*gro; al=np.clip((1.75-wear)*1.3,0,1); x,y,w,h=cells['arrow:']; al[y:y+h,x:x+w]=np.clip((-.35-wear[y:y+h,x:x+w])*1.6,0,1); x,y,w,h=cells['drain:']; al[y:y+h,x:x+w]=1
    A[...,3]*=al; A[...,:3]*=(1+.055*n1+.06*n2)[...,None]
    # bleed colour under transparent texels
    Image.fromarray(np.clip(A,0,255).astype(np.uint8),'RGBA').save('assets/paint.webp',quality=86,alpha_quality=85,exact=True); print('paint',os.path.getsize('assets/paint.webp')//1024,'KB'); json.dump(cells,open('build/paint.json','w'))
def plates():
    T=sorted({c['plate'] for c in L.cars}); im=Image.new('RGB',(1024,1024),(236,236,232)); cells={}
    for i,t in enumerate(T):
        x=(i%4)*256;y=(i//4)*64; d=ImageDraw.Draw(im); d.rectangle([x+1,y+3,x+253,y+59],outline=(30,30,30),width=1); n=len(t); st=236/9.0; x0=x+128-n*st/2
        for q,ch in enumerate(t):
            if ch!=' ': fit(im,(x0+q*st+3,y+13),(st*.74 if ch!='1' else st*.35,37),ch,bold,(14,14,14))
        cells[t]=(x+1,y+3,253,57)
    im=im.crop((0,0,1024,((len(T)-1)//4+1)*64)).resize((1024,768)); k=768/(((len(T)-1)//4+1)*64); im.save('assets/plates.webp',quality=85); json.dump({t:(a/1024,b*k/768,c/1024,e*k/768) for t,(a,b,c,e) in cells.items()},open('build/plates.json','w')); print('plates',len(T))
def labels():
    im=Image.new('RGB',(1024,1024),(255,255,255)); C=G.CELL; S=2
    def new(n,bg): return Image.new('RGB',(C[n][2]*S,C[n][3]*S),bg)
    def put(n,c): im.paste(c.resize((C[n][2],C[n][3]),Image.LANCZOS),C[n][:2])
    def grain(c,a=5,s=1.0):
        h,w=c.size[1],c.size[0]; z=noise(512,s); z=np.tile(z,(h//512+1,w//512+1))[:h,:w]; m=noise(512,40); m=np.tile(m,(h//512+1,w//512+1))[:h,:w]; return Image.fromarray(np.clip(np.asarray(c).astype(float)+(z*a+m*a)[...,None],0,255).astype(np.uint8))
    c=new('card',(255,250,240)); d=ImageDraw.Draw(c); d.rectangle([0,118,384,138],fill=(225,205,170)); put('card',grain(c,6))
    c=np.zeros((384,768,3))+np.array([196,158,112]); yy,xx=np.mgrid[0:384,0:768]; g=np.sin(yy*.09+6*np.sin(xx*.006)+3*np.sin(xx*.013+yy*.01)); c=c+(g*9)[...,None]; put('ply',grain(Image.fromarray(c.astype(np.uint8)),5))
    c=new('bin',(225,230,232)); d=ImageDraw.Draw(c); 
    for i in range(6): d.line([(30+i*65,60),(30+i*65,250)],fill=(190,196,200),width=5)
    for i in range(26): x,y=rng.integers(10,340),rng.integers(60,220); d.rectangle([x,y,x+rng.integers(20,90),y+rng.integers(15,60)],fill=tuple(int(v) for v in rng.integers(120,225,3)))
    c=c.filter(ImageFilter.GaussianBlur(7)); d=ImageDraw.Draw(c); d.rectangle([0,0,384,30],fill=(240,243,245)); d.rectangle([130,30,250,58],fill=(170,175,180)); put('bin',c)
    c=new('case',(110,110,112)); d=ImageDraw.Draw(c)
    for i in range(7): d.rectangle([14+i*54,20,40+i*54,364],fill=(150,150,153)); d.line([(41+i*54,20),(41+i*54,364)],fill=(60,60,60),width=4)
    d.rectangle([150,150,234,180],fill=(60,60,62)); put('case',c)
    c=new('beer',(176,22,30)); d=ImageDraw.Draw(c); d.rectangle([110,50,400,150],fill=(20,70,50)); d.text((255,100),'QUSU',font=bold(76),fill=(255,255,255),anchor='mm'); d.text((255,200),'贏足金 8g',font=cjk(66),fill=(250,205,60),anchor='mm'); d.text((255,275),'開罐掃碼 · 330ml × 24',font=cjk(30),fill=(250,220,190),anchor='mm'); d.rectangle([400,300,480,360],fill=(240,240,240)); put('beer',grain(c,3))
    c=new('50',(196,146,96)); d=ImageDraw.Draw(c); d.text((230,170),'5C',font=bold(210),fill=(178,72,50),anchor='mm'); d.text((420,90),'易碎',font=cjk(54),fill=(178,72,50),anchor='mm'); put('50',grain(c,5))
    c=new('jp',(214,178,110)); d=ImageDraw.Draw(c); d.text((190,120),'お茶',font=cjk(110),fill=(60,50,40),anchor='mm'); d.text((190,215),'GREEN TEA',font=bold(40),fill=(90,60,40),anchor='mm'); put('jp',grain(c,5))
    c=np.zeros((256,256,3))+225; yy,xx=np.mgrid[0:256,0:256]; c[(xx//14)%4==0]=(60,60,90); c[(yy//14)%4==0]*=.62; c[(xx//14)%8==2]=(170,60,60); put('check',Image.fromarray(np.clip(c,0,255).astype(np.uint8)))
    c=new('flower',(38,120,160)); d=ImageDraw.Draw(c); d.rectangle([0,0,384,86],fill=(226,216,170)); d.text((192,44),'FLORA HOME',font=bold(48),fill=(40,90,60),anchor='mm')
    for a in range(5): x,y=192+58*np.cos(a*1.2566),185+58*np.sin(a*1.2566); d.ellipse([x-38,y-38,x+38,y+38],fill=(225,238,244))
    d.ellipse([170,163,214,207],fill=(240,200,70)); put('flower',c)
    c=new('nian',(188,24,30)); d=ImageDraw.Draw(c); d.ellipse([60,40,250,240],fill=(236,170,40)); d.ellipse([90,70,220,210],fill=(200,30,30)); d.text((370,130),'賀年',font=cjk(90),fill=(250,214,90),anchor='mm'); put('nian',grain(c,3))
    c=new('fashion',(214,48,36)); d=ImageDraw.Draw(c); d.text((192,60),'FASHION',font=bold(74),fill=(110,20,15),anchor='mm'); d.arc([90,150,290,420],150,390,fill=(110,20,15),width=9); d.line([(120,470),(280,300),(300,470)],fill=(110,20,15),width=9); d.rectangle([30,190,90,280],outline=(110,20,15),width=6); put('fashion',c)
    c=new('lemon',(236,234,226)); d=ImageDraw.Draw(c); d.ellipse([20,140,130,230],fill=(240,205,50)); d.text((320,110),'Sunny Lemon',font=bold(50),fill=(60,60,60),anchor='mm'); put('lemon',c)
    wall=(243,242,237)
    c=new('G',wall); fit(c,(38,24),(180,208),'G',bold,(24,24,26)); put('G',c)
    c=new('notice',(250,250,248)); d=ImageDraw.Draw(c); d.text((160,34),'停車場使用須知',font=cjk(24),fill=(40,40,40),anchor='mm')
    for i in range(34): d.rectangle([24,64+i*12,24+int(rng.integers(170,272)),68+i*12],fill=(130,130,134))
    put('notice',c)
    c=new('warn',wall); 
    for j,t in enumerate(('亂泊他人車位','鎖車兼收開鎖費')):
        n=len(t)
        for q,ch in enumerate(t): fit(c,(30+q*(708/n)+6,40+j*110),(708/n-22,84),ch,cjk,(170,58,56))
    A=np.asarray(c).astype(float); z=np.tile(noise(512,1.5),(1,2))[:288,:768]; k=np.clip((z-.9),0,1)[...,None]; A=A*(1-k)+np.array(wall)*k; put('warn',Image.fromarray(A.astype(np.uint8)))
    for n in('arrow','out'):
        c=new(n,wall); d=ImageDraw.Draw(c); d.ellipse([4,4,508,508],fill=(196,192,180)); d.ellipse([16,16,496,496],fill=(30,52,104) if n=='arrow' else (24,32,58))
        o=(228,224,204)
        if n=='arrow': d.polygon([(58,226),(318,226),(272,150),(340,150),(448,256),(340,362),(272,362),(318,286),(58,286)],fill=o)
        else: d.polygon([(80,232),(330,232),(296,176),(350,176),(430,256),(350,336),(296,336),(330,280),(80,280)],fill=o); d.text((256,110),'出口',font=cjk(100),fill=o,anchor='mm'); d.text((256,408),'OUT',font=bold(110),fill=o,anchor='mm')
        A=np.asarray(grain(c,4)).astype(float); put(n,Image.fromarray(A.astype(np.uint8)))
    c=new('exit',(20,150,84)); d=ImageDraw.Draw(c); d.text((256,98),'EXIT 出口',font=cjk(94),fill=(245,255,248),anchor='mm'); put('exit',c)
    c=new('door',(24,62,138)); d=ImageDraw.Draw(c); d.rectangle([0,0,255,551],outline=(150,152,150),width=12); d.rectangle([60,70,196,240],fill=(170,185,190)); d.rectangle([206,290,226,340],fill=(200,200,200)); d.rectangle([80,300,170,360],fill=(230,230,230)); put('door',grain(c,3))
    c=new('reel',wall); d=ImageDraw.Draw(c); d.ellipse([6,6,282,282],fill=(168,18,28)); d.ellipse([40,40,248,248],fill=(120,10,18)); d.ellipse([60,60,228,228],fill=(186,30,38)); d.ellipse([120,120,168,168],fill=(60,10,12)); put('reel',c)
    c=new('headroom',(214,142,28)); d=ImageDraw.Draw(c); d.text((240,48),'限高 HEADROOM 2.1m',font=cjk(44),fill=(40,24,10),anchor='mm'); put('headroom',c)
    c=np.zeros((256,256,3))+238; z=noise(256,3)*.6+noise(256,12)*.8; c-=np.clip((z-1.9)*2,0,1)[...,None]*120; c+=noise(256,10)[...,None]*7; put('pipe',Image.fromarray(np.clip(c,0,255).astype(np.uint8)))
    yy,xx=np.mgrid[0:256,0:256]; z=noise(512,9)[:256,:256]; c=200+32*np.sin(z*2.6+xx*.035)[...,None]+np.zeros(3); put('bag',Image.fromarray(np.clip(c,0,255).astype(np.uint8)))
    A=np.asarray(im).astype(np.float32); al=np.full(A.shape[:2],255,np.float32)
    def reg(n): x,y,w,h=C[n]; return slice(y,y+h),slice(x,x+w)
    for n,ink in(('G',(24,24,26)),('warn',(158,58,54))):
        r=reg(n); lum=A[r].min(-1); al[r]=np.clip((236-lum)/(236-(26 if n=='G' else 72)),0,1)*255*(.95 if n=='G' else .85); A[r]=ink
    r=reg('scuff'); yy,xx=np.mgrid[0:128,0:128]; e=np.clip(1.25-np.hypot((xx-64)/50,(yy-64)/58),0,1); z=noise(256,2)[:128,:128]*.6+noise(256,7)[:128,:128]*.8+np.repeat(noise(256,2)[:128,:1],128,1)*.5
    al[r]=np.clip((z+e*2.2-1.75)*1.5,0,1)*230; A[r]=(30,29,28)
    for n in('arrow','out','reel'):
        r=reg(n); x,y,w,h=C[n]; yy,xx=np.mgrid[0:h,0:w]; q=np.hypot(xx-w/2+.5,yy-h/2+.5); al[r]=np.clip(w/2-2-q,0,1)*255; m=q>w/2-3; A[r][m]=(150,146,136)
    im=Image.fromarray(np.dstack([A,al]).clip(0,255).astype(np.uint8),'RGBA')
    im.save('assets/labels.webp',exact=True,quality=88); print('labels',os.path.getsize('assets/labels.webp')//1024,'KB')
if __name__=='__main__':
    for f in(sys.argv[1:] or ['floor','macro','paint_atlas','plates','labels']): globals()[f]()
