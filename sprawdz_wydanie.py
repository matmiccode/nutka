"""Sprawdzenie po publikacji (MATCODE, krok D wydania - zasada centrali z 2026-11-11). Tylko odczyt.

Sprawdza to, co faktycznie leży w źródle aktualizacji (GitHub Releases), tą samą drogą, którą pójdą zainstalowane
Nutki (aktualizacja_programu.py), a nie lokalne dist\\:
  1. repo publiczne; wydanie vX.Y.Z nie jest szkicem ani próbnym i ma dokładnie instalator i plik podpisu,
  2. najnowsze wydanie (releases/latest) = ta wersja - tylko takie program zaproponuje,
  3. pobrany instalator: podpis autora, SHA256 = podpisana = digest GitHuba (pobierz_instalator() z programu)
     i = przygotowany dist\\Nutka-Setup.exe,
  4. opis wydania = sekcja z CHANGELOG.md i przechodzi strażnika opisu (sprawdz_opis.py),
  5. GitHub Pages zbudowane z bieżącego master; strona PL i EN odpowiada, ma przycisk pobierania najnowszego
     wydania i linkuje tylko do publicznych repo,
na koniec lista „do zaktualizowania” (tabela wydań w centrali MATCODE, stan projektu, skrzynka).

  python sprawdz_wydanie.py [X.Y.Z]     bez numeru: WERSJA z app.py (tak woła go zbuduj.ps1 po publikacji)
Kod 0 = opublikowane wydanie się zgadza (lista „do zaktualizowania” to przypomnienia), 1 = błąd.
"""

import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import aktualizacja_programu as ap
import sprawdz_opis

KORZEN = Path(__file__).resolve().parent
TABELA_WYDAN = Path.home() / "matcode" / "WYDANIA.md"  # centrala MATCODE (lokalnie)


class Blad(Exception):
    pass


def z_app(nazwa: str) -> str:
    """Stała z app.py bez importu programu (okno, customtkinter)."""
    m = re.search(rf'^{nazwa} = "([^"]+)"', (KORZEN / "app.py").read_text(encoding="utf-8"), re.M)
    if not m:
        raise Blad(f"nie znalazłem {nazwa} w app.py")
    return m[1]


