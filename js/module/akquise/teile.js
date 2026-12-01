// Kleine HTML-Bausteine, die Anrufliste und Home-Karte gemeinsam nutzen (nur Zahlen, nichts Ungeprüftes).
export const TEL_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/></svg>';

export function zahlenHtml(k) {
  const n = (wert) => Number(wert) || 0;
  return `
    <div class="akq-zahlen">
      <div><strong>${n(k.anrufe)}</strong><span>von ${n(k.ziel)} Anrufen</span></div>
      <div><strong>${n(k.heute)}</strong><span>heute</span></div>
      <div><strong>${n(k.chef)}</strong><span>Chef erreicht</span></div>
      <div><strong>${n(k.termine)}</strong><span>${n(k.termine) === 1 ? 'Termin' : 'Termine'}</span></div>
    </div>
    <div class="akq-fortschritt" role="progressbar" aria-label="Anrufe bis zum Ziel" aria-valuemin="0" aria-valuemax="${n(k.ziel)}" aria-valuenow="${n(k.anrufe)}"><span style="width:${n(k.fortschritt)}%"></span></div>`;
}
