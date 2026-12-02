// Reine Logik des Akquise-Bereichs (ohne DOM und ohne Netz), getestet in test/akquise-logik.test.js.
// Firmen und Texte liegen in Supabase (akquise_firmen, akquise_anrufe, akquise_texte), nicht im Repo.

export const STATUS = {
  offen: 'Noch nicht angerufen',
  nicht_erreicht: 'Nicht erreicht',
  rueckruf: 'Rückruf vereinbart',
  gespraech: 'Gespräch geführt',
  termin: 'Termin vereinbart',
  kein_interesse: 'Kein Interesse',
  gesperrt: 'Nicht mehr anrufen',
  kunde: 'Kunde',
};

export const ERGEBNISSE = [
  { id: 'nicht_erreicht', label: 'Nicht erreicht' },
  { id: 'mailbox', label: 'Mailbox' },
  { id: 'vorzimmer', label: 'Nur Vorzimmer' },
  { id: 'rueckruf', label: 'Rückruf vereinbart' },
  { id: 'gespraech', label: 'Gespräch geführt' },
  { id: 'termin', label: 'Termin vereinbart' },
  { id: 'kein_interesse', label: 'Kein Interesse' },
  { id: 'gesperrt', label: 'Nicht mehr anrufen' },
];

export const MIT_WEM = [
  { id: 'chef', label: 'Chef' },
  { id: 'vorzimmer', label: 'Vorzimmer' },
  { id: 'mitarbeiter', label: 'Mitarbeiter' },
  { id: 'niemand', label: 'Niemand' },
];

export const ZIEL_ANRUFE = 100;

const IN_ARBEIT = new Set(['offen', 'nicht_erreicht', 'rueckruf']);
const NIE_WIEDER = new Set(['gesperrt', 'termin', 'kunde']);

export function ergebnisLabel(id) {
  return ERGEBNISSE.find((e) => e.id === id)?.label ?? id;
}

export function mitWemLabel(id) {
  return MIT_WEM.find((e) => e.id === id)?.label ?? '';
}

// ---------- Datum ----------
export function heuteIso(jetzt = new Date()) {
  const d = new Date(jetzt.getTime() - jetzt.getTimezoneOffset() * 60_000);
  return d.toISOString().slice(0, 10);
}

export function plusTage(iso, tage) {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + tage);
  return d.toISOString().slice(0, 10);
}

// Samstag/Sonntag auf den folgenden Montag schieben (Firmen ruft man werktags an).
export function werktag(iso) {
  const tag = new Date(`${iso}T12:00:00Z`).getUTCDay();
  if (tag === 6) return plusTage(iso, 2);
  if (tag === 0) return plusTage(iso, 1);
  return iso;
}

export function datumKurz(iso) {
  if (!iso) return '';
  const d = new Date(`${String(iso).slice(0, 10)}T12:00:00Z`);
  return d.toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', timeZone: 'UTC' });
}

export function zeitpunktText(isoZeit, jetzt = new Date()) {
  if (!isoZeit) return '';
  const d = new Date(isoZeit);
  const uhr = d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
  const tag = heuteIso(d);
  const heute = heuteIso(jetzt);
  if (tag === heute) return `heute ${uhr}`;
  if (tag === plusTage(heute, -1)) return `gestern ${uhr}`;
  return `${datumKurz(tag)} ${uhr}`;
}

// ---------- Wer ist jetzt dran? ----------
export function istFaellig(firma, heute) {
  if (NIE_WIEDER.has(firma.status)) return false;
  if (IN_ARBEIT.has(firma.status)) return !firma.wiedervorlage || firma.wiedervorlage <= heute;
  // Gespräch ohne Termin oder "kein Interesse": nur wieder dran, wenn eine Wiedervorlage gesetzt ist.
  return Boolean(firma.wiedervorlage) && firma.wiedervorlage <= heute;
}

function vorrang(firma) {
  if (firma.status === 'rueckruf') return 0;
  if (firma.status === 'offen') return 1;
  return 2;
}

