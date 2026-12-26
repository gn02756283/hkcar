import * as THREE from './vendor/three.module.js';
import { loadWorld } from './world.js';
import { Walker } from './controls.js';
import { Drive } from './drive.js';
import { Sfx } from './sfx.js';
import { multiTap } from './tap.js';

const $ = id => document.getElementById(id), qs = new URLSearchParams(location.search);
const touch = matchMedia('(pointer:coarse)').matches, standalone = matchMedia('(display-mode:standalone),(display-mode:fullscreen)').matches || navigator.standalone;
document.body.classList.toggle('touch', touch);

multiTap();
const canvas = $('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', stencil: false });
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1; renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = false; renderer.info.autoReset = true;
const FOV = 60, camera = new THREE.PerspectiveCamera(FOV, 2, .06, 90);

// ---- resolution: start sharp, back off only if the phone cannot hold the frame rate
const DPR = Math.min(devicePixelRatio || 1, 2); let scale = qs.has('dpr') ? +qs.get('dpr') : DPR, lastW = 0, lastH = 0, lastS = 0;
function size() {
  const w = innerWidth, h = innerHeight; if (w === lastW && h === lastH && scale === lastS) return; lastW = w; lastH = h; lastS = scale;
  renderer.setPixelRatio(scale); renderer.setSize(w, h, false); camera.aspect = w / h; if (!photo && !drive?.on) camera.fov = FOV; camera.updateProjectionMatrix(); if (drive) { drive.inset = parseFloat(getComputedStyle($('safe')).paddingLeft) || 0; }
}
let photo = null, walker, data, scene, drive, running = false;

const store = { get: (k, d) => { try { return JSON.parse(localStorage.getItem('cp_' + k)) ?? d; } catch { return d; } }, set: (k, v) => { try { localStorage.setItem('cp_' + k, JSON.stringify(v)); } catch { } } };

const sfx = new Sfx(store);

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
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') { if (running) keepAwake(); sfx.ac?.resume(); last = 0; } else sfx.ac?.suspend(); });

// ---- UI
const PHOTOS = [['IMG_6313', '通道'], ['IMG_6312', '通道遠處'], ['IMG_6314', '69 號望向車位'], ['named_2', '我的車位 68'], ['named_1', '右邊的車'], ['IMG_6317', '通道盡頭']];
function photoView(k) {
  const [x, z, h, yaw, pitch] = data.cams[k]; walker.place(x, z, -yaw - Math.PI / 2, pitch); photo = { x, z, h }; walker.x = x; walker.z = z; camera.fov = 56.8; camera.updateProjectionMatrix(); closeMenu();
}
const closeMenu = () => $('menu').classList.remove('show');
function toast(t) { const e = $('toast'); e.textContent = t; e.classList.add('show'); clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove('show'), 1800); }
function ui() {
  $('fs').onclick = () => goFull(); $('gear').onclick = () => $('menu').classList.toggle('show'); $('menuX').onclick = closeMenu; $('iosX').onclick = () => $('ios').classList.remove('show');
  $('home').onclick = () => { photo = null; camera.fov = FOV; camera.updateProjectionMatrix(); walker.place(1.17, 3.2, 0, -.12); toast('68 號車位'); };
  $('eye').onclick = () => { const sit = walker.eyeT > 1.4; walker.eyeT = sit ? 1.18 : 1.62; $('eye').classList.toggle('on', sit); toast(sit ? '坐姿視線（約 1.18 米，接近駕駛座）' : '站立視線（1.62 米）'); };
  const pv = $('views'); PHOTOS.forEach(([k, n]) => { if (!data.cams?.[k]) return; const b = document.createElement('button'); b.textContent = n; b.onclick = () => photoView(k); pv.append(b); });
  const sens = $('sens'); sens.value = store.get('sens', 1); walker.sens = +sens.value; sens.oninput = () => { walker.sens = +sens.value; store.set('sens', +sens.value); };
  const ex = $('exp'); ex.value = store.get('exp', 1); const setE = () => renderer.toneMappingExposure = BASE_EXP * +ex.value; ex.oninput = () => { setE(); store.set('exp', +ex.value); }; setE();
  const sd = $('snd'); sd.checked = store.get('snd', true); sd.onchange = () => { store.set('snd', sd.checked); if (sd.checked) sfx.start(); sfx.mute(!sd.checked); };
  for (const [id, k] of [['oPip', 'pip'], ['oSelf', 'selfC'], ['oCam', 'rcam'], ['oPdc', 'pdc'], ['oLight', 'lights']]) { const e = $(id); e.checked = drive[k]; e.onchange = () => { drive[k] = e.checked; store.set(k, e.checked); }; }
  const op = $('oPress'); op.checked = drive.press; op.onchange = () => { drive.press = drive.sb.press = op.checked; store.set('press', op.checked); };
  const so = $('oSteer'), sv = () => { $('oSteerV').textContent = Math.round(drive.sSteer * 100) + '%'; }; so.value = drive.sSteer; sv(); so.oninput = () => { drive.sSteer = +so.value; drive.sb.sens = drive.sSteer; store.set('sBtn', drive.sSteer); sv(); };
  const hs = $('oSeat'); hs.checked = store.get('hintSeat', false); hs.onchange = () => store.set('hintSeat', hs.checked);
  $('walkB').onclick = $('driveB').onclick = () => mode(!drive.on); $('mAgain').onclick = () => { closeMenu(); drive.reset(); }; $('mDemo').onclick = () => { closeMenu(); drive.demo(); };
  addEventListener('contextmenu', e => e.preventDefault()); document.addEventListener('gesturestart', e => e.preventDefault()); document.addEventListener('touchmove', e => { if (!e.target.closest('.panel')) e.preventDefault(); }, { passive: false });
}
const BASE_EXP = +(qs.get('exp') || 3.85);

