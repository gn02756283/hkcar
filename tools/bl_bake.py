# blender -b --python tools/bl_bake.py -- samples size
import bpy,sys,os,math,time,numpy as np
sys.path.insert(0,'tools'); import layout as L, geom as G
a=sys.argv[sys.argv.index('--')+1:]; SPP=int(a[0]); SIZE=int(a[1]); t0=time.time()
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.render.engine='CYCLES'
p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='OPTIX'; p.get_devices()
for d in p.devices: d.use=d.type=='OPTIX'
cy=sc.cycles; cy.device='GPU'; cy.samples=SPP; cy.use_adaptive_sampling=False; cy.max_bounces=10; cy.diffuse_bounces=8; cy.sample_clamp_indirect=6; cy.use_light_tree=True
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True
b2=lambda P: np.stack([P[...,0],-P[...,2],P[...,1]],-1)
def mat(n,c,e=0,vc=False):
    m=bpy.data.materials.new(n); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); o=nt.nodes.new('ShaderNodeOutputMaterial')
    s=nt.nodes.new('ShaderNodeEmission' if e else 'ShaderNodeBsdfDiffuse'); s.inputs['Color'].default_value=(*c,1)
    if e: s.inputs['Strength'].default_value=e
    if vc: v=nt.nodes.new('ShaderNodeVertexColor'); v.layer_name='alb'; nt.links.new(v.outputs['Color'],s.inputs['Color'])
    nt.links.new(s.outputs[0],o.inputs['Surface']); return m
def obj(n,V,F,m):
    me=bpy.data.meshes.new(n); me.from_pydata(b2(np.asarray(V,float)).tolist(),[],[tuple(int(i) for i in f) for f in F]); o=bpy.data.objects.new(n,me); sc.collection.objects.link(o)
    for q in(m if isinstance(m,list) else [m]): me.materials.append(q)
    return o
scale=.9; L.pack(2048,3,scale)
M={k:mat(k,c) for k,c in dict(wall=(.74,.73,.69),ceil=(.70,.69,.66),beam=(.74,.73,.70),pillar=(.74,.73,.70),conc=(.35,.33,.31)).items()}
def qmesh(name,qs,ms):
    V=[];F=[];mi=[];uv=[]
    for q in qs:
        n=len(V);p,u,v=q['p'],q['u'],q['v'];V+=[p,p+u,p+u+v,p+v];F.append((n,n+1,n+2,n+3));mi.append(ms.index(q['mat']))
        if 'lm' in q:
            x,y,w,h,r=q['lm'];c=[(x,y+h),(x+w,y+h),(x+w,y),(x,y)] if not r else [(x,y),(x,y+h),(x+w,y+h),(x+w,y)]
        else: c=[(0,2048),(2048,2048),(2048,0),(0,0)]
        uv+=[(a/2048,1-b/2048) for a,b in c]
    o=obj(name,V,F,[M[m] for m in ms]); me=o.data
    for i,pl in enumerate(me.polygons): pl.material_index=mi[i]
    ul=me.uv_layers.new(name='lm'); ul.data.foreach_set('uv',np.array(uv).ravel()); return o
ms=list(M); rest=qmesh('rest',L.flat_quads('rest'),ms); M['floor']=mat('floor',(.33,.31,.285)); floor=qmesh('floor',L.flat_quads('floor'),['floor'])
# cars as simple coloured blockers
cache={}
for i,c in enumerate(L.cars):
    if c['m'] not in cache:
        D=np.load(f"build/cars/m_{c['m']}.npz"); V=D['V'];T=D['T'];l=L.CAR_L[c['m']][0]
        P=np.stack([V[:,1],V[:,2],l/2-V[:,0]],-1); Q=P*np.array([-1,1,1]); cache[c['m']]=(np.concatenate([P,Q]),np.concatenate([T,T[:,::-1]+len(P)]))
    P,T=cache[c['m']]; col=np.array(c['c'])*.7+.012; o=obj(f'car{i}',G.rot(P,math.radians(c['h']))+np.array([c['x'],0,c['z']]),T,mat(f'c{i}',col.tolist()))
tm=mat('tyre',(.015,.015,.015))
import importlib; sys.path.insert(0,'tools'); from carspecs import SPECS
for i,c in enumerate(L.cars):
    s=SPECS[c['m']]; W=[]
    for x in(s['fo'],s['fo']+s['wb']):
        for sg in(-1,1): W.append((sg*(s['W']/2-.13),s['rw'],s['L']/2-x))
    W=G.rot(np.array(W),math.radians(c['h']))+np.array([c['x'],0,c['z']])
    for q in W:
        bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=s['rw']-.004,depth=.2,location=tuple(b2(q)),rotation=(0,math.pi/2,math.radians(c['h']))); bpy.context.object.data.materials.append(tm)
def soup(name,S,m):
    P,N,U,C,T=S; o=obj(name,P,T,m); at=o.data.color_attributes.new('alb','FLOAT_COLOR','POINT'); at.data.foreach_set('color',np.concatenate([np.clip(C,0,1),np.ones((len(C),1))],1).ravel()); return o
clut=soup('clutter',G.clutter(),mat('clut',(1,1,1),vc=True))
sg=soup('signs',G.signs(),mat('sg',(.6,.6,.6)))
P,N,U,C,T=G.lamps()
em={}
for g in sorted({m['g'] for m in L.lamps}):
    if g>0: t=T[np.abs(C[T[:,0],0]-g)<1e-3]; obj(f'lamp{g}',P,t,mat(f'e{g}',(1,.965,.90),95*g))
# dim night light down the exit ramp
bpy.ops.object.light_add(type='AREA',location=((L.EX0+L.EX1)/2,-(L.ZS+7.5),3.2)); l=bpy.context.object.data; l.energy=90; l.size=3; l.color=(.75,.85,1)
def bake(o,img=None):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
    if img is not None:
        for m in o.data.materials: n=m.node_tree.nodes.new('ShaderNodeTexImage'); n.image=img; m.node_tree.nodes.active=n
    bpy.ops.object.bake(type='DIFFUSE',pass_filter={'DIRECT','INDIRECT'},target='IMAGE_TEXTURES' if img is not None else 'VERTEX_COLORS',margin=4,use_clear=True)
sg.hide_render=True      # signs must not shade the pillar behind them
for o in(floor,rest):
    im=bpy.data.images.new(o.name+'_lm',SIZE,SIZE,float_buffer=True,alpha=False); im.colorspace_settings.name='Non-Color'; bake(o,im)
    px=np.empty(SIZE*SIZE*4,np.float32); im.pixels.foreach_get(px); np.save(f'build/lm_{o.name}.npy',px.reshape(SIZE,SIZE,4)[::-1,:,:3].astype(np.float16)); print('BAKED',o.name,round(time.time()-t0,1),flush=True)
sg.hide_render=False
for o in(clut,sg):
    at=o.data.color_attributes.new('lit','FLOAT_COLOR','CORNER'); o.data.color_attributes.active_color=at; o.data.attributes.active_color=at if hasattr(o.data.attributes,'active_color') else None
    bake(o); at=o.data.color_attributes['lit']; c=np.empty(len(at.data)*4,np.float32); at.data.foreach_get('color',c); np.save(f'build/vc_{o.name}.npy',c.reshape(-1,3,4)[...,:3]); print('BAKED',o.name,round(time.time()-t0,1),flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('build/scene.blend')); print('DONE',round(time.time()-t0,1))
