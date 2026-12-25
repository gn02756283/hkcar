import * as THREE from './vendor/three.module.js';
import { loadWorld } from './world.js';
import { Walker, clamp } from './controls.js';

const $ = id => document.getElementById(id), qs = new URLSearchParams(location.search);
const touch = matchMedia('(pointer:coarse)').matches, standalone = matchMedia('(display-mode:standalone),(display-mode:fullscreen)').matches || navigator.standalone;
document.body.classList.toggle('touch', touch);

const canvas = $('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', stencil: false });
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1; renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = false; renderer.info.autoReset = true;
const FOV = 60, camera = new THREE.PerspectiveCamera(FOV, 2, .06, 90);

// ---- resolution: start sharp, back off only if the phone cannot hold the frame rate
const DPR = Math.min(devicePixelRatio || 1, 2); let scale = qs.has('dpr') ? +qs.get('dpr') : DPR, lastW = 0, lastH = 0, lastS = 0;
function size() {
  const w = innerWidth, h = innerHeight; if (w === lastW && h === lastH && scale === lastS) return; lastW = w; lastH = h; lastS = scale;
  renderer.setPixelRatio(scale); renderer.setSize(w, h, false); camera.aspect = w / h; if (!photo) camera.fov = FOV; camera.updateProjectionMatrix();
}
let photo = null, walker, data, scene, running = false;

const store = { get: (k, d) => { try { return JSON.parse(localStorage.getItem('cp_' + k)) ?? d; } catch { return d; } }, set: (k, v) => { try { localStorage.setItem('cp_' + k, JSON.stringify(v)); } catch { } } };

// ---- sound: quiet ventilation hum and footsteps, synthesised
let ac, master;
function audio() {
  if (ac || !store.get('snd', true)) { ac?.resume(); return; }
  const A = window.AudioContext || window.webkitAudioContext; if (!A) return; ac = new A(); master = ac.createGain(); master.gain.value = .5; master.connect(ac.destination);
  const n = ac.createBuffer(1, ac.sampleRate * 4, ac.sampleRate), d = n.getChannelData(0); let b = 0; for (let i = 0; i < d.length; i++) { b = b * .985 + (Math.random() * 2 - 1) * .015; d[i] = b * 6; }
  for (let i = 0; i < 4000; i++) d[i] = d[i] * i / 4000 + d[d.length - 4000 + i] * (1 - i / 4000) * 0;
  const s = ac.createBufferSource(); s.buffer = n; s.loop = true; const f = ac.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = 260; const g = ac.createGain(); g.gain.value = .11; s.connect(f).connect(g).connect(master); s.start();
  const o = ac.createOscillator(), og = ac.createGain(); o.frequency.value = 100; og.gain.value = .0035; o.connect(og).connect(master); o.start();
}
function step(v) {
  if (!ac || ac.state !== 'running' || !store.get('snd', true)) return; const t = ac.currentTime;
  for (const [dt, vol] of [[0, 1], [.11, .22], [.21, .09]]) { // dry step + two garage echoes
    const b = ac.createBuffer(1, ac.sampleRate * .09, ac.sampleRate), d = b.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.exp(-i / d.length * 7);
    const s = ac.createBufferSource(); s.buffer = b; const f = ac.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = 420 + Math.random() * 260 - dt * 700; f.Q.value = .9; const g = ac.createGain(); g.gain.value = .20 * vol * Math.min(1.3, v / 1.7); s.connect(f).connect(g).connect(master); s.start(t + dt);
  }
}

// ---- full screen (Android / desktop) or home-screen app (iPhone)
const root = document.documentElement, reqFS = root.requestFullscreen || root.webkitRequestFullscreen, inFS = () => document.fullscreenElement || document.webkitFullscreenElement;
async function goFull(on = !inFS()) {
  if (!reqFS) { if (!standalone) $('ios').classList.add('show'); return; }
  try {
    if (on) { await reqFS.call(root, { navigationUI: 'hide' }); await screen.orientation?.lock?.('landscape').catch(() => { }); }
    else (document.exitFullscreen || document.webkitExitFullscreen).call(document);
  } catch { if (!standalone && /iP(hone|od)/.test(navigator.userAgent)) $('ios').classList.add('show'); }
}
const fsState = () => { $('fs').classList.toggle('on', !!inFS()); setTimeout(size, 60); };
document.addEventListener('fullscreenchange', fsState); document.addEventListener('webkitfullscreenchange', fsState);
let wake; const keepAwake = async () => { try { wake = await navigator.wakeLock?.request('screen'); } catch { } };
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') { if (running) keepAwake(); ac?.resume(); last = 0; } else ac?.suspend(); });

