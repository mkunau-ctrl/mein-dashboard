import { registriere } from '../../registry.js';
import { obsidianStatus, toolsAusManifesten } from './daten.js';
import manifestListe from '../../../pc-hub/manifeste/pc-hub-tools.json' with { type: 'json' };

function el(tag, klasse, text) {
  const node = document.createElement(tag);
  if (klasse) node.className = klasse;
  if (text != null) node.textContent = String(text);
  return node;
}

function knopf(text, aktion, klasse = 'knopf-neutral') {
  const button = el('button', klasse, text);
  button.type = 'button';
  button.addEventListener('click', aktion);
  return button;
}

function toolKarte(tool) {
  const karte = el('article', 'stat-karte ph-tool');
  const kopf = el('div', 'ph-tool-kopf');
  kopf.append(el('span', 'ph-status-punkt', ''), el('h3', null, tool.name));
  karte.append(kopf, el('p', 'lade', tool.text), el('small', 'ph-lokal', 'Läuft lokal über PC Hub'));
  return karte;
}

registriere({
  id: 'pc-hub',
  titel: 'PC Hub',
  async init(container) {
    container.replaceChildren();
    const intro = el('section', 'stat-karte ph-intro');
    intro.append(el('p', 'ph-kicker', 'LOKALE WINDOWS-TOOLS'));
    intro.append(el('h2', null, 'Alles an einem Ort.'));
    intro.append(el('p', 'lade', 'Der PC Hub überwacht deine lokalen Tools und öffnet die Windows-App. Die Tool-Prozesse und ihre Daten bleiben auf diesem Laptop.'));
    const pcHub = document.createElement('a');
    pcHub.className = 'knopf-primär';
    pcHub.href = 'pc-hub://open';
    pcHub.textContent = 'PC Hub auf diesem Laptop öffnen';
    pcHub.addEventListener('click', () => setzeMeldung('Bestätige im Browser die Nachfrage zum Öffnen der lokalen PC-Hub-App.'));
    intro.append(pcHub, knopf('Dashboard-Verknüpfung erstellen', async () => {
      setzeMeldung('Edge bietet die Installation im Menü „Apps“ → „Diese Website als App installieren“ an. Die Edge-App-Verknüpfung wird anschließend in Windows angezeigt.');
    }));
    const meldung = el('p', 'lade ph-meldung', '');
    meldung.hidden = true;
    intro.append(meldung);
    function setzeMeldung(text) { meldung.textContent = text; meldung.hidden = false; }
    container.appendChild(intro);

    const tools = toolsAusManifesten(manifestListe);
    const kopf = el('div', 'section-head');
    kopf.append(el('h2', null, 'Deine lokalen Tools'), el('span', 'lade', `${tools.length} registrierte Tools`));
    container.appendChild(kopf);
    const liste = el('div', 'ph-tool-grid');
    tools.forEach((tool) => liste.appendChild(toolKarte(tool)));
    container.appendChild(liste);

    const obsidian = el('section', 'stat-karte ph-obsidian');
    obsidian.append(el('p', 'ph-kicker', 'WISSENSSPEICHER'));
    obsidian.append(el('h2', null, 'Obsidian'));
    const status = obsidianStatus();
    obsidian.append(el('strong', null, status.titel), el('p', 'lade', status.text));
    const obsidianLink = document.createElement('a');
    obsidianLink.className = 'knopf-neutral';
    obsidianLink.href = 'obsidian://open?vault=Wissen';
    obsidianLink.textContent = 'Vault in Obsidian öffnen';
    obsidian.append(obsidianLink);
    obsidian.append(el('p', 'lade', 'Die lokale Verbindung ist in automatisierung/.env eingerichtet. Trockenlauf: node automatisierung/obsidian-sync.mjs --trocken. Der letzte Trockenlauf fand 30 unveränderte Notizen und 9 nur im Dashboard vorhandene Notizen; er hat nichts geschrieben. Vor einem echten Sync die Hinweise im Vault-Bericht prüfen.'));
    obsidian.append(knopf('Agentenwissen im Dashboard öffnen', () => { location.hash = '#/agenten'; }));
    container.appendChild(obsidian);
  },
});
