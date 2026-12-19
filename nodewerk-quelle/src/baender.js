// Drei Laufbänder: Mitte läuft nach links, oben und unten nach rechts.
// Scrollen macht sie schneller, mit der Maus hält die Zeile unter dem Zeiger an, das Werkzeug zoomt und wird erklärt.
// Echte Logos aus Simple Icons (frei, lokal gebündelt). Für Marken ohne freies Logo bleibt ein Buchstaben-Abzeichen.
import { siDatev, siGmail, siGooglecalendar, siZoom, siDropbox, siNextcloud, siGoogledrive, siWhatsapp, siIonos, siN8n, siZapier, siMake, siPostgresql, siIlovepdf } from 'simple-icons';
const REIHEN = [
  [['DATEV', 'Unterlagen vorbereiten und sauber für die Weiterverarbeitung in DATEV bereitstellen. Die Anbindung klären wir im Einzelfall.', siDatev], ['Lexware', 'Belege und Angaben vorbereiten, damit sie in Lexware weiterverarbeitet werden können.'], ['Outlook', 'Mandanten-Mails zuordnen, Antworten entwerfen und Termine aus Nachrichten vormerken.'], ['Microsoft 365', 'Word und Excel befüllen, Dokumente in SharePoint ablegen.'], ['Teams', 'Offene Aufgaben ans Team melden und Zuständigkeiten sichtbar machen.'], ['Telefon', 'Standardfragen beantworten und Rückrufe mit Anliegen notieren.'], ['Kalender', 'Termine mit Mandanten vorschlagen und eintragen.', siGooglecalendar], ['Gmail', 'Mails sortieren, etikettieren und Antwortentwürfe vorbereiten.', siGmail]],
  [['Dropbox', 'Eingereichte Unterlagen erkennen, benennen und im richtigen Mandantenordner ablegen.', siDropbox], ['Nextcloud', 'Dokumente in Ihrer eigenen Cloud sortieren und zuordnen.', siNextcloud], ['Google Drive', 'Dokumente lesen, benennen und im richtigen Ordner ablegen.', siGoogledrive], ['PDF', 'Angaben aus PDFs und Scans auslesen und prüfen.', siIlovepdf], ['Scanner', 'Gescannte Post erkennen und dem Mandanten zuordnen.'], ['Formulare', 'Fragebögen und Webformulare auf Vollständigkeit prüfen.'], ['WhatsApp', 'Fotografierte Belege von Mandanten entgegennehmen und vorsortieren.', siWhatsapp], ['Zoom', 'Besprechungstermine mit Link versenden und Notizen ablegen.', siZoom]],
  [['n8n', 'Abläufe zwischen Ihren Programmen verbinden und steuern.', siN8n], ['Zapier', 'Vorhandene Abläufe um einen Agenten erweitern, der mitdenkt.', siZapier], ['Make', 'Szenarien in Make mit KI-Schritten ergänzen.', siMake], ['Datenbanken', 'Daten zwischen Systemen übertragen und aktuell halten.', siPostgresql], ['Server in Europa', 'Betrieb auf europäischen Servern, pro Projekt schriftlich festgelegt.', siIonos], ['Protokoll', 'Jeder Schritt des Agenten wird nachvollziehbar festgehalten.'], ['Freigabe', 'Alles, was an Mandanten rausgeht, gibt Ihr Team frei.'], ['Eigene APIs', 'Anbindung an Ihre eigene Software über Schnittstellen.']],
];
const LOGO = (ic) => `<i class="logo" style="--c:#${ic.hex}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ic.path}"/></svg></i>`;

export function starteBaender(sec) {
  const reihen = [...sec.querySelectorAll('.band')];
  const info = document.getElementById('bandInfo');
  const farbe = (n) => { let h = 0; for (const c of n) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };
  const zustand = reihen.map((el, i) => {
    const spur = el.querySelector('.band-spur');
    const einmal = [...REIHEN[i], ...REIHEN[i]];
    const satz = () => einmal.map(([n, t, ic]) => `<button class="band-item" type="button" data-t="${n}" data-p="${t}">${ic ? LOGO(ic) : `<i style="--h:${farbe(n)}">${n[0]}</i>`}${n}</button>`).join('');
    spur.innerHTML = satz() + satz();
    return { el, spur, dir: +el.dataset.dir, x: -i * 180, v: 1, halt: false, W: 1 };
  });
  const messen = () => zustand.forEach((z) => { z.W = z.spur.scrollWidth / 2 || 1; });
  messen(); addEventListener('resize', messen, { passive: true });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(messen);

  let pin = 0;
  const zeige = (btn, z) => {
    z.halt = true;
    sec.querySelectorAll('.band-item.an').forEach((b) => b.classList.remove('an'));
    btn.classList.add('an');
    info.querySelector('b').textContent = btn.dataset.t;
    info.querySelector('span').textContent = btn.dataset.p;
    const r = btn.getBoundingClientRect(), s = sec.getBoundingClientRect();
    const w = Math.min(320, s.width - 24);
    info.style.width = w + 'px';
    info.style.left = Math.max(12, Math.min(s.width - w - 12, r.left - s.left + r.width / 2 - w / 2)) + 'px';
    info.style.top = (r.top - s.top - info.offsetHeight - 14) + 'px';
    info.classList.add('an');
  };
  const weg = () => { zustand.forEach((z) => { z.halt = false; }); sec.querySelectorAll('.band-item.an').forEach((b) => b.classList.remove('an')); info.classList.remove('an'); };
  zustand.forEach((z) => {
    z.el.addEventListener('mouseover', (e) => { const b = e.target.closest('.band-item'); if (b) { clearTimeout(pin); zeige(b, z); } });
    z.el.addEventListener('mouseleave', () => { clearTimeout(pin); weg(); });
    z.el.addEventListener('click', (e) => { const b = e.target.closest('.band-item'); if (b) { zeige(b, z); clearTimeout(pin); pin = setTimeout(weg, 5000); } });
    z.el.addEventListener('focusin', (e) => { const b = e.target.closest('.band-item'); if (b) zeige(b, z); });
    z.el.addEventListener('focusout', weg);
  });

  let sichtbar = false, last = 0, lastY = scrollY, vel = 0, boost = 0;
  let laeuft = false; // verhindert zwei gleichzeitige Schleifen, wenn der Abschnitt schnell raus und wieder rein scrollt
  new IntersectionObserver(([e]) => { sichtbar = e.isIntersecting; if (sichtbar && !laeuft) { laeuft = true; requestAnimationFrame(tick); } }, { rootMargin: '80px' }).observe(sec);
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  function tick(ms) {
    if (!sichtbar) { last = 0; laeuft = false; return; }
    requestAnimationFrame(tick);
    const dt = last ? Math.min((ms - last) / 1000, 0.1) : 0.016; last = ms;
    const dy = scrollY - lastY; lastY = scrollY;
    vel += (Math.abs(dy) / Math.max(dt, 0.001) - vel) * (1 - Math.exp(-dt * 8));
    boost = Math.min(520, vel * 0.22);
    for (const z of zustand) {
      z.v += ((z.halt ? 0 : 1) - z.v) * (1 - Math.exp(-dt * (z.halt ? 9 : 3)));
      const sp = reduce ? 0 : (48 + boost) * z.v;
      z.x += z.dir * sp * dt;
      z.x = ((z.x % z.W) + z.W) % z.W - z.W;
      z.spur.style.transform = `translate3d(${z.x.toFixed(1)}px,0,0)`;
    }
  }
}
