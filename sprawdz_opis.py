"""Strażnik opisu „Co nowego” (MATCODE, krok A wydania - zasada centrali z 2026-11-11).

Opis wydania Nutki = sekcja „## [X.Y.Z]” z CHANGELOG.md: program pokazuje ją w okienku „Co nowego”, a zbuduj.ps1
wkleja ją jako opis wydania na GitHubie. Nutka ma tylko wydanie MATCODE, więc opis nie może zdradzać firmy ani
sugerować drugiego (firmowego) wydania. Zatrzymuje build i publikację, gdy:
  - sekcji brak, jest pusta albo za długa; przy wydaniu także: nagłówek bez daty („w przygotowaniu”)
    albo brak akapitu „In English:” (angielska Nutka pokazuje tę samą sekcję),
  - opis wspomina wydanie firmowe/wewnętrzne, „dwa wydania”, „wydanie publiczne”,
  - sprawdz-firmowe.js --publiczne z centrali MATCODE znajdzie w nim dane firmy (ich listy nie ma w tym
    publicznym repo - leży w centrali).

  python sprawdz_opis.py 1.8.1 [--zapisz opis.md]   sekcja z CHANGELOG.md; --zapisz = gotowy opis do gh release
  python sprawdz_opis.py 1.8.1 --szkic              build testowy: sekcja może być jeszcze „w przygotowaniu”
  python sprawdz_opis.py --plik opis.md             gotowy opis, np. pobrany z GitHuba (sprawdz_wydanie.py)
Kod 0 = OK, 1 = opis do poprawki (lista powodów), 2 = złe wywołanie.
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

KORZEN = Path(__file__).resolve().parent
KONTROLA_FIRMY = Path.home() / "matcode" / "narzedzia" / "sprawdz-firmowe.js"  # centrala MATCODE (lokalnie)
MAKS_ZNAKOW = 12000

_DRUGIE_WYDANIE = (r"\b(?:dwa|dwóch|dwoch|oba|obu|obydwa|drugi\w*|osobn\w*|niezależn\w*|niezalezn\w*|rozdzielon\w*)"
                   r"\s+(?:\w+\s+)?wyda\w*|\b(?:two|both|separate|other|independent)\s+(?:editions?|releases)\b")
ZAKAZANE = [  # (powód, wzór) - jak Public w radiomat/tools/Check-ReleaseNotes.cjs
    ("wydanie firmowe/wewnętrzne",
     r"\bfirmow\w*|\bcompany\b|\bwewn[eę]trzn\w*\s+wyda\w*|\binternal\s+(?:edition|release|version)s?\b"),
    ("„wydanie publiczne”",
     r"\bwyda\w*\s+publiczn\w*|\bpubliczn\w*\s+wyda\w*|\bpublic\s+(?:edition|release|version|interface)s?\b"),
    ("dwa wydania", _DRUGIE_WYDANIE),
]


def sekcja(changelog: str, wersja: str) -> tuple[str, str]:
    """(nagłówek, treść) sekcji „## [wersja]” - ten sam wycinek, który trafia do „Co nowego”."""
    m = re.search(rf"(?ms)^## \[{re.escape(wersja)}\]([^\n]*)\n(.*?)(?=^## \[|\Z)", changelog)
    return (m[1].strip(), m[2].strip()) if m else ("", "")


def bledy_opisu(opis: str) -> list[str]:
    """Powody, dla których opis nie może iść do użytkowników (bez danych firmy - te sprawdza dane_firmy())."""
    bledy = []
    if not opis.strip():
        return ["opis jest pusty"]
    if len(opis) > MAKS_ZNAKOW:
        bledy.append(f"opis ma {len(opis)} znaków (najwyżej {MAKS_ZNAKOW})")
    for nr, linia in enumerate(opis.splitlines(), 1):
        for powod, wzor in ZAKAZANE:
            if re.search(wzor, linia, re.I):
                bledy.append(f"wiersz {nr} ({powod}): {linia.strip()[:120]}")
    return bledy


def bledy_wydania(naglowek: str, opis: str) -> list[str]:
    """Dodatkowo przy prawdziwym wydaniu: data w nagłówku i akapit po angielsku."""
    bledy = []
    if not re.search(r"\d{4}-\d{2}-\d{2}", naglowek):
        bledy.append(f"nagłówek sekcji bez daty wydania: „{naglowek}” (zamień „w przygotowaniu” na datę)")
    if "In English:" not in opis:
        bledy.append("brak akapitu „In English:” - angielska Nutka pokazuje tę samą sekcję")
    return bledy


def dane_firmy(opis: str) -> list[str]:
    """sprawdz-firmowe.js --publiczne na pliku z opisem. Brak narzędzia = błąd (wydaje się tylko z tego komputera)."""
    if not KONTROLA_FIRMY.exists():
        return [f"brak narzędzia centrali {KONTROLA_FIRMY} - bez niego nie wiadomo, czy opis nie zdradza firmy"]
    katalog = Path(tempfile.mkdtemp(prefix="nutka-opis-"))
    plik = katalog / "opis.md"
    try:
        plik.write_text(opis, encoding="utf-8")
        try:
            r = subprocess.run(["node", str(KONTROLA_FIRMY), "--publiczne", str(plik)], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=120)
        except (OSError, subprocess.TimeoutExpired) as e:
            return [f"sprawdz-firmowe.js nie ruszył: {e}"]
        if r.returncode != 0 or "CZYSTO" not in r.stdout:
            return ["dane firmy w opisie (sprawdz-firmowe.js --publiczne):\n" + (r.stdout + r.stderr).strip()]
        return []
    finally:
        plik.unlink(missing_ok=True)
        katalog.rmdir()


def main(argumenty: list[str]) -> int:
    zapisz = szkic = plik = None
    wersja = None
    reszta = list(argumenty)
    while reszta:
        a = reszta.pop(0)
        if a == "--zapisz" and reszta:
            zapisz = Path(reszta.pop(0))
        elif a == "--plik" and reszta:
            plik = Path(reszta.pop(0))
        elif a == "--szkic":
            szkic = True
        elif not a.startswith("-") and wersja is None:
            wersja = a
        else:
            print(__doc__, f"Złe wywołanie: {argumenty}", sep="\n", file=sys.stderr)
            return 2
    if bool(wersja) == bool(plik):
        print(__doc__, f"Złe wywołanie: {argumenty}", sep="\n", file=sys.stderr)
        return 2

    if plik:
        opis, skad = plik.read_text(encoding="utf-8").strip(), str(plik)
        bledy = bledy_opisu(opis)
    else:
        naglowek, opis = sekcja((KORZEN / "CHANGELOG.md").read_text(encoding="utf-8"), wersja)
        skad = f"CHANGELOG.md [{wersja}]"
        if not naglowek and not opis:
            print(f"Brak sekcji „## [{wersja}]” w CHANGELOG.md - to jest opis „Co nowego” w programie.", file=sys.stderr)
            return 1
        bledy = bledy_opisu(opis) + ([] if szkic else bledy_wydania(naglowek, opis))
    if opis:
        bledy += dane_firmy(opis)
    if bledy:
        print(f"Opis „Co nowego” ({skad}) do poprawki:", file=sys.stderr)
        for b in bledy:
            print(f"  - {b}", file=sys.stderr)
        return 1
    if zapisz:
        zapisz.write_text(opis, encoding="utf-8")  # UTF-8 bez BOM - gh release --notes-file
    print(f"Opis „Co nowego” ({skad}): OK")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
