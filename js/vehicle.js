// Honda Fit GK5 RS: dimensions, low-speed dynamics and exact footprint collisions. No rendering in here.
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const TAU = Math.PI * 2;
// published: length, width, wheelbase, 5.2 m minimum turning radius (outer front wheel). Estimated: overhangs, track, steering turns.
export const CAR = { L: 4.045, W: 1.695, wb: 2.53, fo: .845, track: 1.475, turn: 5.2, lock: 1.35 * TAU };
CAR.ro = CAR.L - CAR.wb - CAR.fo;                                   // rear axle -> rear bumper
CAR.nose = CAR.wb + CAR.fo;                                         // rear axle -> front bumper
CAR.mid = CAR.nose - CAR.L / 2;                                     // rear axle -> body centre
CAR.Rmin = Math.sqrt(CAR.turn ** 2 - CAR.wb ** 2) - CAR.track / 2;  // tightest radius of the rear axle centre
CAR.kMax = 1 / CAR.Rmin; CAR.dMax = Math.atan(CAR.wb * CAR.kMax); CAR.ratio = CAR.lock / CAR.dMax;
export const curvature = steer => Math.tan(steer / CAR.ratio) / CAR.wb;       // steering-wheel angle -> path curvature (left +)
export const steerFor = k => clamp(Math.atan(k * CAR.wb) * CAR.ratio, -CAR.lock, CAR.lock);

// footprint relative to the rear axle: [left, forward]
const w = CAR.W / 2, a = CAR.nose, b = -CAR.ro;
export const BODY = [[w, a - .42], [w - .13, a - .15], [w - .38, a], [-(w - .38), a], [-(w - .13), a - .15], [-w, a - .42], [-w, b + .30], [-(w - .10), b + .08], [-(w - .30), b], [w - .30, b], [w - .10, b + .08], [w, b + .30]];
export const MIRROR = [[.922, CAR.mid + .60], [-.922, CAR.mid + .60]];      // 2.02 m over the mirrors
export const footprint = (x, z, h) => { const s = Math.sin(h), c = Math.cos(h); return BODY.map(([l, f]) => [x + f * s + l * c, z + f * c - l * s]); };

export function near(cols, x, z, r) { return cols.filter(c => { const dx = x - c.x, dz = z - c.z, s = Math.sin(c.a), k = Math.cos(c.a), lx = Math.abs(dx * k - dz * s), lz = Math.abs(dx * s + dz * k); return Math.hypot(Math.max(0, lx - c.hx), Math.max(0, lz - c.hz)) < r; }); }
const segDist = (px, pz, ax, az, bx, bz) => { const ux = bx - ax, uz = bz - az, t = clamp(((px - ax) * ux + (pz - az) * uz) / (ux * ux + uz * uz), 0, 1), qx = ax + t * ux, qz = az + t * uz; return [Math.hypot(px - qx, pz - qz), qx, qz]; };
/** signed gap between a convex footprint and an obstacle box (negative = overlapping), plus the closest point on the car */
export function gap(P, c) {
  const s = Math.sin(c.a), k = Math.cos(c.a), Q = P.map(([x, z]) => { const dx = x - c.x, dz = z - c.z; return [dx * k - dz * s, dx * s + dz * k]; }), n = Q.length;
  let sep = -1e9; let mx = 1e9, Mx = -1e9, mz = 1e9, Mz = -1e9; for (const [x, z] of Q) { mx = Math.min(mx, x); Mx = Math.max(Mx, x); mz = Math.min(mz, z); Mz = Math.max(Mz, z); }
  sep = Math.max(mx - c.hx, -c.hx - Mx, mz - c.hz, -c.hz - Mz);
  if (sep > 3) return { d: sep, i: -1 };
  for (let i = 0; i < n; i++) { const A = Q[i], B = Q[(i + 1) % n]; let nx = B[1] - A[1], nz = -(B[0] - A[0]); const l = Math.hypot(nx, nz); nx /= l; nz /= l; let o = nx * A[0] + nz * A[1]; if (o < nx * (Q[0][0] + Q[6][0]) / 2 + nz * (Q[0][1] + Q[6][1]) / 2) { nx = -nx; nz = -nz; o = -o; } sep = Math.max(sep, -Math.abs(nx) * c.hx - Math.abs(nz) * c.hz - o); }
  if (sep <= 0) { let bi = 0, bd = 1e9; Q.forEach(([x, z], i) => { const d = Math.hypot(Math.max(0, Math.abs(x) - c.hx), Math.max(0, Math.abs(z) - c.hz)); if (d < bd) { bd = d; bi = i; } }); return { d: sep, i: bi }; }
  let d = 1e9, bi = 0; for (let i = 0; i < n; i++) { const [x, z] = Q[i], q = Math.hypot(Math.max(0, Math.abs(x) - c.hx), Math.max(0, Math.abs(z) - c.hz)); if (q < d) { d = q; bi = i; } }
  for (const X of [-c.hx, c.hx]) for (const Z of [-c.hz, c.hz]) for (let i = 0; i < n; i++) { const A = Q[i], B = Q[(i + 1) % n], q = segDist(X, Z, A[0], A[1], B[0], B[1])[0]; if (q < d) { d = q; bi = i; } }
  return { d, i: bi };
}
/** closest pair of points between footprint and box: [distance, x, z on the car, x, z on the obstacle] */
export function closest(P, c) {
  const s = Math.sin(c.a), k = Math.cos(c.a), n = P.length; let b = [1e9];
  for (const [x, z] of P) { const dx = x - c.x, dz = z - c.z, lx = clamp(dx * k - dz * s, -c.hx, c.hx), lz = clamp(dx * s + dz * k, -c.hz, c.hz), qx = c.x + lx * k + lz * s, qz = c.z - lx * s + lz * k, d = Math.hypot(x - qx, z - qz); if (d < b[0]) b = [d, x, z, qx, qz]; }
  for (const X of [-c.hx, c.hx]) for (const Z of [-c.hz, c.hz]) { const px = c.x + X * k + Z * s, pz = c.z - X * s + Z * k; for (let i = 0; i < n; i++) { const A = P[i], B = P[(i + 1) % n], q = segDist(px, pz, A[0], A[1], B[0], B[1]); if (q[0] < b[0]) b = [q[0], q[1], q[2], px, pz]; } }
  return b;
}
export function clearance(cols, x, z, h) {
  const P = footprint(x, z, h); let best = { d: 9, i: -1, c: null };
  for (const c of cols) { const g = gap(P, c); if (g.d < best.d) best = { ...g, c }; }
  const s = Math.sin(h), k = Math.cos(h);
  for (const c of cols) if (c.h > 1.6 && c.kind !== 'car') for (const [l, f] of MIRROR) { const d = segDist0(x + f * s + l * k, z + f * k - l * s, c) - .09; if (d < best.d) best = { d, i: l > 0 ? 0 : 5, c, mirror: true }; }
  return best;
}
const segDist0 = (x, z, c) => { const dx = x - c.x, dz = z - c.z, s = Math.sin(c.a), k = Math.cos(c.a); return Math.hypot(Math.max(0, Math.abs(dx * k - dz * s) - c.hx), Math.max(0, Math.abs(dx * s + dz * k) - c.hz)); };

