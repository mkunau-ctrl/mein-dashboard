import { test } from 'node:test';
import assert from 'node:assert/strict';
import { zuHtml, abschnitte, slug, esc } from '../js/module/akquise/markdown.js';

test('## wird eine Karte mit Sprungmarke, ### eine Zwischenüberschrift', () => {
  const html = zuHtml('## Wer geht ran?\n### 1. Einstieg\nText');
  assert.equal(html, '<section class="akq-karte" id="abschnitt-wer-geht-ran"><h2>Wer geht ran?</h2><h3>1. Einstieg</h3><p>Text</p></section>');
});

test('> wird ein "Das sagst du"-Kasten, je Zeile ein Kasten', () => {
  const html = zuHtml('> Guten Tag.\n> Haben Sie zwei Minuten?');
  assert.equal(html, '<p class="akq-sag">Guten Tag.</p><p class="akq-sag">Haben Sie zwei Minuten?</p>');
});

test('Listen: Punkte, Nummern und Haken-Listen werden sauber geöffnet und geschlossen', () => {
  assert.equal(zuHtml('- a\n- b\n\n1. eins\n2. zwei'), '<ul><li>a</li><li>b</li></ul><ol><li>eins</li><li>zwei</li></ol>');
  assert.equal(zuHtml('- [ ] offen\n- [x] erledigt'), '<ul class="akq-check"><li class="offen">offen</li><li class="erledigt">erledigt</li></ul>');
});

test('Tabellen mit Kopfzeile und Trenner', () => {
  const html = zuHtml('| Er sagt | Du sagst |\n|---|---|\n| **„Kein Interesse.“** | „Verstanden.“ |\n| a | b |\nDanach');
  assert.match(html, /^<div class="akq-tabelle"><table><thead><tr><th>Er sagt<\/th><th>Du sagst<\/th><\/tr><\/thead><tbody>/);
  assert.match(html, /<tr><td><strong>„Kein Interesse.“<\/strong><\/td><td>„Verstanden.“<\/td><\/tr><tr><td>a<\/td><td>b<\/td><\/tr><\/tbody><\/table><\/div><p>Danach<\/p>$/);
});

test('HTML im Text wird maskiert, auch in Kästen und Tabellen', () => {
  const html = zuHtml('<script>x</script>\n> <b>fett</b>\n| <i> | y |\n|---|---|\n| <img src=x> | z |');
  assert.ok(!/<script|<b>|<i>|<img/.test(html));
  assert.match(html, /&lt;script&gt;/);
  assert.equal(esc('"<&>'), '&quot;&lt;&amp;&gt;');
});

test('abschnitte liefert Titel und Sprungmarken in Reihenfolge', () => {
  assert.deepEqual(abschnitte('## Ziel und Haltung\ntext\n## Einwände vom Chef\n### nicht'), [
    { titel: 'Ziel und Haltung', id: 'abschnitt-ziel-und-haltung' },
    { titel: 'Einwände vom Chef', id: 'abschnitt-einwaende-vom-chef' },
  ]);
  assert.equal(slug('Was es kostet (Vorschlag, leg die Zahlen selbst fest)'), 'was-es-kostet-vorschlag-leg-die-zahlen-selbst-fest');
});