// ---- UI
const PHOTOS = [['IMG_6313', '通道'], ['IMG_6312', '通道遠處'], ['IMG_6314', '69 號望向車位'], ['named_2', '我的車位 68'], ['named_1', '右邊的車'], ['IMG_6317', '通道盡頭']];
function photoView(k) {
  const [x, z, h, yaw, pitch] = data.cams[k]; walker.place(x, z, -yaw - Math.PI / 2, pitch); photo = { x, z, h }; walker.x = x; walker.z = z; camera.fov = 56.8; camera.updateProjectionMatrix(); closeMenu();
}
const closeMenu = () => $('menu').classList.remove('show');
function toast(t) { const e = $('toast'); e.textContent = t; e.classList.add('show'); clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove('show'), 1800); }
function ui() {
  $('fs').onclick = () => goFull(); $('gear').onclick = () => $('menu').classList.toggle('show'); $('menuX').onclick = closeMenu; $('iosX').onclick = () => $('ios').classList.remove('show');
  $('home').onclick = () => { photo = null; camera.fov = FOV; camera.updateProjectionMatrix(); walker.place(1.25, 3.4, 0, -.12); toast('68 號車位'); };
  $('eye').onclick = () => { const sit = walker.eyeT > 1.4; walker.eyeT = sit ? 1.18 : 1.62; $('eye').classList.toggle('on', sit); toast(sit ? '坐姿視線（約 1.18 米，接近駕駛座）' : '站立視線（1.62 米）'); };
  const pv = $('views'); PHOTOS.forEach(([k, n]) => { if (!data.cams?.[k]) return; const b = document.createElement('button'); b.textContent = n; b.onclick = () => photoView(k); pv.append(b); });
  const sens = $('sens'); sens.value = store.get('sens', 1); walker.sens = +sens.value; sens.oninput = () => { walker.sens = +sens.value; store.set('sens', +sens.value); };
  const ex = $('exp'); ex.value = store.get('exp', 1); const setE = () => renderer.toneMappingExposure = BASE_EXP * +ex.value; ex.oninput = () => { setE(); store.set('exp', +ex.value); }; setE();
  const sd = $('snd'); sd.checked = store.get('snd', true); sd.onchange = () => { store.set('snd', sd.checked); if (sd.checked) audio(); if (master) master.gain.value = sd.checked ? .5 : 0; };
  addEventListener('contextmenu', e => e.preventDefault()); document.addEventListener('gesturestart', e => e.preventDefault()); document.addEventListener('touchmove', e => { if (!e.target.closest('.panel')) e.preventDefault(); }, { passive: false });
}
const BASE_EXP = +(qs.get('exp') || 3.85);

// ---- loop
let last = 0, slow = 0, fast = 0, fN = 0, fT = 0;
function frame(t) {
  requestAnimationFrame(frame); if (!running) return; size();
  const raw = last ? (t - last) / 1000 : .016; last = t; const dt = Math.min(raw, .05);
  walker.update(dt);
  if (photo) { if (Math.hypot(walker.x - photo.x, walker.z - photo.z) > .05 || Math.hypot(walker.vx, walker.vz) > .2) { photo = null; camera.fov = FOV; camera.updateProjectionMatrix(); } else camera.position.y = photo.h; }
  renderer.render(scene, camera);
  if (raw < .2 && !qs.has('dpr')) { // adaptive resolution
    fN++; fT += raw; if (fN >= 45) { const f = fN / fT; fN = fT = 0; if (f < 48) { fast = 0; if (++slow >= 2 && scale > 1) { scale = Math.max(1, scale - .2); slow = 0; } } else { slow = 0; if (f > 57 && ++fast >= 10 && scale < DPR) { scale = Math.min(DPR, scale + .1); fast = 0; } } if (qs.has('fps')) $('toast').textContent = f.toFixed(0) + ' fps @' + scale.toFixed(1) + ' ' + renderer.info.render.calls + ' calls ' + (renderer.info.render.triangles / 1000 | 0) + 'k', $('toast').classList.add('show'); }
  }
}

async function boot() {
  try {
    size(); const w = await loadWorld(renderer, p => { $('bar').style.width = (p * 100).toFixed(0) + '%'; }); scene = w.scene; data = w.data;
    walker = new Walker(camera, canvas, data.colliders, data.bounds); walker.onStep = step; ui();
    walker.update(0.001); renderer.compile(scene, camera); renderer.render(scene, camera);
    $('load').classList.add('ready'); $('start').disabled = false; $('start').textContent = '開始';
    $('start').onclick = () => { $('load').classList.add('gone'); running = true; document.body.classList.add('play'); audio(); keepAwake(); if (touch && !standalone && reqFS) goFull(true); };
    requestAnimationFrame(frame); window.__cp = { THREE, renderer, scene, camera, walker, data, photoView, get running() { return running; }, set running(v) { running = v; } };
  } catch (e) { console.error(e); $('start').textContent = '載入失敗，請重新整理'; $('err').textContent = String(e.message || e); }
}
canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); running = false; $('load').classList.remove('gone'); $('start').textContent = '重新載入'; $('start').disabled = false; $('start').onclick = () => location.reload(); });
addEventListener('resize', size); addEventListener('orientationchange', () => setTimeout(size, 250)); boot();
