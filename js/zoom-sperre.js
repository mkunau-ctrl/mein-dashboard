// Kein Zoomen am Handy: die Seite bleibt starr. Das Viewport-Meta (user-scalable=no) reicht auf iOS nicht, Safari ignoriert es
// für Zwei-Finger-Zoom. Deshalb zusätzlich die Zoom-Gesten abfangen. Doppeltipp-Zoom verhindert `touch-action: manipulation` in app.css.
export function sperreZoom(doc = document) {
  const stoppen = (e) => { if (e.cancelable) e.preventDefault(); };
  for (const art of ['gesturestart', 'gesturechange', 'gestureend']) doc.addEventListener(art, stoppen, { passive: false });
  doc.addEventListener('touchmove', (e) => { if (e.touches && e.touches.length > 1) stoppen(e); }, { passive: false });
}
