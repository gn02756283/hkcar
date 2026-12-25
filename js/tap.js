// Phones only make a "click" for the first finger, and drop it when that finger slides a little.
// Here every finger is followed on its own, so buttons work while the other hand holds the brake or the wheel.
export function multiTap() {
  const T = new Map(), end = b => b.classList.remove('down');
  document.addEventListener('touchstart', e => { for (const t of e.changedTouches) { const b = t.target.closest?.('button'); if (b) { T.set(t.identifier, { b, x: t.clientX, y: t.clientY }); b.classList.add('down'); } } }, { passive: true, capture: true });
  document.addEventListener('touchend', e => {
    for (const t of e.changedTouches) {
      const q = T.get(t.identifier); if (!q) continue; T.delete(t.identifier); end(q.b); const { b } = q, r = b.getBoundingClientRect(), scroll = b.closest('.panel') && Math.hypot(t.clientX - q.x, t.clientY - q.y) > 12, m = 26;
      if (e.cancelable) e.preventDefault();           // no second, late click from the browser
      if (!scroll && !b.disabled && t.clientX > r.left - m && t.clientX < r.right + m && t.clientY > r.top - m && t.clientY < r.bottom + m) b.click();
    }
  }, { passive: false, capture: true });
  document.addEventListener('touchcancel', e => { for (const t of e.changedTouches) { const q = T.get(t.identifier); if (q) { end(q.b); T.delete(t.identifier); } } }, true);
}