// ---- walking <-> driving
function mode(on) {
  closeMenu(); photo = null; if (!on && Math.abs(drive.car.v) > .05) { toast('先停車再落車'); return; }
  if (!on) { // step out beside the driver's door, or wherever there is room
    drive.takeOver(); drive.car.v = 0; drive.car.gear = 'P'; drive.C.setGear('P'); const h = drive.car.h, [x, z] = drive.car.centre, s = Math.sin(h), c = Math.cos(h), at = (l, f) => [x + l * c + f * s, z - l * s + f * c];
    const spot = [[-1.35, .2], [1.35, .2], [0, 2.6], [0, -2.6]].map(q => at(...q)).find(([a, b]) => !data.colliders.some(k => { const dx = a - k.x, dz = b - k.z, S = Math.sin(k.a), C = Math.cos(k.a); return Math.hypot(Math.max(0, Math.abs(dx * C - dz * S) - k.hx), Math.max(0, Math.abs(dx * S + dz * C) - k.hz)) < .3; })) || at(0, 2.6);
    walker.col = [...data.colliders, drive.obb]; walker.eyeT = 1.62; walker.place(...spot, h + Math.PI, -.08); camera.fov = FOV; sfx.quiet();
  }
  walker.enabled = !on; walker.keys.clear(); walker.move = walker.look = null; walker.jx = walker.jy = 0; $('joy').classList.remove('on'); drive.enter(on); camera.near = .04; camera.updateProjectionMatrix();
}

// ---- loop
let last = 0, slow = 0, fast = 0, fN = 0, fT = 0;
function frame(t) {
  requestAnimationFrame(frame); if (!running) return; size();
  const raw = last ? (t - last) / 1000 : .016; last = t; const dt = Math.min(raw, .05);
  if (drive.on) { drive.update(dt); drive.render(); } else {
  walker.update(dt);
  if (photo) { if (Math.hypot(walker.x - photo.x, walker.z - photo.z) > .05 || Math.hypot(walker.vx, walker.vz) > .2) { photo = null; camera.fov = FOV; camera.updateProjectionMatrix(); } else camera.position.y = photo.h; }
  renderer.render(scene, camera); }
  if (raw < .2 && !qs.has('dpr')) { // adaptive resolution
    fN++; fT += raw; if (fN >= 45) { const f = fN / fT; fN = fT = 0; if (f < 48) { fast = 0; if (++slow >= 2 && scale > 1) { scale = Math.max(1, scale - .2); slow = 0; } else if (slow >= 4 && scale <= 1) drive.every = 2; } else { slow = 0; if (f > 57 && ++fast >= 10 && scale < DPR) { scale = Math.min(DPR, scale + .1); fast = 0; } } if (qs.has('fps')) $('toast').textContent = f.toFixed(0) + ' fps @' + scale.toFixed(1) + ' ' + renderer.info.render.calls + ' calls ' + (renderer.info.render.triangles / 1000 | 0) + 'k', $('toast').classList.add('show'); }
  }
}

async function boot() {
  try {
    size(); const w = await loadWorld(renderer, p => { $('bar').style.width = (p * 100).toFixed(0) + '%'; }); scene = w.scene; data = w.data;
    walker = new Walker(camera, canvas, data.colliders, data.bounds); walker.onStep = v => sfx.step(v); drive = new Drive({ renderer, world: w, camera, store, sfx, toast }); ui(); size(); mode(true); drive.update(.001); drive.render();
       $('load').classList.add('ready'); $('start').disabled = false; $('start').textContent = '開始泊車'; $('startW').hidden = false;
    const go = on => { if (!on) mode(false); $('load').classList.add('gone'); running = true; document.body.classList.add('play'); sfx.start(); keepAwake(); if (touch && !standalone && reqFS) goFull(true); };
    $('start').onclick = () => go(true); $('startW').onclick = () => go(false);
    requestAnimationFrame(frame); window.__cp = { THREE, renderer, scene, camera, walker, data, photoView, drive, mode, sfx, get running() { return running; }, set running(v) { running = v; } };
  } catch (e) { console.error(e); $('start').textContent = '載入失敗，請重新整理'; $('err').textContent = String(e.message || e); }
}
canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); running = false; $('load').classList.remove('gone'); $('start').textContent = '重新載入'; $('start').disabled = false; $('start').onclick = () => location.reload(); });
addEventListener('resize', size); addEventListener('orientationchange', () => setTimeout(size, 250)); boot();
