// E-Mail an die Firma senden (Steckbrief und Gesprächsmodus): Adresse, Vorlage, Vorschau, ein Klick.
// Das Dashboard legt nur einen Auftrag an; der lokale Dienst (automatisierung/mail-senden.mjs) erzeugt den Meet-Link und sendet.
import { esc } from './markdown.js';
import { heuteIso } from './logik.js';
import {
  istEmail, bereinigeEmail, mailVorlagen, standardTermin, vorbelegungAusBericht, baueMail, mailAuftragZeile, statusZeile,
} from './mail-logik.js';
import { speichereEmail, legeMailAuftragAn, ladeMailAuftraege } from './daten.js';

export function mailHtml(firma, zustand) {
  const vorlagen = mailVorlagen(zustand.texte);
  const t = standardTermin(heuteIso());
  return `
    <section class="akq-karte akq-mail" data-mail>
      <h2>E-Mail senden</h2>
      ${vorlagen.length ? `
      <label class="akq-feld"><span>E-Mail-Adresse</span>
        <input type="email" inputmode="email" autocomplete="off" autocapitalize="off" spellcheck="false" data-mail-an value="${esc(firma.email || '')}" placeholder="name@firma.de"></label>
      <label class="akq-feld"><span>Vorlage</span>
        <select data-mail-vorlage>${vorlagen.map((v) => `<option value="${esc(v.id)}">${esc(v.titel)}</option>`).join('')}</select></label>
      <div class="akq-mail-termin" data-mail-termin hidden>
        <label class="akq-feld"><span>Datum</span><input type="date" data-mail-datum value="${t.datum}"></label>
        <label class="akq-feld"><span>Uhrzeit</span><input type="time" data-mail-zeit value="${t.zeit}"></label>
      </div>
      <label class="akq-feld"><span>Betreff</span><input type="text" data-mail-betreff></label>
      <label class="akq-feld"><span>Text (du kannst ihn ändern)</span><textarea rows="10" data-mail-text></textarea></label>
      <p class="akq-klein" data-mail-recaphinweis hidden></p>
      <p class="akq-klein" data-mail-meethinweis hidden>Den Google-Meet-Link setzt der Versand-Dienst beim Senden an der Stelle {meet} ein.</p>
      <p class="akq-meldung" role="status" data-mail-meldung></p>
      <div class="akq-knoepfe"><button type="button" data-mail-senden>Senden</button></div>
      <ul class="akq-mail-liste" data-mail-liste></ul>` : '<p class="lade">Keine E-Mail-Vorlagen gefunden.</p>'}
    </section>`;
}

export function verbindeMail(el, firma, zustand) {
  const wurzel = el.querySelector('[data-mail]');
  const vorlagen = mailVorlagen(zustand.texte);
  if (!wurzel || !vorlagen.length) return;
  const feld = (n) => wurzel.querySelector(`[data-mail-${n}]`);
  const meldung = feld('meldung');
  const senden = feld('senden');
  const bericht = (zustand.berichte || []).find((b) => b.firma_id === firma.id);

  const aktuelleVorlage = () => vorlagen.find((v) => v.id === feld('vorlage').value) || vorlagen[0];
  const termin = () => (aktuelleVorlage().mitTermin ? { datum: feld('datum').value, zeit: feld('zeit').value } : null);

  const fuelle = () => {
    const v = aktuelleVorlage();
    feld('termin').hidden = !v.mitTermin;
    feld('meethinweis').hidden = !v.mitTermin;
    const m = baueMail(v.roh, firma, { termin: termin(), zusammenfassung: bericht?.zusammenfassung || '' });
    feld('betreff').value = m.betreff;
    feld('text').value = m.text;
  };

  const zeigeListe = async () => {
    const liste = await ladeMailAuftraege(firma.id);
    feld('liste').innerHTML = liste.map((a) => `<li>${esc(statusZeile(a))}${/^https:\/\//.test(a.meet_link || '') ? ` ·<a href="${esc(a.meet_link)}" target="_blank" rel="noopener noreferrer">Meet</a>` : ''}</li>`).join('');
    return liste;
  };

  const beobachte = async () => {
    for (let i = 0; i < 120 && wurzel.isConnected; i += 1) {
      await new Promise((r) => setTimeout(r, 2500));
      const liste = await zeigeListe();
      const neu = liste[0];
      if (!neu) continue;
      meldung.textContent = statusZeile(neu);
      if (neu.status === 'gesendet' || neu.status === 'fehler') return;
    }
  };

  feld('vorlage').addEventListener('change', fuelle);
  feld('datum').addEventListener('change', fuelle);
  feld('zeit').addEventListener('change', fuelle);
  feld('an').addEventListener('change', async () => {
    const an = bereinigeEmail(feld('an').value);
    feld('an').value = an;
    if (an && !istEmail(an)) { meldung.textContent = 'Die E-Mail-Adresse sieht nicht richtig aus.'; return; }
    meldung.textContent = '';
    try { await speichereEmail(firma, an); } catch (e) { meldung.textContent = e.message; }
  });

  senden.addEventListener('click', async () => {
    meldung.textContent = '';
    try {
      const v = aktuelleVorlage();
      const mail = { betreff: feld('betreff').value.trim(), text: feld('text').value.trim(), mitTermin: v.mitTermin };
      const zeile = mailAuftragZeile(firma, v.id, mail, feld('an').value, termin());
      senden.disabled = true;
      await speichereEmail(firma, zeile.empfaenger);
      const auftrag = await legeMailAuftragAn(zeile);
      meldung.textContent = statusZeile(auftrag);
      await zeigeListe();
      await beobachte();
    } catch (e) {
      meldung.textContent = e.message;
    } finally {
      senden.disabled = false;
    }
  });

  // Termin aus dem Recap: Terminvorlage, Datum und Uhrzeit sind schon gesetzt, du prüfst nur noch und drückst Senden.
  const vorbelegt = vorbelegungAusBericht(bericht, vorlagen, heuteIso());
  if (vorbelegt) {
    feld('vorlage').value = vorbelegt.vorlageId;
    feld('datum').value = vorbelegt.termin.datum;
    feld('zeit').value = vorbelegt.termin.zeit;
    feld('recaphinweis').hidden = false;
    feld('recaphinweis').textContent = 'Termin aus dem Recap übernommen. Bitte Datum und Uhrzeit prüfen.';
  }
  fuelle();
  zeigeListe();
}