def gh_api(sciezka: str) -> dict:
    for proba in (1, 2):  # jedna powtórka: zdarza się chwilowy „TLS handshake timeout”
        r = subprocess.run(["gh", "api", sciezka], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0:
            return json.loads(r.stdout)
        if proba == 1 and "timeout" in (r.stderr or "").lower():
            time.sleep(5)
            continue
        raise Blad(f"gh api {sciezka}: {(r.stderr or r.stdout).strip()}")


def git(*argumenty: str) -> str:
    return subprocess.run(["git", "-C", str(KORZEN), *argumenty], capture_output=True, text=True).stdout.strip()


def sha256(plik: Path) -> str:
    skrot = hashlib.sha256()
    with plik.open("rb") as f:
        while kawalek := f.read(1 << 20):
            skrot.update(kawalek)
    return skrot.hexdigest()


def wydanie_na_githubie(repo: str, wersja: str):
    dane = gh_api(f"repos/{repo}")
    if dane.get("private") or dane.get("visibility") != "public":
        raise Blad(f"repo {repo} nie jest publiczne - zainstalowane Nutki nie zobaczą wydania")
    wydanie = gh_api(f"repos/{repo}/releases/tags/v{wersja}")
    if wydanie.get("draft") or wydanie.get("prerelease"):
        raise Blad(f"wydanie v{wersja} jest szkicem albo wydaniem próbnym")
    pliki = sorted(a["name"] for a in wydanie.get("assets", []))
    if pliki != sorted([ap.NAZWA_INSTALATORA, ap.NAZWA_PODPISU]):
        raise Blad(f"wydanie v{wersja} ma pliki {pliki}, a ma mieć {ap.NAZWA_INSTALATORA} i {ap.NAZWA_PODPISU}")
    print(f"OK: repo {repo} publiczne, wydanie v{wersja} ma instalator i podpis.")


def instalator_jak_u_uzytkownika(repo: str, wersja: str) -> dict:
    """Ta sama droga co „Sprawdź aktualizacje” w programie: najnowsze wydanie, podpis, pobranie, SHA256."""
    wydanie = ap.najnowsze_wydanie(repo)
    if not wydanie or wydanie["wersja"] != wersja:
        raise Blad(f"najnowsze wydanie na GitHubie to {wydanie and wydanie['wersja']}, nie {wersja} - "
                   "program zaproponowałby inną wersję")
    if not wydanie["podpis_url"]:
        raise Blad("najnowsze wydanie nie ma pliku podpisu - program go nie zaproponuje")
    if not wydanie["sha256"]:
        raise Blad("GitHub nie podaje sumy (digest) instalatora - program odrzuci aktualizację")
    pobrany = ap.pobierz_instalator(wydanie)  # sprawdza podpis autora i SHA256, inaczej wyjątek
    try:
        suma = sha256(pobrany)
    finally:
        pobrany.unlink(missing_ok=True)
    print(f"OK: najnowsze wydanie = {wersja}, podpis autora i SHA256 ({suma[:16]}…) zgodne - tak jak w programie.")
    przygotowany = KORZEN / "dist" / ap.NAZWA_INSTALATORA
    if przygotowany.exists():
        if sha256(przygotowany) != suma:
            raise Blad(f"opublikowany instalator różni się od przygotowanego {przygotowany}")
        print("OK: opublikowany instalator = przygotowany dist\\Nutka-Setup.exe.")
    else:
        print("UWAGA: brak dist\\Nutka-Setup.exe - nie porównano z przygotowanym (podpis i SHA256 sprawdzone).")
    return wydanie


def opis(wydanie: dict, wersja: str):
    naglowek, z_changelogu = sprawdz_opis.sekcja((KORZEN / "CHANGELOG.md").read_text(encoding="utf-8"), wersja)
    opublikowany = wydanie["opis"].replace("\r\n", "\n").strip()
    if opublikowany != z_changelogu:
        raise Blad(f"opis wydania na GitHubie różni się od sekcji [{wersja}] w CHANGELOG.md "
                   "(popraw: gh release edit --notes-file)")
    bledy = (sprawdz_opis.bledy_opisu(opublikowany) + sprawdz_opis.bledy_wydania(naglowek, opublikowany)
             + sprawdz_opis.dane_firmy(opublikowany))
    if bledy:
        raise Blad("opis wydania do poprawki:\n  - " + "\n  - ".join(bledy))
    print("OK: opis „Co nowego” = sekcja z CHANGELOG.md, strażnik opisu bez uwag.")


def strony(repo: str, do_zrobienia: list[str]):
    budowa = gh_api(f"repos/{repo}/pages/builds/latest")
    master = git("rev-parse", "origin/master")
    if budowa.get("status") == "errored":
        raise Blad(f"budowa GitHub Pages się nie udała: {budowa.get('error')}")
    if budowa.get("status") != "built" or budowa.get("commit") != master:
        do_zrobienia.append(f"GitHub Pages: {budowa.get('status')} z {str(budowa.get('commit'))[:7]}, a master to "
                            f"{master[:7]} - sprawdź za kilka minut (python sprawdz_wydanie.py)")
    adres = gh_api(f"repos/{repo}/pages")["html_url"].rstrip("/") + "/"
    wlasciciel = repo.split("/")[0]
    sprawdzone = {}
    for strona in (adres, adres + "en/"):
        zadanie = urllib.request.Request(f"{strona}?sprawdzenie={int(time.time())}", headers={"User-Agent": "Nutka"})
        with urllib.request.urlopen(zadanie, timeout=30) as odp:
            html = odp.read().decode("utf-8", "replace")
        if f"github.com/{repo}/releases/latest" not in html or "data-pobierz" not in html:
            raise Blad(f"{strona}: brak przycisku pobierania najnowszego wydania")
        for inne in set(re.findall(rf"github\.com/{re.escape(wlasciciel)}/([\w.-]+)", html)):
            inne = inne.removesuffix(".git")
            if inne not in sprawdzone:
                sprawdzone[inne] = gh_api(f"repos/{wlasciciel}/{inne}").get("private", True)
            if sprawdzone[inne]:
                raise Blad(f"{strona} linkuje do prywatnego repo {wlasciciel}/{inne} (dla ludzi 404)")
    print(f"OK: strona PL i EN ({adres}) odpowiada, ma pobieranie, linki tylko do publicznych repo "
          f"({', '.join(sorted(sprawdzone))}).")


def przypomnienia(wersja: str, do_zrobienia: list[str]):
    if TABELA_WYDAN.exists():
        wiersz = next((w for w in TABELA_WYDAN.read_text(encoding="utf-8").splitlines() if w.startswith("| Nutka ")), "")
        if f"{wersja} (" not in wiersz:
            do_zrobienia.append(f"{TABELA_WYDAN}: wiersz Nutki nie ma jeszcze {wersja} (wersja, data, braki); "
                                "commit i push w centrali")
    else:
        do_zrobienia.append("tabela wydań w centrali MATCODE (WYDANIA.md) - nie znalazłem jej, uzupełnij tam, gdzie leży")
    stan = KORZEN / "PROGRESS.md"
    if not stan.exists() or wersja not in stan.read_text(encoding="utf-8").split("\n## ")[0]:
        do_zrobienia.append(f"blok STAN projektu: wpisz wydanie {wersja} (i wpis w HISTORIA.md)")
    do_zrobienia.append("skrzynka: zamknij wiadomości o tym wydaniu (skrzynka.js odpowiedz/przeczytane)")


def main(argumenty: list[str]) -> int:
    if len(argumenty) > 1 or (argumenty and not re.fullmatch(r"\d+\.\d+\.\d+", argumenty[0])):
        print(__doc__, file=sys.stderr)
        return 2
    do_zrobienia: list[str] = []
    try:
        wersja, repo = (argumenty[0] if argumenty else z_app("WERSJA")), z_app("REPO_GITHUB")
        print(f"Sprawdzam opublikowaną Nutkę {wersja} ({repo})")
        wydanie_na_githubie(repo, wersja)
        wydanie = instalator_jak_u_uzytkownika(repo, wersja)
        opis(wydanie, wersja)
        strony(repo, do_zrobienia)
        przypomnienia(wersja, do_zrobienia)
    except Exception as e:  # noqa: BLE001 - każdy błąd = wydanie nie jest w porządku
        print(f"BŁĄD: {e}", file=sys.stderr)
        return 1
    print(f"SPRAWDZONE: opublikowana Nutka {wersja} zgadza się z przygotowaną i podpisaną.")
    print("DO ZAKTUALIZOWANIA:")
    for rzecz in do_zrobienia:
        print(f"  - {rzecz}")
    return 0


if __name__ == "__main__":
    for strumien in (sys.stdout, sys.stderr):
        strumien.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
