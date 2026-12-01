// Kleiner Markdown-Wandler für Skript, Angebot und Spickzettel (Texte kommen aus akquise_texte).
// Kann: ## Abschnitt (wird eine Glas-Karte), ### Zwischenüberschrift, > "Das sagst du"-Kasten,
// Listen (-, 1., - [ ]), Tabellen mit Kopfzeile, **fett**, `code`. Alles andere wird ein Absatz.
// HTML im Text wird immer maskiert. Getestet in test/akquise-markdown.test.js.

const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' };

export function esc(s) {
  return String(s ?? '').replace(/[&<>"]/g, (c) => ESC[c]);
}

function inline(text) {
  return esc(text)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>');
}

export function slug(text) {
  return String(text).toLowerCase()
    .replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss')
    .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
}

function istTabellenZeile(zeile) {
  return /^\s*\|.*\|\s*$/.test(zeile);
}

function zellen(zeile) {
  return zeile.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim());
}

function istTrenner(zeile) {
  return istTabellenZeile(zeile) && zellen(zeile).every((c) => /^:?-{3,}:?$/.test(c));
}

export function zuHtml(markdown) {
  const zeilen = String(markdown ?? '').replace(/\r\n?/g, '\n').split('\n');
  const out = [];
  let liste = null; // 'ul' | 'ol' | 'check'
  let inAbschnitt = false;

  const schliesseListe = () => {
    if (liste) out.push(liste === 'ol' ? '</ol>' : '</ul>');
    liste = null;
  };
  const oeffneListe = (art) => {
    if (liste === art) return;
    schliesseListe();
    out.push(art === 'ol' ? '<ol>' : art === 'check' ? '<ul class="akq-check">' : '<ul>');
    liste = art;
  };

  for (let i = 0; i < zeilen.length; i += 1) {
    const t = zeilen[i].trim();

    if (t.startsWith('## ')) {
      schliesseListe();
      if (inAbschnitt) out.push('</section>');
      const titel = t.slice(3).trim();
      out.push(`<section class="akq-karte" id="abschnitt-${slug(titel)}"><h2>${inline(titel)}</h2>`);
      inAbschnitt = true;
      continue;
    }
    if (t.startsWith('### ')) { schliesseListe(); out.push(`<h3>${inline(t.slice(4).trim())}</h3>`); continue; }
    if (t === '') { schliesseListe(); continue; }
    if (t === '>' || t.startsWith('> ')) {
      schliesseListe();
      out.push(`<p class="akq-sag">${inline(t.replace(/^>\s?/, ''))}</p>`);
      continue;
    }
    if (istTabellenZeile(t) && i + 1 < zeilen.length && istTrenner(zeilen[i + 1])) {
      schliesseListe();
      const kopf = zellen(t);
      i += 1;
      const reihen = [];
      while (i + 1 < zeilen.length && istTabellenZeile(zeilen[i + 1])) {
        i += 1;
        reihen.push(zellen(zeilen[i]));
      }
      out.push('<div class="akq-tabelle"><table><thead><tr>'
        + kopf.map((c) => `<th>${inline(c)}</th>`).join('')
        + '</tr></thead><tbody>'
        + reihen.map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`).join('')
        + '</tbody></table></div>');
      continue;
    }
    const haken = /^[-*] \[( |x|X)\] (.*)$/.exec(t);
    if (haken) {
      oeffneListe('check');
      out.push(`<li class="${haken[1] === ' ' ? 'offen' : 'erledigt'}">${inline(haken[2])}</li>`);
      continue;
    }
    const punkt = /^[-*] (.*)$/.exec(t);
    if (punkt) { oeffneListe('ul'); out.push(`<li>${inline(punkt[1])}</li>`); continue; }
    const nummer = /^\d+\. (.*)$/.exec(t);
    if (nummer) { oeffneListe('ol'); out.push(`<li>${inline(nummer[1])}</li>`); continue; }

    schliesseListe();
    out.push(`<p>${inline(t)}</p>`);
  }
  schliesseListe();
  if (inAbschnitt) out.push('</section>');
  return out.join('');
}

export function abschnitte(markdown) {
  return String(markdown ?? '').split(/\r?\n/)
    .map((z) => z.trim())
    .filter((z) => z.startsWith('## '))
    .map((z) => {
      const titel = z.slice(3).trim();
      return { titel, id: `abschnitt-${slug(titel)}` };
    });
}
