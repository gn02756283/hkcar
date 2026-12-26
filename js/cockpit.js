// Right-hand-drive Fit RS cockpit, built from the owner's interior photos. Car space: +X left, +Y up, +Z forward, origin at body centre on the floor.
import * as THREE from './vendor/three.module.js';
const TAU = Math.PI * 2, V = (x, y, z) => new THREE.Vector3(x, y, z);
export const EYE = V(-.36, 1.205, .07);

class Soup {
  constructor() { this.p = []; this.n = []; this.c = []; this.m = []; }
  add(g, col, rough = .7, metal = 0, M = null) {
    g = g.index ? g.toNonIndexed() : g; if (M) g.applyMatrix4(M); const p = g.attributes.position, n = g.attributes.normal;
    for (let i = 0; i < p.count; i++) { this.p.push(p.getX(i), p.getY(i), p.getZ(i)); this.n.push(n.getX(i), n.getY(i), n.getZ(i)); this.c.push(...col); this.m.push(rough, metal); }
    return this;
  }
  mesh(mat) { const g = new THREE.BufferGeometry(), f = (a, s) => new THREE.Float32BufferAttribute(a, s); g.setAttribute('position', f(this.p, 3)); g.setAttribute('normal', f(this.n, 3)); g.setAttribute('color', f(this.c, 3)); g.setAttribute('rm', f(this.m, 2)); return new THREE.Mesh(g, mat); }
}
const at = (x, y, z, rx = 0, ry = 0, rz = 0) => new THREE.Matrix4().compose(V(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)), V(1, 1, 1));
/** box with rounded edges */
function rbox(w, h, d, r = .01) {
  const g = new THREE.BoxGeometry(1, 1, 1, 4, 4, 4).toNonIndexed(), p = g.attributes.position, n = g.attributes.normal, H = [w / 2, h / 2, d / 2]; r = Math.min(r, ...H.map(v => v * .98)); const v = V(), q = V();
  for (let i = 0; i < p.count; i++) {
    const a = [p.getX(i), p.getY(i), p.getZ(i)].map((t, k) => Math.abs(t) < .01 ? 0 : Math.abs(t) < .3 ? Math.sign(t) * (H[k] - r) : Math.sign(t) * H[k]);
    q.set(...a.map((t, k) => Math.max(-(H[k] - r), Math.min(H[k] - r, t)))); v.set(...a).sub(q).normalize(); p.setXYZ(i, q.x + v.x * r, q.y + v.y * r, q.z + v.z * r); n.setXYZ(i, v.x, v.y, v.z);
  }
  return g;
}
/** door-mirror shell: rounded frame, then a smooth dome behind it; strip = the amber turn lamp let into the dome */
function housing(w, h, d, strip = 0) {
  const g = new THREE.BufferGeometry(), P = [], I = [], M = 48, pw = (c, e) => Math.sign(c) * Math.abs(c) ** e, R = [], at = (k, z, i, e = .62, o = 0) => { const a = i / M * TAU; return [pw(Math.cos(a), e) * (w / 2 * k + o), pw(Math.sin(a), e) * (h / 2 * k + o), z]; };
  if (strip) { for (let j = 0; j < 3; j++) for (let i = 0; i <= 14; i++) { const u = (i / 14 - .5) * 1.7, v = .10 + (j - 1) * .035, t = Math.sqrt(Math.max(0, 1 - Math.abs(u) ** 2.6 - Math.abs(v) ** 2.6)); P.push(u * w / 2, v * h / 2, -.012 - d * t ** .9 - .0015); } for (let j = 0; j < 2; j++) for (let i = 0; i < 14; i++) { const a = j * 15 + i; I.push(a, a + 15, a + 1, a + 1, a + 15, a + 16); } }
  else {
    R.push([.86, .004], [.90, .010], [.965, .010], [1, .002], [1, -.012]); for (let j = 1; j <= 12; j++) { const t = j / 12 * Math.PI / 2; R.push([Math.max(.001, Math.cos(t)) ** .77, -.012 - d * Math.sin(t)]); }
    R.forEach(([k, z], q) => { for (let i = 0; i < M; i++) P.push(...at(k, z, i, q < 5 ? .62 : .62 + (q - 4) * .03)); }); for (let q = 0; q < R.length - 1; q++) for (let i = 0; i < M; i++) { const a = q * M + i, b = q * M + (i + 1) % M; I.push(a, a + M, b, b, a + M, b + M); }
  }
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I); g.computeVertexNormals(); return g;
}
/** profile [(outward, z)...] swept round a rounded rectangle w x h */
function ringOf(w, h, r, pr, n = 6) {
  const g = new THREE.BufferGeometry(), P = [], I = [], C = []; for (const [cx, cy, a0] of [[1, 1, 0], [-1, 1, 1], [-1, -1, 2], [1, -1, 3]]) for (let i = 0; i <= n; i++) { const a = (a0 + i / n) * Math.PI / 2; C.push([cx * (w / 2 - r), cy * (h / 2 - r), Math.cos(a), Math.sin(a)]); }
  const m = C.length; for (const [o, z] of pr) for (const [x, y, c, s] of C) P.push(x + c * (r + o), y + s * (r + o), z); for (let j = 0; j < pr.length - 1; j++) for (let i = 0; i < m; i++) { const a = j * m + i, b = j * m + (i + 1) % m; I.push(a, b, a + m, b, b + m, a + m); }
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I); g.computeVertexNormals(); return g;
}
/** profile [(z,y)...] swept along X, smooth */
function sweepX(pr, x0, x1, bow = 0, nx = 10) {
  const g = new THREE.BufferGeometry(), P = [], N = [], I = [], m = pr.length;
  const nr = pr.map((_, i) => { const a = pr[Math.max(0, i - 1)], b = pr[Math.min(m - 1, i + 1)], dz = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dz, dy); return [dy / l, -dz / l]; });
  for (let j = 0; j <= nx; j++) { const x = x0 + (x1 - x0) * j / nx, e = bow * (x * x); pr.forEach(([z, y], i) => { P.push(x, y - e * .25, z - e); N.push(0, nr[i][1], nr[i][0]); }); }
  for (let j = 0; j < nx; j++) for (let i = 0; i < m - 1; i++) { const a = j * m + i, b = a + 1, c = a + m, d = c + 1; I.push(a, c, b, b, c, d); }
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); g.setIndex(I); return g;
}
export function roundRect(w, h, r, n = 6) {
  const s = new THREE.Shape(), a = w / 2, b = h / 2; r = Math.min(r, a, b); s.moveTo(-a + r, -b); s.lineTo(a - r, -b); s.absarc(a - r, -b + r, r, -Math.PI / 2, 0); s.lineTo(a, b - r); s.absarc(a - r, b - r, r, 0, Math.PI / 2); s.lineTo(-a + r, b); s.absarc(-a + r, b - r, r, Math.PI / 2, Math.PI); s.lineTo(-a, -b + r); s.absarc(-a + r, -b + r, r, Math.PI, Math.PI * 1.5);
  const g = new THREE.ShapeGeometry(s, n), p = g.attributes.position, u = g.attributes.uv; for (let i = 0; i < p.count; i++) u.setXY(i, p.getX(i) / w + .5, p.getY(i) / h + .5); return g;
}
const canvasTex = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return { c, x: c.getContext('2d'), t }; };

