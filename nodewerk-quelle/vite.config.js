// Relative Pfade, damit die Seite auch in einem Unterordner (z. B. /nodewerk/) läuft.
// Mehrere HTML-Seiten teilen sich Kopf, Navigation, Fußzeile und Kontaktkasten aus partials/.
import fs from 'node:fs';
import path from 'node:path';

const seiten = ['index', 'agenten', 'leistungen', 'ablauf', 'datenschutz', 'checkliste', 'sicherheit', 'faq', 'kontakt', 'impressum', 'ki-agenten', 'service-as-a-software', 'ki-crm'];
const teile = () => ({
  name: 'html-teile',
  transformIndexHtml: {
    order: 'pre',
    handler(html) {
      return html.replace(/<!--@(\w+)-->/g, (_, n) => fs.readFileSync(path.resolve('partials', n + '.html'), 'utf8'));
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