export function anrufListe(firmen, heute) {
  return firmen
    .filter((f) => istFaellig(f, heute))
    .sort((a, b) => vorrang(a) - vorrang(b)
      || String(a.wiedervorlage || '').localeCompare(String(b.wiedervorlage || ''))
      || (a.rang ?? 999) - (b.rang ?? 999));
}

// Zum Warmwerden die letzten noch offenen Plätze der Liste (die schwächsten Firmen), damit die besten
// nicht für die ersten, holprigen Anrufe draufgehen. Erst ab fünf offenen Firmen sinnvoll.
export function aufwaermPlaetze(firmen, anzahl = 3) {
  const raenge = firmen
    .filter((f) => f.status === 'offen' && f.rang != null && Number.isFinite(Number(f.rang)))
    .map((f) => Number(f.rang))
    .sort((a, b) => a - b);
  if (raenge.length < anzahl + 2) return null;
  const letzte = raenge.slice(-anzahl);
  return { von: letzte[0], bis: letzte[letzte.length - 1] };
}

export const FILTER = [
  { id: 'jetzt', label: 'Jetzt anrufen' },
  { id: 'spaeter', label: 'Später' },
  { id: 'termine', label: 'Termine' },
  { id: 'erledigt', label: 'Erledigt' },
  { id: 'alle', label: 'Alle' },
];

export function filtere(firmen, filter, heute) {
  if (filter === 'jetzt') return anrufListe(firmen, heute);
  const nachRang = (liste) => [...liste].sort((a, b) => (a.rang ?? 999) - (b.rang ?? 999));
  if (filter === 'spaeter') return nachRang(firmen.filter((f) => !istFaellig(f, heute) && (IN_ARBEIT.has(f.status) || ((f.status === 'gespraech' || f.status === 'kein_interesse') && f.wiedervorlage))));
  if (filter === 'termine') return nachRang(firmen.filter((f) => f.status === 'termin' || f.status === 'kunde'));
  if (filter === 'erledigt') return nachRang(firmen.filter((f) => !istFaellig(f, heute) && (f.status === 'gesperrt' || ((f.status === 'gespraech' || f.status === 'kein_interesse') && !f.wiedervorlage))));
  return nachRang(firmen);
}

export function zaehleFilter(firmen, heute) {
  return Object.fromEntries(FILTER.map((f) => [f.id, filtere(firmen, f.id, heute).length]));
}

// ---------- Ergebnis eintragen ----------
export function statusNachErgebnis(ergebnis, wiedervorlage) {
  switch (ergebnis) {
    case 'termin': return 'termin';
    case 'kein_interesse': return 'kein_interesse';
    case 'gesperrt': return 'gesperrt';
    case 'rueckruf': return 'rueckruf';
    case 'gespraech': return wiedervorlage ? 'rueckruf' : 'gespraech';
    default: return 'nicht_erreicht';
  }
}

// Vorschlag für die Wiedervorlage (Mark kann ihn im Formular ändern).
export function vorschlagWiedervorlage(ergebnis, versucheNachher, heute) {
  switch (ergebnis) {
    case 'nicht_erreicht':
    case 'mailbox':
      return werktag(plusTage(heute, versucheNachher >= 3 ? 28 : 2));
    case 'vorzimmer':
    case 'rueckruf':
      return werktag(plusTage(heute, 1));
    case 'gespraech':
      return werktag(plusTage(heute, 14));
    case 'kein_interesse':
      return werktag(plusTage(heute, 182));
    default:
      return '';
  }
}

export function vorschlagMitWem(ergebnis) {
  if (ergebnis === 'mailbox' || ergebnis === 'nicht_erreicht') return 'niemand';
  if (ergebnis === 'vorzimmer') return 'vorzimmer';
  if (ergebnis === 'gespraech' || ergebnis === 'termin' || ergebnis === 'kein_interesse') return 'chef';
  return '';
}

export function aenderungNachAnruf(firma, eingabe, jetztIso) {
  const empfang = (eingabe.empfang_name ?? '').trim() || firma.empfang_name || null;
  return {
    status: statusNachErgebnis(eingabe.ergebnis, eingabe.wiedervorlage),
    versuche: (firma.versuche || 0) + 1,
    letzter_kontakt: jetztIso,
    wiedervorlage: eingabe.wiedervorlage || null,
    naechster_schritt: (eingabe.naechster_schritt || '').trim() || null,
    empfang_name: empfang,
    aktualisiert_am: jetztIso,
  };
}

