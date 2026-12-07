// Reine Logik für den Kunden-Export ins Obsidian-Vault (kein Netz, kein Dateizugriff).
export const BLOCK_START = '<!-- dashboard:start -->';
export const BLOCK_ENDE = '<!-- dashboard:ende -->';

// Dateiname ohne Endung, ohne Zeichen, die Windows oder Obsidian nicht mögen.
export function kundenDateiName(firma) {
  const n = String(firma ?? '').replace(/[\\/:*?"<>|#^[\]]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80);
  return n || 'Unbenannt';
}

const tag = (iso) => String(iso ?? '').slice(0, 10);
const zeile = (label, wert) => (wert ? `- **${label}:** ${String(wert).replace(/\n+/g, ' ')}` : null);

export function baueKundenBlock(f, anrufe = []) {
  const kopf = [
    zeile('Ort', f.ort), zeile('Branche', f.branche), zeile('Chef', f.chef), zeile('Telefon', f.telefon),
    zeile('Website', f.website), zeile('Status', f.status), zeile('Nächster Schritt', f.naechster_schritt),
    zeile('Wiedervorlage', f.wiedervorlage), zeile('Problem', f.problem), zeile('Lösung', f.loesung),
  ].filter(Boolean);
  const sortiert = [...anrufe].sort((a, b) => String(b.erstellt_am).localeCompare(String(a.erstellt_am)));
  const verlauf = sortiert.length
    ? sortiert.map((a) => `- ${tag(a.erstellt_am)} · ${a.ergebnis ?? '?'}${a.mit_wem ? ` (${a.mit_wem})` : ''}${a.notiz ? `: ${String(a.notiz).replace(/\n+/g, ' ')}` : ''}`)
    : ['- noch kein Anruf'];
  return [BLOCK_START, '## Steckbrief (automatisch aus dem Dashboard)', ...kopf, '', '## Anrufverlauf', ...verlauf, BLOCK_ENDE].join('\n') + '\n';
}

export function mischeKundenNotiz(bestehend, block, f) {
  if (bestehend == null) {
    return `---\ntyp: kunde\nfirma: "${String(f.firma ?? '').replace(/"/g, "'")}"\ntags: [kunde]\n---\n# ${f.firma ?? 'Unbenannt'}\n\n${block}\n## Meine Notizen\n`;
  }
  const a = bestehend.indexOf(BLOCK_START);
  const e = bestehend.indexOf(BLOCK_ENDE);
  if (a === -1 || e === -1 || e < a) return `${bestehend.replace(/\s*$/, '\n\n')}${block}`;
  const ende = e + BLOCK_ENDE.length;
  const rest = bestehend.slice(ende).replace(/^\n/, '');
  return `${bestehend.slice(0, a)}${block.trimEnd()}\n${rest}`;
}

export function gespraechDateiName(anruf, f) {
  return `${tag(anruf.erstellt_am)} ${kundenDateiName(f.firma)}.md`;
}

export function baueGespraechNotiz(anruf, f) {
  const k = kundenDateiName(f.firma);
  return [
    '---', 'typ: gespraech', `firma: "${String(f.firma ?? '').replace(/"/g, "'")}"`, `datum: ${tag(anruf.erstellt_am)}`, 'tags: [gespraech]', '---',
    `# Gespräch ${tag(anruf.erstellt_am)} · ${f.firma ?? ''}`, '', `Firma: [[Akquise/Firmen/${k}]]`, '',
    zeile('Ergebnis', anruf.ergebnis), zeile('Gesprächspartner', anruf.mit_wem), zeile('Notiz', anruf.notiz),
    zeile('Nächster Schritt', anruf.naechster_schritt), zeile('Wiedervorlage', anruf.wiedervorlage),
  ].filter((x) => x !== null).join('\n') + '\n';
}
