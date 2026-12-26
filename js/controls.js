// First-person walking for touch (left thumb = move, right thumb = look) and for keyboard + mouse.
const EYE = 1.62, RADIUS = .27;
export class Walker {
  constructor(camera, dom, colliders, bounds) {
    this.cam = camera; this.dom = dom; this.col = colliders; this.b = bounds;
    this.x = -8.95; this.z = 2.9; this.yaw = -Math.PI / 2; this.pitch = -.06; this.eye = EYE; this.eyeT = EYE; this.vx = this.vz = 0; this.bob = 0; this.roll = 0;
    this.keys = new Set(); this.move = null; this.look = null; this.jx = this.jy = 0; this.lvx = this.lvy = 0; this.sens = 1; this.enabled = true; this.onStep = null;
    camera.rotation.order = 'YXZ'; this.bind();
  }
  bind() {
    const d = this.dom, base = document.getElementById('joy'), knob = document.getElementById('knob'), MAX = 52;
    d.addEventListener('pointerdown', e => {
      if (!this.enabled) return; e.preventDefault(); try { d.setPointerCapture(e.pointerId); } catch { }
      if (e.pointerType === 'mouse') { this.look = { id: e.pointerId, x: e.clientX, y: e.clientY }; return; }
      if (e.clientX < innerWidth * .42 && !this.move) {
        this.move = { id: e.pointerId, x: e.clientX, y: e.clientY }; base.style.left = e.clientX + 'px'; base.style.top = e.clientY + 'px'; base.classList.add('on'); knob.style.transform = '';
      } else if (!this.look) this.look = { id: e.pointerId, x: e.clientX, y: e.clientY };
    });
    d.addEventListener('pointermove', e => {
      const m = this.move, l = this.look;
      if (m && e.pointerId === m.id) {
        let dx = e.clientX - m.x, dy = e.clientY - m.y; const n = Math.hypot(dx, dy) || 1, k = Math.min(n, MAX) / n; dx *= k; dy *= k;
        knob.style.transform = `translate(${dx}px,${dy}px)`; const v = Math.min(1, Math.max(0, (n - 6) / (MAX - 6))); this.jx = dx / (n * k || 1) * v; this.jy = dy / (n * k || 1) * v;
        base.classList.toggle('run', n > MAX * 1.45); this.run = n > MAX * 1.45;
      } else if (l && e.pointerId === l.id) {
        const s = .0052 * this.sens * (e.pointerType === 'mouse' ? .7 : 1), dx = e.clientX - l.x, dy = e.clientY - l.y; l.x = e.clientX; l.y = e.clientY;
        this.yaw -= dx * s; this.pitch = clamp(this.pitch - dy * s * .85, -1.35, 1.35); this.lvx = -dx * s; this.lvy = -dy * s * .85;
      }
    });
    const up = e => {
      if (this.move && e.pointerId === this.move.id) { this.move = null; this.jx = this.jy = 0; this.run = false; base.classList.remove('on', 'run'); }
      if (this.look && e.pointerId === this.look.id) this.look = null;
    };
    for (const t of ['pointerup', 'pointercancel', 'lostpointercapture']) d.addEventListener(t, up);
    addEventListener('keydown', e => { if (!e.metaKey && !e.ctrlKey) this.keys.add(e.code); }); addEventListener('keyup', e => this.keys.delete(e.code)); addEventListener('blur', () => this.keys.clear());
  }
  place(x, z, yaw, pitch = -.05) { this.x = x; this.z = z; this.yaw = yaw; this.pitch = pitch; this.vx = this.vz = 0; this.lvx = this.lvy = 0; this.resolve(); }
  resolve() {
    for (let it = 0; it < 3; it++) for (const c of this.col) {
      const dx = this.x - c.x, dz = this.z - c.z, s = Math.sin(c.a), k = Math.cos(c.a);
      const lx = dx * k - dz * s, lz = dx * s + dz * k, qx = clamp(lx, -c.hx, c.hx), qz = clamp(lz, -c.hz, c.hz); let ex = lx - qx, ez = lz - qz, d = Math.hypot(ex, ez);
      if (d >= RADIUS) continue; let px, pz;
      if (d > 1e-5) { px = ex / d * (RADIUS - d); pz = ez / d * (RADIUS - d); }
      else { const ax = c.hx - Math.abs(lx), az = c.hz - Math.abs(lz); px = ax < az ? Math.sign(lx || 1) * (ax + RADIUS) : 0; pz = ax < az ? 0 : Math.sign(lz || 1) * (az + RADIUS); }
      this.x += px * k + pz * s; this.z += -px * s + pz * k;
    }
  }
  update(dt) {
    const K = this.keys, ax = (K.has('KeyD') || K.has('ArrowRight') ? 1 : 0) - (K.has('KeyA') || K.has('ArrowLeft') ? 1 : 0), ay = (K.has('KeyS') || K.has('ArrowDown') ? 1 : 0) - (K.has('KeyW') || K.has('ArrowUp') ? 1 : 0);
    let mx = this.jx + ax, my = this.jy + ay; const n = Math.hypot(mx, my); if (n > 1) { mx /= n; my /= n; }
    const sp = (this.run || K.has('ShiftLeft')) ? 3.6 : 1.75, s = Math.sin(this.yaw), c = Math.cos(this.yaw), tx = (mx * c + my * s) * sp, tz = (-mx * s + my * c) * sp, a = 1 - Math.exp(-dt * 9);
    this.vx += (tx - this.vx) * a; this.vz += (tz - this.vz) * a; const ox = this.x, oz = this.z; this.x += this.vx * dt; this.z += this.vz * dt; this.resolve();
    if (!this.look) { const f = Math.exp(-dt * 11); this.lvx *= f; this.lvy *= f; this.yaw += this.lvx * dt * 28; this.pitch = clamp(this.pitch + this.lvy * dt * 28, -1.35, 1.35); }
    const v = Math.hypot(this.x - ox, this.z - oz) / Math.max(dt, 1e-3), pb = this.bob; this.bob += Math.min(v, 4) * dt * 4.1; if (Math.floor(pb / Math.PI) !== Math.floor(this.bob / Math.PI) && v > .4) this.onStep?.(v);
    this.amp = (this.amp || 0) + ((Math.min(v, 2.2) / 2.2) - (this.amp || 0)) * Math.min(1, dt * 6); this.eye += (this.eyeT - this.eye) * Math.min(1, dt * 7);
    this.cam.position.set(this.x + Math.cos(this.bob) * .010 * this.amp * c, this.eye - Math.abs(Math.sin(this.bob)) * .026 * this.amp, this.z - Math.cos(this.bob) * .010 * this.amp * s); this.cam.rotation.set(this.pitch, this.yaw, 0);
  }
}
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
