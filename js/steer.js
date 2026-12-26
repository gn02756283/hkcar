// Left / right steering buttons with force: the wheel turns while a button is held, and the harder it is pressed the faster it turns.
// Few phones report real pressure, so force is read three ways and the strongest counts:
//  1. height of the finger on the button, like the pedals (low = gentle, high = hard);
//  2. true pressure, where the phone has it;  3. the finger flattening against the glass when it is pressed harder.
import { clamp } from './vehicle.js';
export class SteerButtons {
  constructor(L, R, onTouch) {
    this.press = true; this.sens = 1; this.b = [this.one(L, onTouch), this.one(R, onTouch)]; this.rate = 0;
  }
  one(el, onTouch) {
    const s = { el, id: null, pos: 0, boost: 0, level: 0, fill: el.querySelector('i') }; let q = null;
    const pos = e => { const r = el.getBoundingClientRect(); s.pos = clamp((r.bottom - e.clientY) / r.height * 1.08 - .04, 0, 1); };
    el.addEventListener('pointerdown', e => { e.preventDefault(); if (s.id !== null) return; onTouch(); s.id = e.pointerId; try { el.setPointerCapture(s.id); } catch { } s.boost = 0; pos(e); el.classList.add('on'); });
    el.addEventListener('pointermove', e => { if (e.pointerId === s.id) pos(e); });
    const off = e => { if (e.pointerId === s.id) { s.id = null; s.boost = 0; q = null; el.classList.remove('on'); } }; for (const t of ['pointerup', 'pointercancel', 'lostpointercapture']) el.addEventListener(t, off);
    const feel = e => {
      const t = e.targetTouches?.[0]; if (!t) return; const f = t.force || 0, r = Math.max(t.radiusX || 0, t.radiusY || 0), now = performance.now(); if (e.type === 'touchstart' || !q) q = { t: now, y: t.clientY, f, r };
      if (now - q.t < 120) { q.f = Math.max(q.f, f); q.r = Math.max(q.r, r); return; }          // the resting grip of this touch is the zero point
      const hard = clamp((f - q.f) * 2.4, 0, 1), flat = q.r > 2 && Math.abs(t.clientY - q.y) < 20 ? clamp((r / q.r - 1.25) * 1.5, 0, 1) : 0; s.boost = Math.max(hard, flat);
    };
    for (const t of ['touchstart', 'touchmove', 'touchforcechange']) el.addEventListener(t, feel, { passive: true }); return s;
  }
  get held() { return this.b.some(s => s.id !== null); }
  release() { for (const s of this.b) { s.id = null; s.boost = 0; s.el.classList.remove('on'); } }
  /** steering-wheel speed in rad/s (left +); 0..1 of force gives about 1/8 to 1 1/4 turns a second */
  step(dt) {
    let want = 0; this.b.forEach((s, i) => { const l = s.id === null ? 0 : clamp(s.pos + (this.press ? s.boost * (1 - s.pos) : 0), 0, 1); s.level += (l - s.level) * Math.min(1, dt * (l > s.level ? 18 : 30)); if (s.id !== null) want += (i ? -1 : 1) * SteerButtons.speed(l); const h = s.id === null ? 0 : 8 + 92 * s.level; if (h !== s.h) { s.h = h; s.fill.style.height = h.toFixed(1) + '%'; } });
    want *= this.sens; this.rate = want ? this.rate + (want - this.rate) * Math.min(1, dt * 22) : 0; return this.rate;
  }
  static speed(l) { return .8 + 7 * l ** 1.5; }
}
