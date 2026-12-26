// Slide controls: pedals (bottom to top) and the two steering bars (from the middle outwards).
// The place of the finger is the value; letting go puts it back to zero.
import { clamp } from './vehicle.js';

/** One slide control on one or more bars. at(finger) gives [value, the bar it is on], show(value) draws it.
 *  The newest finger counts. It can never stay on without a finger: a new touch replaces a lost one,
 *  and every way a touch can end (also the ones the browser forgets to report) releases it. */
export class Slide {
  constructor(els, at, show, onTouch) {
    this.els = els; this.at = at; this.show = show; this.f = []; this.v = 0; this.bar = null;
    const find = e => this.f.find(q => q.id === e.pointerId), off = e => { if (find(e)) { this.f = this.f.filter(q => q.id !== e.pointerId); this.draw(); } };
    for (const el of els) {
      el.addEventListener('pointerdown', e => { e.preventDefault(); onTouch(); this.f = this.f.filter(q => q.id !== e.pointerId); this.f.push({ id: e.pointerId, touch: e.pointerType === 'touch', x: e.clientX, y: e.clientY }); try { el.setPointerCapture(e.pointerId); } catch { } this.draw(); });
      el.addEventListener('pointermove', e => { const q = find(e); if (!q) return; if (e.pointerType === 'mouse' && !e.buttons) return off(e); q.x = e.clientX; q.y = e.clientY; this.draw(); });
      el.addEventListener('lostpointercapture', off);
    }
    for (const t of ['pointerup', 'pointercancel']) addEventListener(t, off, true);
    // the list of fingers really on the glass has the last word; the oldest ones are the lost ones
    const real = e => { const n = [...e.touches].filter(t => els.some(el => el.contains(t.target))).length, t = this.f.filter(q => q.touch); if (t.length > n) { const lost = t.slice(0, t.length - n); this.f = this.f.filter(q => !lost.includes(q)); this.draw(); } };
    for (const t of ['touchstart', 'touchend', 'touchcancel']) document.addEventListener(t, real, { passive: true, capture: true });
    const all = () => this.release(); for (const t of ['blur', 'pagehide', 'orientationchange']) addEventListener(t, all); for (const t of ['visibilitychange', 'fullscreenchange']) document.addEventListener(t, all);
  }
  get held() { return this.f.length > 0; }
  draw() {
    const q = this.f[this.f.length - 1], [v, bar] = q ? this.at(q) : [0, null];
    if (bar && this.bar && bar !== this.bar) navigator.vibrate?.(12);
    this.v = v; this.bar = bar; for (const el of this.els) el.classList.toggle('on', el === bar); this.show(v);
  }
  release() { this.f = []; this.draw(); }
}

/** Left bar slides from right to left, right bar from left to right: the further out, the faster the wheel turns.
 *  Both bars are one control, so a finger can glide from one to the other without letting go. */
export class SteerSlides {
  constructor(L, R, onTouch) {
    this.sens = 1; this.rate = 0; const fill = [L, R].map(el => el.querySelector('i'));
    this.s = new Slide([L, R], q => { const l = L.getBoundingClientRect(), r = R.getBoundingClientRect(); return q.x < (l.right + r.left) / 2 ? [clamp((l.right - q.x) / l.width * 1.06, .001, 1), L] : [-clamp((q.x - r.left) / r.width * 1.06, .001, 1), R]; },
      v => { fill[0].style.width = (Math.max(v, 0) * 100).toFixed(1) + '%'; fill[1].style.width = (Math.max(-v, 0) * 100).toFixed(1) + '%'; }, onTouch);
  }
  get held() { return this.s.held; }
  release() { this.s.release(); this.rate = 0; }
  /** steering-wheel speed in rad/s (left +) */
  step(dt) {
    const v = this.s.v, want = Math.sign(v) * SteerSlides.speed(Math.abs(v)) * this.sens;
    this.rate = want ? (want * this.rate < 0 ? 0 : this.rate) + (want - (want * this.rate < 0 ? 0 : this.rate)) * Math.min(1, dt * 22) : 0; return this.rate;
  }
  static speed(v) { return v <= 0 ? 0 : .45 + 7.4 * v ** 1.6; }      // from 1/14 to 1 1/4 turns a second
}