// ---------- Kennzahlen ("1 von 100") ----------
export function kennzahlen(anrufe, heute) {
  return {
    anrufe: anrufe.length,
    heute: anrufe.filter((a) => heuteIso(new Date(a.erstellt_am)) === heute).length,
    chef: anrufe.filter((a) => a.mit_wem === 'chef').length,
    termine: anrufe.filter((a) => a.ergebnis === 'termin').length,
    ziel: ZIEL_ANRUFE,
    fortschritt: Math.min(100, Math.round((anrufe.length / ZIEL_ANRUFE) * 100)),
  };
}

export function statusText(firma, heute) {
  const teile = [STATUS[firma.status] ?? firma.status];
  if (firma.versuche) teile.push(`${firma.versuche} ${firma.versuche === 1 ? 'Versuch' : 'Versuche'}`);
  if (firma.wiedervorlage && firma.status !== 'termin') {
    teile.push(firma.wiedervorlage > heute ? `wieder ab ${datumKurz(firma.wiedervorlage)}` : `fällig seit ${datumKurz(firma.wiedervorlage)}`);
  }
  if (firma.status === 'termin' && firma.wiedervorlage) teile.push(`am ${datumKurz(firma.wiedervorlage)}`);
  return teile.join(' · ');
}

// ---------- Telefon, Anrede, Vorlagen ----------
export function telLink(nummer) {
  const ziffern = String(nummer || '').replace(/[^\d+]/g, '');
  if (!ziffern) return '';
  if (ziffern.startsWith('+')) return `tel:${ziffern}`;
  if (ziffern.startsWith('00')) return `tel:+${ziffern.slice(2)}`;
  if (ziffern.startsWith('0')) return `tel:+49${ziffern.slice(1)}`;
  return `tel:${ziffern}`;
}

export function alsDativ(anrede) {
  const a = String(anrede || '').trim();
  return a.startsWith('Herr ') ? `Herrn ${a.slice(5)}` : a;
}

export function fuelleVorlage(vorlage, firma) {
  const werte = {
    anrede: firma.anrede || 'den Chef',
    anrede_dativ: firma.anrede ? alsDativ(firma.anrede) : 'dem Chef',
    einstieg: firma.einstieg || '',
    firma: firma.firma || '',
    chef: firma.chef || '',
    fragen: fragenListe(firma.fragen).map((f) => `- ${f}`).join('\n'),
  };
  return String(vorlage || '').replace(/\{(anrede_dativ|anrede|einstieg|firma|chef|fragen)\}/g, (_, k) => werte[k]);
}

// Gesprächsmodus: der erste "## "-Abschnitt ist der Anruf (Mitte), alle weiteren kommen nach rechts.
export function teileGespraech(markdown) {
  const zeilen = String(markdown ?? '').split(/\r?\n/);
  const starts = zeilen.map((z, i) => (z.trim().startsWith('## ') ? i : -1)).filter((i) => i >= 0);
  if (!starts.length) return { mitte: zeilen.join('\n').trim(), rechts: '' };
  const ende = starts[1] ?? zeilen.length;
  return {
    mitte: zeilen.slice(starts[0], ende).join('\n').trim(),
    rechts: starts.length > 1 ? zeilen.slice(starts[1]).join('\n').trim() : '',
  };
}

// Wer ist nach dieser Firma dran? Gleiche Reihenfolge wie "Jetzt anrufen".
export function naechsteFaellige(firmen, aktuelleId, heute) {
  return anrufListe(firmen.filter((f) => f.id !== aktuelleId), heute)[0] || null;
}

export function fragenListe(text) {
  return String(text || '').split(/\r?\n/).map((z) => z.trim()).filter(Boolean);
}

export function kurz(text, max = 110) {
  const t = String(text || '').trim();
  return t.length <= max ? t : `${t.slice(0, max - 1).trimEnd()}…`;
}