export class Vehicle {
  constructor(cols) { this.cols = cols; this.reset(-9.05, 2.89, Math.PI / 2); }
  reset(x, z, h) { Object.assign(this, { x, z, h, v: 0, steer: 0, gear: 'P', throttle: 0, brake: 0, acc: 0, dist: 0, pitch: 0, pv: 0, roll: 0, rv: 0, hits: 0, hit: null, rpm: 700, wheelSpin: 0, steerRate: 0, cool: 0 }); }
  get centre() { return [this.x + Math.sin(this.h) * CAR.mid, this.z + Math.cos(this.h) * CAR.mid]; }
  /** creep like a CVT held on the foot brake; everything below walking pace is brake work, as in the real car */
  step(dt) {
    const g = this.gear, dir = g === 'D' ? 1 : g === 'R' ? -1 : 0, br = this.brake, v0 = this.v; let v = this.v, acc = 0;
    if (dir) {
      const cap = dir > 0 ? 8.3 : 4.2, want = 1.55 + this.throttle ** 1.3 * (cap - 1.55), s = v * dir;
      acc = clamp((want - s) * (s < want ? .75 : .55), -1.1, .62 + this.throttle * 2.1) * (1 - Math.min(1, br * 4)); acc *= dir;
    }
    const drag = (g === 'P' ? 9 : .10) + br ** 1.25 * 7.5; v += acc * dt; const f = drag * dt; v = Math.abs(v) <= f ? 0 : v - Math.sign(v) * f;
    const st = clamp(this.steer, -CAR.lock, CAR.lock); this.steer = st; const k = curvature(st), ds = (v + v0) / 2 * dt; this.v = v;
    const px = this.x, pz = this.z, ph = this.h; this.hit = null; this.cool = Math.max(0, this.cool - dt);
    if (ds) {
      const hm = ph + ds * k / 2, nx = px + ds * Math.sin(hm), nz = pz + ds * Math.cos(hm), nh = ph + ds * k, cols = near(this.cols, nx, nz, 4.4), c1 = clearance(cols, nx, nz, nh);
      if (c1.d < 0) { const c0 = clearance(cols, px, pz, ph); if (c1.d < c0.d - 1e-6) { if (!this.cool && Math.abs(v) > .04) { this.hits++; this.hit = { ...c1, v: Math.abs(v) }; this.cool = .8; } this.v = v = 0; } }
      if (this.v || !ds) { this.x = nx; this.z = nz; this.h = nh; this.dist += Math.abs(ds); this.wheelSpin += ds / .305; }
    }
    this.acc += ((this.v - v0) / dt - this.acc) * Math.min(1, dt * 12);
    // body on its springs: nose dips when braking, small lean in turns
    const at = clamp(this.acc, -6, 6); this.pv += (at * -.62 - this.pitch * 95 - this.pv * 9) * dt; this.pitch += this.pv * dt;
    const ay = this.v * this.v * k; this.rv += (ay * .9 - this.roll * 80 - this.rv * 8) * dt; this.roll += this.rv * dt;
    const rt = g === 'P' || g === 'N' ? 720 + this.throttle * 3200 : 760 + this.throttle * 2300 + Math.abs(this.v) * 95 - (Math.abs(this.v) < .1 ? 40 : 0); this.rpm += (rt - this.rpm) * Math.min(1, dt * 4);
  }
}
