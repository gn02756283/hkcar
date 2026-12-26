// Loads the baked car park (geometry, light maps, cars) and builds the scene.
import * as THREE from './vendor/three.module.js';

const COMMON = /* glsl */`
  #include <common>
`;
const OUT = /* glsl */`
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
`;

// light thrown by the player's own car: brake lamps, reversing lamps, dipped beam
const CARLIGHT = /* glsl */`
  uniform vec4 uCar; uniform vec3 uLamp;
  vec3 carLight(vec3 p, vec3 n){
    if(uLamp.x+uLamp.y+uLamp.z<.001) return vec3(0.);
    vec2 d=p.xz-uCar.xy; vec3 q=vec3(d.x*uCar.w-d.y*uCar.z,p.y,d.x*uCar.z+d.y*uCar.w); vec3 o=vec3(0.);
    if(dot(d,d)>150.) return o;
    for(int i=0;i<2;i++){ float s=i==0?1.:-1.;
      vec3 r=q-vec3(s*.62,.86,-1.98); float l2=dot(r,r)+.10; float b=max(0.,-r.z)/sqrt(l2);
      float nl=abs(dot(n,normalize(p-vec3(uCar.x,.8,uCar.y)))); nl=.35+.65*nl;
      o+=(vec3(1.,.035,.02)*uLamp.x*.16+vec3(1.,.96,.88)*uLamp.y*.22*b)*b*nl/l2;
      vec3 f=q-vec3(s*.62,.70,1.80); float fl=length(f)+.001; vec3 fd=f/fl; float c=smoothstep(.80,.99,fd.z)*smoothstep(.02,-.03,fd.y+abs(s*.0))*step(0.,f.z);
      o+=vec3(1.,.97,.90)*uLamp.z*c*2.2/(fl*fl+1.5)*nl; }
    return o; }`;

