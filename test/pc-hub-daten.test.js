import test from 'node:test';
import assert from 'node:assert/strict';
import { toolsAusManifesten, obsidianStatus } from '../js/module/pc-hub/daten.js';
import manifeste from '../pc-hub/manifeste/pc-hub-tools.json' with { type: 'json' };

test('PC-Hub-Katalog nennt die installierten Manifest-Tools', () => {
  assert.deepEqual(toolsAusManifesten(manifeste).map((tool) => tool.id).sort(), [
    'auto-weiter', 'autokorrektur', 'energiesparer-modus', 'gespraechs-rekorder',
    'mac-look', 'monitor-focus-follow', 'talkme',
  ]);
});

test('Obsidian-Status zeigt die konfigurierte lokale Verbindung ohne Browser-Live-Status', () => {
  const status = obsidianStatus();
  assert.match(status.titel, /eingerichtet/);
  assert.match(status.text, /nicht direkt auslesen/);
});

test('Obsidian-Status zeigt den letzten lokalen Sync', () => {
  assert.match(obsidianStatus({ vorhanden: true, letzteAenderung: '29.11.2026' }).titel, /29\.11\.2026/);
});
