"""Tests fuer assistent.py ohne Mikrofon und ohne claude: python -I -m unittest test_assistent (im Ordner)."""
import json
import os
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from pathlib import Path

os.environ["ASSISTENT_LLM"] = "test"
os.environ["ASSISTENT_PORT"] = "47899"
import assistent as a  # noqa: E402

TOKEN = "0123456789abcdef0123456789abcdef"


class Logik(unittest.TestCase):
    def test_parse_nimmt_json_aus_text_und_kuerzt(self):
        v = a.parse_vorschlag('Hier: {"hinweis":"x","sag":"' + "a" * 500 + '","frage":null,"einwand":null,"unklar":false} fertig')
        self.assertEqual(len(v["sag"]), 300)
        self.assertIsNone(v["frage"])

    def test_parse_lehnt_muell_ab(self):
        for roh in [None, "", "kein json", "{kaputt", "[1,2]", '{"x":1}']:
            self.assertIsNone(a.parse_vorschlag(roh))

    def test_parse_einwand_ohne_antwort_faellt_weg(self):
        v = a.parse_vorschlag('{"sag":"hi","einwand":{"erkannt":"zu teuer","antwort":""}}')
        self.assertIsNone(v["einwand"])

    def test_prompt_enthaelt_abschrift_und_firma_nur_bekannte_felder(self):
        k = a.kontext_bereinigen({"firma": {"firma": "Muster GmbH", "boese": "x", "problem": "Mails"}})
        self.assertEqual(set(k["firma"]), {"firma", "problem"})
        p = a.baue_prompt(k, [{"t": 5, "text": "Guten Tag"}])
        self.assertIn("Muster GmbH", p)
        self.assertIn("[00:05] Guten Tag", p)

    def test_zustand_segmente(self):
        z = a.Zustand()
        z.neue_sitzung()
        z.segment("  hallo  ")
        z.segment("   ")
        self.assertEqual([s["text"] for s in z.ausschnitt()["segmente"]], ["hallo"])


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = Path(tempfile.mkdtemp())
        a.TOKEN_DATEI = d / "t.txt"
        a.TOKEN_DATEI.write_text(TOKEN, encoding="utf-8")
        cls.srv = a.ThreadingHTTPServer(("127.0.0.1", a.PORT), a.Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def req(self, pfad, token=TOKEN, daten=None, host=None):
        r = urllib.request.Request(f"http://127.0.0.1:{a.PORT}{pfad}", data=json.dumps(daten).encode() if daten else None,
                                   headers={"X-Rekorder": token, "Origin": "https://mkunau-ctrl.github.io"})
        if host:
            r.add_header("Host", host)
        try:
            with urllib.request.urlopen(r) as x:
                return x.status, json.loads(x.read()), x.headers
        except urllib.error.HTTPError as e:
            return e.code, None, e.headers

    def test_ohne_oder_mit_falschem_kuerzel_401(self):
        self.assertEqual(self.req("/status", token="")[0], 401)
        self.assertEqual(self.req("/status", token="f" * 32)[0], 401)

    def test_fremder_host_abgelehnt(self):
        self.assertEqual(self.req("/status", host="evil.example")[0], 401)

    def test_status_und_kontext(self):
        code, daten, h = self.req("/status")
        self.assertEqual(code, 200)
        self.assertFalse(daten["aktiv"])
        self.assertEqual(h["Access-Control-Allow-Origin"], "https://mkunau-ctrl.github.io")
        self.assertEqual(self.req("/kontext", daten={"firma": {"firma": "X GmbH"}})[0], 200)
        self.assertEqual(a.ZUSTAND.kontext["firma"]["firma"], "X GmbH")

    def test_fake_llm_liefert_vorschlag(self):
        text, fehler = a.frage_claude("egal")
        self.assertIsNone(fehler)
        self.assertEqual(a.parse_vorschlag(text)["sag"], "Das ist ein Testsatz.")


if __name__ == "__main__":
    unittest.main()
