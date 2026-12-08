"""Strażnik opisu „Co nowego” (sprawdz_opis.py) bez sieci, z warunków odbioru zasady centrali MATCODE (11.11):
opis Nutki (tylko wydanie MATCODE) nie może sugerować drugiego, firmowego wydania ani zdradzać firmy, a przy
wydaniu ma datę i akapit po angielsku. Narzędzie centrali (sprawdz-firmowe.js) jest tu podmienione."""

import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

import sprawdz_opis as so

DOBRY = ("- **Koniec z oknem błędu przy starcie.** Nutka po cichu pomija zepsutą bibliotekę.\n\n"
         "In English: **No more error window at startup.**")


class Sekcja(unittest.TestCase):
    def test_wycina_sekcje_wersji(self):
        changelog = "# Historia\n\n## [1.8.1] – 2026-12-08\n\n- nowe\n\nIn English: new\n\n## [1.8.0] – 2026-11-11\n\n- stare\n"
        self.assertEqual(so.sekcja(changelog, "1.8.1"), ("– 2026-12-08", "- nowe\n\nIn English: new"))
        self.assertEqual(so.sekcja(changelog, "1.8.0"), ("– 2026-11-11", "- stare"))
        self.assertEqual(so.sekcja(changelog, "1.8"), ("", ""))  # „1.8” to nie „1.8.0”

    def test_dotychczasowe_opisy_bez_falszywych_alarmow(self):
        changelog = (Path(so.KORZEN) / "CHANGELOG.md").read_text(encoding="utf-8")
        wersje = __import__("re").findall(r"(?m)^## \[([\d.]+)\]", changelog)
        self.assertGreater(len(wersje), 5)
        for w in wersje:
            with self.subTest(wersja=w):
                self.assertEqual(so.bledy_opisu(so.sekcja(changelog, w)[1]), [])


class Zakazane(unittest.TestCase):
    def test_dobry_opis(self):
        self.assertEqual(so.bledy_opisu(DOBRY), [])
        self.assertEqual(so.bledy_wydania("– 2026-12-08", DOBRY), [])

    def test_wydanie_firmowe(self):
        for zdanie in ("W wydaniu firmowym nie ma kawy.", "Wewnętrzne wydanie dostało to wcześniej.",
                       "The company edition is separate."):
            with self.subTest(zdanie=zdanie):
                self.assertTrue(so.bledy_opisu(DOBRY + "\n" + zdanie))

    def test_dwa_wydania_i_wydanie_publiczne(self):
        for zdanie in ("Od teraz są dwa wydania programu.", "W wydaniu publicznym jest przycisk.",
                       "Obu wydań to dotyczy.", "Both editions get this fix.", "Publiczne wydanie ma stronę."):
            with self.subTest(zdanie=zdanie):
                self.assertTrue(so.bledy_opisu(DOBRY + "\n" + zdanie))

    def test_pusty_i_za_dlugi(self):
        self.assertTrue(so.bledy_opisu("   "))
        self.assertTrue(so.bledy_opisu("a" * (so.MAKS_ZNAKOW + 1)))

    def test_wydanie_bez_daty_i_bez_angielskiego(self):
        self.assertTrue(so.bledy_wydania("– w przygotowaniu", DOBRY))
        self.assertTrue(so.bledy_wydania("– 2026-12-08", "- tylko po polsku"))


class Main(unittest.TestCase):
    """Całe wywołanie: kod wyjścia, który zatrzymuje zbuduj.ps1."""

    def uruchom(self, *argumenty, firma=()):
        wyjscie, bledy = StringIO(), StringIO()
        with mock.patch.object(so, "dane_firmy", return_value=list(firma)), redirect_stdout(wyjscie), \
                redirect_stderr(bledy):
            kod = so.main(list(argumenty))
        return kod, wyjscie.getvalue() + bledy.getvalue()

    def changelog(self, tresc: str):
        katalog = Path(tempfile.mkdtemp(prefix="nutka-test-opis-"))
        self.addCleanup(__import__("shutil").rmtree, katalog, True)
        (katalog / "CHANGELOG.md").write_text(tresc, encoding="utf-8")
        patch = mock.patch.object(so, "KORZEN", katalog)
        patch.start()
        self.addCleanup(patch.stop)
        return katalog

    def test_wydanie_ok_i_zapis_opisu(self):
        katalog = self.changelog(f"# H\n\n## [1.8.1] – 2026-12-08\n\n{DOBRY}\n\n## [1.8.0] – 2026-11-11\n\n- x\n")
        kod, tekst = self.uruchom("1.8.1", "--zapisz", str(katalog / "opis.md"))
        self.assertEqual(kod, 0, tekst)
        self.assertEqual((katalog / "opis.md").read_text(encoding="utf-8"), DOBRY)

    def test_w_przygotowaniu_zatrzymuje_wydanie_ale_nie_szkic(self):
        self.changelog(f"## [1.8.1] – w przygotowaniu\n\n{DOBRY}\n")
        self.assertEqual(self.uruchom("1.8.1")[0], 1)
        self.assertEqual(self.uruchom("1.8.1", "--szkic")[0], 0)

    def test_szkic_z_wydaniem_firmowym_tez_zatrzymuje(self):
        self.changelog(f"## [1.8.1] – w przygotowaniu\n\n{DOBRY}\nW wydaniu firmowym inaczej.\n")
        kod, tekst = self.uruchom("1.8.1", "--szkic")
        self.assertEqual(kod, 1)
        self.assertIn("firmowe", tekst)

    def test_brak_sekcji(self):
        self.changelog("## [1.8.0] – 2026-11-11\n\n- x\n")
        self.assertEqual(self.uruchom("1.8.1")[0], 1)

    def test_dane_firmy_zatrzymuja(self):
        self.changelog(f"## [1.8.1] – 2026-12-08\n\n{DOBRY}\n")
        kod, tekst = self.uruchom("1.8.1", firma=["dane firmy w opisie: trafienie"])
        self.assertEqual(kod, 1)
        self.assertIn("dane firmy", tekst)

    def test_plik_z_githuba(self):
        katalog = self.changelog("")
        (katalog / "body.md").write_text("Two editions now.\n", encoding="utf-8")
        self.assertEqual(self.uruchom("--plik", str(katalog / "body.md"))[0], 1)

    def test_zle_wywolanie(self):
        self.assertEqual(self.uruchom()[0], 2)
        self.assertEqual(self.uruchom("1.8.1", "--plik", "x.md")[0], 2)


class KontrolaFirmy(unittest.TestCase):
    def test_bez_narzedzia_centrali_nie_przepuszcza(self):
        with mock.patch.object(so, "KONTROLA_FIRMY", Path(tempfile.gettempdir()) / "nie-ma-takiego.js"):
            self.assertTrue(so.dane_firmy(DOBRY))
