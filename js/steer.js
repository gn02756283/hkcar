// Slide controls: pedals (bottom to top) and the two steering bars (from the middle outwards).
// The place of the finger is the value; letting go puts it back to zero.
import { clamp } from './vehicle.js';

/** One slide bar. at(event, rect) gives the value, show(value) draws it. A bar can never stay on without a finger:
 *  a new finger always takes over, and every way a touch can end (also the ones the browser forgets to report) releases it. */
export class Slide {
  constructor(el, at, show, onTouch) {
    this.el = el; this.id = null; this.v = 0; this.show = show; this.touch = false; const set = e => { this.v = at(e, el.getBoundingClientRect()); show(this.v); };
    el.addEventListener('pointerdown', e => { e.preventDefault(); onTouch(); this.id = e.pointerId; this.touch = e.pointerType === 'touch'; try { el.setPointerCapture(e.pointerId); } catch { } el.classList.add('on'); set(e); });
    el.addEventListener('pointermove', e => { if (e.pointerId !== this.id) return; if (e.pointerType === 'mouse' && !e.buttons) this.release(); else set(e); });
    const off = e => { if (e.pointerId === this.id) this.release(); };
    el.addEventListener('lostpointercapture', off); for (const t of ['pointerup', 'pointercancel']) addEventListener(t, off, true);
    // the list of fingers really on the glass has the last word
    const real = e => { if (this.id !== null && this.touch && ![...e.touches].some(t => el.contains(t.target))) this.release(); };
    for (const t of ['touchstart', 'touchend', 'touchcancel']) document.addEventListener(t, real, { passive: true, capture: true });
    const all = () => this.release(); for (const t of ['blur', 'pagehide', 'orientationchange']) addEventListener(t, all); for (const t of ['visibilitychange', 'fullscreenchange']) document.addEventListener(t, all);
  }
  get held() { return this.id !== null; }
  release() { this.id = null; this.v = 0; this.el.classList.remove('on'); this.show(0); }
}

/** Left bar slides from right to left, right bar from left to right: the further out, the faster the wheel turns. */
export class SteerSlides {
  constructor(L, R, onTouch) {
    this.sens = 1; this.rate = 0;
    this.b = [L, R].map((el, i) => { const fill = el.querySelector('i'); return new Slide(el, (e, r) => clamp((i ? e.clientX - r.left : r.right - e.clientX) / r.width * 1.06, 0, 1), v => { fill.style.width = (v * 100).toFixed(1) + '%'; }, onTouch); });
  }
  get held() { return this.b.some(s => s.held); }
  release() { this.b.forEach(s => s.release()); this.rate = 0; }
  /** steering-wheel speed in rad/s (left +) */
  step(dt) {
    let want = 0; this.b.forEach((s, i) => { if (s.held) want += (i ? -1 : 1) * SteerSlides.speed(s.v); }); want *= this.sens;
    this.rate = want ? this.rate + (want - this.rate) * Math.min(1, dt * 22) : 0; return this.rate;
  }
  static speed(v) { return v <= 0 ? 0 : .45 + 7.4 * v ** 1.6; }      // from 1/14 to 1 1/4 turns a second
}
