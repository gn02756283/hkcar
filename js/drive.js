// Driving mode: car rendering, driver's eye / top view, working mirrors, parking guidance, scoring.
import * as THREE from './vendor/three.module.js';
import { CAR, Vehicle, clamp, near, clearance, closest, footprint, curvature, BODY } from './vehicle.js';
import { search, Guide, autopilot, wrap, move } from './planner.js';
import { W as BW, D as BD, MODULE, AISLE } from './park.js';
import { Slide, SteerSlides } from './steer.js';
import { buildCockpit, EYE, roundRect } from './cockpit.js';
const $ = id => document.getElementById(id), TAU = Math.PI * 2, { sin, cos, abs, PI } = Math;
// target: rear axle position that centres the car in the bay
export const BAY = { x: BW / 2, z: -BD / 2 - CAR.mid, x0: 0, x1: BW, z0: -BD, z1: 0, n: 68 };
const START = [-9.05, AISLE / 2, PI / 2], NAMES = { pillar: '柱', car: '旁邊的車', junk: '雜物', wall: '牆', barrier: '閘' };
const ease = (a, b, k) => a + (b - a) * k;

export class Drive {
  constructor({ renderer, world, camera, store, sfx, toast }) {
    Object.assign(this, { renderer, world, scene: world.scene, cam: camera, store, sfx, toast }); this.cols = world.data.colliders; this.car = new Vehicle(this.cols); this.on = false; this.view = 'seat'; this.look = 'front';
    this.hint = store.get('hint', true); this.pip = store.get('pip', true); this.selfC = store.get('selfC', false); this.rcam = store.get('rcam', true); this.pdc = store.get('pdc', true); this.lights = store.get('lights', true); this.antler = store.get('antler', true); this.sSteer = store.get('sBtn', 1); this.brkT = -1e9;
    this.yaw = this.pit = 0; this.e = EYE.clone(); this.ey = 0; this.ep = -.09; this.fov = 60; this.leanK = 0; this.dragY = this.dragP = 0; this.tick = 0; this.stats = null; this.auto = false; this.keys = new Set(); this.steerT = null;
    this.build(); this.controls(); this.reset();
  }
  // ------------------------------------------------------------------ scene objects
  build() {
    const { scene, world } = this, P = this.P = world.makePlayer([.53, .525, .50]), root = this.root = new THREE.Group(), body = this.bodyG = new THREE.Group(); root.add(body); body.add(P.body, P.glass);
    const C = this.C = buildCockpit(P.env); C.inn.traverse(o => o.layers.set(1)); body.add(C.inn, C.ext);
    const [rw, zf, zr, hx] = P.w; this.wheels = [];
    for (const [z, f] of [[zf, 1], [zr, 0]]) for (const s of [1, -1]) { const st = new THREE.Group(); st.position.set(s * (hx + .005), rw, z); const m = new THREE.InstancedMesh(P.wheelGeo, P.wheelMat, 1); m.setColorAt(0, new THREE.Color(.62, .63, .65)); m.frustumCulled = false; st.add(m); root.add(st); this.wheels.push({ st, m, s, f, rw }); }
    body.add(this.trim(P), this.antlers = this.makeAntlers(P)); this.antlers.visible = this.antler;
    // contact shadow
    const sh = this.shadow = new THREE.Mesh(new THREE.PlaneGeometry(3.1, 5.4).rotateX(-PI / 2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, vertexShader: 'varying vec2 p; void main(){ p=position.xz; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
      fragmentShader: 'varying vec2 p; float bx(vec2 q,vec2 h,float r){ vec2 d=abs(q)-h+r; return length(max(d,0.))+min(max(d.x,d.y),0.)-r; } void main(){ float d=bx(p,vec2(.80,1.95),.3); float a=.80*(1.-smoothstep(-.55,.42,d)); a=max(a,.35*(1.-smoothstep(-.2,.7,d))); gl_FragColor=vec4(0.,0.,0.,a); }' }));
    sh.position.y = .012; sh.renderOrder = 1.5; root.add(sh); scene.add(root); root.visible = false;
    // ---- mirrors: off-screen views
    const { OUT, COMMON } = world, rt = (w, h) => new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: 2, generateMipmaps: false });
    this.mMat = (tex, flip = 1) => new THREE.ShaderMaterial({ uniforms: { t: { value: tex }, flip: { value: flip }, tint: { value: new THREE.Color(.90, .93, .94) }, edge: { value: 1 } }, vertexShader: 'varying vec2 v; void main(){ v=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
      fragmentShader: COMMON + `uniform sampler2D t; uniform vec3 tint; uniform float flip, edge; varying vec2 v; void main(){ vec2 q=flip>0.?vec2(1.-v.x,v.y):v; vec2 e=min(v,1.-v); gl_FragColor=vec4(texture2D(t,q).rgb*tint*mix(1.,smoothstep(.0,.045,min(e.x*1.6,e.y)),.55*edge),1.); ${OUT} }` });
    this.mir = C.mirrors.map(m => {
      const n = EYE.clone().sub(m.pos).normalize().add(m.aim.clone().normalize()).normalize(), T = rt(m.name === 'C' ? 512 : 384, m.name === 'C' ? 128 : 246), g = new THREE.Mesh(roundRect(m.w, m.h, m.r), this.mMat(T.texture)); g.position.copy(m.pos); g.lookAt(m.pos.clone().add(n)); g.layers.set(1); body.add(g);
      if (m.name === 'C') { C.mirrorHousing.position.copy(m.pos).addScaledVector(n, -.0145); C.mirrorHousing.quaternion.copy(g.quaternion); C.mirrorHousing.layers.set(1); } else g.position.addScaledVector(n, .0035);
      const cam = new THREE.PerspectiveCamera(m.fov * m.h / m.w * 1.02, m.w / m.h, .14, 60); cam.layers.set(0); return { ...m, n, T, g, cam, age: 9 };
    });
    this.rc = { T: rt(320, 192), cam: new THREE.PerspectiveCamera(82, 1.66, .05, 40) }; this.rc.cam.layers.set(0); this.rc.cam.layers.enable(3); this.rcMat = this.mMat(this.rc.T.texture, 1); this.rcMat.uniforms.edge.value = 0; this.rcMat.uniforms.tint.value.set(1, 1, 1);
    // picture-in-picture mirrors for the narrow phone view
    this.hud = new THREE.Scene(); this.hudCam = new THREE.OrthographicCamera(0, 1, 1, 0, -1, 1); this.pipM = ['L', 'R'].map((k, i) => { const bg = new THREE.Mesh(roundRect(158, 104, 16), new THREE.MeshBasicMaterial({ color: 0x050607, toneMapped: false })), q = new THREE.Mesh(roundRect(150, 96, 13), this.mir[i].g.material); q.position.z = .1; const G = new THREE.Group(); G.add(bg, q); this.hud.add(G); return G; });
    // ---- top view helpers
    this.top = new THREE.PerspectiveCamera(30, 2, 1, 60); this.top.layers.enable(2); this.top.up.set(0, 0, -1); this.tc = [0, 1, 20];
    const caps = new THREE.Group(), cm = new THREE.MeshBasicMaterial({ color: 0x23262b, toneMapped: false }); for (const c of this.cols) if (c.kind === 'pillar') { const q = new THREE.Mesh(new THREE.PlaneGeometry(c.hx * 2, c.hz * 2).rotateX(-PI / 2), cm); q.position.set(c.x, 1.985, c.z); caps.add(q); } caps.traverse(o => o.layers.set(4)); this.top.layers.enable(4); scene.add(caps);
    const line = (order, layer) => { const g = new THREE.BufferGeometry(), m = new THREE.Mesh(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: { cur: { value: 0 }, at: { value: 0 }, time: { value: 0 } },
      vertexShader: 'attribute vec4 a; varying vec4 v; void main(){ v=a; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
      // a = across -1..1, metres along, segment, direction
      fragmentShader: `varying vec4 v; uniform float cur,at,time; void main(){ float s=floor(v.z+.5); if(s<cur-.5||(s<cur+.5&&v.y<at-.02)) discard; vec3 c=v.w>0.?vec3(.20,.62,1.):vec3(1.,.70,.08); float on=s<cur+.5?1.:.62; float ch=fract((v.y+abs(v.x)*.16)*1.6-time*.9); float ar=smoothstep(.58,.66,ch)*smoothstep(1.,.92,ch); float ed=smoothstep(.70,.80,abs(v.x)); c=mix(c,vec3(1.),ar*.75*on); gl_FragColor=vec4(c,on*(.34+.55*ar+.45*ed)*smoothstep(1.,.93,abs(v.x))); }` })); m.frustumCulled = false; m.renderOrder = order; m.layers.set(layer); scene.add(m); return m; };
    this.path = line(4, 2); this.path.visible = false;
    const solid = (n, layers, order = 4) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 6 * 3), 3).setUsage(THREE.DynamicDrawUsage)); g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 6 * 4), 4).setUsage(THREE.DynamicDrawUsage)); const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, toneMapped: false, side: THREE.DoubleSide })); m.frustumCulled = false; m.renderOrder = order; m.layers.set(layers[0]); layers.slice(1).forEach(l => m.layers.enable(l)); scene.add(m); return { m, n: 0, max: n }; };
    this.track = solid(90, [2, 3]); this.ghost = solid(60, [2]); this.bayL = solid(12, [2]);
  }
  /** blank number plates (the owner's plate is not shown), badges, rear wiper and aerial */
  trim(P) {
    const G = new THREE.Group(), D = P.decals, V = a => new THREE.Vector3(...a), sit = (o, d, up = .002) => { const n = V(d.slice(3)); o.position.copy(V(d)).addScaledVector(n, up); const u = new THREE.Vector3(0, 1, 0).cross(n).normalize(); o.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(u, n.clone().cross(u), n)); G.add(o); return o; };
    const std = o => new THREE.MeshStandardMaterial({ envMap: P.env, roughness: .5, envMapIntensity: .7, ...o }), box = (w, h, d, m) => new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m), black = std({ color: 0x0b0b0c, roughness: .4 });
    const plate = (d, c) => { const o = sit(box(.54, .125, .012, black), d, .010); const f = new THREE.Mesh(new THREE.PlaneGeometry(.515, .108), std({ color: c })); f.position.z = .0065; o.add(f); }; plate(D.plateF, 0xe8e8e2); plate(D.plateR, 0xe0a818);
    const a = V(D.wiper), b = V(D.wiperE), arm = box(a.distanceTo(b) + .03, .016, .012, black), n = V(D.wiper.slice(3)); arm.position.copy(a).add(b).multiplyScalar(.5).addScaledVector(n, .022); const u = b.clone().sub(a).normalize(), w = n.clone().cross(u).normalize(); arm.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(u, w, u.clone().cross(w))); G.add(arm); sit(box(.075, .045, .03, black), D.wiper, .014);
    const aerial = new THREE.Mesh(new THREE.CylinderGeometry(.0025, .006, .20, 6), black); aerial.position.set(0, 1.575, -1.20); aerial.rotation.x = -.85; const foot = new THREE.Mesh(new THREE.SphereGeometry(.034, 10, 6), black); foot.scale.set(.7, .55, 1.2); foot.position.set(0, 1.500, -1.12); G.add(aerial, foot); return G;
  }
  /** a pair of brown soft-toy reindeer antlers clipped to the roof edge above the front doors */
  makeAntlers(P) {
    const G = new THREE.Group(), [x, y, z] = P.decals.antler, m = new THREE.MeshStandardMaterial({ color: new THREE.Color(.135, .060, .027), roughness: 1, envMap: P.env, envMapIntensity: .85 });
    m.onBeforeCompile = s => {
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vO;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvO=position;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
        varying vec3 vO; float h3(vec3 p){ p=fract(p*.3183099+.1); p*=17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
        float n3(vec3 x){ vec3 i=floor(x), f=fract(x); f=f*f*(3.-2.*f); return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z); }`)
        .replace('#include <normal_fragment_maps>', `float px=length(fwidth(vO)), nap=1.-smoothstep(.0012,.005,px); vec3 q=vO*420.;                    // short pile, fading out where it would only flicker
          normal=normalize(normal+(vec3(n3(q),n3(q+31.),n3(q+67.))-.5)*.85*nap); float pile=n3(vO*vec3(520.,260.,520.)), soft=n3(vO*38.);
          diffuseColor.rgb*=mix(1.,.62+.76*pile,nap)*(.86+.28*soft); diffuseColor.rgb*=1.-.45*(1.-smoothstep(.0006,.0022+px,abs(vO.z)));      // sewn edge`)
        .replace('#include <opaque_fragment>', 'float rim=pow(1.-clamp(dot(normalize(normal),normalize(vViewPosition)),0.,1.),2.6); outgoingLight+=vec3(.17,.10,.06)*rim*.5;\n#include <opaque_fragment>');
    };
    m.customProgramCacheKey = () => 'plush'; const strap = new THREE.MeshStandardMaterial({ color: 0x0c0c0d, roughness: .6, envMap: P.env });
    for (const s of [1, -1]) { const g = new THREE.Group(), a = new THREE.Mesh(P.antlerGeo, m), b = new THREE.Mesh(new THREE.CylinderGeometry(.036, .043, .022, 24), strap); g.position.set(s * x, y, z); g.scale.x = s; a.position.y = .040; b.position.y = .004; b.rotation.z = -.32; b.rotation.x = .12; g.rotation.y = s * .10; g.add(a, b); G.add(g); }
    return G;
  }
  quad(S, a, b, c, d, col) { if (S.n >= S.max) return; const p = S.m.geometry.attributes.position.array, k = S.m.geometry.attributes.color.array; let i = S.n * 18, j = S.n * 24; for (const q of [a, b, c, a, c, d]) { p[i++] = q[0]; p[i++] = q[2] ?? .022; p[i++] = q[1]; for (const v of col) k[j++] = v; } S.n++; }
  seg(S, a, b, w, col) { const dx = b[0] - a[0], dz = b[1] - a[1], l = Math.hypot(dx, dz) || 1, x = -dz / l * w / 2, z = dx / l * w / 2; this.quad(S, [a[0] + x, a[1] + z], [b[0] + x, b[1] + z], [b[0] - x, b[1] - z], [a[0] - x, a[1] - z], col); }
  flush(S) { S.m.geometry.setDrawRange(0, S.n * 6); S.m.geometry.attributes.position.needsUpdate = S.m.geometry.attributes.color.needsUpdate = true; }

  // ------------------------------------------------------------------ input
  controls() {
    this.sb = new SteerSlides($('sL'), $('sR'), () => { this.takeOver(); this.steerT = null; }); this.sb.sens = this.sSteer;
    this.ped = { brake: 0, gas: 0 }; this.slides = [];
    for (const k of ['brake', 'gas']) { const el = $(k), fill = el.querySelector('i'); this.slides.push(new Slide([el], q => { const r = el.getBoundingClientRect(); return [clamp((r.bottom - q.y) / r.height * 1.12, k === 'brake' ? .2 : .06, 1), el]; }, v => { this.ped[k] = v; fill.style.height = v * 100 + '%'; }, () => this.takeOver())); }
    document.querySelectorAll('#gears button').forEach(b => b.onclick = () => { this.takeOver(); this.shift(b.dataset.g); });
    document.querySelectorAll('#glance button').forEach(b => b.onclick = () => this.setLook(this.look === b.dataset.l ? 'front' : b.dataset.l));
    $('centre').onclick = () => { this.takeOver(); this.steerT = 0; }; $('hintB').onclick = () => { this.hint = !this.hint; this.store.set('hint', this.hint); this.replan(); this.sync(); }; $('demo').onclick = () => this.demo(); $('replan').onclick = () => { this.replan(); this.toast('已由目前位置重新計算路線'); };
    $('viewB').onclick = () => this.setView(this.view === 'top' ? 'seat' : 'top'); $('again').onclick = () => this.reset(); $('resAgain').onclick = () => { $('result').classList.remove('show'); this.reset(); }; $('resX').onclick = () => $('result').classList.remove('show');
    addEventListener('keydown', e => { if (!this.on || e.repeat || e.metaKey || e.ctrlKey) return; this.keys.add(e.code); const g = { Digit1: 'P', Digit2: 'R', Digit3: 'N', Digit4: 'D' }[e.code]; if (g) this.shift(g); const l = { KeyQ: 'L', KeyE: 'R', KeyC: 'C', KeyX: 'lean', KeyZ: 'back' }[e.code]; if (l) this.setLook(this.look === l ? 'front' : l); if (e.code === 'KeyV') this.setView(this.view === 'top' ? 'seat' : 'top'); });
    addEventListener('keyup', e => this.keys.delete(e.code)); addEventListener('blur', () => this.keys.clear());
    const d = $('c'), T = new Map(); let pinch = 0; this.zoom = 1;
    d.addEventListener('pointerdown', e => { if (this.on) { T.set(e.pointerId, [e.clientX, e.clientY]); pinch = 0; } });
    d.addEventListener('pointermove', e => { const p = T.get(e.pointerId); if (!this.on || !p) return; const dx = e.clientX - p[0], dy = e.clientY - p[1]; p[0] = e.clientX; p[1] = e.clientY;
      if (this.view === 'top') { if (T.size === 2) { const [a, b] = [...T.values()], q = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) this.zoom = clamp(this.zoom * pinch / q, .45, 1.6); pinch = q; } return; }
      const s = .0048 * (this.fov / 60); this.dragY = clamp(this.dragY + dx * s, -3, 3); this.dragP = clamp(this.dragP + dy * s * .8, -.9, .9); });
    for (const t of ['pointerup', 'pointercancel']) d.addEventListener(t, e => { T.delete(e.pointerId); pinch = 0; }); d.addEventListener('wheel', e => { if (this.on && this.view === 'top') this.zoom = clamp(this.zoom * (1 + e.deltaY * .001), .45, 1.6); }, { passive: true });
  }
  /** let go of every bar and pedal */
  letGo() { this.sb.release(); this.slides.forEach(p => p.release()); this.keys.clear(); }
  takeOver() { if (this.auto) { this.auto = false; this.car.brake = 0; this.toast('你已接手駕駛'); this.sync(); } }
  shift(g) {
    const c = this.car; if (g === c.gear) return; if (abs(c.v) > .35 && (g === 'P' || (g === 'R' && c.v > 0) || (g === 'D' && c.v < 0))) { this.toast('先踩煞車停定，再轉波'); return; }
    if (c.gear === 'P' && this.brk() < .1 && performance.now() - this.brkT > 1500 && !this.auto) { this.toast('踩住煞車才可以離開 P 波'); return; }
    c.gear = g; this.C.setGear(g); this.sfx.click(); if (g === 'P') this.judge(); this.sync();
  }
  brk() { return Math.max(this.ped.brake, this.keys.has('KeyS') || this.keys.has('ArrowDown') || this.keys.has('Space') ? .55 : 0); }
  setLook(l) { this.look = l; this.dragY = this.dragP = 0; if (this.view === 'top') this.setView('seat'); this.sync(); }
  setView(v) { this.view = v; this.dragY = this.dragP = 0; document.body.classList.toggle('top', v === 'top'); this.sync(); }
  sync() { document.querySelectorAll('#gears button').forEach(b => b.classList.toggle('on', b.dataset.g === this.car.gear)); document.querySelectorAll('#glance button').forEach(b => b.classList.toggle('on', b.dataset.l === this.look)); $('hintB').classList.toggle('on', this.hint); $('demo').classList.toggle('on', this.auto); $('demo').textContent = this.auto ? '停止示範' : '自動示範'; $('viewB').textContent = this.view === 'top' ? '駕駛座' : '俯瞰'; document.body.classList.toggle('hint', this.hint); }
  demo() { if (this.auto) { this.takeOver(); return; } if (this.car.gear === 'P' && this.inBay().ok) this.reset(); this.hint = true; this.auto = true; this.replan(); this.sync(); this.toast('示範中：留意軚盤和路線。觸碰扭軚滑桿或踏板即可接手'); }
  reset(s = START) { this.letGo(); this.car.reset(...s); this.C.setGear('P'); this.auto = false; this.brkT = -1e9; this.t0 = null; this.shifts = 0; this.lastG = 0; this.minGap = 9; this.look = 'front'; this.dragY = this.dragP = 0; this.guide = null; this.replan(); this.sync(); $('result').classList.remove('show'); }
  enter(on) { this.on = on; this.root.visible = true; document.body.classList.toggle('drive', on); if (on) this.sync(); this.cam.layers.set(0); this.cam.layers.enable(1); this.path.visible = this.track.m.visible = this.ghost.m.visible = this.bayL.m.visible = on; this.car.v = on ? this.car.v : 0; }
  /** obstacle for the pedestrian mode */
  get obb() { const [x, z] = this.car.centre; return { x, z, hx: CAR.W / 2, hz: CAR.L / 2, a: this.car.h, h: 1.5, kind: 'own' }; }

  // ------------------------------------------------------------------ guidance
  replan() { if (!this.hint && !this.auto) { this.guide = null; this.gen = null; this.path.visible = false; return; } const c = this.car; this.from = [c.x, c.z, c.h]; this.gen = search(this.from, BAY, this.cols); this.noPlan = false; }
  think() {
    if (!this.gen) return; const t = performance.now(); let r; do r = this.gen.next(); while (!r.done && performance.now() - t < 5); if (!r.done) return; this.gen = null;
    if (!r.value) { this.guide = null; this.noPlan = true; this.path.visible = false; return; }
    this.guide = new Guide(r.value, this.from); this.drawPath();
  }
  drawPath() {
    const P = [], A = [], I = []; this.guide.S.forEach((g, si) => { const w = .17; g.pts.forEach((p, j) => { const l = g.len * j / g.n, n = P.length / 3; for (const s of [-1, 1]) { P.push(p[0] + s * w * cos(p[2]), .02 + si * .002, p[1] - s * w * sin(p[2])); A.push(s, l, si, g.dir); } if (j) I.push(n - 2, n - 1, n, n, n - 1, n + 1); }); });
    const G = this.path.geometry; G.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); G.setAttribute('a', new THREE.Float32BufferAttribute(A, 4)); G.setIndex(I); this.path.visible = this.on;
    const S = this.ghost; S.n = 0; this.guide.S.forEach((g, i) => { const last = i === this.guide.S.length - 1, nx = this.guide.S[i + 1]; if (!last && nx.dir === g.dir) return; const f = footprint(...g.pts[g.n]), c = last ? [.25, 1, .45, .9] : [1, 1, 1, .75]; f.forEach((p, k) => this.seg(S, p, f[(k + 1) % f.length], .05, c)); }); this.flush(S);
  }
  bayAt(x) { const m = Math.floor(x / MODULE), r = x - m * MODULE; return 68 - m * 3 - Math.min(2, Math.floor(r / BW)); }
  turns(d) { const q = Math.round(abs(d) / TAU * 4) / 4, w = Math.floor(q), f = { .25: '¼', .5: '½', .75: '¾' }[q - w] || ''; return (w || '') + f + ' 圈'; }
  advise(o) {
    const c = this.car, d = o.steer - c.steer, side = d > 0 ? '左' : '右', still = abs(c.v) < .05, m = v => v < 1 ? Math.round(v * 20) * 5 + ' 厘米' : v.toFixed(1) + ' 米', need = o.dir > 0 ? 'D' : 'R', go = o.dir > 0 ? '向前' : '倒車'; let a = '', b = '', ic = o.dir > 0 ? '↑' : '↓';
    const tgt = abs(o.steer) < .35 ? `回正軚盤（向${side}${this.turns(d)}）` : abs(o.steer) > CAR.lock * .95 ? `向${side}扭盡` : `向${side}扭 ${this.turns(d)}`;
    if (o.finished) return still ? ['✓', '停定，轉 P 波', '已到車位目標位置'] : ['■', '停車', '已到位'];
    if (c.gear !== need) { if (!still) return ['■', '停車', `下一步要${go}`]; a = `踩煞車，入 ${need} 波`; b = `然後${go} ${m(o.left)}`; ic = need; }
    else if (abs(d) > .8 && still) { a = tgt; b = `扭好後${go} ${m(o.left)}`; ic = d > 0 ? '↺' : '↻'; }
    else if (o.left < .12 && o.nextDir && o.nextDir !== o.dir) { a = '停車'; b = `下一步${o.nextDir > 0 ? '向前' : '倒車'}`; ic = '■'; }
    else if (abs(d) > .8) { a = tgt; b = `慢慢${go}，尚餘 ${m(o.left)}`; ic = d > 0 ? '↺' : '↻'; }
    else { a = `${go} ${m(o.left)}`; b = o.nextDir === o.dir ? `之後${abs(o.next) < .35 ? '回正軚盤' : '向' + (o.next > c.steer ? '左' : '右') + '扭軚'}` : o.last ? '保持直入車位' : '到點停車'; }
    if (o.dir > 0 && o.nextDir < 0 && o.left > .3) { const g = this.guide.seg, p = g.pts[g.n], ex = p[0] + (CAR.mid + EYE.z) * sin(p[2]), n = this.bayAt(ex); b = `停在你的座位對正 ${n} 號位的位置`; }
    return [ic, a, b];
  }
  inBay() { const c = this.car, f = footprint(c.x, c.z, c.h), xs = f.map(p => p[0]), zs = f.map(p => p[1]), L = Math.min(...xs) - BAY.x0, R = BAY.x1 - Math.max(...xs), F = BAY.z1 - Math.max(...zs), B = Math.min(...zs) - BAY.z0, a = wrap(c.h) * 180 / PI; return { L, R, F, B, a, ok: L > -.02 && R > -.02 && F > -.06 && B > -.12 && abs(a) < 12 }; }
  judge() {
    const q = this.inBay(); if (!q.ok || this.t0 === null || this.auto) { if (this.auto) this.auto = false; return; } const c = this.car, off = (q.L - q.R) / 2, t = Math.round((performance.now() - this.t0) / 1000);
    let s = 100 - Math.min(30, abs(off) * 100 * .8) - Math.min(20, abs(q.a) * 5) - c.hits * 20 - Math.max(0, this.shifts - 2) * 4 - (q.F < .05 ? 8 : 0); s = Math.max(0, Math.round(s)); const best = Math.max(s, this.store.get('best', 0)); this.store.set('best', best);
    const cm = v => Math.round(v * 100) + ' 厘米', row = (a, b) => `<li><span>${a}</span><b>${b}</b></li>`;
    $('resT').textContent = s + ' 分'; $('resL').innerHTML = row('左邊到線', cm(q.L)) + row('右邊到線', cm(q.R)) + row('車頭到線', cm(q.F)) + row('車身偏斜', abs(q.a).toFixed(1) + '°') + row('最近障礙物時', this.minGap > 3 ? '—' : cm(Math.max(0, this.minGap))) + row('轉換前後', this.shifts + ' 次') + row('碰撞', c.hits + ' 次') + row('用時', `${Math.floor(t / 60)} 分 ${t % 60} 秒`) + row('最佳分數', best);
    $('resN').textContent = c.hits ? '先求零碰撞：接近柱和旁邊的車時，用煞車控制到最慢。' : abs(off) > .06 ? `車身偏${off > 0 ? '右' : '左'} ${cm(abs(off))}，倒車後段多看兩邊倒後鏡，令兩邊黃線闊度相同。` : abs(q.a) > 1.2 ? '車身未完全平行，最後一段早一點回正軚盤。' : '位置和角度都很好。'; $('result').classList.add('show');
  }

  // ------------------------------------------------------------------ per frame
  update(dt) {
    const c = this.car, K = this.keys, has = (...a) => a.some(k => K.has(k)); this.time = (this.time || 0) + dt; this.think();
    if (this.auto) { if (this.guide && !this.gen) { const g0 = c.gear, o = autopilot(c, this.guide, dt); this.C.setGear(c.gear); if (o.finished && abs(c.v) < .01) { c.gear = 'P'; this.C.setGear('P'); this.auto = false; this.toast('示範完成。按「重來」自己試一次'); } if (c.gear !== g0 || !this.auto) this.sync(); } else c.brake = 1; }
    else {
      c.brake = this.brk(); if (c.brake > .1) this.brkT = performance.now(); c.throttle = Math.max(this.ped.gas, has('KeyW', 'ArrowUp') ? .35 : 0); if (c.brake > .05) c.throttle = 0; const ks = (has('KeyA', 'ArrowLeft') ? 1 : 0) - (has('KeyD', 'ArrowRight') ? 1 : 0), sr = this.sb.step(dt) + ks * 3.6 * this.sSteer, was = c.steer;
      if (sr) { c.steer = clamp(was + sr * dt, -CAR.lock, CAR.lock); this.steerT = null; if (abs(c.steer) === CAR.lock && abs(was) < CAR.lock) navigator.vibrate?.(25); else if (this.want !== undefined && (was - this.want) * (c.steer - this.want) < 0) navigator.vibrate?.(12); }      // felt at full lock and when the advised angle is reached
      if (this.steerT !== null) { const e = this.steerT - c.steer; c.steer += clamp(e, -5 * dt, 5 * dt); if (abs(e) < .01) this.steerT = null; }
      else if (this.selfC && !ks && !this.sb.held && abs(c.v) > .3) c.steer -= clamp(c.steer, -1, 1) * Math.min(4.5, abs(c.v) * 2.2) * dt;
    }
    if (this.t0 === null && abs(c.v) > .05) this.t0 = performance.now(); const sg = abs(c.v) > .06 ? Math.sign(c.v) : 0; if (sg && sg !== this.lastG) { if (this.lastG) this.shifts++; this.lastG = sg; }
    const n = Math.max(1, Math.ceil(dt / .012)); let hit = null; for (let i = 0; i < n; i++) { c.step(dt / n); hit = c.hit || hit; }
    if (hit) { this.sfx.crash(hit.v); this.toast('碰到' + (NAMES[hit.c?.kind] || '障礙物') + (hit.mirror ? '（倒後鏡）' : '')); navigator.vibrate?.(80); this.shake = Math.min(1, .3 + hit.v * .4); this.auto = false; this.sync(); }
    // pose
    const [mx, mz] = c.centre; this.root.position.set(mx, 0, mz); this.root.rotation.y = c.h; this.shake = (this.shake || 0) * Math.exp(-dt * 7); this.bodyG.rotation.set(-c.pitch + sin(this.time * 70) * this.shake * .006, 0, c.roll); this.bodyG.position.y = (c.gear !== 'P' || 1) ? sin(this.time * c.rpm / 60 * .5 * TAU % TAU) * .00012 : 0;
    const dl = Math.atan(CAR.wb * curvature(c.steer)); for (const w of this.wheels) { const kk = curvature(c.steer), ack = w.f && kk ? Math.atan(CAR.wb / (1 / kk - w.s * CAR.track / 2)) : 0; w.st.rotation.y = w.f ? ack : 0; const o = this.tmp ||= new THREE.Object3D(); o.rotation.set(0, 0, 0); o.rotateX(c.wheelSpin % TAU); o.rotateZ(-w.s * PI / 2); o.scale.set(w.rw, 1, w.rw); o.updateMatrix(); w.m.setMatrixAt(0, o.matrix); w.m.instanceMatrix.needsUpdate = true; }
    this.C.spin.rotation.z = -c.steer; const now = new Date(); this.C.cluster({ kmh: c.v * 3.6, rpm: c.rpm, gear: c.gear, lamp: this.lights, time: now.getHours() + ':' + String(now.getMinutes()).padStart(2, '0') });
    const u = this.world.shared; u.uCar.value.set(mx, mz, sin(c.h), cos(c.h)); u.uLamp.value.set(c.brake > .02 ? 1 : this.lights ? .12 : 0, c.gear === 'R' ? 1 : 0, this.lights ? 1 : 0);
    this.lampLight(mx, mz, dt); this.sense(dt); this.eyes(dt); if (this.on) { this.guidance(dt); this.ui(); }
    this.sfx.engine(c.rpm, c.throttle, this.view === 'seat' && this.leanK < .5, abs(c.steer - (this.ps ?? c.steer)) / dt, abs(c.v)); this.ps = c.steer;
  }
  lampLight(x, z, dt) {
    if (!this.lm) { const im = this.world.shared.lmF.value.image, k = document.createElement('canvas'); k.width = k.height = 64; const q = k.getContext('2d', { willReadFrequently: true }); q.drawImage(im, 0, 0, 64, 64); this.lm = q.getImageData(0, 0, 64, 64).data; let s = 0; for (let i = 0; i < 4096; i++) s += this.lm[i * 4] ** 2; this.lmM = s / 4096; }
    const B = this.world.shared.B.value, a = clamp((x - B.x) * B.z * 64 | 0, 1, 62), b = clamp((z - B.y) * B.w * 64 | 0, 1, 62); let s = 0; for (const [i, j] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) s += this.lm[((b + j) * 64 + a + i) * 4] ** 2 / 5; const v = clamp(Math.sqrt(s / this.lmM), .6, 1.15); this.li = ease(this.li ?? v, v, Math.min(1, dt * 2)); this.P.setLight(this.li);
  }
  sense(dt) {
    const c = this.car, f = footprint(c.x, c.z, c.h), cs = near(this.cols, ...c.centre, 4.6), all = cs.map(k => ({ k, p: closest(f, k) })).sort((a, b) => a.p[0] - b.p[0]); this.close = all.filter(a => a.p[0] < .9).slice(0, 3); const g = clearance(cs, c.x, c.z, c.h); if (abs(c.v) > .02) this.minGap = Math.min(this.minGap, g.d);
    let d = 9; const s = sin(c.h), k = cos(c.h); for (const a of all) { const fw = (a.p[1] - c.x) * s + (a.p[2] - c.z) * k; if (c.gear === 'R' ? fw < -.25 : c.gear === 'D' && c.v < 2 && fw > CAR.nose - .5) d = Math.min(d, c.gear === 'R' ? a.p[0] : a.p[0] + .35); }
    this.pd = this.pdc && this.on ? d : 9; this.sfx.pdc(this.pd < 1.3 ? this.pd : 9, dt);
  }
  eyes(dt) {
    const c = this.car, k = 1 - Math.exp(-dt * 8), ml = this.mir, to = (m, f) => { const d = m.pos.clone().sub(EYE); return { p: EYE, y: Math.atan2(d.x, d.z), t: Math.asin(d.y / d.length()), f }; };
    const L = { front: { p: EYE, y: c.gear === 'R' && this.rcam ? (innerWidth < innerHeight * 2 ? .42 : .22) : 0, t: c.gear === 'R' && this.rcam ? -.26 : -.13, f: 62 }, L: to(ml[0], 34), R: to(ml[1], 40), C: to(ml[2], 34), back: { p: new THREE.Vector3(-.10, 1.235, .06), y: 2.93, t: -.10, f: 62 }, lean: { p: new THREE.Vector3(-1.03, 1.19, .05), y: -2.86, t: -.30, f: 64 } }[this.look];
    // moving the head out: only as far as there is room
    let p = L.p; if (this.look === 'lean') { const s = sin(c.h), q = cos(c.h), [mx, mz] = c.centre; let r = 1; for (let i = 0; i <= 10; i++) { const x = -.62 - .41 * i / 10, w = [mx + x * q + p.z * s, mz - x * s + p.z * q]; if (near(this.cols, w[0], w[1], .14).length) { r = Math.max(0, (i - 1) / 10); break; } } if (r < 1) p = new THREE.Vector3(-.62 - .41 * r, p.y, p.z); }
    this.leanK = ease(this.leanK, this.look === 'lean' ? 1 : 0, k); this.P.glass.material.userData.u && (this.P.glass.material.userData.u.win.value = this.leanK > .02 ? 1 : 0);
    this.e.lerp(p, k); this.ey = ease(this.ey, L.y + this.dragY, k); this.ep = ease(this.ep, clamp(L.t + this.dragP, -1.2, .9), k); this.fov = ease(this.fov, L.f, k);
    if (this.on && this.view === 'seat') { this.root.updateMatrixWorld(true); const m = this.bodyG.matrixWorld, q = this.q1 ||= new THREE.Quaternion(), eu = this.eu ||= new THREE.Euler(0, 0, 0, 'YXZ'); this.cam.position.copy(this.e).applyMatrix4(m); eu.set(this.ep, PI + this.ey, 0); q.setFromEuler(eu); this.bodyG.getWorldQuaternion(this.cam.quaternion).multiply(q); if (abs(this.cam.fov - this.fov) > .01) { this.cam.fov = this.fov; this.cam.updateProjectionMatrix(); } }
    // top camera frames car + bay
    const [mx, mz] = c.centre, dB = Math.hypot(mx - BAY.x, mz + BD / 2), w = clamp((15 - dB) / 4, 0, 1), gs = this.hint && this.guide ? this.guide.seg : null, gp = gs && gs.left0 !== 0 ? gs.pts[gs.n] : null, gx = gp && Math.hypot(gp[0] - mx, gp[1] - mz) < 11 ? gp[0] + CAR.mid * sin(gp[2]) : mx, r = 2.9, x0 = Math.min(mx - r, ease(mx, -.6, w)), x1 = Math.max(mx + r, gx + 2.4, ease(mx, BW + .6, w)), z0 = Math.min(mz - r, ease(mz, -BD - .5, w)), z1 = Math.max(mz + r, ease(mz, .5, w)), asp = innerWidth / innerHeight, th = Math.tan(15 * PI / 180), H = 2 + Math.max((z1 - z0) / 2 / th * 1.10, (x1 - x0) / 2 / th / asp * 1.35) * this.zoom, kt = this.tInit ? 1 - Math.exp(-dt * 2.2) : 1; this.tInit = 1;
    this.tc[0] = ease(this.tc[0], (x0 + x1) / 2, kt); this.tc[1] = ease(this.tc[1], (z0 + z1) / 2, kt); this.tc[2] = ease(this.tc[2], H, kt); const T = this.top; T.position.set(this.tc[0], this.tc[2], this.tc[1]); T.lookAt(this.tc[0], 0, this.tc[1]); T.near = this.tc[2] - 2.0; T.far = this.tc[2] + 1; T.aspect = asp; T.updateProjectionMatrix();
  }
  guidance(dt) {
    const c = this.car, S = this.track; let o = null;
    if (this.guide && !this.gen) { o = this.guide.update(c); if (!this.auto && o.off && abs(c.v) < 1.2 && !this.inBay().ok) { this.offT = (this.offT || 0) + dt; if (this.offT > .5) { this.offT = 0; this.replan(); } } else this.offT = 0; const u = this.path.material.uniforms; u.cur.value = o.i; u.at.value = o.i < o.n ? this.guide.S[o.i].len - o.left : 0; u.time.value = this.time; }
    this.o = o; const show = this.hint && (this.view === 'top' || this.store.get('hintSeat', false)); this.path.layers.set(show ? 2 : 5); this.ghost.m.layers.set(show ? 2 : 5); if (this.view === 'seat') this.cam.layers[show ? 'enable' : 'disable'](2);
    // where the present steering angle takes the car
    S.n = 0; if (c.gear === 'R' || c.gear === 'D') { const dir = c.gear === 'R' ? -1 : 1, k = curvature(c.steer), N = 16, len = 3.4, base = dir < 0 ? -CAR.ro : CAR.nose; let pv = null; for (let i = 0; i <= N; i++) { const s = len * i / N * dir, q = move([c.x, c.z, c.h], s, k), e = [-1, 1].map(t => [q[0] + base * sin(q[2]) + t * .86 * cos(q[2]), q[1] + base * cos(q[2]) - t * .86 * sin(q[2])]), d = abs(s), col = d < .5 ? [1, .16, .10, .95] : d < 1.3 ? [1, .78, .05, .9] : [.2, .95, .4, .75]; if (pv) for (const t of [0, 1]) this.seg(S, pv[t], e[t], .055, col); if (i === 2 || i === 6 || i === 12) this.seg(S, e[0], e[1], .04, col); pv = e; } } this.flush(S); S.m.layers.set(3); if (this.view === 'top') S.m.layers.enable(2);
    const Bk = this.bayL; Bk.n = 0; const g = this.inBay().ok, col = [.2, 1, .45, g ? .95 : .55 + .3 * sin(this.time * 3)], q = [[.05, -.05], [BW - .05, -.05], [BW - .05, .05 - BD], [.05, .05 - BD]]; q.forEach((p, i) => this.seg(Bk, p, q[(i + 1) % 4], .07, col)); this.flush(Bk); Bk.m.layers.set(show ? 2 : 5);
  }
  ui() {
    const c = this.car; $('wheelR').setAttribute('transform', `rotate(${(-c.steer * 180 / PI).toFixed(1)})`); const t = c.steer / TAU; $('steerT').textContent = abs(t) < .03 ? '正' : (t > 0 ? '左 ' : '右 ') + abs(t).toFixed(2) + ' 圈'; $('kmh').textContent = abs(c.v * 3.6).toFixed(1);
    const o = this.o, tm = $('wheelT'), dS = o && this.hint && !o.done && !o.finished ? o.steer - c.steer : 0; this.want = dS && !this.auto ? o.steer : undefined; $('sL').classList.toggle('ask', dS > .25); $('sR').classList.toggle('ask', dS < -.25); $('wheel').classList.toggle('ok', !!this.want && abs(dS) <= .25); if (o && this.hint && !o.done) { const a = -(o.steer - c.steer), m = clamp(a, -PI * 1.96, PI * 1.96), p = r => [sin(r) * 88, -cos(r) * 88], e = p(m); tm.setAttribute('d', abs(m) < .06 ? '' : `M0 -88A88 88 0 ${abs(m) > PI ? 1 : 0} ${m > 0 ? 1 : 0} ${e[0].toFixed(1)} ${e[1].toFixed(1)}`); $('wheelD').setAttribute('transform', `translate(${e[0].toFixed(1)} ${e[1].toFixed(1)})`); $('wheelD').style.display = ''; } else { tm.setAttribute('d', ''); $('wheelD').style.display = 'none'; }
    if ((this.uiN = (this.uiN || 0) + 1) % 6 === 0) { let r = null; if (this.hint) r = this.gen ? ['…', '計算路線中', ''] : this.noPlan ? ['!', '這個位置未找到路線', '先向前駛開一點，再按「重新計算」'] : o ? this.advise(o) : null; $('tip').classList.toggle('show', !!r); if (r) { $('tipI').textContent = r[0]; $('tipA').textContent = r[1]; $('tipB').textContent = r[2]; } }
    const sv = $('anno'); if (this.view !== 'top') { if (sv.innerHTML) sv.innerHTML = ''; return; }
    const W = innerWidth, H = innerHeight, v = this.v3 ||= new THREE.Vector3(), pr = (x, z) => { v.set(x, .1, z).project(this.top); return [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]; }; let s = ''; const f = q => q.map(n => n.toFixed(1)).join(' ');
    for (const { p } of this.close) if (p[0] < .75) { const a = pr(p[1], p[2]), b = pr(p[3], p[4]), hot = p[0] < .3; s += `<path class="${hot ? 'hot' : 'gap'}" d="M${f(a)}L${f(b)}"/><text class="${hot ? 'hot' : ''}" x="${((a[0] + b[0]) / 2).toFixed(0)}" y="${((a[1] + b[1]) / 2 - 7).toFixed(0)}">${Math.round(p[0] * 100)} 厘米</text>`; }
    const ang = wrap(c.h); if (this.hint && abs(c.x - BAY.x) < 8 && abs(ang) > .02) { const O = [c.x, c.z], a = pr(...O), R = 1.55, back = r => pr(O[0] - R * sin(r), O[1] - R * cos(r)), b = back(ang), e = back(0); s += `<path class="ax" d="M${f(a)}L${f(b)}M${f(a)}L${f(e)}"/><path class="arc" d="M${f(b)}${Array.from({ length: 12 }, (_, i) => 'L' + f(back(ang * (1 - (i + 1) / 12)))).join('')}"/>`; const m = pr(O[0] - 2.05 * sin(ang / 2), O[1] - 2.05 * cos(ang / 2)); s += `<text class="deg" x="${m[0].toFixed(0)}" y="${m[1].toFixed(0)}">${abs(ang * 180 / PI).toFixed(0)}°</text>`; }
    sv.innerHTML = s;
  }

  // ------------------------------------------------------------------ rendering
  mirrorPass(m) {
    const M = this.bodyG.matrixWorld, e = this.look === 'lean' ? EYE : this.e, v = m.pos.clone().sub(e).normalize(), d = v.addScaledVector(m.n, -2 * v.dot(m.n)); const q = m.cam; q.position.copy(m.pos).addScaledVector(m.n, .02).applyMatrix4(M); const t = m.pos.clone().add(d).applyMatrix4(M); q.up.set(0, 1, 0); q.lookAt(t.add(q.position).sub(m.pos.clone().applyMatrix4(M))); this.offscreen(m.T, q);
  }
  offscreen(T, cam) { const r = this.renderer, g = this.scene.userData.glow; r.setRenderTarget(T); r.render(this.scene, cam); r.setRenderTarget(null); }
  render() {
    const r = this.renderer, c = this.car; this.root.updateMatrixWorld(true); this.tick++;
    if (this.view === 'top') { this.C.inn.visible = false; r.render(this.scene, this.top); this.C.inn.visible = true; return; }
    // one mirror per frame keeps phones fast; whichever is being looked at comes round most often
    const fr = this.fr ||= new THREE.Frustum(), pm = this.pm ||= new THREE.Matrix4(); this.cam.updateMatrixWorld(); fr.setFromProjectionMatrix(pm.multiplyMatrices(this.cam.projectionMatrix, this.cam.matrixWorldInverse));
    const want = []; for (const m of this.mir) { const w = m.pos.clone().applyMatrix4(this.bodyG.matrixWorld), vis = fr.intersectsSphere(new THREE.Sphere(w, .12)); if (vis || (this.pip && m.name !== 'C' && this.look !== 'lean' && this.look !== 'back')) want.push(m); m.g.visible = vis; }
    const rc = this.rcam && c.gear === 'R'; if (rc !== this.rcOn) { this.rcOn = rc; this.C.screen.material = rc ? this.rcMat : this.C.huMat; } if (rc && abs(this.ey) < 1.3) want.push(this.rc);
    want.forEach(m => m.age = (m.age || 0) + 1); want.sort((a, b) => b.age - a.age); const n = this.first ? (this.tick % (this.every || 1) ? 0 : 1) : want.length; this.first = true;
    for (const m of want.slice(0, n)) { m.age = 0; if (m === this.rc) { const q = m.cam, M = this.bodyG.matrixWorld; q.position.set(0, .90, -2.06).applyMatrix4(M); q.lookAt(new THREE.Vector3(0, 0, -3.35).applyMatrix4(M)); this.offscreen(m.T, q); } else this.mirrorPass(m); }
    r.render(this.scene, this.cam);
    if (this.pip && (this.look === 'front' || this.look === 'C')) {
      const W = innerWidth, H = innerHeight, k = clamp(H / 390, .85, 1.4); this.hudCam.right = W; this.hudCam.top = H; this.hudCam.updateProjectionMatrix(); const ins = 12 + (this.inset || 0); this.pipM[0].position.set(ins + 79 * k, H - 66 - 52 * k, 0); this.pipM[1].position.set(W - ins - 79 * k, H - 66 - 52 * k, 0); this.pipM.forEach(p => p.scale.setScalar(k)); r.autoClear = false; r.clearDepth(); r.render(this.hud, this.hudCam); r.autoClear = true;
    }
  }
}
