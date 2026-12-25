// All sound is synthesised: garage hum, footsteps, engine, tyres on epoxy floor, parking sensors, bumps.
export class Sfx {
  constructor(store) { this.store = store; this.beepT = 0; }
  get live() { return this.ac && this.ac.state === 'running' && this.store.get('snd', true); }
  mute(on) { if (this.master) this.master.gain.value = on ? 0 : .5; }
  start() {
    if (this.ac || !this.store.get('snd', true)) { this.ac?.resume(); return; }
    const A = window.AudioContext || window.webkitAudioContext; if (!A) return; const ac = this.ac = new A(), m = this.master = ac.createGain(); m.gain.value = .5; m.connect(ac.destination);
    const n = ac.createBuffer(1, ac.sampleRate * 4, ac.sampleRate), d = n.getChannelData(0); let b = 0; for (let i = 0; i < d.length; i++) { b = b * .985 + (Math.random() * 2 - 1) * .015; d[i] = b * 6; } for (let i = 0; i < 4000; i++) d[i] *= i / 4000;
    const w = this.white = ac.createBuffer(1, ac.sampleRate * 2, ac.sampleRate), wd = w.getChannelData(0); for (let i = 0; i < wd.length; i++) wd[i] = Math.random() * 2 - 1;
    const loop = (buf, type, f, q, vol) => { const s = ac.createBufferSource(); s.buffer = buf; s.loop = true; const F = ac.createBiquadFilter(); F.type = type; F.frequency.value = f; F.Q.value = q; const g = ac.createGain(); g.gain.value = vol; s.connect(F).connect(g).connect(m); s.start(); return { F, g }; };
    loop(n, 'lowpass', 260, .7, .11);
    // engine: firing order fundamental plus two harmonics through a cabin low-pass
    const eg = ac.createGain(), ef = ac.createBiquadFilter(); eg.gain.value = 0; ef.type = 'lowpass'; ef.frequency.value = 220; this.eng = { eg, ef, o: [[1, 'triangle', .55], [.5, 'sine', .5], [2, 'sawtooth', .10]].map(([k, type, v]) => { const o = ac.createOscillator(), g = ac.createGain(); o.type = type; g.gain.value = v; o.connect(g).connect(ef); o.start(); return [o, k]; }) }; ef.connect(eg).connect(m);
    this.roll = loop(n, 'bandpass', 380, .8, 0); this.sq = loop(w, 'bandpass', 1500, 9, 0);
  }
  burst(f, q, len, vol, at = 0, type = 'bandpass') { const ac = this.ac, t = ac.currentTime + at, s = ac.createBufferSource(), F = ac.createBiquadFilter(), g = ac.createGain(); s.buffer = this.white; F.type = type; F.frequency.value = f; F.Q.value = q; g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(.0004, t + len); s.connect(F).connect(g).connect(this.master); s.start(t, Math.random()); s.stop(t + len); }
  step(v) { if (!this.live) return; for (const [dt, vol] of [[0, 1], [.11, .22], [.21, .09]]) this.burst(420 + Math.random() * 260 - dt * 700, .9, .07, .22 * vol * Math.min(1.3, v / 1.7), dt); }
  click() { if (this.live) { this.burst(1500, 2, .035, .3); this.burst(500, 2, .05, .3, .045); } }
  crash(v) { if (!this.live) return; const k = Math.min(1, .35 + v * .5); this.burst(120, .8, .35, 1.4 * k, 0, 'lowpass'); this.burst(900, 1.2, .22, .5 * k, .01); this.burst(2600, 3, .3, .12 * k, .03); }
  /** parking sensor: the closer, the faster; one steady tone under 30 cm */
  pdc(d, dt) { if (!this.live || d > 1.2) { this.beepT = 0; return; } this.beepT -= dt; if (this.beepT > 0) return; const solid = d < .3, len = solid ? .14 : .07; this.beepT = solid ? .12 : .10 + (d - .3) * .62; const ac = this.ac, t = ac.currentTime, o = ac.createOscillator(), g = ac.createGain(); o.type = 'square'; o.frequency.value = 1850; g.gain.setValueAtTime(.045, t); g.gain.setValueAtTime(.045, t + len - .01); g.gain.linearRampToValueAtTime(0, t + len); o.connect(g).connect(this.master); o.start(t); o.stop(t + len); }
  engine(rpm, thr, inside, steerRate, v) {
    if (!this.live) return; const t = this.ac.currentTime, set = (p, x) => p.setTargetAtTime(x, t, .05), E = this.eng; for (const [o, k] of E.o) set(o.frequency, rpm / 30 * k); set(E.ef.frequency, (inside ? 170 : 420) + thr * 420 + rpm * .03); set(E.eg.gain, (inside ? .10 : .17) + thr * .10);
    set(this.roll.g.gain, Math.min(.35, v * .075)); set(this.roll.F.frequency, 240 + v * 90); set(this.sq.g.gain, v < 2.5 ? Math.min(.05, Math.max(0, steerRate - 1) * .012) * (v < .1 ? .8 : .35) : 0);   // front tyres scrub on the painted floor
  }
  quiet() { if (this.ac) for (const g of [this.eng.eg, this.roll.g, this.sq.g]) g.gain.setTargetAtTime(0, this.ac.currentTime, .1); }
}
