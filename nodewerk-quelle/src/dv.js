/* Dashboard-Bild: Ring um den Bereich, Erklaerung in der Leiste darunter */
const dv = document.getElementById('dv');
if (dv) {
  const zonen = [...dv.querySelectorAll('.dv-z')];
  const pop = dv.querySelector('#dvPop');
  const texte = [...pop.querySelectorAll('article')];
  // Handy: Erklärung steht direkt im jeweiligen Bereich (per CSS nur bis 820 px sichtbar)
  zonen.forEach((z, i) => { const a = texte[i]; if (!a) return; const p = document.createElement('p'); p.className = 'dv-erkl'; p.textContent = a.querySelector('p').textContent; z.querySelector('.dv-pill').before(p); });
  let fest = -1;
  const NS = 'http://www.w3.org/2000/svg';

  const ringBauen = (z) => {
    let svg = z.querySelector('.dv-ring');
    if (!svg) {
      svg = document.createElementNS(NS, 'svg'); svg.setAttribute('class', 'dv-ring'); svg.setAttribute('aria-hidden', 'true');
      for (let i = 0; i < 2; i++) { const p = document.createElementNS(NS, 'path'); p.setAttribute('pathLength', '100'); svg.appendChild(p); }
      z.appendChild(svg);
    }
    const w = z.clientWidth, h = z.clientHeight, m = 6, r = 18, x0 = m, y0 = m, x1 = w - m, y1 = h - m, cx = w / 2;
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    const [a, b] = svg.querySelectorAll('path');
    /* beide Hälften starten oben in der Mitte und laufen gegenläufig nach unten zusammen */
    a.setAttribute('d', `M${cx} ${y0}H${x1 - r}A${r} ${r} 0 0 1 ${x1} ${y0 + r}V${y1 - r}A${r} ${r} 0 0 1 ${x1 - r} ${y1}H${cx}`);
    b.setAttribute('d', `M${cx} ${y0}H${x0 + r}A${r} ${r} 0 0 0 ${x0} ${y0 + r}V${y1 - r}A${r} ${r} 0 0 0 ${x0 + r} ${y1}H${cx}`);
  };
  const alle = () => zonen.forEach(ringBauen);
  alle();
  new ResizeObserver(alle).observe(dv);

  const zeige = (i) => {
    texte.forEach((t, k) => t.classList.toggle('an', k === i));
    pop.classList.toggle('hat', i >= 0);
    zonen.forEach((z, k) => z.classList.toggle('an', k === i && fest === i));
  };
  zonen.forEach((z, i) => {
    z.addEventListener('mouseenter', () => { if (fest < 0) zeige(i); });
    z.addEventListener('mouseleave', () => { if (fest < 0) zeige(-1); });
    z.addEventListener('focus', () => { if (fest < 0) zeige(i); });
    z.addEventListener('blur', () => { if (fest < 0) zeige(-1); });
    z.addEventListener('click', () => {
      fest = fest === i ? -1 : i;
      zeige(fest);
    });
    z.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); z.click(); } });
  });
}
