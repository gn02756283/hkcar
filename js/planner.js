// Finds a clean reverse-parking manoeuvre made of a few constant-steering pieces, and turns it into plain instructions.
import { CAR, clamp, near, clearance, steerFor } from './vehicle.js';
const { sin, cos, abs, PI } = Math;
export const wrap = a => { while (a > PI) a -= 2 * PI; while (a < -PI) a += 2 * PI; return a; };
export const move = ([x, z, h], s, k) => abs(k) < 1e-6 ? [x + s * sin(h), z + s * cos(h), h] : [x + (cos(h) - cos(h + s * k)) / k, z + (sin(h + s * k) - sin(h)) / k, h + s * k];
/** straight + reverse arc + straight into the bay (bay axis x = t.x, final heading 0) */
function finish(p, t, k) {
  const h = wrap(p[2]), end = z => z - t.z;
  if (abs(h) < .012) return abs(p[0] - t.x) < .035 && end(p[1]) > -.02 ? [{ s: -end(p[1]), k: 0 }] : null;
  if (abs(h) > 2.6) return null;
  const q = Math.sign(h) * k, s0 = (t.x - p[0] + (1 - cos(h)) / q) / sin(h), z1 = p[1] + s0 * cos(h) - sin(h) / q, last = z1 - t.z;
  if (last < .25 || abs(s0) > 12) return null;
  return [{ s: s0, k: 0 }, { s: -h / q, k: q }, { s: -last, k: 0 }];
}
const tidy = S => { const o = []; for (const g of S) { if (abs(g.s) < .03) continue; const l = o[o.length - 1]; if (l && abs(l.k - g.k) < 1e-6 && l.s * g.s > 0) l.s += g.s; else o.push({ ...g }); } return o; };
function price(p, S, cols, best) {
  let c = 0, dir = 0, minD = 9, pk = null; for (const g of S) { const d = Math.sign(g.s); if (d !== dir) { c += dir ? 2.6 : 0; dir = d; } c += abs(g.s) + (pk !== null && pk !== g.k ? 1.3 : 0) + (abs(g.k) > CAR.kMax * .92 ? 1.4 : 0) + (abs(g.s) < .35 ? .8 : 0); pk = g.k; }
  if (c >= best) return null;
  for (const g of S) { const n = Math.max(1, Math.ceil(abs(g.s) / .22)); for (let i = 1; i <= n; i++) { const q = move(p, g.s * i / n, g.k), d = clearance(near(cols, q[0], q[1], 3.9), ...q).d; if (d < .13) return null; minD = Math.min(minD, d); c += Math.max(0, .5 - d) * .3; if (c >= best) return null; } p = move(p, g.s, g.k); }
  return { cost: c + Math.max(0, .45 - minD) * 7, minD };
}
/** generator: yields now and then so it can be spread over several frames */
export function* search(pose, t, cols) {
  const K = CAR.kMax, Rs = [.97, .90, .82, .73, .64, .54].map(f => f * K); let best = { cost: 1e9 }, n = 0;
  const local = near(cols, (pose[0] + t.x) / 2, (pose[1] + t.z) / 2, 15);
  const tryIt = pre => { let p = pose; for (const g of pre) p = move(p, g.s, g.k); for (const k of Rs) { const f = finish(p, t, k); if (!f) continue; const S = tidy([...pre, ...f]); if (!S.length) continue; const r = price(pose, S, local, best.cost); if (r && r.cost < best.cost) best = { ...r, segs: S }; } };
  tryIt([]); yield;
  const P1 = []; for (const s of [.6, 1.2, 1.8, 2.5, 3.2, 4, 5, -.5, -1, -1.6, -2.3, -3, -4]) for (const f of [-.97, -.6, -.3, 0, .3, .6, .97]) P1.push({ s, k: f * K });
  for (const g of P1) { tryIt([g]); if (++n % 6 === 0) yield; }
  if (best.cost > 16) for (const g of P1) for (const q of P1) { if (abs(q.k - g.k) < 1e-6 || q.s * g.s > 0 && abs(q.s + g.s) > 6) continue; if (best.cost < 12) break; tryIt([g, q]); if (++n % 6 === 0) yield; }
  return best.segs ? best : null;
}
export const planNow = (...a) => { const g = search(...a); let r; do r = g.next(); while (!r.done); return r.value; };

export class Guide {
  constructor(plan, pose) {
    this.plan = plan; this.i = 0; this.at = 0; this.S = plan.segs.map(g => { const start = pose, n = Math.max(2, Math.ceil(abs(g.s) / .08)), pts = []; for (let i = 0; i <= n; i++) pts.push(move(start, g.s * i / n, g.k)); pose = pts[n]; return { ...g, len: abs(g.s), dir: Math.sign(g.s), pts, n }; });
  }
  get seg() { return this.S[this.i]; }
  /** follow the car along the plan; returns what the driver should do now */
  update(car) {
    let g = this.seg; if (!g) return { done: true };
    const find = g => { let bj = 0, bd = 1e9; for (let j = 0; j <= g.n; j++) { const p = g.pts[j], d = (p[0] - car.x) ** 2 + (p[1] - car.z) ** 2 + .6 * wrap(p[2] - car.h) ** 2; if (d < bd) { bd = d; bj = j; } } return bj; };
    let j = find(g); let left = g.len * (1 - j / g.n); const nx = this.S[this.i + 1], same = nx && nx.dir === g.dir;
    if (left < (same ? .10 : .07) && (nx ? (same || abs(car.v) < .05) : false)) { this.i++; g = nx; j = find(g); left = g.len * (1 - j / g.n); }
    const p = g.pts[j], ey = (car.x - p[0]) * cos(p[2]) - (car.z - p[1]) * sin(p[2]), eh = wrap(car.h - p[2]);
    const last = this.i === this.S.length - 1, k1 = last ? .55 : .35, k2 = last ? 1.5 : 1.15, near0 = left < .25 ? .3 : 1;
    const k = clamp(g.k + (g.dir > 0 ? -k1 * ey - k2 * eh : -k1 * ey + k2 * eh) * near0, -CAR.kMax, CAR.kMax);
    // metres until the driver has to stop (same direction pieces run on without stopping if the wheel moves in time)
    const nxt = this.S[this.i + 1]; return { i: this.i, n: this.S.length, dir: g.dir, left, ey, eh, k, steer: steerFor(k), base: steerFor(g.k), next: nxt ? steerFor(nxt.k) : 0, nextDir: nxt ? nxt.dir : 0, off: abs(ey) > .38 || abs(eh) > .22, last, finished: last && left < .06 };
  }
}
/** drives the plan by itself: used by the demo button and by the automated tests */
export function autopilot(car, guide, dt) {
  const o = guide.update(car); if (o.done) { car.brake = 1; return o; }
  const want = o.steer, err = want - car.steer; car.steer += clamp(err, -6.8 * dt, 6.8 * dt);
  const gear = o.dir > 0 ? 'D' : 'R', stopFor = o.finished || abs(err) > (abs(car.v) > .05 ? 1.1 : .12) || (o.left < .05); let vt = Math.min(.95, .16 + o.left * .8);
  if (car.gear !== gear) { car.brake = 1; car.throttle = 0; if (abs(car.v) < .02) car.gear = gear; return o; }
  car.throttle = 0; const s = abs(car.v); car.brake = stopFor ? .55 : s > vt ? clamp((s - vt) * 1.6 + .10, 0, .6) : s > vt - .12 ? .10 : 0; return o;
}