export function buildCockpit(env) {
  const BLK = [.020, .020, .021], PAD = [.030, .030, .031], GLOSS = [.006, .006, .007], SILV = [.42, .43, .44], CHR = [.75, .76, .78], LEA = [.016, .016, .017];
  const mat = new THREE.MeshStandardMaterial({ vertexColors: true, envMap: env, roughness: 1, metalness: 1, side: THREE.DoubleSide });
  mat.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec2 rm; varying vec2 vRm; varying float vH;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvRm=rm; vH=position.y;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vRm; varying float vH;').replace('#include <roughnessmap_fragment>', 'float roughnessFactor=vRm.x;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=vRm.y;')
      .replace('#include <opaque_fragment>', 'outgoingLight*=OCC;\n#include <opaque_fragment>'.replace('OCC', 'mix(.14,.62,smoothstep(.45,1.02,vH))'));
  };
  mat.customProgramCacheKey = () => 'cockpit';
  const wheelMat = mat.clone(); wheelMat.onBeforeCompile = s => { mat.onBeforeCompile(s); s.fragmentShader = s.fragmentShader.replace('mix(.14,.62,smoothstep(.45,1.02,vH))', '.55'); }; wheelMat.customProgramCacheKey = () => 'cockpitw';
  const inn = new THREE.Group(), ext = new THREE.Group(), S = new Soup(), basic = (map, o = {}) => new THREE.MeshBasicMaterial({ map, toneMapped: false, ...o });
  const face = (w, h, r, x, y, z, rx, m) => { const o = new THREE.Mesh(roundRect(w, h, r), m); o.position.set(x, y, z); o.rotation.set(rx, Math.PI, 0, 'YXZ'); inn.add(o); return o; };   // faces the driver (-Z)

  // --- dashboard
  S.add(sweepX([[1.16, .990], [1.00, .985], [.86, .975], [.775, .958], [.735, .930], [.722, .885], [.722, .845]], -.76, .76, .06), PAD, .82);
  S.add(sweepX([[.722, .845], [.715, .80], [.712, .74], [.690, .66], [.640, .585], [.58, .56]], -.76, .76, .06), BLK, .7);
  S.add(rbox(.40, .012, .012, .004), SILV, .35, .8, at(.44, .835, .702, 0, -.04)); S.add(rbox(.42, .10, .05, .02), BLK, .75, 0, at(.45, .755, .690, .1, -.04));
  S.add(rbox(.30, .004, .02, .002), GLOSS, .5, 0, at(-.10, .989, 1.00));
  // binnacle hood
  { const n = 22, z0 = .625, z1 = .78, P = []; const ring = (a, b, z) => Array.from({ length: n + 1 }, (_, i) => { const t = -.18 + (Math.PI + .36) * i / n; return V(-.36 + Math.cos(t) * a, .892 + Math.sin(t) * b, z + (1 - Math.max(0, Math.sin(t))) * .04); });
    const A = ring(.214, .112, z0), B = ring(.226, .108, z1), C = ring(.198, .098, z0 + .004), D = ring(.188, .088, .72); const g = new THREE.BufferGeometry(), q = (a, b, c, d) => P.push(...a.toArray(), ...b.toArray(), ...c.toArray(), ...a.toArray(), ...c.toArray(), ...d.toArray());
    for (let i = 0; i < n; i++) { q(A[i], A[i + 1], B[i + 1], B[i]); q(C[i], C[i + 1], A[i + 1], A[i]); q(D[i], D[i + 1], C[i + 1], C[i]); } g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.computeVertexNormals(); S.add(g, PAD, .8); }
  S.add(rbox(.40, .13, .02, .01), GLOSS, .5, 0, at(-.36, .892, .728, .36));
  // vents with silver frames
  // each one is a real opening: frame, side walls, dark back, and slats that stay behind the frame; it follows the curve of the dash
  const vent = (x, w, h = .052, y = .912) => {
    const n = V(-.12 * x, .10, -1).normalize(), u = V(0, 1, 0).cross(n).normalize(), M = new THREE.Matrix4().makeBasis(u, n.clone().cross(u), n).setPosition(x, y - .015 * x * x, .702 - .06 * x * x), put = (px, py, pz, rx = 0) => M.clone().multiply(at(px, py, pz, rx));
    S.add(ringOf(w, h, .009, [[.0082, -.075], [.0082, -.009]]), PAD, .8, 0, M); S.add(ringOf(w, h, .009, [[.0080, -.0095], [.009, -.0085], [.009, -.004], [.0078, -.0012], [.005, 0], [.0025, 0], [.0006, -.0010], [0, -.003]]), SILV, .38, .75, M); S.add(ringOf(w, h, .009, [[0, -.003], [0, -.018]]), [.010, .010, .011], .7, 0, M);
    S.add(roundRect(w, h, .009), [.004, .004, .0045], .9, 0, put(0, 0, -.0175));
    for (let k = 0; k < 4; k++) S.add(rbox(w - .001, .0026, .0105, .0012), [.022, .022, .024], .45, 0, put(0, (k - 1.5) * h * .235, -.0100, .30));
    S.add(rbox(.0085, h * .42, .010, .0025), [.030, .030, .032], .4, 0, put(0, 0, -.0062));
  };
  vent(.105, .114); vent(-.030, .114); vent(-.650, .100); vent(.650, .100);
  // centre stack
  S.add(rbox(.285, .142, .03, .012), GLOSS, .10, 0, at(.035, .803, .704, .10)); S.add(rbox(.285, .085, .03, .010), GLOSS, .10, 0, at(.035, .683, .690, .20)); S.add(rbox(.285, .007, .034, .003), SILV, .35, .8, at(.035, .729, .694, .1)); S.add(rbox(.285, .007, .034, .003), SILV, .35, .8, at(.035, .638, .676, .2));
  S.add(new THREE.CylinderGeometry(.021, .021, .02, 24), SILV, .3, .8, at(-.150, .775, .700, Math.PI / 2));
  // console, handbrake, lever surround, pedals
  S.add(rbox(.21, .20, .62, .03), BLK, .75, 0, at(.02, .40, .30)); S.add(rbox(.13, .02, .24, .01), SILV, .4, .7, at(.02, .505, .37, .12)); S.add(rbox(.105, .024, .215, .01), GLOSS, .12, 0, at(.02, .506, .37, .12));
  S.add(rbox(.030, .030, .24, .012), BLK, .6, 0, at(.055, .545, -.03, .20)); S.add(rbox(.17, .14, .30, .04), BLK, .8, 0, at(.02, .46, -.22));
  S.add(rbox(.085, .055, .012, .008), CHR, .35, .9, at(-.27, .33, .80, -.5)); S.add(rbox(.045, .11, .012, .008), CHR, .35, .9, at(-.44, .32, .81, -.5));
  // tissue box from the photo stays on the passenger side
  // door trims, arm rests, handles, window switches
  for (const s of [1, -1]) {
    S.add(rbox(.05, .50, 1.22, .022), BLK, .78, 0, at(s * .742, .735, .24)); S.add(rbox(.05, .035, 1.22, .015), PAD, .8, 0, at(s * .742, .985, .24)); S.add(rbox(.085, .055, .46, .02), PAD, .72, 0, at(s * .705, .735, .13)); S.add(rbox(.02, .035, .12, .01), SILV, .3, .8, at(s * .708, .86, .40));
    S.add(rbox(.05, .012, .19, .005), GLOSS, .3, 0, at(s * .700, .765, .22)); for (let i = 0; i < 2; i++) S.add(rbox(.024, .010, .030, .004), PAD, .6, 0, at(s * .700, .774, .17 + i * .05));
    S.add(rbox(.30, .014, .15, .006), [.20, .195, .185], .9, 0, at(s * .35, 1.412, .235, .30));
  }
  // column shroud and stalks
  S.add(rbox(.12, .075, .16, .03), BLK, .7, 0, at(-.36, .806, .63, -.42)); S.add(new THREE.CylinderGeometry(.009, .011, .15, 10), BLK, .5, 0, at(-.475, .885, .60, 0, 0, Math.PI / 2 - .12)); S.add(new THREE.CylinderGeometry(.009, .011, .15, 10), BLK, .5, 0, at(-.245, .885, .60, 0, 0, Math.PI / 2 + .12));
  // rear-view mirror housing + dash camera below it (as in the photo)
  const MC = V(0, 1.318, .43);
  S.add(new THREE.CylinderGeometry(.007, .007, .034, 8), BLK, .6, 0, at(0, 1.350, .438, .5));
  S.add(rbox(.072, .056, .030, .008), GLOSS, .3, 0, at(-.055, 1.262, .52)); S.add(new THREE.CylinderGeometry(.004, .004, .02, 6), BLK, .6, 0, at(-.055, 1.288, .522, .3));
  for (let i = 0; i < S.p.length; i += 3) if (S.p[i + 2] > .95 && Math.abs(S.p[i]) > .70) { S.p[i] = Math.sign(S.p[i]) * (.70 + (Math.abs(S.p[i]) - .70) * .4); S.p[i + 1] -= .012; }      // front corners of the dash stay under the body
  const cockpit = S.mesh(mat); inn.add(cockpit);

  // --- instruments
  const cl = canvasTex(768, 288), cb = document.createElement('canvas'); cb.width = 768; cb.height = 288;
  { const x = cb.getContext('2d'); x.fillStyle = '#030408'; x.fillRect(0, 0, 768, 288);
    const dial = (cx, cy, r, n, lab, a0, a1, fs) => {
      const g = x.createRadialGradient(cx, cy, r * .55, cx, cy, r * 1.02); g.addColorStop(0, '#04050c'); g.addColorStop(.62, '#0a1680'); g.addColorStop(.9, '#2440ff'); g.addColorStop(1, '#050922'); x.fillStyle = g; x.beginPath(); x.arc(cx, cy, r, 0, TAU); x.fill(); x.lineWidth = 5; x.strokeStyle = '#8b939e'; x.stroke();
      for (let i = 0; i <= n * 2; i++) { const a = a0 + (a1 - a0) * i / (n * 2), c = Math.cos(a), s = Math.sin(a), b = i % 2 ? .90 : .84; x.strokeStyle = '#eef3ff'; x.lineWidth = i % 2 ? 2 : 4; x.beginPath(); x.moveTo(cx + c * r * .96, cy + s * r * .96); x.lineTo(cx + c * r * b, cy + s * r * b); x.stroke(); }
      x.fillStyle = '#fff'; x.font = `600 ${fs}px Arial`; x.textAlign = 'center'; x.textBaseline = 'middle'; for (let i = 0; i <= n; i++) { const a = a0 + (a1 - a0) * i / n; x.fillText(lab(i), cx + Math.cos(a) * r * .69, cy + Math.sin(a) * r * .69); }
      x.fillStyle = '#04050a'; x.beginPath(); x.arc(cx, cy, r * .50, 0, TAU); x.fill();
    };
    dial(118, 165, 88, 8, i => i, Math.PI * .78, Math.PI * 1.80, 17); dial(384, 146, 134, 11, i => i * 20, Math.PI * .80, Math.PI * 2.20, 18);
    x.fillStyle = '#ff2a1c'; x.font = 'italic 800 24px Arial'; x.textAlign = 'center'; x.fillText('RS', 384, 110); x.fillStyle = '#cfd6ff'; x.font = '12px Arial'; x.fillText('km/h', 384, 88);
    x.fillStyle = '#1022b8'; x.beginPath(); x.arc(650, 165, 84, 0, TAU); x.fill(); x.lineWidth = 5; x.strokeStyle = '#8b939e'; x.stroke(); }
  const cluster = face(.355, .133, .02, -.36, .900, .706, -.36, basic(cl.t));
  let cs = '';
  const drawCluster = o => {
    const k = [Math.abs(o.kmh).toFixed(1), Math.round(o.rpm / 60), o.gear, o.lamp].join(); if (k === cs) return; cs = k; const x = cl.x; x.drawImage(cb, 0, 0);
    const needle = (cx, cy, r, a, w) => { x.strokeStyle = '#fff'; x.lineWidth = w; x.lineCap = 'round'; x.beginPath(); x.moveTo(cx + Math.cos(a) * r * .25, cy + Math.sin(a) * r * .25); x.lineTo(cx + Math.cos(a) * r * .92, cy + Math.sin(a) * r * .92); x.stroke(); x.fillStyle = '#11131a'; x.beginPath(); x.arc(cx, cy, r * .24, 0, TAU); x.fill(); x.strokeStyle = '#aab'; x.lineWidth = 3; x.stroke(); };
    needle(384, 146, 134, Math.PI * (.80 + 1.40 * Math.abs(o.kmh) / 220), 7); needle(118, 165, 88, Math.PI * (.78 + 1.02 * o.rpm / 8000), 5);
    x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = '#dfe6ff'; x.fillRect(100, 206, 36, 32); x.fillStyle = '#0a1050'; x.font = '700 27px Arial'; x.fillText(o.gear, 118, 223);
    x.fillStyle = '#fff'; x.font = '700 38px Arial'; x.fillText(Math.abs(o.kmh).toFixed(0), 650, 150); x.font = '15px Arial'; x.fillText('km/h', 650, 180); x.fillText(o.time, 650, 115);
    if (o.gear === 'P') { x.fillStyle = '#ff2b1f'; x.font = '700 20px Arial'; x.fillText('(P)', 384, 212); } if (o.lamp) { x.fillStyle = '#35e06a'; x.font = '700 17px Arial'; x.fillText('≡D', 430, 212); } cl.t.needsUpdate = true;
  };
  // head unit + climate panel
  const hu = canvasTex(512, 300); { const x = hu.x; x.fillStyle = '#5b67a8'; x.fillRect(0, 0, 512, 300); x.fillStyle = '#1d2452'; x.fillRect(0, 0, 512, 52); x.fillStyle = '#fff'; x.font = '600 30px "Noto Sans HK","Microsoft JhengHei",sans-serif'; x.textAlign = 'center'; x.fillText('關閉音訊電源', 256, 150); }
  const huMat = basic(hu.t), screen = face(.163, .098, .003, .058, .806, .6875, -.10, huMat);
  const cp = canvasTex(512, 160); { const x = cp.x; x.fillStyle = '#020203'; x.fillRect(0, 0, 512, 160); x.fillStyle = '#16245e'; x.fillRect(170, 18, 172, 42); x.fillStyle = '#ff4136'; x.fillText('', 0, 0); x.font = '700 40px Arial'; x.textAlign = 'center'; x.fillText('⌃', 430, 52); x.fillStyle = '#4a8bff'; x.fillText('⌄', 430, 88); x.fillStyle = '#fff'; x.fillText('⌃', 82, 52); x.fillText('⌄', 82, 88); x.fillRect(130, 78, 110, 3); x.fillRect(272, 78, 110, 3); x.font = '600 19px Arial'; ['FRONT', 'REAR', '⟳', 'A/C', 'OFF', 'AUTO'].forEach((t, i) => x.fillText(t, 52 + i * 82, 134)); }
  face(.262, .074, .004, .035, .683, .6725, -.20, basic(cp.t));
  const st = canvasTex(128, 128); { const x = st.x; x.fillStyle = '#200'; x.fillRect(0, 0, 128, 128); x.strokeStyle = '#ff2a20'; x.lineWidth = 9; x.beginPath(); x.arc(64, 64, 52, 0, TAU); x.stroke(); x.fillStyle = '#ffb4a8'; x.font = '700 21px Arial'; x.textAlign = 'center'; x.fillText('ENGINE', 64, 50); x.fillText('START', 64, 72); x.fillText('STOP', 64, 94); } face(.037, .037, .0185, -.150, .775, .688, 0, basic(st.t));
  const dc = canvasTex(64, 48); dc.x.fillStyle = '#16306a'; dc.x.fillRect(0, 0, 64, 48); dc.x.fillStyle = '#8fb6ff'; dc.x.fillRect(6, 26, 52, 14); face(.058, .042, .003, -.055, 1.262, .5035, 0, basic(dc.t));

  // --- steering wheel
  const tilt = new THREE.Group(), spin = new THREE.Group(); tilt.position.set(-.36, .872, .505); tilt.rotation.x = .42; tilt.add(spin); inn.add(tilt);
  { const W = new Soup(), T = new THREE.TorusGeometry(.1815, .0168, 12, 64); W.add(T, LEA, .55); for (const a of [.55, 2.6, 3.75, 5.67]) W.add(new THREE.TorusGeometry(.1815, .0174, 10, 3, .035), [.004, .004, .004], .6, 0, at(0, 0, 0, 0, 0, a));
    W.add(rbox(.158, .122, .052, .026), BLK, .62, 0, at(0, .006, -.012)); W.add(rbox(.31, .056, .026, .012), BLK, .6, 0, at(0, .004, .006));
    for (const s of [1, -1]) { W.add(rbox(.050, .050, .02, .02), [.010, .010, .011], .45, 0, at(s * .112, .008, -.012)); W.add(rbox(.017, .150, .012, .005), SILV, .33, .85, at(s * .049, -.092, -.006, 0, 0, s * -.36)); W.add(rbox(.085, .012, .012, .005), SILV, .33, .85, at(s * .114, -.024, -.006, 0, 0, s * .12)); }
    W.add(rbox(.070, .035, .02, .008), SILV, .33, .85, at(0, -.158, -.002)); W.add(rbox(.046, .07, .012, .004), GLOSS, .5, 0, at(0, -.105, -.004));
    W.add(rbox(.007, .030, .006, .002), CHR, .15, 1, at(.012, .008, -.040, 0, 0, .10)); W.add(rbox(.007, .030, .006, .002), CHR, .15, 1, at(-.012, .008, -.040, 0, 0, -.10)); W.add(rbox(.020, .006, .006, .002), CHR, .15, 1, at(0, .008, -.040));
    spin.add(W.mesh(wheelMat)); }
  // gear lever
  const lever = new THREE.Group(); lever.position.set(.02, .50, .37); { const G = new Soup(); G.add(new THREE.CylinderGeometry(.010, .012, .12, 10), BLK, .5, 0, at(0, .06, 0)); G.add(rbox(.050, .085, .058, .024), LEA, .5, 0, at(0, .145, -.004)); lever.add(G.mesh(wheelMat)); } inn.add(lever);

  // --- door mirrors (outside)
  // the door skin is at .805 here: the shells start 2 cm outside it and only the arm touches the car
  const E = new Soup(); const DM = [V(.922, 1.066, .60), V(-.922, 1.066, .60)];
  const AIM = [V(.200, -.115, -1), V(-.200, -.115, -1)], MN = DM.map((p, i) => EYE.clone().sub(p).normalize().add(AIM[i].clone().normalize()).normalize());
  DM.forEach((p, i) => { const s = i ? -1 : 1, n = MN[i], q = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().lookAt(n, V(0, 0, 0), V(0, 1, 0))), put = (d, dx = 0, dy = 0) => new THREE.Matrix4().compose(p.clone().addScaledVector(n, -d).add(V(dx, dy, 0).applyQuaternion(q)), q, V(1, 1, 1));
    E.add(housing(.200, .140, .108), [.007, .007, .008], .07, 0, put(.012)); E.add(housing(.200, .140, .108, 1), [.55, .26, .03], .12, 0, put(.012));
    E.add(rbox(.100, .028, .058, .013), [.007, .007, .008], .1, 0, at(s * .863, .994, .672, 0, 0, s * .36)); });
  const extMat = new THREE.MeshStandardMaterial({ vertexColors: true, envMap: env, roughness: 1, metalness: 1 }); extMat.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec2 rm; varying vec2 vRm;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvRm=rm;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vRm;').replace('#include <roughnessmap_fragment>', 'float roughnessFactor=vRm.x;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=vRm.y;'); }; extMat.customProgramCacheKey = () => 'mirrorhousing';
  ext.add(E.mesh(extMat));
  const mirrorHousing = new Soup().add(rbox(.255, .072, .026, .012), GLOSS, .4).mesh(wheelMat); inn.add(mirrorHousing);
  return {
    inn, ext, spin, cluster: drawCluster, screen, huMat, huTex: hu.t, cockpit, mirrorHousing,
    // position, size, where each mirror should look (car space), field of view across
    mirrors: [
      { name: 'L', pos: DM[0], w: .172, h: .110, r: .032, aim: AIM[0], fov: 38 },
      { name: 'R', pos: DM[1], w: .172, h: .110, r: .032, aim: AIM[1], fov: 38 },
      { name: 'C', pos: MC, w: .236, h: .056, r: .012, aim: V(.0, -.045, -1), fov: 34 }],
    setGear(g) { lever.rotation.x = { P: .30, R: .16, N: .04, D: -.08 }[g] ?? 0; }
  };
}
