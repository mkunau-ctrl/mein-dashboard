// Relative Pfade, damit die Seite auch in einem Unterordner (z. B. /nodewerk/) läuft.
// Mehrere HTML-Seiten teilen sich Kopf, Navigation, Fußzeile und Kontaktkasten aus partials/.
import fs from 'node:fs';
import path from 'node:path';

const seiten = ['index', 'agenten', 'leistungen', 'ablauf', 'datenschutz', 'checkliste', 'sicherheit', 'faq', 'kontakt', 'impressum'];
// SEO: Vorschau-Daten (Open Graph) und strukturierte Daten entstehen aus Titel, Beschreibung und Inhalt
// der jeweiligen Seite. So können sie nie vom sichtbaren Text abweichen.
const DOMAIN = 'https://nodework-agent.com/';
const klartext = (s) => s.replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim();
const ld = (o) => `<script type="application/ld+json">${JSON.stringify({ '@context': 'https://schema.org', ...o }).replace(/</g, '\\u003c')}</script>\n`;
function seo(html) {
  const url = html.match(/rel="canonical" href="([^"]+)"/)?.[1];
  const titel = html.match(/<title>(.*?)<\/title>/)?.[1];
  const text = html.match(/name="description" content="([^"]*)"/)?.[1];
  if (!url || !titel || !text || html.includes('content="noindex')) return html;
  let neu = '';
  if (!html.includes('og:title')) neu += `<meta property="og:type" content="website">\n<meta property="og:title" content="${titel}">\n<meta property="og:description" content="${text}">\n<meta property="og:url" content="${url}">\n`;
  neu += `<meta property="og:site_name" content="Nodework Agent">\n<meta property="og:locale" content="de_DE">\n<meta property="og:image" content="${DOMAIN}nodewerk/teilen.png">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n<meta name="twitter:card" content="summary_large_image">\n`;
  if (url === DOMAIN) neu += ld({ '@type': 'WebSite', name: 'Nodework Agent', url: DOMAIN, inLanguage: 'de', publisher: { '@id': DOMAIN + '#anbieter' } });
  else neu += ld({ '@type': 'BreadcrumbList', itemListElement: [{ '@type': 'ListItem', position: 1, name: 'Start', item: DOMAIN }, { '@type': 'ListItem', position: 2, name: klartext(titel).split(' | ')[0].replace(' – Nodework Agent', ''), item: url }] });
  if (url.endsWith('/faq.html')) {
    const fragen = [...html.matchAll(/<details><summary>(.*?)<\/summary><p>(.*?)<\/p><\/details>/gs)];
    neu += ld({ '@type': 'FAQPage', mainEntity: fragen.map((m) => ({ '@type': 'Question', name: klartext(m[1]), acceptedAnswer: { '@type': 'Answer', text: klartext(m[2]) } })) });
  }
  return html.replace('</head>', () => neu + '</head>');
}
const teile = () => ({
  name: 'html-teile',
  transformIndexHtml: {
    order: 'pre',
    handler(html) {
      return seo(html.replace(/<!--@(\w+)-->/g, (_, n) => fs.readFileSync(path.resolve('partials', n + '.html'), 'utf8')));
    },
  },
});

export default {
  // Assets bleiben unter /nodewerk/, auch wenn die Hauptseite per Vercel-Rewrite
  // direkt unter der Domain-Wurzel erscheint.
  base: '/nodewerk/',
  plugins: [teile()],
  build: { rollupOptions: { input: Object.fromEntries(seiten.map((s) => [s, path.resolve(s + '.html')])) } },
};