export async function loadWorld(renderer, onProgress) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xb4b0a7);      // concrete: hairline joints between wall pieces then never show as dark dashes
  const total = { n: 0, done: 0 };
  const track = p => { total.n++; return p.then(v => { total.done++; onProgress(total.done / total.n); return v; }); };

  const texLoader = new THREE.TextureLoader();
  const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const tex = (url, o = {}) => track(texLoader.loadAsync('assets/' + url).then(t => {
    t.flipY = false; t.colorSpace = o.srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    if (o.repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
    if (o.nomip) { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; }
    t.anisotropy = o.aniso ?? aniso; t.premultiplyAlpha = false; renderer.initTexture(t); return t;
  }));

  const [J, bin, FJ, fbin] = await Promise.all([
    track(fetch('assets/world.json').then(r => r.json())),
    track(fetch('assets/world.bin').then(r => r.arrayBuffer())), track(fetch('assets/fit.json').then(r => r.json())), track(fetch('assets/fit.bin').then(r => r.arrayBuffer()))
  ]);
  const TYPES = { f32: Float32Array, u16: Uint16Array, u32: Uint32Array, u8: Uint8Array, i16: Int16Array };
  const geom = name => {
    const g = new THREE.BufferGeometry(), own = name === 'car_fit' || name === 'wheel_rs' || name === 'antler', a = (own ? FJ : J).mesh[name].a, buf = own ? fbin : bin;
    for (const k in a) {
      const [off, n, type, size, norm] = a[k], arr = new TYPES[type](buf, off, n);
      if (k === 'index') g.setIndex(new THREE.BufferAttribute(arr, 1));
      else g.setAttribute(k, new THREE.BufferAttribute(arr, size, !!norm));
    }
    return g;
  };
  const carNames = Object.keys(J.mesh).filter(n => n.startsWith('car_')).map(n => n.slice(4)); carNames.push('fit');
  const [floorT, detailT, paintT, platesT, labelsT, lmF, lmR, ...carTex] = await Promise.all([
    tex('floor.webp', { repeat: true, srgb: true }), tex('detail.webp', { repeat: true }), tex('paint.webp', { srgb: true }),
    tex('plates.webp', { srgb: true }), tex('labels.webp', { srgb: true }), tex('lm_floor.webp', { nomip: true, aniso: 1 }), tex('lm_rest.webp', { nomip: true, aniso: 1 }),
    ...carNames.flatMap(n => [tex(`cars/${n}_c.webp`, { srgb: true, aniso: n === 'fit' ? 8 : 4 }), tex(`cars/${n}_n.webp`, { aniso: 4 })])
  ]);

  const [XW, XE, ZN, ZS] = J.bounds, R = J.range;
  const shared = {
    tDetail: { value: detailT }, lmF: { value: lmF }, lmR: { value: lmR }, R: { value: R },
    B: { value: new THREE.Vector4(XW, ZN, 1 / (XE - XW), 1 / (ZS - ZN)) }, uCar: { value: new THREE.Vector4(0, 0, 0, 1) }, uLamp: { value: new THREE.Vector3() }
  };
  const mat = (uniforms, vertexShader, fragmentShader, o = {}) => new THREE.ShaderMaterial({ uniforms: { ...shared, ...uniforms }, vertexShader, fragmentShader, ...o });
  const add = (g, m, order = 0) => { const o = new THREE.Mesh(g, m); o.matrixAutoUpdate = false; o.renderOrder = order; scene.add(o); return o; };

  // --- walls, ceiling, beams, pillars
  add(geom('rest'), mat({}, /* glsl */`
    attribute vec2 uv1; attribute float kind; varying vec2 vUv; centroid varying vec2 vL; varying vec3 vP; varying float vK;
    void main(){ vUv=uv; vL=uv1; vP=position; vK=kind; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`, COMMON + /* glsl */`
    uniform sampler2D tDetail, lmR; uniform float R; varying vec2 vUv; centroid varying vec2 vL; varying vec3 vP; varying float vK; ${CARLIGHT}
    void main(){
      vec3 l=texture2D(lmR,vL).rgb; l*=l*R; vec3 fn=cross(dFdx(vP),dFdy(vP)); float fl=length(fn); if(fl>1e-12) l+=carLight(vP,fn/fl);
      float d1=texture2D(tDetail,vUv*.62).r-.5, d2=texture2D(tDetail,vUv*2.3+.37).r-.5;
      float m=texture2D(tDetail,vUv*.071+vP.xz*.013).g-.5, m2=texture2D(tDetail,vUv*.23+.21).g-.5;
      float pil=step(2.5,vK)*step(vK,3.5), ce=step(.5,vK)*step(vK,1.5), co=step(3.5,vK), wa=step(vK,.5);
      vec3 a=mix(vec3(.835,.845,.835),vec3(.76,.76,.745),ce);
      a*=1.+d1*.42+d2*.40+m*.07+m2*.04;
      float low=(pil+wa)*(1.-smoothstep(.0,.55+.5*m2,vP.y));
      a*=1.-low*(.16+.5*max(0.,m2));
      float scuff=(pil)*smoothstep(.09,.20,m2+d1*.8)*smoothstep(1.15,.5,vP.y); a=mix(a,vec3(.43,.42,.40),scuff*.55);
      float chip=texture2D(tDetail,vUv*.36+.11).b*(pil*step(vP.y,1.2)*.8+ce*.12+wa*.3); a=mix(a,vec3(.50,.48,.45),chip*.7);
      // hairline cracks in the slab
      float cr=abs(texture2D(tDetail,vP.xz*.031+.5).g-.5+.12*(texture2D(tDetail,vP.xz*.21).g-.5)); a=mix(a,vec3(.93,.92,.88),ce*(1.-smoothstep(.0,.0032,cr))*.55);
      a=mix(a,vec3(.36,.34,.31)*(1.+d1),co);
      gl_FragColor=vec4(a*l,1.);
      ${OUT}
    }`));

  // --- floor (real concrete texture taken from the reference photos)
  const lmFloor = CARLIGHT + /* glsl */`vec3 floorLight(vec2 p){ vec3 l=texture2D(lmF,(p-B.xy)*B.zw).rgb; return l*l*R+carLight(vec3(p.x,0.,p.y),vec3(0.,1.,0.)); }`;
  add(geom('floor'), mat({ tFloor: { value: floorT } }, /* glsl */`
    varying vec3 vP; void main(){ vP=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`, COMMON + /* glsl */`
    uniform sampler2D tFloor, tDetail, lmF; uniform vec4 B; uniform float R; varying vec3 vP; ${lmFloor}
    void main(){
      vec2 p=vP.xz; vec3 n1=texture2D(tDetail,p*.043).rgb, n2=texture2D(tDetail,p*.17+.3).rgb;
      vec3 a=texture2D(tFloor,p/2.4).rgb, b=texture2D(tFloor,vec2(-p.x,p.y)/2.4*1.13+vec2(.37,.61)).rgb;
      vec3 c=mix(a,b,smoothstep(.36,.64,n2.g+(n1.g-.5)*.5));
      c/=.305;                                             // texture mean -> 1
      c=mix(vec3(1.),c,.92+.5*(n2.g-.5));
      c*=vec3(.366,.332,.292)*(1.+.42*(n1.g-.5)+.30*(n2.g-.5));
      float cr=abs(texture2D(tDetail,p*.021+.13).g-.5+.10*(texture2D(tDetail,p*.33).g-.5)); c*=1.-.30*.4*(1.-smoothstep(.0,.0012,cr));
      gl_FragColor=vec4(c*floorLight(p),1.);
      ${OUT}
    }`));
  add(geom('marks'), mat({ tPaint: { value: paintT } }, /* glsl */`
    varying vec3 vP; varying vec2 vUv; void main(){ vP=position; vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`, COMMON + /* glsl */`
    uniform sampler2D tPaint, tFloor, lmF; uniform vec4 B; uniform float R; varying vec3 vP; varying vec2 vUv; ${lmFloor}
    void main(){ vec4 t=texture2D(tPaint,vUv); if(t.a<.02) discard; gl_FragColor=vec4(t.rgb*.82*floorLight(vP.xz),t.a*.93); ${OUT} }`,
    { transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 }), 1);

  // --- clutter, pipes, signs: light baked per vertex
  const litMat = (o = {}) => mat({ tLab: { value: labelsT } }, /* glsl */`
    attribute vec4 color, lit; varying vec3 vC; varying vec2 vUv; uniform float R;
    void main(){ vUv=uv; vC=color.rgb*color.rgb*lit.rgb*lit.rgb*R; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`, COMMON + /* glsl */`
    uniform sampler2D tLab; varying vec3 vC; varying vec2 vUv; void main(){ vec4 t=texture2D(tLab,vUv); gl_FragColor=vec4(t.rgb*vC,t.a); ${OUT} }`, o);
  add(geom('clutter'), litMat({ side: THREE.DoubleSide }));
  add(geom('signs'), litMat({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 }), 2);
  add(geom('lamps'), mat({}, `attribute vec4 color; varying float v; void main(){ v=color.r; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    COMMON + `varying float v; void main(){ gl_FragColor=vec4(vec3(1.,.985,.95)*(v*55.+.06),1.); ${OUT} }`));

  // --- soft glow around the tubes
  {
    const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3]);
    const on = J.lamps.filter(l => l[2] > 0); g.setAttribute('l', new THREE.InstancedBufferAttribute(new Float32Array(on.flat()), 3)); g.instanceCount = on.length;
    const glow = new THREE.Mesh(g, mat({}, `attribute vec3 l; varying vec2 q; varying float a; void main(){ q=position.xy; vec4 c=viewMatrix*vec4(l.x,2.53,l.y,1.); vec4 e=viewMatrix*vec4(1.,0.,0.,0.); vec2 d=e.xy; float s=.34; c.xy+=q*s+d*q.x*.62; c.z+=.05; a=l.z*smoothstep(.6,2.,-c.z); gl_Position=projectionMatrix*c; }`,
      COMMON + `varying vec2 q; varying float a; void main(){ float r=max(0.,1.-length(q)); gl_FragColor=vec4(vec3(1.,.97,.9)*r*r*r*.07*a,1.); }`, { transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    glow.frustumCulled = false; glow.renderOrder = 5; scene.add(glow); scene.userData.glow = glow;
  }

  // --- reflection probes rendered from the scene itself
  renderer.compile(scene, new THREE.PerspectiveCamera());
  const pm = new THREE.PMREMGenerator(renderer); scene.userData.glow.visible = false;
  const probe = (x, y, z) => pm.fromScene(scene, 0, .05, 80, { size: 256, position: new THREE.Vector3(x, y, z) }).texture;
  const envOwn = pm.fromScene(scene, 0, .05, 80, { size: 512, position: new THREE.Vector3(1.78, 1.1, 2.8) }).texture;
  const envs = [probe(1.78, 1.1, 2.8), probe(1.78, 1.15, -11.8), probe(1.78, 1.15, 17.7)];
  scene.userData.glow.visible = true;

  // --- cars
  const carTexMap = {}; carNames.forEach((n, i) => carTexMap[n] = [carTex[i * 2], carTex[i * 2 + 1]]);
  const glassGeo = {}, carGeo = {}; carNames.forEach(n => { const g = geom('car_' + n); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, .25, 0), .95); carGeo[n] = g; if (n === 'fit') g.setAttribute('pw', g.attributes.position);      // the fourth number is the material
    const [off, cnt, type] = (n === 'fit' ? FJ : J).mesh['car_' + n].g, q = new THREE.BufferGeometry(); for (const k of ['position', 'normal', 'uv']) q.setAttribute(k, g.attributes[k]);
    q.setIndex(new THREE.BufferAttribute(new TYPES[type](n === 'fit' ? fbin : bin, off, cnt), 1)); q.boundingSphere = g.boundingSphere; glassGeo[n] = q; });
  const carMat = (c, env) => {
    const m = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 1, metalness: 0, envMap: envs[env], envMapIntensity: 1, side: THREE.DoubleSide });      // back faces = inside of the body shell
    m.onBeforeCompile = s => {
      Object.assign(s.uniforms, { tC: { value: carTexMap[c.m][0] }, tN: { value: carTexMap[c.m][1] }, paint: { value: new THREE.Color(...c.c) }, li: { value: c.li }, belt: { value: c.cb.b }, uCar: shared.uCar, uLamp: shared.uLamp }); m.userData.u = s.uniforms;
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 cab; varying vec4 vCab; varying vec2 vCuv; varying vec3 vO, vW, vWn;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvCuv=uv; vO=position; vCab=cab; vW=(modelMatrix*vec4(position,1.)).xyz; vWn=normalize(mat3(modelMatrix)*normal);');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
        uniform sampler2D tC,tN; uniform vec3 paint; uniform float li,belt; varying vec4 vCab; varying vec2 vCuv; varying vec3 vO, vW, vWn; float gAO; ${CARLIGHT}`)
        .replace('#include <map_fragment>', `vec4 tc=texture2D(tC,vCuv); vec4 t2=texture2D(tN,vCuv); float tn=t2.r, inside=max(step(.02,vCab.a),gl_FrontFacing?0.:1.); if(t2.a<.62&&vCab.a<.02) discard; diffuseColor.rgb=mix(paint,tc.rgb*tc.rgb*.35+tc.rgb*.65,smoothstep(.02,.98,tc.a));
          float hY=vO.y*3.; gAO=mix(.24,1.,smoothstep(.0,.80,hY));
          if(inside>.5){ if(vCab.a>.02){ diffuseColor.rgb=vCab.rgb*vCab.rgb; gAO=vCab.a*.62; } else { float up=smoothstep(belt-.02,belt+.05,hY); diffuseColor.rgb=mix(vec3(.035,.035,.037),vec3(.27,.262,.245),up); gAO=mix(.28,.42,up); } tc.a=1.; tn=.9; }`)
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=mix(.11,max(.045,tn),tc.a);')
        .replace('#include <metalnessmap_fragment>', 'float metalnessFactor=(1.-inside)*tc.a*smoothstep(.45,.60,min(tc.r,tc.b))*step(tn,.21)*step(.1,tn);')
        .replace('#include <opaque_fragment>', `outgoingLight*=li*gAO;
          outgoingLight+=diffuseColor.rgb*(1.-inside)*carLight(vW,vWn)*.8+.03*(1.-inside)*carLight(vW,vWn);
          #include <opaque_fragment>`);
    };
    m.customProgramCacheKey = () => 'car'; return m;
  };
  // the player's own car: every panel carries its own material; only lamps, grille mesh and lettering use a picture
  const ownMat = c => {
    const NM = FJ.mats.length, m = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 1, metalness: 0, envMap: envOwn, side: THREE.DoubleSide });
    m.onBeforeCompile = s => {
      Object.assign(s.uniforms, { tC: { value: carTexMap.fit[0] }, tN: { value: carTexMap.fit[1] }, paint: { value: new THREE.Color(...c.c) }, li: { value: c.li }, uCar: shared.uCar, uLamp: shared.uLamp, pal: { value: FJ.mats.map(a => new THREE.Vector4(...a)) }, pal2: { value: FJ.mats.map(a => new THREE.Vector2(a[4], a[5])) } }); m.userData.u = s.uniforms;
      s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\nattribute vec4 cab, pw; uniform vec4 pal[${NM}]; uniform vec2 pal2[${NM}]; varying vec4 vCab, vMt; varying vec2 vCuv, vMk; varying vec3 vO, vON, vCam;`).replace('#include <begin_vertex>', '#include <begin_vertex>\nvCuv=uv; vO=position*3.; vON=normal; vCab=cab; int mi=int(pw.w*32767.+.5)-1; vMt=mi<0?vec4(0.):pal[mi]; vMk=mi<0?vec2(0.):pal2[mi]; vCam=(inverse(modelMatrix)*vec4(cameraPosition,1.)).xyz*3.-vO;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
        uniform sampler2D tC,tN; uniform mat3 normalMatrix; uniform vec3 paint; uniform float li; varying vec4 vCab, vMt; varying vec2 vCuv, vMk; varying vec3 vO, vON, vCam; vec4 T; vec2 RM; float gAO, inside, kd; uniform vec4 uCar; uniform vec3 uLamp;`)
        .replace('#include <map_fragment>', `kd=floor(vMk.y+.5); vec3 eye=vCam+vO; bool cin=abs(eye.x)<.72&&eye.y>.5&&eye.y<1.46&&eye.z>-1.5&&eye.z<.75;          // seen from a seat
          inside=vCab.a>.02||(cin&&vMk.y<1.2&&(vO.z<.93||dot(vON,vCam)<0.||(abs(vO.x)>.66&&vO.y>.97&&vO.z<1.15)))||(!gl_FrontFacing&&dot(normalize(vON),normalize(vCam))<.05)?1.:0.; T=vec4(0.); RM=vec2(vMt.a,vMk.x); float hY=vO.y; gAO=mix(.24,1.,smoothstep(.0,.80,hY));
          if(cin&&vMk.y>1.2) gAO*=.38;                                  // rubber strips stay black against the pale trim
          if(inside>.5){ RM=vec2(.9,0.); if(vCab.a>.02){ diffuseColor.rgb=vCab.rgb*vCab.rgb; gAO=vCab.a*.62; }
            else { float up=smoothstep(1.03,1.12,hY); diffuseColor.rgb=mix(vec3(.030,.030,.031),vec3(.30,.292,.275),up); vec3 fn=normalize(vec3(-vO.x,1.08-vO.y,-.3-vO.z)); gAO=mix(.26,.40,up)*(.62+.38*abs(fn.x)+.12*abs(fn.z))*mix(1.12,.86,smoothstep(1.2,1.5,hY)); if(kd>.5&&up>.5&&!cin) diffuseColor.rgb=vec3(.012); } }
          else if(kd<.5) diffuseColor.rgb=paint;
          else if(kd<1.5) diffuseColor.rgb=vMt.rgb;
          else { vec2 q=vCuv;
            if(kd<2.5){ vec3 n=normalize(vON), v=normalize(vCam), t=normalize(vec3(n.z,0.,-n.x))*(vO.x<0.?-1.:1.)*(vO.z>0.?1.:-1.); float d=.013/max(.35,dot(n,v)); q+=vec2(-dot(v,t),v.y-dot(n,v)*n.y)*d*1650./2048.; }      // lamp insides sit behind the clear lens
            T=texture2D(tC,q); if(kd>3.5&&T.a<.02) discard; RM=texture2D(tN,q).rg; diffuseColor.rgb=T.rgb; if(kd>3.5){ diffuseColor.rgb=mix(vO.z>0.?vec3(.0125):paint,T.rgb,T.a); RM=mix(vec2(vO.z>0.?.22:.1,0.),RM,T.a); } }`)
        .replace('#include <normal_fragment_maps>', `if(vCab.a<.02) normal=inside>.5?normalize(normalMatrix*vec3(-vO.x,1.08-vO.y,-.3-vO.z)):gl_FrontFacing?normal:-normal;`)
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=max(.04,RM.x);').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=RM.y;')
        .replace('#include <opaque_fragment>', `outgoingLight*=li*gAO;
          if(inside<.5&&kd>1.5&&kd<2.5){ float red=smoothstep(.01,.05,T.r-T.g*2.5)*(.30+T.r*3.2), wh=step(.12,T.g);
            if(vO.z<-1.2) outgoingLight+=vec3(1.,.004,.006)*red*(uLamp.x*.62*step(.757,vO.y)+uLamp.z*.012)+vec3(1.,.95,.85)*wh*uLamp.y*1.4*step(.6,abs(vO.x));
            else outgoingLight+=vec3(1.,.97,.9)*smoothstep(.30,.75,T.b)*uLamp.z*2.5; }
          #include <opaque_fragment>`);
    };
    m.customProgramCacheKey = () => 'own'; return m;
  };
  // real glass: tinted, mirror-like layer over the cut-out windows
  const glassMat = (c, env) => {
    const m = new THREE.MeshStandardMaterial({ color: 0, roughness: .03, metalness: 0, envMap: c.m === 'fit' ? envOwn : envs[env], transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor });
    m.onBeforeCompile = s => {
      m.userData.u = s.uniforms; Object.assign(s.uniforms, { tN: { value: carTexMap[c.m][1] }, own: { value: c.m === 'fit' ? 1 : 0 }, li: { value: c.li }, bz: { value: c.cb.z }, win: { value: 0 } });
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vCuv; varying vec3 vO;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvCuv=uv; vO=position;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D tN; uniform float li,bz,win,own; varying vec2 vCuv; varying vec3 vO;')
        .replace('#include <map_fragment>', 'if(own<.5&&texture2D(tN,vCuv).a>.62) discard; if(win>.5&&vO.x<0.&&vO.z*3.>-.12&&vO.z*3.<.70&&vO.y*3.>.98&&vO.y*3.<1.02+win*.45) discard;')
        .replace('#include <opaque_fragment>', 'outgoingLight*=li;\n#include <opaque_fragment>')
        .replace('#include <dithering_fragment>', 'float rf=max(gl_FragColor.r,max(gl_FragColor.g,gl_FragColor.b)), tint=mix(.62,.38,smoothstep(-.06,.0,vO.z*3.-bz)); gl_FragColor.a=min(1.,tint+(1.-tint)*rf*1.5);');
    };
    m.customProgramCacheKey = () => 'glass'; return m;
  };
  const wheelM = [[], [], []], wheelC = [[], [], []], plateP = [], plateU = [], plateC = [], plateL = [], plateI = [];
  const obj = new THREE.Object3D(), M = new THREE.Matrix4(), v3 = new THREE.Vector3();
  J.cars.forEach(c => {
    const env = c.z < -7.4 ? (c.z < -15 ? 1 : 1) : c.z > 13 ? 2 : 0;
    const o = new THREE.Mesh(carGeo[c.m], carMat(c, env)); o.position.set(c.x, 0, c.z); o.rotation.y = c.h * Math.PI / 180; o.scale.setScalar(3); o.updateMatrix(); o.matrixAutoUpdate = false; scene.add(o);
    const gl = new THREE.Mesh(glassGeo[c.m], glassMat(c, env)); gl.position.copy(o.position); gl.rotation.copy(o.rotation); gl.scale.copy(o.scale); gl.updateMatrix(); gl.matrixAutoUpdate = false; gl.renderOrder = 3; scene.add(gl);
    const base = new THREE.Matrix4().makeRotationY(o.rotation.y).setPosition(c.x, 0, c.z), [r, zf, zr, hx] = c.w;
    for (const z of [zf, zr]) for (const s of [-1, 1]) {
      obj.position.set(s * hx, r, z); obj.rotation.set(0, 0, 0); obj.rotateZ(-s * Math.PI / 2); obj.rotateY((c.x * 7.3 + z) % 3); obj.scale.set(r, 1, r); obj.updateMatrix();
      wheelM[c.rt].push(base.clone().multiply(obj.matrix)); wheelC[c.rt].push(new THREE.Color(...c.rim));
    }
    const [zfp, yf, af, zrp, yr, ar] = c.pf;
    for (const e of [0, 1]) {
      const n = plateP.length / 3, w = .26, h = .058, [u0, v0, u1, v1] = c.pl, y0 = e ? yr : yf, z0 = e ? zrp : zfp, sl = e ? ar : -af;
      for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
        v3.set((e ? -a : a) * w, y0 + b * h, z0 + Math.tan(sl) * b * h * (e ? 1 : 1)).applyMatrix4(base); plateP.push(v3.x, v3.y, v3.z);
        plateU.push(u0 + (a + 1) / 2 * u1, v0 + (1 - (b + 1) / 2) * v1); e ? plateC.push(.95, .66, .02) : plateC.push(.86, .86, .84); plateL.push(c.li);
      }
      plateI.push(n, n + 1, n + 2, n, n + 2, n + 3);
    }
  });
  const wheelMatOf = (y0 = 0) => {
    const m = new THREE.MeshStandardMaterial({ roughness: 1, metalness: 0, envMap: envs[0] });
    m.onBeforeCompile = s => {
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float k; varying float vK; varying float vWy;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvK=k; vWy=(instanceMatrix*vec4(position,1.)).y+' + y0.toFixed(3) + ';');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vK; varying float vWy;')
        .replace('#include <color_fragment>', 'vec3 rim=vColor.rgb; float sp=step(.5,vK)*step(vK,1.5), br=step(1.5,vK); diffuseColor.rgb=mix(vec3(.016),rim,sp); diffuseColor.rgb=mix(diffuseColor.rgb,(rim*.22+.008)*(vK>2.5?.16:1.),br);')
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=mix(.85,.30,sp+br*.5);').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=sp*.75;')
        .replace('#include <opaque_fragment>', 'outgoingLight*=mix(.16,.62,smoothstep(.0,.62,vWy));\n#include <opaque_fragment>');
    };
    m.customProgramCacheKey = () => 'wheel' + y0; return m;
  };
  for (let d = 0; d < 3; d++) {
    const m = wheelMatOf();
    const I = new THREE.InstancedMesh(geom('wheel' + d), m, wheelM[d].length); wheelM[d].forEach((x, i) => { I.setMatrixAt(i, x); I.setColorAt(i, wheelC[d][i]); }); I.frustumCulled = false; scene.add(I);
  }
  {
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(plateP, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(plateU, 2)); g.setAttribute('color', new THREE.Float32BufferAttribute(plateC, 3)); g.setAttribute('li', new THREE.Float32BufferAttribute(plateL, 1)); g.setIndex(plateI);
    add(g, mat({ tP: { value: platesT }, fm: { value: J.floorMean } }, `attribute vec3 color; attribute float li; varying vec3 c; varying vec2 vUv; uniform float fm; void main(){ vUv=uv; c=color*li*fm*.62; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
      COMMON + `uniform sampler2D tP; varying vec3 c; varying vec2 vUv; void main(){ gl_FragColor=vec4(texture2D(tP,vUv).rgb*c,1.); ${OUT} }`, { side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
  }
  scene.traverse(o => { if (o.isMesh) o.updateMatrix(); });
  // the player's car body + glass (rotating wheels, cockpit and mirrors are added in drive.js)
  const makePlayer = paint => {
    const c = { m: 'fit', c: paint, li: 1, cb: FJ.cb }, body = new THREE.Mesh(carGeo.fit, ownMat(c)), glass = new THREE.Mesh(glassGeo.fit, glassMat(c, 0)); body.scale.setScalar(3); glass.scale.setScalar(3); glass.renderOrder = 3;
    return { body, glass, w: FJ.w, decals: FJ.decals, wheelGeo: geom('wheel_rs'), antlerGeo: geom('antler'), wheelMat: wheelMatOf(FJ.w[0]), env: envs[0], setLight(v) { for (const m of [body.material, glass.material]) if (m.userData.u) m.userData.u.li.value = v; } };
  };
  return { scene, data: J, shared, makePlayer, OUT, COMMON };
}
