"""Nutka - okienko: wyszukujesz albo wklejasz link (YouTube lub Spotify), dostajesz mp3 albo film mp4.

YouTube  -> yt-dlp pobiera audio i konwertuje do mp3 (ffmpeg); w trybie „Wideo” obraz + dźwięk sklejone do mp4.
Spotify  -> lista utworów (spotapi), każdy dopasowany w YouTube Music i stamtąd pobrany (spotify_lista.py).
Playlista/album z YouTube -> ta sama lista z ptaszkami (youtube_lista.py), mp3 albo mp4 wg przełącznika.
Szukaj   -> wyniki z YouTube Music (ytmusicapi), odsłuch przez ffplay. Jedno pole: fraza albo link (od 1.6.0);
            link do jednego filmu pokazuje się jako wiersz w tabeli, żeby było widać, co się pobierze.
Exe sam po cichu aktualizuje yt-dlp, ytmusicapi i spotapi (aktualizacje.py), a nową wersję programu
proponuje z GitHub Releases (aktualizacja_programu.py).

MATCODE
"""

import ctypes
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

import customtkinter as ctk

import aktualizacja_programu
import aktualizacje
import spotify_lista
import teksty
import teksty_piosenek
import youtube_lista
from teksty import t

# język interfejsu: NUTKA_JEZYK (testy) > wybór z przełącznika w nagłówku (ustawienia.json) > język Windows
teksty.ustaw(os.environ.get("NUTKA_JEZYK") or aktualizacja_programu.czytaj_ustawienia().get("jezyk"))

WERSJA = "1.8.0"  # jedyne źródło wersji: czyta ją zbuduj.ps1 (instalator, wydanie na GitHubie) i aktualizacja_programu
REPO_GITHUB = "matmiccode/nutka"  # skąd program bierze informację o nowych wersjach (GitHub Releases)
BUYCOFFEE_URL = "https://buycoffee.to/matcode"  # profil na buycoffee.to - pusty = przycisk „Postaw kawę” się nie pokazuje
STRONA_PROGRAMU = "https://matmiccode.github.io/nutka/"  # link „Strona programu” w oknie „O programie” (en: /nutka/en/)
STRONA_INSTRUKCJI = "https://matmiccode.github.io/nutka/instrukcja.html"  # ta sama strona co docs/instrukcja.html obok exe
STRONA_ZGLOSZEN = f"https://github.com/{REPO_GITHUB}/issues/new"  # „Zgłoś problem” w stopce (raport autotestu w treści)
teksty_piosenek.AGENT = f"Nutka/{WERSJA} (https://github.com/{REPO_GITHUB})"  # LRCLIB prosi o nazwę i wersję programu
DOMYSLNY_FOLDER = Path.home() / "Music" / t("Pobrane")  # po angielsku Music\Nutka
DOMYSLNY_FOLDER_WIDEO = Path.home() / "Videos" / t("Pobrane")  # filmy osobno od muzyki: Filmy\Pobrane (en: Videos\Nutka)
# jakość wideo: klucz w ustawieniach -> kolejność formatów yt-dlp (-S). Do 1080p wolimy H.264 + AAC, bo taki mp4 gra
# wszędzie (Windows, telefon, telewizor); „najwyższa” bierze też 1440p/4K, które YouTube ma tylko w VP9/AV1 -
# zostają bez przekodowania (ffmpeg tylko skleja), więc starszy telewizor może takiego pliku nie odtworzyć
JAKOSCI_WIDEO = {"najwyzsza": "res,vcodec:h264,acodec:aac", "1080p": "res:1080,vcodec:h264,acodec:aac",
                 "720p": "res:720,vcodec:h264,acodec:aac", "480p": "res:480,vcodec:h264,acodec:aac"}
NAZWY_JAKOSCI = {"najwyzsza": t("Najwyższa"), "1080p": "1080p", "720p": "720p", "480p": "480p"}  # napisy na liście
# napisy przełącznika = wartości self.tryb; format w nawiasie, żeby przed szukaniem było jasne, co wyjdzie z pobrania
TRYB_MUZYKA, TRYB_WIDEO = t("♫  Muzyka (mp3)"), t("▶  Wideo (mp4)")
DOMYSLNA_JAKOSC = "1080p"
ROWNOLEGLE_POBIERANIA = 3  # lista Spotify: ile utworów naraz
# wklejony tekst trafia jako argument do yt-dlp, więc „link” = tylko http(s) na jednym z tych hostów (rozpoznaj_zrodlo)
HOSTY_YOUTUBE = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be", "www.youtu.be"}
HOSTY_SPOTIFY = {"open.spotify.com", "play.spotify.com"}
BEZ_OKNA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CO_ILE_AKTUALIZACJE_MS = 6 * 3600 * 1000  # poza startem - gdyby okno wisiało otwarte dniami
ROZCIAGANE = ("tytul", "wykonawca", "album")  # kolumny tabeli, które dzielą wolne miejsce i skracają się do „…”
MAKS_SZEROKOSC = 1280  # szersze okno: treść pod nagłówkiem zostaje wyśrodkowana, boki wypełnia tło

# paleta Nutka - ciemny motyw w kolorach ikony (róż -> fiolet)
TLO = "#141019"          # tło okna
KARTA = "#1E1826"        # panele
POLE = "#2A2233"         # pola tekstowe, przyciski drugorzędne
OBRYS = "#3A3045"
TEKST = "#F4EEF7"
TEKST_SZARY = "#A99BB5"
AKCENT = "#E0479E"       # róż z ikony
AKCENT_NAJECHANY = "#C4358A"
WYBRANY = "#5E2656"      # zaznaczony wiersz tabeli - stonowana malina, żeby róż zostawał dla „Pobierz”
WYBRANY_NAJECHANY = "#6F2E66"
LINK = "#F08FCB"         # link w stopce - jaśniejszy róż, czytelny na ciemnym tle
BLAD = "#FF8FA8"         # wiersz, którego nie udało się pobrać
FIOLET = "#8E2FB8"       # koniec gradientu nagłówka (naglowek.png)
FONT = "Segoe UI"

SPAKOWANY = getattr(sys, "frozen", False)  # exe z PyInstallera; bez tego = python app.py z build\venv (testy)
FOLDER_PROGRAMU = Path(sys.executable).parent if SPAKOWANY else Path(__file__).parent
ZASOBY = Path(getattr(sys, "_MEIPASS", FOLDER_PROGRAMU))  # ikona itp. - w exe leżą w _internal
if SPAKOWANY:
    aktualizacje.zastosuj()  # musi być przed pierwszym importem yt_dlp/ytmusicapi

# ffmpeg/ffplay/deno: w exe leżą w narzedzia\ (przy testach z venv deno jest obok pythona)
_dodatkowe = [FOLDER_PROGRAMU / "narzedzia", Path(sys.executable).parent]
os.environ["PATH"] = os.pathsep.join([*map(str, _dodatkowe), os.environ.get("PATH", "")])
# procesy potomne exe (--yt-dlp, test aktualizacji) nie pokazują ekranu wczytywania
os.environ["PYINSTALLER_SUPPRESS_SPLASH_SCREEN"] = "1"
ENV_UTF8 = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


def zamknij_ekran_startowy():
    """Ekran wczytywania exe (PyInstaller --splash, splash.png): znika, gdy okno gotowe albo od razu w trybie
    bez okna (--autotest itd.). Procesy potomne w ogóle go nie pokazują (PYINSTALLER_SUPPRESS_SPLASH_SCREEN)."""
    try:
        import pyi_splash
        pyi_splash.close()
    except (ImportError, RuntimeError):
        pass


def narzedzie(nazwa: str) -> list[str]:
    """Początek komendy dla yt-dlp. Exe nie ma osobnego Pythona, więc woła sam siebie (--yt-dlp)."""
    if SPAKOWANY:
        return [sys.executable, f"--{nazwa}"]
    return [sys.executable, "-m", {"yt-dlp": "yt_dlp"}[nazwa]]


def wyjscie_utf8():
    """Exe z PyInstallera ignoruje PYTHONUTF8, więc polskie znaki w logu trzeba wymusić ręcznie."""
    for strumien in (sys.stdout, sys.stderr):
        if strumien is not None:
            strumien.reconfigure(encoding="utf-8", errors="replace")


def uruchom_narzedzie(przelacznik: str, argumenty: list[str]):
    """Druga strona narzedzie(): w procesie potomnym exe zamiast okna odpala yt-dlp."""
    wyjscie_utf8()
    import yt_dlp
    sys.exit(yt_dlp.main(argumenty))


def rozpoznaj_zrodlo(link: str) -> str | None:
    """„youtube” / „spotify” / None - po schemacie i hoście, nie po podciągu: tekst zaczynający się od „-” albo
    wskazujący obcy host nie może udawać linku (do yt-dlp idzie jako argument)."""
    link = link.strip()
    if link.lower().startswith("spotify:"):
        return "spotify"
    try:
        adres = urlsplit(link if "://" in link else "https://" + link)  # „youtu.be/…” bez schematu też działa
    except ValueError:
        return None
    host = (adres.hostname or "").lower()
    if adres.scheme not in ("http", "https") or not host:
        return None
    return "youtube" if host in HOSTY_YOUTUBE else "spotify" if host in HOSTY_SPOTIFY else None


def to_playlista_yt(link: str) -> bool:
    """Czysty link do playlisty/albumu (youtube.com/playlist?list=...).

    Link do pojedynczego filmu z doklejonym &list=... (np. z miksu) traktujemy jak jeden utwór.
    """
    link = link.lower()
    return "/playlist?" in link or "music.youtube.com/browse/" in link


def zbuduj_komende(link: str, folder: Path, jakosc_wideo: str | None = None) -> list[str]:
    """yt-dlp dla linku z YouTube: mp3 (domyślnie) albo film mp4 w podanej jakości (klucz z JAKOSCI_WIDEO)."""
    zrodlo = rozpoznaj_zrodlo(link)
    if zrodlo == "youtube":
        if to_playlista_yt(link):
            szablon = [
                # YT Music nazywa albumy "Album - Tytuł" - do nazwy folderu wystarczy sam tytuł
                "--replace-in-metadata", "playlist_title", "^(Album|Single|EP) - ", "",
                "-o", "%(playlist_title)s/%(playlist_index)02d - %(title)s.%(ext)s",
            ]
        else:
            # "Wykonawca - Tytuł" gdy YT Music zna wykonawcę; zwykłe filmy mają go zwykle już w tytule
            szablon = ["-o", "%(artists.0&{} - |)s%(title)s.%(ext)s", "--no-playlist"]
        if jakosc_wideo:
            # obraz i dźwięk osobno (tak YouTube trzyma wszystko powyżej 360p), ffmpeg skleja je do mp4 bez przekodowania;
            # bez okładki - w mp4 byłaby drugą ścieżką obrazu, którą część odtwarzaczy bierze za film
            format_pliku = ["-f", "bv*+ba/b", "-S", JAKOSCI_WIDEO[jakosc_wideo], "--merge-output-format", "mp4",
                            "--embed-metadata"]
        else:
            format_pliku = ["-x", "--audio-format", "mp3", "--audio-quality", "0", "--embed-thumbnail", "--embed-metadata"]
        return [
            *narzedzie("yt-dlp"),
            *format_pliku,
            # zamiast pełnego logu: tylko nasze znaczniki, które GUI rozumie
            "-q", "--no-warnings", "--ignore-config", "--no-simulate", "--color", "never",
            "--progress", "--newline",
            "--progress-template", "download:POSTEP %(progress._percent_str)s",
            "--print", "before_dl:UTWOR %(playlist_index|)s/%(n_entries|)s %(title)s",
            "--print", "after_move:PLIK %(filepath)s",
            "-P", str(folder),
            *szablon,
            "--", link,  # „--” = koniec opcji: wklejony tekst nigdy nie będzie opcją yt-dlp
        ]
    raise ValueError(t("Nieznany link - obsługiwane są YouTube i Spotify."))  # Spotify idzie przez tryb listy


# wspólne opcje pobierania jednej pozycji listy: cicho, tylko znacznik postępu dla kolumny STATUS
_OPCJE_POZYCJI = ["-q", "--no-warnings", "--ignore-config", "--color", "never", "--no-playlist", "--progress",
                  "--newline", "--progress-template", "download:POSTEP %(progress._percent_str)s"]


def _szablon_pliku(plik: Path) -> list[str]:
    """yt-dlp ma zapisać dokładnie ten plik (rozszerzenie dopisze sam); % w tytule ≠ pole szablonu yt-dlp."""
    return ["-o", str(plik.with_suffix("")).replace("%", "%%") + ".%(ext)s"]


def komenda_utworu(video_id: str, plik: Path, z_okladka: bool = False) -> list[str]:
    """Jeden utwór z listy -> dokładnie ten plik mp3. Lista Spotify: tagi i okładkę dopisze otaguj(). Lista
    z YouTube (z_okladka): okładkę i tagi wkleja yt-dlp, a otaguj() poprawia tytuł, wykonawcę, album i numer."""
    return [
        *narzedzie("yt-dlp"), "-x", "--audio-format", "mp3", "--audio-quality", "0",
        *(["--embed-thumbnail", "--embed-metadata"] if z_okladka else []),
        *_OPCJE_POZYCJI, *_szablon_pliku(plik),
        "--", f"https://music.youtube.com/watch?v={video_id}",
    ]


def komenda_wideo(video_id: str, plik: Path, jakosc: str) -> list[str]:
    """Jeden film z listy YouTube -> dokładnie ten plik mp4 w podanej jakości (klucz z JAKOSCI_WIDEO);
    format jak w zbuduj_komende()."""
    return [
        *narzedzie("yt-dlp"), "-f", "bv*+ba/b", "-S", JAKOSCI_WIDEO[jakosc], "--merge-output-format", "mp4",
        "--embed-metadata", *_OPCJE_POZYCJI, *_szablon_pliku(plik),
        "--", f"https://www.youtube.com/watch?v={video_id}",
    ]


def lista_youtube(link: str) -> spotify_lista.Lista:
    """Playlista albo album z YouTube jako Lista (youtube_lista.z_danych): sam spis pozycji z yt-dlp
    (--flat-playlist, bez wchodzenia na strony filmów, ~2 s), nic nie pobiera."""
    r = subprocess.run([*narzedzie("yt-dlp"), "-q", "--no-warnings", "--ignore-config", "--flat-playlist", "-J",
                        "--", link], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=ENV_UTF8, creationflags=BEZ_OKNA)
    if r.returncode != 0 or not r.stdout.strip():
        blad = r.stderr.strip().splitlines()
        raise ValueError(blad[-1] if blad else t("yt-dlp nic nie zwrócił"))
    return youtube_lista.z_danych(json.loads(r.stdout))


def opis_filmu(link: str) -> dict:
    """Jeden film/utwór z YouTube jako wiersz tabeli (youtube_lista.wiersz_filmu): yt-dlp -J bez pobierania, ~2 s."""
    r = subprocess.run([*narzedzie("yt-dlp"), "-q", "--no-warnings", "--ignore-config", "--no-playlist", "-J", "--", link],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV_UTF8,
                       creationflags=BEZ_OKNA)
    if r.returncode != 0 or not r.stdout.strip():
        blad = r.stderr.strip().splitlines()
        raise ValueError(blad[-1] if blad else t("yt-dlp nic nie zwrócił"))
    return youtube_lista.wiersz_filmu(json.loads(r.stdout), link)


def linki_utworu(utwor: spotify_lista.Utwor, plik: Path | None = None) -> dict:
    """Adresy wiersza listy do menu prawego klawisza: film w YouTube (gdy znany), utwór w Spotify (gdy stamtąd),
    pobrany plik (gdy już leży w folderze)."""
    return {"youtube": f"https://www.youtube.com/watch?v={utwor.youtube_id}" if utwor.youtube_id else "",
            "spotify": f"https://open.spotify.com/track/{utwor.spotify_id}" if utwor.spotify_id else "",
            "plik": plik if plik and plik.exists() else None}


def bez_nazwy_uzytkownika(tekst: str) -> str:
    """Ścieżki w raporcie autotestu zawierają nazwę konta Windows - w zgłoszeniu zastępujemy ją „~”."""
    dom = str(Path.home())
    return tekst.replace(dom, "~").replace(dom.replace("\\", "/"), "~")


def adres_zgloszenia(raport: str) -> str:
    """Strona nowego zgłoszenia na GitHubie z tytułem i raportem autotestu w treści (opis dopisuje użytkownik)."""
    tresc = t("**Co nie działa / co kliknąłem:**\n\n(opisz tutaj)\n\n**Raport autotestu:**") + f"\n```\n{raport.strip()}\n```"
    return STRONA_ZGLOSZEN + "?" + urlencode({"title": f"Nutka {WERSJA}: ", "body": tresc})


def podpis_stopki() -> str:
    """Lewy dół okna - ten sam podpis we wszystkich apkach MATCODE (APKI.md w centrali)."""
    return t("MATCODE · wersja {wersja}").format(wersja=WERSJA)


def strona_programu() -> str:
    """Link „Strona programu” w oknie „O programie” - strona w języku okna."""
    return STRONA_PROGRAMU + "en/" if teksty.jezyk() == "en" else STRONA_PROGRAMU


def _markdown_na_tekst(tekst: str) -> str:
    """THIRD-PARTY.md do okna „Licencje”: bez znaczników, tabela składników jako lista „• nazwa – licencja (do czego)”
    z adresem kodu pod spodem."""
    wiersze, naglowek_tabeli = [], True
    for linia in tekst.replace("`", "").splitlines():
        if linia.startswith("|"):
            komorki = [k.strip() for k in linia.strip("|").split("|")]
            if naglowek_tabeli or set(komorki[0]) <= set("-: "):  # pierwszy wiersz tabeli i linia „| --- |”
                naglowek_tabeli = False
                continue
            nazwa, do_czego, licencja, kod = (komorki + [""] * 4)[:4]
            wiersze.append(f"•  {nazwa} – {licencja} ({do_czego})\n     {kod}")
        else:
            wiersze.append(linia.lstrip("# ") if linia.startswith("#") else linia)
    return "\n".join(wiersze).strip()


def tekst_licencji(folder: Path) -> str:
    """Licencja Nutki (LICENSE) i składników z instalatora (THIRD-PARTY.md) - zbuduj.ps1 kładzie oba pliki obok
    Nutka.exe. Gdyby ich nie było, zostają adresy tych plików na GitHubie."""
    czesci = []
    for nazwa in ("LICENSE", "THIRD-PARTY.md"):
        try:
            czesci.append(_markdown_na_tekst((folder / nazwa).read_text(encoding="utf-8")))
        except OSError:
            czesci.append(f"https://github.com/{REPO_GITHUB}/blob/master/{nazwa}")
    return "\n\n\n".join(czesci)


_watki = threading.local()


def klient_yt_music():
    """Osobny klient YouTube Music na wątek (lista Spotify dopasowuje kilka utworów naraz)."""
    from ytmusicapi import YTMusic  # import dopiero przy pierwszym użyciu - szybszy start okna

    if not hasattr(_watki, "klient"):
        _watki.klient = YTMusic(location="PL")
    return _watki.klient


def szukaj_yt_music(fraza: str, rodzaj: str, ile: int = 15) -> list[dict]:
    """Wyniki z YouTube Music jako słowniki: tytul, wykonawca, album, czas, link. rodzaj = "Utwory" | "Albumy"
    (klucz, nie napis z przełącznika - ten bywa po angielsku)."""
    klient = klient_yt_music()
    wyniki = []
    if rodzaj == "Albumy":
        for w in klient.search(fraza, filter="albums", limit=ile)[:ile]:
            if not w.get("playlistId"):
                continue
            wyniki.append({
                "tytul": w.get("title", ""),
                "wykonawca": ", ".join(a["name"] for a in w.get("artists") or []),
                "album": " ".join(filter(None, [w.get("type"), w.get("year")])),
                "czas": "",
                "link": f"https://music.youtube.com/playlist?list={w['playlistId']}",
            })
    else:
        for w in klient.search(fraza, filter="songs", limit=ile)[:ile]:
            if not w.get("videoId"):
                continue
            wyniki.append({
                "tytul": w.get("title", ""),
                "wykonawca": ", ".join(a["name"] for a in w.get("artists") or []),
                "album": (w.get("album") or {}).get("name", ""),
                "czas": w.get("duration", ""),
                "link": f"https://music.youtube.com/watch?v={w['videoId']}",
            })
    return wyniki


def procent_postepu(tekst: str) -> float | None:
    """„POSTEP  64.0%” (nasz --progress-template dla yt-dlp) -> 64.0; None, gdy to nie jest pełna linia postępu."""
    if not tekst.startswith("POSTEP "):
        return None
    try:
        return float(tekst.split()[1].rstrip("%"))
    except (IndexError, ValueError):
        return None


# karaoke przy odsłuchu (od 1.8.0): yt-dlp podaje razem z adresem strumienia dane do szukania tekstu - tytuł do logu,
# wykonawca (pierwszy z listy; przy zwykłym filmie kanał), tytuł utworu, album, długość - a ffplay z -stats
# wypisuje na stderr zegar audio „  12.34 M-A: …” (co ~30 ms, mimo -loglevel quiet), czyli prawdziwą sekundę piosenki
POLA_STRUMIENIA = ("--print", "%(title)s", "--print", "%(artists.0,artist,creator,uploader|)s",
                   "--print", "%(track,title)s", "--print", "%(album|)s", "--print", "%(duration|0)s", "--print", "urls")
_POZYCJA_FFPLAY = re.compile(rb"\s*(-?\d+\.\d+)\s+[AMV]-[AMV]:")
ODSLUCH_ADRES_GOTOWY_S = 3.0  # adres strumienia od yt-dlp działa dopiero po tylu sekundach (wcześniej YouTube daje 403)


def dane_strumienia(wyjscie: str) -> tuple[str, str, tuple[str, str, str, int]] | None:
    """Wyjście yt-dlp z POLA_STRUMIENIA -> (tytuł, adres, (wykonawca, tytuł utworu, album, sekundy)); None = błąd."""
    linie = wyjscie.rstrip("\r\n").split("\n")
    if len(linie) < 6 or not linie[-1].startswith("http"):
        return None
    tytul, kto, co, album, dlugosc = (linia.strip() for linia in linie[:5])
    try:
        sekundy = round(float(dlugosc))
    except ValueError:
        sekundy = 0
    return tytul, linie[-1].strip(), (kto, co or tytul, album, sekundy)


def pozycja_ffplay(linia: bytes) -> float | None:
    """Linia stanu ffplay -stats -> bieżąca sekunda (zegar audio); inne linie -> None."""
    m = _POZYCJA_FFPLAY.match(linia)
    return max(0.0, float(m[1])) if m else None


def skroc_tekst(tekst: str, szer: float, czcionka) -> str:
    """Tekst mieszczący się w szer pikseli: za długi kończy się „…” po ostatnim mieszczącym się znaku
    (Tk obcina w pół litery). czcionka = tkinter.font.Font (CTkFont też nim jest)."""
    if czcionka.measure(tekst) <= szer:
        return tekst
    od, do = 0, len(tekst)  # najdłuższy początek, który z „…” się mieści
    while od < do:
        srodek = (od + do + 1) // 2
        od, do = (srodek, do) if czcionka.measure(tekst[:srodek].rstrip() + "…") <= szer else (od, srodek - 1)
    return tekst[:od].rstrip() + "…"


def ikona_kawy(bok: int, kolor: str):
    """Filiżanka z parą (przycisk kawy) - emoji w Tk renderują się źle, więc rysujemy ją sami: w 4x na siatce
    32x32, potem zmniejszenie = gładkie krawędzie. Zwraca obraz RGBA bok x bok."""
    from PIL import Image, ImageDraw
    k = bok * 4 / 32
    maska = Image.new("L", (bok * 4, bok * 4))
    rysuj = ImageDraw.Draw(maska)
    s = lambda *punkty: [v * k for v in punkty]  # noqa: E731 - siatka 32x32 -> piksele
    rysuj.rounded_rectangle(s(5, 13, 21, 26), radius=4 * k, fill=255)       # filiżanka
    rysuj.rectangle(s(5, 13, 21, 17), fill=255)                              # płaska góra
    rysuj.ellipse(s(17, 15, 27, 24), outline=255, width=round(2.4 * k))      # ucho
    rysuj.rounded_rectangle(s(3, 27.5, 25, 30), radius=1.2 * k, fill=255)    # spodek
    for x in (9.5, 15):                                                      # para
        rysuj.arc(s(x - 2, 2, x + 2, 6.5), 90, 270, fill=255, width=round(1.8 * k))
        rysuj.arc(s(x - 2, 6, x + 2, 10.5), 270, 90, fill=255, width=round(1.8 * k))
    obraz = Image.new("RGBA", (bok, bok), kolor)
    obraz.putalpha(maska.resize((bok, bok), Image.LANCZOS))
    return obraz


class Aplikacja(ctk.CTk):
    def __init__(self):
        # własny identyfikator aplikacji: pasek zadań bierze wtedy naszą ikonę, a nie ikonę pythona
        # (skróty z instalatora mają ten sam AppUserModelID - przypięcie do paska też trafia w Nutka)
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MATCODE.Nutka")
        except (AttributeError, OSError):
            pass
        ctk.set_appearance_mode("dark")  # ciemny też pasek tytułu Windows
        super().__init__(fg_color=TLO)
        self.title("Nutka – MATCODE")
        self.geometry("960x720")
        self.minsize(900, 660)  # węższe okno: opis listy wchodził na przyciski, a tabela miała 3 wiersze
        self._ustaw_ikone()

        self.kolejka: queue.Queue = queue.Queue()
        self.proces: subprocess.Popen | None = None
        self.odsluch: subprocess.Popen | None = None
        self.odsluch_nr = 0  # numer bieżącego odsłuchu; stary wątek po zmianie numeru się wycofuje
        self.linki_wynikow: dict[str, str] = {}
        self._pelne_teksty: dict[str, dict[str, str]] = {}  # iid -> pełny tytuł/wykonawca/album (w tabeli bywa „…”)
        self._skracanie = None
        # foldery, tryb (muzyka/wideo) i jakość wideo wracają z ustawienia.json (_zapisz_ustawienia_pobierania)
        ustawienia = aktualizacja_programu.czytaj_ustawienia()
        self.folder = tk.StringVar(value=ustawienia.get("folder") or str(DOMYSLNY_FOLDER))
        self.folder_wideo = tk.StringVar(value=ustawienia.get("folder_wideo") or str(DOMYSLNY_FOLDER_WIDEO))
        jakosc = ustawienia.get("jakosc_wideo")
        self.jakosc = tk.StringVar(value=NAZWY_JAKOSCI[jakosc if jakosc in NAZWY_JAKOSCI else DOMYSLNA_JAKOSC])
        self.tryb = tk.StringVar(value=TRYB_WIDEO if ustawienia.get("pobieranie") == "wideo" else TRYB_MUZYKA)
        # „Teksty do karaoke” (od 1.8.0): czy do nowych mp3 dopisywać tekst z LRCLIB; domyślnie tak jak w 1.7.0
        self.z_tekstami = tk.BooleanVar(value=ustawienia.get("teksty") is not False)
        self.link = tk.StringVar()
        self.rodzaj = tk.StringVar(value=t("Utwory"))  # napis z przełącznika; klucz daje _rodzaj_wyszukiwania()
        self._tryb_paska = "determinate"
        self._pasek_widoczny = False
        self._bok = None  # ostatnia szerokość pustych kolumn po bokach treści (_ogranicz_szerokosc)
        self._opis_listy = {"naglowek": "", "nazwa": "", "dopisek": "", "postep": ""}  # części opisu nad listą
        # tryb listy (Spotify): tabela pokazuje utwory z playlisty/albumu z ptaszkami zamiast wyników wyszukiwania
        self.lista: spotify_lista.Lista | None = None
        self.wiersze_listy: dict[str, spotify_lista.Utwor] = {}
        self.zaznaczone: set[str] = set()
        self.pobieranie_listy = False
        self.przerwij_liste = threading.Event()
        self.procesy_listy: set[subprocess.Popen] = set()
        self.okno_aktualizacji: ctk.CTkToplevel | None = None
        self.okno_o_programie: ctk.CTkToplevel | None = None
        self.okno_licencji: ctk.CTkToplevel | None = None
        self.okno_pomocy_tekstow: ctk.CTkToplevel | None = None
        # okno „Karaoke” przy odsłuchu (od 1.8.0): wątek odsłuchu numeruje utwory (_karaoke_nr), pozycja z ffplay
        # i znaleziony tekst ze starszego numeru są pomijane
        self.okno_karaoke: ctk.CTkToplevel | None = None
        self._karaoke_nr = 0
        self._karaoke_utwor: tuple | None = None  # (nr, (wykonawca, tytuł utworu, album, sekundy))
        self._karaoke_slowa: tuple | None = None  # (nr, Slowa | None) - None w krotce = nie ma tekstu
        self._karaoke_pozycja: tuple | None = None  # (nr, sekunda piosenki, time.monotonic() odczytu)
        self._karaoke_czasy: list[int] = []  # ms linijek wyświetlonego tekstu (puste = bez przewijania)
        self._karaoke_biezaca = -1
        self._karaoke_szukany: int | None = None  # numer utworu, którego tekst właśnie idzie z LRCLIB
        self._teksty_odsluchu: dict[tuple, teksty_piosenek.Slowa | None] = {}  # LRCLIB pytany raz na utwór
        self._raport_w_toku = False  # „Zgłoś problem”: autotest w tle już leci

        self._zbuduj_ui()
        self._zmien_tryb(zapisz=False)  # jakość i folder wideo widać tylko w trybie „Wideo”
        self.protocol("WM_DELETE_WINDOW", self._zamknij)
        self.after(100, self._odbierz_logi)
        self.after(150, self._kolor_paska_tytulu)
        if SPAKOWANY:
            self.after(200, self._po_ekranie_startowym)  # okno już narysowane
            self.after(3000, self._aktualizuj)

    def _kolor_paska_tytulu(self, okno=None):
        """Windows 11: pasek tytułu w kolorze tła okna (na Windows 10 po prostu ciemny - ignoruje atrybut)."""
        try:
            hwnd = ctypes.windll.user32.GetParent((okno or self).winfo_id())
            r, g, b = (int(TLO[i:i + 2], 16) for i in (1, 3, 5))
            kolor = ctypes.c_int(r | g << 8 | b << 16)  # COLORREF = 0x00BBGGRR
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(kolor), 4)  # DWMWA_CAPTION_COLOR
        except (AttributeError, OSError):
            pass

    def _ustaw_ikone(self):
        ikona = ZASOBY / "ikona.ico"
        if ikona.exists():
            self.iconbitmap(default=str(ikona))  # default = też okna dialogowe

    def _po_ekranie_startowym(self):
        zamknij_ekran_startowy()
        # ekran wczytywania PyInstallera używa tego samego Tk i gubi ikonę okna (zostaje piórko Tk) - ustawiamy ją jeszcze raz
        self._ustaw_ikone()

    # ---------- wygląd ----------

    def _przycisk(self, rodzic, tekst: str, polecenie, glowny: bool = False, **opcje) -> ctk.CTkButton:
        """Główny = różowy (Szukaj, Pobierz), reszta = ciemny z jaśniejszym najechaniem."""
        return ctk.CTkButton(
            rodzic, text=tekst, command=polecenie, corner_radius=10, height=opcje.pop("height", 36),
            fg_color=AKCENT if glowny else POLE, hover_color=AKCENT_NAJECHANY if glowny else OBRYS,
            text_color=TEKST, text_color_disabled=TEKST_SZARY,
            font=ctk.CTkFont(FONT, 14, "bold" if glowny else "normal"), **opcje)

    def _pole(self, rodzic, **opcje) -> ctk.CTkEntry:
        return ctk.CTkEntry(rodzic, height=38, corner_radius=10, border_width=1, fg_color=POLE, border_color=OBRYS,
                            text_color=TEKST, placeholder_text_color=TEKST_SZARY, font=ctk.CTkFont(FONT, 14), **opcje)

    def _pigulka(self, naglowek: ctk.CTkFrame, gradient, od_prawej: int, szer: int, wys: int, tresc, akcja,
                 szklana: bool = False) -> ctk.CTkLabel:
        """Przycisk-pigułka w nagłówku, rysowany w Pillow (2x pod DPI) na wycinku gradientu, który leży dokładnie
        pod nim - zaokrąglone rogi CTk mają jeden kolor tła, a pod pigułką gradient przechodzi z różu w fiolet,
        więc rogi wychodziły kanciaste. Biała albo „szklana” (półprzezroczysta biel = przycisk drugorzędny).
        tresc(obraz, rysuj, najechany) dorysowuje ikonę i napisy; od_prawej = odstęp od prawego brzegu okna."""
        from PIL import Image, ImageDraw
        gora_y = (84 - wys) // 2  # nagłówek ma 84 px logicznych
        przycisk = ctk.CTkLabel(naglowek, text="", width=szer, height=wys, fg_color=FIOLET, cursor="hand2")
        przycisk.place(relx=1.0, x=-od_prawej, y=gora_y, anchor="ne")
        obrazy: dict[tuple[int, bool], ctk.CTkImage] = {}
        stan = {"najechany": False}

        def narysuj(_=None):
            x = round((naglowek.winfo_width() / self._skala - od_prawej - szer) * 2)  # naglowek.png jest 2x
            klucz = (x, stan["najechany"])
            if klucz not in obrazy:
                if len(obrazy) > 40:  # przeciąganie krawędzi okna = dziesiątki pozycji
                    obrazy.clear()
                W, H = szer * 2, wys * 2
                obraz = Image.new("RGB", (W, H), FIOLET)  # za prawym końcem naglowek.png nagłówek jest FIOLET
                widoczne = min(W, gradient.width - x) if gradient is not None else 0
                if widoczne > 0:
                    obraz.paste(gradient.crop((x, gora_y * 2, x + widoczne, gora_y * 2 + H)))
                maska = Image.new("L", (W * 2, H * 2))  # podwójna rozdzielczość -> gładkie rogi po zmniejszeniu
                ImageDraw.Draw(maska).rounded_rectangle((0, 0, W * 2 - 1, H * 2 - 1), radius=H, fill=255)
                maska = maska.resize((W, H), Image.LANCZOS)
                if szklana:
                    krycie = 0.30 if stan["najechany"] else 0.18
                    obraz.paste("#FFFFFF", mask=maska.point(lambda a: int(a * krycie)))
                else:
                    obraz.paste("#F6E6F3" if stan["najechany"] else "#FFFFFF", mask=maska)
                tresc(obraz, ImageDraw.Draw(obraz), stan["najechany"])
                obrazy[klucz] = ctk.CTkImage(obraz, size=(szer, wys))
            przycisk.configure(image=obrazy[klucz])

        def najechanie(tak: bool):
            stan["najechany"] = tak
            narysuj()
        naglowek.bind("<Configure>", narysuj, add="+")
        przycisk.bind("<Button-1>", lambda _: akcja())
        przycisk.bind("<Enter>", lambda _: najechanie(True))
        przycisk.bind("<Leave>", lambda _: najechanie(False))
        return przycisk

    @staticmethod
    def _czcionka_pil(rozmiar: int):
        from PIL import ImageFont
        try:
            return ImageFont.truetype("segoeuib.ttf", rozmiar)
        except (OSError, ImportError):  # brak czcionki albo FreeType w paczce - prosty krój zamiast błędu
            return ImageFont.load_default()

    def _przyciski_naglowka(self, naglowek: ctk.CTkFrame, gradient, margines: int):
        """Prawy górny róg: „Postaw kawę autorowi / MATCODE”, obok „Instrukcja” i mała pigułka z drugim językiem
        („EN” w polskim oknie, „PL” w angielskim) - wszystkie szklane (biała pigułka była najjaśniejszym elementem
        okna i przyćmiewała „Szukaj”; róż i biel zostają dla akcji). Szerokości liczone z napisów, bo angielskie
        są dłuższe."""
        duza, mala = self._czcionka_pil(28), self._czcionka_pil(21)
        wys = 48
        napis_kawy, napis_instrukcji = t("Postaw kawę autorowi"), t("Instrukcja")
        szer_kawy = max(232, round((36 + 56 + 18 + duza.getlength(napis_kawy) + 40) / 2))
        if BUYCOFFEE_URL:
            kawka = ikona_kawy(56, "#FFFFFF")  # 2x: 28 px logicznych, po lewej od napisów

            def kawa(obraz, rysuj, _najechany):
                W, H = obraz.size
                obraz.paste(kawka, (36, (H - kawka.height) // 2 - 2), kawka)
                srodek = (36 + kawka.width + 18 + W - 40) / 2  # napisy na środku miejsca obok filiżanki
                rysuj.text((srodek, H * 0.38), napis_kawy, font=duza, fill="#FFFFFF", anchor="mm")
                rysuj.text((srodek, H * 0.72), "MATCODE", font=mala, fill="#FBE3F1", anchor="mm")
            self._pigulka(naglowek, gradient, margines, szer_kawy, wys, kawa, lambda: webbrowser.open(BUYCOFFEE_URL),
                          szklana=True)

        def instrukcja(obraz, rysuj, _najechany):
            W, H = obraz.size
            r, sx = 15, 30 + 15  # kółko z „?” po lewej
            rysuj.ellipse((sx - r, H / 2 - r, sx + r, H / 2 + r), outline="#FFFFFF", width=3)
            rysuj.text((sx, H / 2 + 1), "?", font=mala, fill="#FFFFFF", anchor="mm")
            rysuj.text(((sx + r + W - 26) / 2 + 4, H / 2), napis_instrukcji, font=duza, fill="#FFFFFF", anchor="mm")
        szer_instrukcji = max(110, round((45 + 15 + 24 + duza.getlength(napis_instrukcji) + 26 + 8) / 2))
        od_prawej = margines + (szer_kawy + 10 if BUYCOFFEE_URL else 0)
        self._pigulka(naglowek, gradient, od_prawej, szer_instrukcji, wys, instrukcja, self._otworz_instrukcje,
                      szklana=True)

        drugi = "EN" if teksty.jezyk() == "pl" else "PL"

        def jezyk(obraz, rysuj, _najechany):
            W, H = obraz.size
            rysuj.text((W / 2, H / 2), drugi, font=duza, fill="#FFFFFF", anchor="mm")
        self._pigulka(naglowek, gradient, od_prawej + szer_instrukcji + 10, 60, wys, jezyk, self._zmien_jezyk,
                      szklana=True)

    def _zmien_jezyk(self):
        """Przełącznik PL/EN: zapis w ustawieniach i ponowne uruchomienie (okno jest zbudowane z napisami na stałe)."""
        if (self.proces or self.pobieranie_listy) and not messagebox.askyesno(
                t("Język"), t("Trwa pobieranie - przerwać je i zmienić język teraz?")):
            return
        nowy = "en" if teksty.jezyk() == "pl" else "pl"
        aktualizacja_programu.zapisz_ustawienie("jezyk", nowy)
        srodowisko = {k: v for k, v in os.environ.items() if k not in ("PYINSTALLER_SUPPRESS_SPLASH_SCREEN", "NUTKA_JEZYK")}
        subprocess.Popen([sys.executable] if SPAKOWANY else [sys.executable, __file__], env=srodowisko, close_fds=True)
        self._zamknij()

    def _otworz_instrukcje(self):
        """Instrukcja = docs/instrukcja.html (po angielsku docs/en/instrukcja.html); w instalacji leży w podfolderze
        instrukcja obok Nutka.exe (kopiuje zbuduj.ps1). Otwiera się w przeglądarce i działa bez internetu;
        gdyby jej nie było - wersja online."""
        czesc = Path("en") / "instrukcja.html" if teksty.jezyk() == "en" else Path("instrukcja.html")
        for plik in (FOLDER_PROGRAMU / "instrukcja" / czesc, FOLDER_PROGRAMU / "docs" / czesc):
            if plik.exists():
                webbrowser.open(plik.resolve().as_uri())
                return
        webbrowser.open(STRONA_INSTRUKCJI.replace("/nutka/", "/nutka/en/") if teksty.jezyk() == "en" else STRONA_INSTRUKCJI)

    def _okienko(self, tytul: str, rozmiar: str, zmienne: bool = False) -> ctk.CTkToplevel:
        """Okno dialogowe w kolorach Nutki, nad głównym, z ikoną (CTk podmienia ją po ~200 ms, stąd after)."""
        okno = ctk.CTkToplevel(self, fg_color=TLO)
        okno.title(tytul)
        okno.geometry(rozmiar)
        okno.resizable(zmienne, zmienne)
        okno.transient(self)
        okno.after(250, lambda: (okno.iconbitmap(str(ZASOBY / "ikona.ico")) if (ZASOBY / "ikona.ico").exists() else None,
                                 okno.lift(), okno.focus_force()))
        return okno

    @staticmethod
    def _juz_otwarte(okno: ctk.CTkToplevel | None) -> bool:
        """Drugi klik w link nie mnoży okien - otwarte wychodzi na wierzch."""
        if okno is not None and okno.winfo_exists():
            okno.lift()
            okno.focus_force()
            return True
        return False

    def _pokaz_o_programie(self):
        """Krótkie okno ze standardu apek MATCODE: nazwa, wersja, jedno zdanie, „MATCODE · Strona programu”, „Licencje”."""
        if self._juz_otwarte(self.okno_o_programie):
            return
        okno = self.okno_o_programie = self._okienko(t("O programie"), "480x240")
        ctk.CTkLabel(okno, text="Nutka", text_color=TEKST, font=ctk.CTkFont(FONT, 22, "bold")).pack(
            anchor="w", padx=24, pady=(20, 0))
        ctk.CTkLabel(okno, text=t("wersja {wersja}").format(wersja=WERSJA), text_color=TEKST_SZARY,
                     font=ctk.CTkFont(FONT, 13)).pack(anchor="w", padx=24)
        ctk.CTkLabel(okno, text=t("Wpisz tytuł albo wklej link z YouTube lub Spotify, a dostaniesz mp3 z okładką "
                                  "albo film mp4."),
                     text_color=TEKST, font=ctk.CTkFont(FONT, 13), wraplength=430, justify="left").pack(
            anchor="w", padx=24, pady=(14, 0))
        dol = ctk.CTkFrame(okno, fg_color="transparent")
        dol.pack(fill="x", side="bottom", padx=24, pady=(0, 20))
        ctk.CTkLabel(dol, text="MATCODE  ·", text_color=TEKST_SZARY, font=ctk.CTkFont(FONT, 13)).pack(side="left")
        self._link(dol, t("Strona programu"), lambda: webbrowser.open(strona_programu()), 13).pack(side="left", padx=(7, 0))
        self._przycisk(dol, t("Licencje"), self._pokaz_licencje, width=120, height=34).pack(side="right")

    def _pokaz_pomoc_tekstow(self):
        """„?” przy „Teksty do karaoke”: co robi przełącznik, czym odtwarzać, jak zrobić karaoke. Samo okienko, bez
        odsyłania do instrukcji - kotwica w lokalnym pliku HTML ginie przy otwieraniu przez Windows."""
        if self._juz_otwarte(self.okno_pomocy_tekstow):
            return
        okno = self.okno_pomocy_tekstow = self._okienko(t("Teksty do karaoke"), "560x400")
        ctk.CTkLabel(okno, text=t("Teksty do karaoke"), text_color=TEKST, font=ctk.CTkFont(FONT, 18, "bold")).pack(
            anchor="w", padx=24, pady=(20, 6))

        def akapit(tekst: str, naglowek: bool = False, szary: bool = False):
            ctk.CTkLabel(okno, text=tekst, text_color=TEKST_SZARY if szary else TEKST, wraplength=510, justify="left",
                         font=ctk.CTkFont(FONT, 14 if naglowek else 13, "bold" if naglowek else "normal")).pack(
                anchor="w", padx=24, pady=(14 if naglowek or szary else 0, 4 if naglowek else 0))

        akapit(t("Gdy przełącznik jest włączony, Nutka dopisuje do każdego nowego mp3 tekst piosenki z otwartej bazy "
                 "LRCLIB. Jeśli baza zna też czasy linijek, obok mp3 pojawia się plik .lrc – z niego tekst przewija się "
                 "w rytm piosenki."))
        akapit(t("Czym odtwarzać"), naglowek=True)
        akapit(t("•  W Nutce: w trakcie odsłuchu kliknij „Karaoke”.\n"
                 "•  Komputer: AIMP (za darmo, po polsku).\n"
                 "•  Telefon z Androidem: Musicolet (za darmo, bez reklam) albo Poweramp.\n"
                 "Wiele innych odtwarzaczy pokaże sam tekst, bez przewijania."))
        akapit(t("Karaoke krok po kroku"), naglowek=True)
        akapit(t("1.  Pobierz piosenki z włączonym przełącznikiem.\n"
                 "2.  Na telefon albo pendrive kopiuj mp3 razem z plikiem .lrc – w jednym folderze, z tą samą nazwą.\n"
                 "3.  Włącz piosenkę i otwórz w odtwarzaczu widok tekstu."))
        akapit(t("Nie każdy utwór jest w bazie – wtedy plik zostaje bez tekstu. Głosu wokalisty Nutka nie wycina."),
               szary=True)

    def _pokaz_licencje(self):
        """LICENSE i THIRD-PARTY.md w oknie z przewijaniem (plik .md nie ma w Windows domyślnego programu)."""
        if self._juz_otwarte(self.okno_licencji):
            return
        okno = self.okno_licencji = self._okienko(t("Licencje"), "720x560", zmienne=True)
        tresc = ctk.CTkTextbox(okno, corner_radius=10, fg_color=KARTA, text_color=TEKST_SZARY,
                               font=ctk.CTkFont(FONT, 13), wrap="word")
        tresc.pack(fill="both", expand=True, padx=16, pady=16)
        tresc.insert("end", tekst_licencji(FOLDER_PROGRAMU))
        tresc.configure(state="disabled")

    def _styl_tabeli(self):
        """Tabela wyników to ttk.Treeview (CustomTkinter nie ma tabeli) - ubieramy ją w te same kolory."""
        try:
            skala = self._get_window_scaling()
        except AttributeError:
            skala = 1.0
        self._skala = skala  # Treeview liczy w pikselach fizycznych - szerokości kolumn też trzeba przeskalować
        styl = ttk.Style(self)
        styl.theme_use("clam")  # tylko "clam" pozwala przemalować nagłówki kolumn
        styl.layout("Nutka.Treeview", [("Nutka.Treeview.treearea", {"sticky": "nswe"})])  # bez ramki
        self._czcionka_wierszy = tkfont.Font(self, family=FONT, size=11)  # ta sama co w wierszach - do skracania „…”
        styl.configure("Nutka.Treeview", background=KARTA, fieldbackground=KARTA, foreground=TEKST,
                       rowheight=int(32 * skala), borderwidth=0, font=self._czcionka_wierszy)
        styl.map("Nutka.Treeview", background=[("selected", WYBRANY)], foreground=[("selected", "#FFFFFF")])
        # padding nagłówka = wcięcie tekstu w komórkach, inaczej nazwy kolumn stoją kilka pikseli obok treści
        styl.configure("Nutka.Treeview.Heading", background=KARTA, foreground=TEKST_SZARY, relief="flat",
                       borderwidth=0, font=(FONT, 10, "bold"), padding=(4, int(6 * skala)))
        styl.map("Nutka.Treeview.Heading", background=[("active", KARTA)])

    def _zbuduj_ui(self):
        self._styl_tabeli()
        # treść (wiersze 1-6) siedzi w kolumnie 1: przy szerokim oknie dostaje najwyżej MAKS_SZEROKOSC, nadmiar
        # idzie do pustych kolumn 0 i 2 (_ogranicz_szerokosc) - pola rozciągnięte na 1900 px wyglądały pusto
        self.columnconfigure(1, weight=1)
        self.bind("<Configure>", self._ogranicz_szerokosc, add="+")
        margines = 18

        # --- nagłówek: gradient z nutką i nazwą (naglowek.png; nadmiar po prawej przycięty, dalej kolor FIOLET) ---
        naglowek = ctk.CTkFrame(self, height=84, corner_radius=0, fg_color=FIOLET)
        naglowek.grid(row=0, column=0, columnspan=3, sticky="ew")
        naglowek.grid_propagate(False)
        plik_naglowka = ZASOBY / ("naglowek-en.png" if teksty.jezyk() == "en" else "naglowek.png")  # podpis pod nazwą
        obraz = None
        if plik_naglowka.exists():
            from PIL import Image
            obraz = Image.open(plik_naglowka).convert("RGB")
            ctk.CTkLabel(naglowek, text="", image=ctk.CTkImage(obraz, size=(obraz.width // 2, obraz.height // 2))
                         ).place(x=0, y=0)
        self._przyciski_naglowka(naglowek, obraz, margines)

        # --- wyszukiwarka ---
        wiersz_szukaj = ctk.CTkFrame(self, fg_color="transparent")
        wiersz_szukaj.grid(row=1, column=1, sticky="ew", padx=margines, pady=(margines, 10))
        wiersz_szukaj.columnconfigure(1, weight=1)
        # „Muzyka / Wideo” na początku wiersza (od 1.8.0; przy „Zapisz do” ginął): już przy szukaniu widać, co wyjdzie
        # z pobrania. Przy wideo lista jakości przy „Zapisz do”, a pole „Zapisz do” pokazuje folder filmów (_zmien_tryb)
        self.przelacznik_trybu = ctk.CTkSegmentedButton(
            wiersz_szukaj, values=[TRYB_MUZYKA, TRYB_WIDEO], variable=self.tryb, command=lambda _: self._zmien_tryb(),
            height=38, corner_radius=10, fg_color=POLE, unselected_color=POLE, unselected_hover_color=OBRYS,
            selected_color=WYBRANY, selected_hover_color=WYBRANY_NAJECHANY, text_color=TEKST,
            text_color_disabled=TEKST_SZARY, font=ctk.CTkFont(FONT, 13))
        self.przelacznik_trybu.grid(row=0, column=0, padx=(0, 10))
        # krótko, bo pole dzieli wiersz z przełącznikiem; pełny opis jest na pustej tabeli (_pokaz_pusta)
        self.pole_szukaj = self._pole(wiersz_szukaj, placeholder_text=t("Tytuł, wykonawca albo link"))
        self.pole_szukaj.grid(row=0, column=1, sticky="ew")
        self.pole_szukaj.bind("<Return>", lambda _: self.szukaj())
        self.after(300, self.pole_szukaj.focus)
        # jedno pole na wszystko (od 1.6.0): fraza do wyszukania albo link; „Wklej” = schowek do pola + Enter
        self._przycisk(wiersz_szukaj, t("Wklej"), self._wklej, width=90, height=38).grid(row=0, column=2, padx=(10, 0))
        ctk.CTkSegmentedButton(
            wiersz_szukaj, values=[t("Utwory"), t("Albumy")], variable=self.rodzaj, height=38, corner_radius=10,
            fg_color=POLE, unselected_color=POLE, unselected_hover_color=OBRYS, selected_color=WYBRANY,
            selected_hover_color=WYBRANY_NAJECHANY, text_color=TEKST, font=ctk.CTkFont(FONT, 13),
        ).grid(row=0, column=3, padx=(10, 0))
        self.przycisk_szukaj = self._przycisk(wiersz_szukaj, t("Szukaj"), self.szukaj, glowny=True, width=110, height=38)
        self.przycisk_szukaj.grid(row=0, column=4, padx=(10, 0))

        # --- wyniki ---
        karta_wynikow = ctk.CTkFrame(self, fg_color=KARTA, corner_radius=14)
        karta_wynikow.grid(row=2, column=1, sticky="nsew", padx=margines)
        karta_wynikow.columnconfigure(0, weight=1)
        karta_wynikow.rowconfigure(1, weight=1)
        self.rowconfigure(2, weight=1)  # całe wolne miejsce w pionie dostaje tabela (log ma stałą wysokość)

        # pasek trybu listy (Spotify) - widoczny tylko, gdy tabela pokazuje playlistę/album
        self.pasek_listy = ctk.CTkFrame(karta_wynikow, fg_color="transparent")
        self.pasek_listy.grid(row=0, column=0, columnspan=2, sticky="ew", padx=14, pady=(12, 0))
        # przyciski pakowane przed opisem: pack przydziela miejsce w kolejności pakowania, więc długi tytuł playlisty
        # nie wypycha ich za krawędź - opis dostaje resztę i skraca się do „…” (_ustaw_opis_listy)
        maly_przycisk = dict(width=10, height=30)
        self._przycisk(self.pasek_listy, t("Zamknij listę"), self.zamknij_liste, **maly_przycisk).pack(side="right")
        self._przycisk(self.pasek_listy, t("Odznacz wszystko"), lambda: self._zaznacz_wszystko(False),
                       **maly_przycisk).pack(side="right", padx=6)
        self._przycisk(self.pasek_listy, t("Zaznacz wszystko"), lambda: self._zaznacz_wszystko(True),
                       **maly_przycisk).pack(side="right")
        self._czcionka_opisu = ctk.CTkFont(FONT, 14, "bold")
        self.opis_listy = ctk.CTkLabel(self.pasek_listy, text="", text_color=TEKST, anchor="w", width=1,
                                       font=self._czcionka_opisu)
        self.opis_listy.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.opis_listy.bind("<Configure>", lambda _: self._ustaw_opis_listy(), add="+")
        self.pasek_listy.grid_remove()

        # szerokości minimalne - wolne miejsce dostają tytuł/wykonawca/album (stretch); razem muszą się zmieścić
        # w najwęższym oknie także w trybie listy (z ptaszkiem i statusem), inaczej CZAS/STATUS uciekają za krawędź
        kolumny = {"wybor": ("", 36), "tytul": (t("Tytuł"), 170), "wykonawca": (t("Wykonawca"), 120),
                   "album": (t("Album"), 120), "czas": (t("Czas"), 56), "status": (t("Status"), 140)}
        self.wyniki = ttk.Treeview(karta_wynikow, columns=list(kolumny), show="headings", height=4,
                                   selectmode="browse", style="Nutka.Treeview")
        self._szerokosci = {klucz: szer for klucz, (_, szer) in kolumny.items()}
        for klucz, (naglowek_kol, szer) in kolumny.items():
            kotwica = {"czas": "e", "wybor": "center"}.get(klucz, "w")
            self.wyniki.heading(klucz, text=naglowek_kol, anchor=kotwica)
            self.wyniki.column(klucz, width=szer, anchor=kotwica, stretch=False)  # rozkład robi _dopasuj_kolumny
        self.wyniki.heading("wybor", text="✓", command=self._przelacz_wszystkie)  # ☑ renderował się krzywo
        self._pokaz_kolumny(("tytul", "wykonawca", "album", "czas"))  # tryb wyszukiwania
        self.wyniki.tag_configure("parzysty", background="#231C2C")  # delikatne paski co drugi wiersz
        self.wyniki.tag_configure("odznaczony", foreground=TEKST_SZARY)
        self.wyniki.tag_configure("blad", foreground=BLAD)  # po tagu odznaczony - nieudany wiersz zawsze widać
        self.wyniki.grid(row=1, column=0, sticky="nsew", padx=(12, 0), pady=10)
        suwak_wyn = ctk.CTkScrollbar(karta_wynikow, command=self.wyniki.yview, button_color=OBRYS,
                                     button_hover_color=AKCENT)
        suwak_wyn.grid(row=1, column=1, sticky="ns", padx=4, pady=10)
        self.wyniki.configure(yscrollcommand=suwak_wyn.set)
        self.wyniki.bind("<<TreeviewSelect>>", self._wybrano_wynik)
        self.wyniki.bind("<Double-1>", self._dwuklik)
        self.wyniki.bind("<Button-1>", self._klik_w_tabeli, add="+")
        self.wyniki.bind("<Button-3>", self._menu_tabeli)  # kopiuj link, otwórz w YouTube/Spotify, pokaż plik
        self.wyniki.bind("<Configure>", lambda _: self._dopasuj_kolumny(), add="+")
        # pusta tabela = zachęta: co zrobić najpierw, pod spodem jak obsługiwać wyniki
        # zasłania całą kartę razem z nagłówkami kolumn (nagłówki nad pustką wyglądały na niedokończone)
        self.pusta_tabela = ctk.CTkFrame(karta_wynikow, fg_color=KARTA, bg_color=TLO, corner_radius=14)  # bg = rogi karty
        srodek = ctk.CTkFrame(self.pusta_tabela, fg_color="transparent")
        srodek.place(relx=0.5, rely=0.47, anchor="center")
        ctk.CTkLabel(srodek, text="♫", text_color=AKCENT, font=ctk.CTkFont(FONT, 34)).pack()
        self.pusta_tytul = ctk.CTkLabel(srodek, text="", text_color=TEKST, font=ctk.CTkFont(FONT, 17, "bold"))
        self.pusta_tytul.pack(pady=(2, 6))
        self.pusta_opis = ctk.CTkLabel(srodek, text="", text_color=TEKST_SZARY, font=ctk.CTkFont(FONT, 13),
                                       justify="center")
        self.pusta_opis.pack()
        self._pokaz_pusta()

        # --- folder (od 1.6.0 bez osobnego pola „Link”: link wkleja się w pole u góry; przełącznik Muzyka/Wideo
        # od 1.8.0 przy wyszukiwarce - przy folderze ginął) ---
        karta_zapisu = ctk.CTkFrame(self, fg_color="transparent")
        karta_zapisu.grid(row=3, column=1, sticky="ew", padx=margines, pady=(12, 0))
        karta_zapisu.columnconfigure(1, weight=1)
        opis = dict(text_color=TEKST_SZARY, font=ctk.CTkFont(FONT, 13))
        ctk.CTkLabel(karta_zapisu, text=t("Zapisz do"), **opis).grid(row=0, column=0, sticky="w", padx=(2, 12))
        self.pole_folder = self._pole(karta_zapisu, textvariable=self.folder)
        self.pole_folder.grid(row=0, column=1, sticky="ew")
        self.wybor_jakosci = ctk.CTkOptionMenu(
            karta_zapisu, values=list(NAZWY_JAKOSCI.values()), variable=self.jakosc, width=112, height=38,
            corner_radius=10, fg_color=POLE, button_color=POLE, button_hover_color=OBRYS, text_color=TEKST,
            dropdown_fg_color=KARTA, dropdown_hover_color=WYBRANY, dropdown_text_color=TEKST,
            font=ctk.CTkFont(FONT, 13), dropdown_font=ctk.CTkFont(FONT, 13),
            command=lambda _: self._zapisz_ustawienia_pobierania())
        self.wybor_jakosci.grid(row=0, column=2, padx=(10, 0))
        # to samo miejsce co lista jakości: przy muzyce przełącznik tekstów, przy wideo jakość (_zmien_tryb);
        # tekst dostają tylko mp3
        self.ramka_tekstow = ctk.CTkFrame(karta_zapisu, fg_color="transparent")
        self.ramka_tekstow.grid(row=0, column=2, padx=(14, 0))
        ctk.CTkSwitch(self.ramka_tekstow, text=t("Teksty do karaoke"), variable=self.z_tekstami,
                      command=self._zapisz_ustawienia_pobierania, switch_width=38, switch_height=20,
                      fg_color=OBRYS, progress_color=WYBRANY, button_color=TEKST, button_hover_color="#FFFFFF",
                      text_color=TEKST, font=ctk.CTkFont(FONT, 13)).pack(side="left")
        # „?” = okienko: co robi przełącznik, czym odtwarzać teksty, jak zrobić karaoke (_pokaz_pomoc_tekstow)
        ctk.CTkButton(self.ramka_tekstow, text="?", command=self._pokaz_pomoc_tekstow, width=26, height=26, corner_radius=13,
                      fg_color=POLE, hover_color=OBRYS, text_color=TEKST, font=ctk.CTkFont(FONT, 13, "bold")
                      ).pack(side="left", padx=(6, 0))
        self._przycisk(karta_zapisu, t("Wybierz…"), self._wybierz_folder, width=120, height=38).grid(
            row=0, column=3, padx=(10, 0))

        # --- przyciski i pasek postępu ---
        przyciski = ctk.CTkFrame(self, fg_color="transparent")
        przyciski.grid(row=4, column=1, sticky="ew", padx=margines, pady=14)
        self.przycisk_pobierz = self._przycisk(przyciski, t("Pobierz mp3"), self.pobierz, glowny=True, width=150, height=42)
        self.przycisk_pobierz.pack(side="left")
        self.przycisk_odsluch = self._przycisk(przyciski, t("▶  Odsłuchaj"), self.odsluchaj, width=130, height=42)
        self.przycisk_odsluch.pack(side="left", padx=(10, 0))
        # „Następny” pojawia się tylko podczas odsłuchu (_pokaz_odsluch) - stale wyszarzony był martwym elementem
        self.przycisk_nastepny = self._przycisk(przyciski, t("Następny  ›"), self._nastepny, width=110, height=42)
        # „Karaoke” też tylko podczas odsłuchu: okno z tekstem i podświetloną bieżącą linijką (_pokaz_karaoke)
        self.przycisk_karaoke = self._przycisk(przyciski, t("Karaoke"), self._pokaz_karaoke, width=100, height=42)
        self._przycisk(przyciski, t("Otwórz folder"), self._otworz_folder, width=130, height=42).pack(side="left", padx=(6, 0))
        # w spoczynku pasek ma kolor tła (_schowaj_postep) - szara kreska wyglądała jak ozdobny separator;
        # obok napis: procent albo „3/12” przy liście
        self.postep_tekst = ctk.CTkLabel(przyciski, text="", width=52, anchor="e", text_color=TEKST_SZARY,
                                         font=ctk.CTkFont(FONT, 12))
        self.postep_tekst.pack(side="right")
        self.pasek = ctk.CTkProgressBar(przyciski, height=6, corner_radius=3, fg_color=TLO, progress_color=TLO,
                                        mode="determinate")
        self.pasek.set(0)
        self.pasek.pack(side="left", fill="x", expand=True, padx=(18, 8))

        # --- log ---
        # wysokość = równe 3 linie + marginesy (tekst stoi corner_radius od brzegu), inaczej po przewinięciu
        # pierwsza widoczna linia była ucięta w połowie
        czcionka_logu = ctk.CTkFont(FONT, 13)
        wys_logu = 3 * czcionka_logu.metrics("linespace") + 2 * 14  # CTkFont liczy w pikselach logicznych, jak height
        self.log = ctk.CTkTextbox(self, height=wys_logu, corner_radius=14, fg_color=KARTA, text_color=TEKST_SZARY,
                                  font=czcionka_logu, wrap="word", state="disabled",
                                  scrollbar_button_color=OBRYS, scrollbar_button_hover_color=AKCENT)
        self.log.grid(row=5, column=1, sticky="ew", padx=margines)

        # --- stopka: wspólny układ apek MATCODE - podpis z wersją po lewej, linki po prawej ---
        # (wersja yt-dlp nie jest już na ekranie - ma ją raport autotestu z „Zgłoś problem”)
        stopka = ctk.CTkFrame(self, fg_color="transparent")
        stopka.grid(row=6, column=1, sticky="ew", padx=margines + 2, pady=(8, 10))
        maly = dict(text_color=TEKST_SZARY, font=ctk.CTkFont(FONT, 12))
        ctk.CTkLabel(stopka, text=podpis_stopki(), **maly).pack(side="left")
        linki = [(t("Sprawdź aktualizacje"), lambda: self.sprawdz_wersje_programu(recznie=True)),
                 (t("O programie"), self._pokaz_o_programie),
                 # autotest w tle, raport do schowka i strona nowego zgłoszenia na GitHubie z raportem w treści
                 (t("Zgłoś problem"), self._zglos_problem)]
        for nr, (napis, akcja) in enumerate(reversed(linki)):  # side="right" układa od prawej krawędzi
            if nr:
                ctk.CTkLabel(stopka, text="·", **maly).pack(side="right", padx=7)
            self._link(stopka, napis, akcja).pack(side="right")

    @staticmethod
    def _link(rodzic, tekst: str, akcja, rozmiar: int = 12) -> ctk.CTkLabel:
        """Napis, który działa jak link: jaśniejszy róż, podkreślenie po najechaniu."""
        zwykla, podkreslona = ctk.CTkFont(FONT, rozmiar), ctk.CTkFont(FONT, rozmiar, underline=True)
        link = ctk.CTkLabel(rodzic, text=tekst, cursor="hand2", text_color=LINK, font=zwykla)
        link.bind("<Button-1>", lambda _: akcja())
        link.bind("<Enter>", lambda _: link.configure(font=podkreslona))
        link.bind("<Leave>", lambda _: link.configure(font=zwykla))
        return link

    # ---------- ciche aktualizacje (tylko exe) ----------

    def _aktualizuj(self):
        threading.Thread(target=self._aktualizuj_w_tle, daemon=True).start()
        self.after(CO_ILE_AKTUALIZACJE_MS, self._aktualizuj)

    def _aktualizuj_w_tle(self):
        self.sprawdz_wersje_programu()  # nowa wersja Nutki na GitHubie -> okienko z propozycją
        try:
            nowe = aktualizacje.aktualizuj(narzedzie("yt-dlp")[:1])
            if nowe:
                aktualizacje.zapisz_log(f"zaktualizowano: {nowe}")
        except Exception as e:
            # brak internetu / PyPI zablokowane / zła wersja - zostaje to, co działa
            aktualizacje.zapisz_log(f"bez zmian, błąd: {e!r}")

    # ---------- aktualizacja samego programu (GitHub Releases) ----------

    def sprawdz_wersje_programu(self, recznie: bool = False):
        """Automatycznie: w tle i po cichu. Ręcznie (link w stopce): z komunikatem także, gdy brak nowej."""
        def w_tle():
            try:
                wydanie = aktualizacja_programu.do_zaproponowania(REPO_GITHUB, WERSJA, recznie)
            except Exception as e:
                wydanie = None
                if recznie:
                    self.kolejka.put(("log", t("✖ Nie udało się sprawdzić aktualizacji: {e}").format(e=e)))
                    return
            if wydanie:
                self.kolejka.put(("nowa_wersja", wydanie))
            elif recznie:
                self.kolejka.put(("log", t("✔ Masz najnowszą wersję Nutki ({wersja}).").format(wersja=WERSJA)))
        if recznie:
            self._dopisz(t("Sprawdzam, czy jest nowa wersja Nutki…"))
        threading.Thread(target=w_tle, daemon=True).start()

    def _pokaz_nowa_wersje(self, wydanie: dict):
        if self.okno_aktualizacji is not None and self.okno_aktualizacji.winfo_exists():
            return
        okno = self.okno_aktualizacji = self._okienko(t("Aktualizacja Nutki"), "560x430")
        ctk.CTkLabel(okno, text=t("Dostępna jest nowa wersja Nutki {wersja}").format(wersja=wydanie["wersja"]),
                     text_color=TEKST, font=ctk.CTkFont(FONT, 18, "bold")).pack(anchor="w", padx=22, pady=(20, 2))
        ctk.CTkLabel(okno, text=t("Masz wersję {wersja}. Aktualizacja zajmie około minuty, Twoje pliki zostają.").format(wersja=WERSJA),
                     text_color=TEKST_SZARY, font=ctk.CTkFont(FONT, 13)).pack(anchor="w", padx=22)
        ctk.CTkLabel(okno, text=t("Co nowego:"), text_color=TEKST, font=ctk.CTkFont(FONT, 13, "bold")).pack(
            anchor="w", padx=22, pady=(14, 4))
        # przyciski pakowane przed opisem: pack przydziela miejsce w kolejności, więc opis (expand) bierze resztę
        # i nad przyciskami nie zostaje pusta dziura
        przyciski = ctk.CTkFrame(okno, fg_color="transparent")
        przyciski.pack(fill="x", padx=22, pady=(16, 18), side="bottom")
        opis = ctk.CTkTextbox(okno, corner_radius=10, fg_color=KARTA, text_color=TEKST_SZARY,
                              font=ctk.CTkFont(FONT, 13), wrap="word")
        opis.pack(fill="both", expand=True, padx=22)
        # opis wydania = treść sekcji z CHANGELOG bez nagłówka „## [x.y.z]” (tak publikuje zbuduj.ps1)
        tresc = re.sub(r"^#+\s*", "", wydanie["opis"].strip(), flags=re.M).replace("**", "")
        tresc = re.sub(r"^\s*[-*]\s+", "•  ", tresc, flags=re.M)  # markdownowe punkty -> kropki
        opis.insert("end", tresc or t("Poprawki i ulepszenia."))
        opis.configure(state="disabled")
        pasek = ctk.CTkProgressBar(okno, height=8, fg_color=POLE, progress_color=AKCENT)
        pasek.set(0)
        stan = ctk.CTkLabel(okno, text="", text_color=TEKST_SZARY, font=ctk.CTkFont(FONT, 12))

        def pomin():
            aktualizacja_programu.zapisz_ustawienie("pominieta_wersja", wydanie["wersja"])
            okno.destroy()

        def zaktualizuj():
            if (self.proces or self.pobieranie_listy) and not messagebox.askyesno(
                    t("Aktualizacja"), t("Trwa pobieranie - przerwać je i zaktualizować teraz?"), parent=okno):
                return
            for p in przyciski.winfo_children():
                p.configure(state="disabled")
            pasek.pack(fill="x", padx=22, pady=(14, 2))
            stan.pack(anchor="w", padx=22)
            stan.configure(text=t("Pobieram nową wersję…"))

            def w_tle():
                try:
                    plik = aktualizacja_programu.pobierz_instalator(
                        wydanie, lambda p: self.kolejka.put(("aktualizacja_postep", (pasek, stan, p))))
                    self.kolejka.put(("aktualizacja_gotowa", plik))
                except Exception as e:
                    self.kolejka.put(("aktualizacja_blad", (okno, str(e))))
            threading.Thread(target=w_tle, daemon=True).start()

        self._przycisk(przyciski, t("Zaktualizuj teraz"), zaktualizuj, glowny=True, width=170).pack(side="right")
        self._przycisk(przyciski, t("Przypomnij później"), okno.destroy, width=10).pack(side="right", padx=8)
        self._przycisk(przyciski, t("Pomiń tę wersję"), pomin, width=10).pack(side="left")

    def _zainstaluj_aktualizacje(self, plik: Path):
        """Instalator /SILENT sam zamknie, zainstaluje i uruchomi nową wersję - my tylko znikamy."""
        aktualizacja_programu.uruchom_instalator(plik)
        self._zamknij()

    # ---------- schowek, folder, log ----------

    def _wklej(self):
        """Schowek do pola u góry i od razu Enter: link = lista albo podgląd filmu, zwykły tekst = wyszukiwanie."""
        try:
            tekst = self.clipboard_get().strip()
        except tk.TclError:
            return
        self.pole_szukaj.delete(0, "end")
        self.pole_szukaj.insert(0, tekst)
        self.szukaj()

    def _wideo(self) -> bool:
        return self.tryb.get() == TRYB_WIDEO

    def _jakosc_wideo(self) -> str:
        """Klucz z JAKOSCI_WIDEO dla napisu wybranego na liście."""
        return next((klucz for klucz, napis in NAZWY_JAKOSCI.items() if napis == self.jakosc.get()), DOMYSLNA_JAKOSC)

    def _zmienna_folderu(self) -> tk.StringVar:
        """Pole „Zapisz do” pokazuje folder muzyki albo filmów - zależnie od przełącznika."""
        return self.folder_wideo if self._wideo() else self.folder

    def _zmien_tryb(self, zapisz: bool = True):
        """Przełącznik „Muzyka / Wideo”: lista jakości i folder filmów tylko przy wideo, napis na „Pobierz”."""
        wideo = self._wideo()
        if wideo:
            self.ramka_tekstow.grid_remove()
            self.wybor_jakosci.grid()
        else:
            self.wybor_jakosci.grid_remove()
            self.ramka_tekstow.grid()
        self.pole_folder.configure(textvariable=self._zmienna_folderu())
        if not self.lista:  # w trybie listy przycisk ma swój napis („Pobierz zaznaczone (N)” / „Zatrzymaj”)
            self.przycisk_pobierz.configure(text=t("Pobierz wideo") if wideo else t("Pobierz mp3"))
        elif self.lista.zrodlo == "youtube" and not self.pobieranie_listy:
            self._oznacz_posiadane()  # lista z YouTube: mp3 albo mp4, inny folder - inne „masz już”
        if zapisz:
            self._zapisz_ustawienia_pobierania()

    def _zapisz_ustawienia_pobierania(self):
        aktualizacja_programu.zapisz_ustawienia({
            "folder": self.folder.get().strip(), "folder_wideo": self.folder_wideo.get().strip(),
            "pobieranie": "wideo" if self._wideo() else "muzyka", "jakosc_wideo": self._jakosc_wideo(),
            "teksty": self.z_tekstami.get()})

    def _wybierz_folder(self):
        zmienna = self._zmienna_folderu()
        wybrany = filedialog.askdirectory(initialdir=zmienna.get())
        if wybrany:
            zmienna.set(wybrany)
            self._zapisz_ustawienia_pobierania()

    def _otworz_folder(self):
        folder = Path(self._zmienna_folderu().get())
        folder.mkdir(parents=True, exist_ok=True)
        os.startfile(folder)

    def _dopisz(self, tekst: str):
        self.log.configure(state="normal")
        self.log.insert("end", tekst + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    # ---------- wyszukiwarka ----------

    def szukaj(self):
        fraza = self.pole_szukaj.get().strip()
        if not fraza:
            return
        if rozpoznaj_zrodlo(fraza):  # link: lista (Spotify, playlista/album z YouTube) albo podgląd jednego filmu
            self.link.set(fraza)
            if not self._wczytaj_liste(fraza):
                self.wczytaj_film(fraza)
            return
        self.przycisk_szukaj.configure(state="disabled")
        self._dopisz(t("🔍 Szukam: {fraza}").format(fraza=fraza))
        rodzaj = "Albumy" if self.rodzaj.get() == t("Albumy") else "Utwory"  # klucz, nie napis z przełącznika
        threading.Thread(target=self._szukaj_w_tle, args=(fraza, rodzaj), daemon=True).start()

    def _szukaj_w_tle(self, fraza: str, rodzaj: str):
        try:
            self.kolejka.put(("wyniki", szukaj_yt_music(fraza, rodzaj)))
        except Exception as e:
            self.kolejka.put(("log", t("✖ Wyszukiwanie nie wyszło: {e}").format(e=e)))
            self.kolejka.put(("wyniki", None))

    def _pokaz_wyniki(self, wyniki: list[dict] | None):
        self.przycisk_szukaj.configure(state="normal")
        if wyniki is None:
            return
        if self.lista:
            if self.pobieranie_listy:
                self._dopisz(t("Najpierw poczekaj na koniec pobierania listy (albo kliknij „Zatrzymaj”)."))
                return
            self.zamknij_liste()
        self._wyczysc_tabele()
        self.linki_wynikow.clear()
        for i, w in enumerate(wyniki):
            iid = self._wstaw_wiersz(i, w["tytul"], w["wykonawca"], w["album"], w["czas"])
            self.linki_wynikow[iid] = w["link"]
        if wyniki:
            self.pusta_tabela.place_forget()
            if len(wyniki) == 1:  # podgląd wklejonego linku (wczytaj_film): od razu zaznaczony = cel „Pobierz”
                self.wyniki.selection_set(iid)
        else:
            self._pokaz_pusta(t("Nic nie znaleziono"), t("Sprawdź pisownię albo wpisz samego wykonawcę.\n"
                                                          "Szukasz całej płyty? Przełącz na „Albumy”."))

    def _wybrano_wynik(self, _=None):
        zaznaczone = self.wyniki.selection()
        if zaznaczone:
            if not self.lista:  # w trybie listy pole „Link” zostaje linkiem do playlisty
                self.link.set(self.linki_wynikow[zaznaczone[0]])
            if self.przycisk_odsluch.cget("text").startswith("■"):  # coś gra -> przełącz na nowy utwór
                self._zatrzymaj_odsluch()
                self.odsluchaj()

    def _dwuklik(self, zdarzenie):
        if self.lista:  # lista: dwuklik = zaznacz/odznacz
            wiersz = self.wyniki.identify_row(zdarzenie.y)
            if wiersz:
                self._przelacz(wiersz)
        else:
            self.pobierz()

    def _klik_w_tabeli(self, zdarzenie):
        """Lista: klik w kolumnę z ptaszkiem przełącza utwór."""
        if self.lista and self.wyniki.identify_region(zdarzenie.x, zdarzenie.y) == "cell" \
                and self.wyniki.identify_column(zdarzenie.x) == "#1":
            wiersz = self.wyniki.identify_row(zdarzenie.y)
            if wiersz:
                self._przelacz(wiersz)

    def _menu_tabeli(self, zdarzenie):
        """Prawy klik na wierszu: kopiuj link, otwórz w YouTube / Spotify, pokaż pobrany plik w folderze."""
        iid = self.wyniki.identify_row(zdarzenie.y)
        if not iid:
            return
        self.wyniki.selection_set(iid)
        linki = self._linki_wiersza(iid)
        if not (linki["youtube"] or linki["spotify"]):
            return
        menu = tk.Menu(self, tearoff=0, bg=KARTA, fg=TEKST, activebackground=WYBRANY, activeforeground=TEKST,
                       relief="flat", bd=0, font=(FONT, 10))
        menu.add_command(label=t("Kopiuj link"), command=lambda: self._do_schowka(linki["youtube"] or linki["spotify"]))
        if linki["youtube"]:
            menu.add_command(label=t("Otwórz w YouTube"), command=lambda: webbrowser.open(linki["youtube"]))
        if linki["spotify"]:
            menu.add_command(label=t("Otwórz w Spotify"), command=lambda: webbrowser.open(linki["spotify"]))
        if linki["plik"]:
            menu.add_separator()
            menu.add_command(label=t("Pokaż plik w folderze"),
                             command=lambda: subprocess.Popen(f'explorer /select,"{linki["plik"]}"'))
        try:
            menu.tk_popup(zdarzenie.x_root, zdarzenie.y_root)
        finally:
            menu.grab_release()

    def _linki_wiersza(self, iid: str) -> dict:
        """youtube / spotify / plik dla wiersza: wynik wyszukiwania ma link z YouTube Music; wiersz listy - film
        z YouTube (gdy znany), utwór ze Spotify (gdy stamtąd) i pobrany plik (gdy już leży w folderze)."""
        if self.lista:
            utwor = self.wiersze_listy.get(iid)
            if utwor is None:
                return {"youtube": "", "spotify": "", "plik": None}
            plik = spotify_lista.sciezka_pliku(utwor, self.lista, Path(self._zmienna_folderu().get()), self._rozszerzenie())
            return linki_utworu(utwor, plik)
        return {"youtube": self.linki_wynikow.get(iid, ""), "spotify": "", "plik": None}

    def _do_schowka(self, tekst: str):
        self.clipboard_clear()
        self.clipboard_append(tekst)
        self._dopisz(t("Skopiowano: {tekst}").format(tekst=tekst))

    def _link_do_pobrania(self) -> str:
        """Co pobrać/odsłuchać: link wpisany w pole u góry (ostatnia intencja), inaczej zaznaczony wynik (self.link)."""
        w_polu = self.pole_szukaj.get().strip()
        return w_polu if rozpoznaj_zrodlo(w_polu) else self.link.get().strip()

    def wczytaj_film(self, link: str):
        """Link do jednego filmu/utworu z YouTube -> jeden wiersz w tabeli (tytuł, wykonawca, czas), od razu
        zaznaczony, żeby „Pobierz” i „Odsłuchaj” działały jak dla wyniku wyszukiwania i było widać, co się pobierze."""
        if self.lista:
            if self.pobieranie_listy:
                self._dopisz(t("Najpierw poczekaj na koniec pobierania listy (albo kliknij „Zatrzymaj”)."))
                return
            self.zamknij_liste()
        self._dopisz(t("Sprawdzam link…"))
        self.przycisk_szukaj.configure(state="disabled")
        self._ustaw_postep(None)

        def w_tle():
            try:
                self.kolejka.put(("wyniki", [opis_filmu(link)]))
            except Exception as e:
                self.kolejka.put(("log", t("✖ Nie udało się odczytać linku ({e}).").format(e=e)))
                self.kolejka.put(("wyniki", None))
            self.kolejka.put(("koniec", None))
        threading.Thread(target=w_tle, daemon=True).start()

    def _zglos_problem(self):
        """Autotest w tle -> raport (bez nazwy konta w ścieżkach) do schowka + strona nowego zgłoszenia na GitHubie
        z raportem w treści. Nie przeszkadza trwającemu pobieraniu."""
        if self._raport_w_toku:
            return
        self._raport_w_toku = True
        self._dopisz(t("Sprawdzam, co działa, a co nie – to potrwa kilkanaście sekund…"))

        def w_tle():
            try:
                komenda = [sys.executable, "--autotest"] if SPAKOWANY else [sys.executable, str(FOLDER_PROGRAMU / "app.py"), "--autotest"]
                r = subprocess.run(komenda, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   env=ENV_UTF8, creationflags=BEZ_OKNA, timeout=240)
                raport = r.stdout + r.stderr
            except Exception as e:
                raport = f"autotest nie zadziałał: {e!r}"
            self.kolejka.put(("raport", bez_nazwy_uzytkownika(raport)))
        threading.Thread(target=w_tle, daemon=True).start()

    def _pokaz_raport(self, raport: str):
        self._raport_w_toku = False
        self.clipboard_clear()
        self.clipboard_append(raport)
        webbrowser.open(adres_zgloszenia(raport))
        self._dopisz(t("Raport jest w schowku, a w przeglądarce otworzyła się strona nowego zgłoszenia z raportem "
                       "w treści – dopisz, co nie działa, i kliknij „Submit new issue”."))

    # ---------- tryb listy (playlista / album / utwór ze Spotify, playlista / album z YouTube) ----------

    def _wczytaj_liste(self, link: str) -> bool:
        """Spotify (zawsze) i playlista/album z YouTube idą przez tryb listy: najpierw widzisz, co pobierzesz.
        Zwraca False, gdy link to nie lista (pojedynczy film z YouTube pobiera się od razu)."""
        zrodlo = rozpoznaj_zrodlo(link)
        if zrodlo == "spotify":
            self.wczytaj_spotify(link)
        elif zrodlo == "youtube" and to_playlista_yt(link):
            self.wczytaj_youtube(link)
        else:
            return False
        return True

    def wczytaj_youtube(self, link: str):
        """Playlista albo album z YouTube -> ten sam tryb listy co Spotify (youtube_lista.py); przełącznik
        „Muzyka / Wideo” decyduje, czy pozycje pobiorą się jako mp3, czy jako filmy mp4."""
        if self.pobieranie_listy:
            self._dopisz(t("Trwa pobieranie listy - poczekaj albo kliknij „Zatrzymaj”."))
            return
        self._dopisz(t("Wczytuję listę z YouTube…"))
        self.przycisk_pobierz.configure(state="disabled")
        self._ustaw_postep(None)

        def w_tle():
            try:
                self.kolejka.put(("lista", (link, lista_youtube(link))))
            except Exception as e:
                self.kolejka.put(("log", t("✖ Nie udało się wczytać listy z YouTube ({e}). Czy playlista jest "
                                           "publiczna?").format(e=e)))
                self.kolejka.put(("koniec", None))
        threading.Thread(target=w_tle, daemon=True).start()

    def wczytaj_spotify(self, link: str):
        if self.pobieranie_listy:
            self._dopisz(t("Trwa pobieranie listy - poczekaj albo kliknij „Zatrzymaj”."))
            return
        if not spotify_lista.rozpoznaj(link):
            messagebox.showinfo(t("Spotify"), t("To nie wygląda na link do utworu, albumu ani playlisty Spotify.\n"
                                                "W Spotify: … → Udostępnij → Kopiuj link."))
            return
        self._dopisz(t("Wczytuję listę utworów ze Spotify…"))
        self.przycisk_pobierz.configure(state="disabled")
        self._ustaw_postep(None)

        def w_tle():
            try:
                self.kolejka.put(("lista", (link, spotify_lista.wczytaj(link))))
            except Exception as e:
                self.kolejka.put(("log", t("✖ Nie udało się wczytać listy ze Spotify ({e}). Czy playlista jest "
                                           "publiczna? Prywatnych playlist i „Polubionych” program nie widzi.").format(e=e)))
                self.kolejka.put(("koniec", None))
        threading.Thread(target=w_tle, daemon=True).start()

    def _pokaz_liste(self, link: str, lista: spotify_lista.Lista):
        self._schowaj_postep()
        self.przycisk_pobierz.configure(state="normal")
        if lista.zrodlo == "spotify":
            if self._wideo():  # Spotify nie ma filmów, a dopasowany „teledysk” z YouTube Music to zwykle sama okładka
                self.tryb.set(TRYB_MUZYKA)
                self._zmien_tryb()
                self._dopisz(t("♫ Ze Spotify Nutka pobiera tylko muzykę (mp3) – przełączam na „Muzyka”."))
            self.przelacznik_trybu.configure(state="disabled")  # lista Spotify zawsze mp3; wraca w zamknij_liste
        self.lista = lista
        self.wiersze_listy.clear()
        self.zaznaczone.clear()
        self._wyczysc_tabele()
        self._pokaz_kolumny(("wybor", "tytul", "wykonawca", "album", "czas", "status"))
        self.pusta_tabela.place_forget()
        for i, utwor in enumerate(lista.utwory):
            self.wiersze_listy[self._wstaw_wiersz(i, utwor.tytul, utwor.wykonawca, utwor.album, utwor.czas)] = utwor
        self.pasek_listy.grid()
        masz = self._oznacz_posiadane()
        opis = f"{self._rodzaj_listy()} {t('„')}{lista.nazwa}”  ·  {self._ile_pozycji()}" + (
            t(" – {n} już masz, są odznaczone.").format(n=masz) if masz else "")
        self._dopisz(t("♫ {opis} Odznacz, czego nie chcesz, i kliknij „Pobierz zaznaczone”.").format(opis=opis))
        if lista.zrodlo == "youtube":
            self._dopisz(t("Przełącznikiem u góry wybierasz, czy lista pobierze się jako mp3, czy jako filmy mp4."))

    def _rodzaj_listy(self) -> str:
        return {"playlista": t("Playlista"), "album": t("Album"), "utwór": t("Utwór")}[self.lista.rodzaj]

    def _ile_pozycji(self) -> str:
        return f"{len(self.lista.utwory)} {t('poz.') if self._wideo() else t('utw.')}"

    def _rozszerzenie(self) -> str:
        """Lista z YouTube w trybie „Wideo” to pliki mp4; wszystko inne mp3."""
        return "mp4" if self._wideo() else "mp3"

    def _oznacz_posiadane(self) -> int:
        """Synchronizacja: pozycje, których plik już leży w folderze (mp3 albo mp4 wg trybu), dostają „masz już”
        i są odznaczone, reszta zaznaczona. Zwraca liczbę posiadanych. Wołane przy wczytaniu listy i przy
        przełączeniu Muzyka / Wideo przy liście z YouTube (inny folder i rozszerzenie = inne „masz już”)."""
        lista, folder = self.lista, Path(self._zmienna_folderu().get())
        masz = 0
        for iid, utwor in self.wiersze_listy.items():
            jest = spotify_lista.sciezka_pliku(utwor, lista, folder, self._rozszerzenie()).exists()
            masz += jest
            self._ustaw_status(iid, t("masz już") if jest else "")
            self._ustaw_zaznaczenie(iid, not jest)
        self._ustaw_opis_listy(self._rodzaj_listy(), lista.nazwa,
                               self._ile_pozycji() + (f"  ·  {t('{n} już masz').format(n=masz)}" if masz else ""),
                               postep="")
        return masz

    def _ogranicz_szerokosc(self, zdarzenie):
        """Nadmiar ponad MAKS_SZEROKOSC (po DPI) idzie po równo do pustych kolumn 0 i 2. Wagę ma tylko kolumna
        treści - grid kurczy wyłącznie kolumny z wagą, a tabela żąda tyle, ile ostatnio dostała, więc kolumna bez
        wagi nie zmieściłaby się po zwężeniu okna."""
        if zdarzenie.widget is self:
            bok = max(0, (zdarzenie.width - int(MAKS_SZEROKOSC * self._skala)) // 2)
            if bok != self._bok:  # Configure leci też przy samym przesuwaniu okna
                self._bok = bok
                self.columnconfigure((0, 2), minsize=bok)

    def _ustaw_opis_listy(self, naglowek: str | None = None, nazwa: str | None = None, dopisek: str | None = None,
                          postep: str | None = None):
        """Opis nad listą: „Playlista „Nazwa”  ·  12 utw.  ·  3 już masz  ·  [2/12]”. Części trzymamy osobno
        (_opis_listy), bo w wąskim oknie do „…” skracamy samą nazwę - liczby mają zostać widoczne.
        Bez argumentów = tylko przerysowanie po zmianie szerokości."""
        for klucz, wartosc in (("naglowek", naglowek), ("nazwa", nazwa), ("dopisek", dopisek), ("postep", postep)):
            if wartosc is not None:
                self._opis_listy[klucz] = wartosc
        o, czcionka = self._opis_listy, self._czcionka_opisu
        poczatek = f"{o['naglowek']} {t('„')}{o['nazwa']}"  # po angielsku cudzysłów otwierający to “
        reszta = f"”  ·  {o['dopisek']}" + (f"  ·  [{o['postep']}]" if o["postep"] else "")
        # CTkFont mierzy w pikselach logicznych (skaluje się dopiero przy rysowaniu), winfo_width daje fizyczne
        szer = self.opis_listy.winfo_width() / self._skala - 6
        if szer <= 30 or czcionka.measure(poczatek + reszta) <= szer:
            self.opis_listy.configure(text=poczatek + reszta)
        elif czcionka.measure(reszta) <= szer * 0.6:
            self.opis_listy.configure(text=skroc_tekst(poczatek, szer - czcionka.measure(reszta), czcionka) + reszta)
        else:
            self.opis_listy.configure(text=skroc_tekst(poczatek + reszta, szer, czcionka))

    def _pokaz_kolumny(self, kolumny: tuple[str, ...]):
        """Zmiana trybu tabeli. Szerokości wracają do bazowych - inaczej Tk zostawia te rozciągnięte w poprzednim
        trybie i nowe kolumny (CZAS, STATUS) lądują za prawą krawędzią."""
        self.wyniki.configure(displaycolumns=kolumny)
        self._dopasuj_kolumny()

    def _dopasuj_kolumny(self):
        """Stałe kolumny (☑, CZAS, STATUS) mają swoją szerokość, a resztę miejsca dzielą proporcjonalnie
        TYTUŁ / WYKONAWCA / ALBUM. Wbudowane „stretch” Tk po zmianie trybu zostawiało kolumny za krawędzią."""
        widoczne = self.wyniki.cget("displaycolumns")
        widoczne = list(self._szerokosci) if widoczne in ("#all", ("#all",)) else list(widoczne)
        baza = {k: int(self._szerokosci[k] * self._skala) for k in widoczne}
        rozciagane = [k for k in widoczne if k in ROZCIAGANE]
        wolne = max(0, self.wyniki.winfo_width() - 4 - sum(baza.values()))
        suma = sum(baza[k] for k in rozciagane)
        for k in widoczne:
            self.wyniki.column(k, width=baza[k] + (wolne * baza[k] // suma if k in rozciagane else 0))
        # przy przeciąganiu krawędzi okna Configure leci seriami - skracamy teksty raz, po chwili spokoju
        if self._skracanie:
            self.after_cancel(self._skracanie)
        self._skracanie = self.after(60, self._skroc_wiersze)

    def _wstaw_wiersz(self, nr: int, tytul: str, wykonawca: str, album: str, czas: str, status: str = "") -> str:
        """Wiersz tabeli - wartości dla WSZYSTKICH kolumn (wybor, tytul, wykonawca, album, czas, status), ukryte też
        liczą się do kolejności. Pełne teksty zostają w _pelne_teksty, w tabeli mogą być skrócone do „…”."""
        iid = self.wyniki.insert("", "end", values=("", tytul, wykonawca, album, czas, status),
                                 tags=("parzysty",) if nr % 2 else ())
        self._pelne_teksty[iid] = {"tytul": tytul, "wykonawca": wykonawca, "album": album}
        self._skroc_wiersze([iid])
        return iid

    def _wyczysc_tabele(self):
        self.wyniki.delete(*self.wyniki.get_children())
        self._pelne_teksty.clear()
        self.link.set("")  # bez pola „Link” cel pobierania nie jest widoczny - nie może przeżyć starych wierszy

    def _skroc_wiersze(self, wiersze=None):
        """Treeview obcina za długi tekst w pół litery - zamiast tego „…” po ostatnim mieszczącym się znaku."""
        if wiersze is None:
            self._skracanie = None
        czcionka = self._czcionka_wierszy
        margines = int(14 * self._skala)  # wcięcie tekstu w komórce z obu stron
        szerokosci = {k: self.wyniki.column(k, "width") - margines for k in ROZCIAGANE}
        for iid in wiersze if wiersze is not None else list(self._pelne_teksty):
            if self.wyniki.exists(iid):
                for k, tekst in self._pelne_teksty[iid].items():
                    self.wyniki.set(iid, k, skroc_tekst(tekst, szerokosci[k], czcionka))

    def _ustaw_status(self, iid: str, tekst: str):
        """Kolumna STATUS; „✗ …” (nie udało się) barwi cały wiersz, żeby było widać, co ponowić."""
        if not self.wyniki.exists(iid):
            return
        self.wyniki.set(iid, "status", tekst)
        tagi = [t for t in self.wyniki.item(iid, "tags") if t != "blad"] + (["blad"] if tekst.startswith("✗") else [])
        self.wyniki.item(iid, tags=tagi)

    def _pokaz_pusta(self, tytul: str | None = None, opis: str | None = None):
        self.pusta_tytul.configure(text=tytul if tytul is not None else t("Czego chcesz posłuchać?"))
        self.pusta_opis.configure(text=opis if opis is not None else t(
            "Wpisz tytuł lub wykonawcę i kliknij „Szukaj” – albo wklej link z YouTube lub Spotify.\n"
            "Klik w wynik wybiera utwór, dwuklik od razu go pobiera."))
        self.pusta_tabela.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.pusta_tabela.lift()

    def zamknij_liste(self):
        if self.pobieranie_listy:
            self._dopisz(t("Najpierw zatrzymaj pobieranie listy."))
            return
        self.lista = None
        self.wiersze_listy.clear()
        self.zaznaczone.clear()
        self._wyczysc_tabele()
        self._pokaz_kolumny(("tytul", "wykonawca", "album", "czas"))
        self.pasek_listy.grid_remove()
        self.przelacznik_trybu.configure(state="normal")
        self._zmien_tryb(zapisz=False)  # napis na „Pobierz” wg trybu
        self._pokaz_pusta()

    def _ustaw_zaznaczenie(self, iid: str, zaznacz: bool):
        if zaznacz:
            self.zaznaczone.add(iid)
        else:
            self.zaznaczone.discard(iid)
        self.wyniki.set(iid, "wybor", "☑" if zaznacz else "☐")
        tagi = [t for t in self.wyniki.item(iid, "tags") if t != "odznaczony"] + ([] if zaznacz else ["odznaczony"])
        self.wyniki.item(iid, tags=tagi)
        if not self.pobieranie_listy:
            self.przycisk_pobierz.configure(text=t("Pobierz zaznaczone ({n})").format(n=len(self.zaznaczone)))

    def _przelacz(self, iid: str):
        if not self.pobieranie_listy:
            self._ustaw_zaznaczenie(iid, iid not in self.zaznaczone)

    def _zaznacz_wszystko(self, zaznacz: bool):
        if not self.pobieranie_listy:
            for iid in self.wiersze_listy:
                self._ustaw_zaznaczenie(iid, zaznacz)

    def _przelacz_wszystkie(self):
        self._zaznacz_wszystko(len(self.zaznaczone) < len(self.wiersze_listy))

    def pobierz_liste(self):
        """Zaznaczone pozycje po kilka naraz. Spotify: dopasowanie w YouTube Music -> mp3 -> tagi i okładka ze
        Spotify. YouTube: film już znany -> mp3 (okładka i tagi z yt-dlp, poprawione ze spisu) albo mp4 wg trybu."""
        if self.pobieranie_listy:  # przycisk jest wtedy „Zatrzymaj”
            self.przerwij_liste.set()
            for p in list(self.procesy_listy):
                p.kill()
            self._dopisz(t("Zatrzymuję…"))
            return
        do_pobrania = [iid for iid in self.wiersze_listy if iid in self.zaznaczone]
        if not do_pobrania:
            messagebox.showinfo(t("Pobieranie"), t("Nic nie jest zaznaczone."))
            return
        lista, folder = self.lista, Path(self._zmienna_folderu().get())
        wideo, jakosc = self._wideo(), self._jakosc_wideo()  # lista z YouTube: mp3 albo mp4 wg przełącznika
        z_tekstami = self.z_tekstami.get()  # zmiennych Tk nie czytamy z wątków
        self._zapisz_ustawienia_pobierania()  # folder mógł być wpisany ręcznie
        self.pobieranie_listy = True
        self.przerwij_liste.clear()
        self.przycisk_pobierz.configure(text=t("Zatrzymaj"))
        self.przelacznik_trybu.configure(state="disabled")  # w trakcie nie zmieniamy formatu ani folderu
        for iid in do_pobrania:
            self._ustaw_status(iid, t("w kolejce"))
        self._dopisz(t("▶ Pobieram {n} utw. z „{nazwa}” (po {k} naraz)…").format(
            n=len(do_pobrania), nazwa=lista.nazwa, k=ROWNOLEGLE_POBIERANIA))
        self._ustaw_postep(0, f"0/{len(do_pobrania)}")
        nowe_mp3, z_tekstem = [], []  # do podsumowania tekstów piosenek (list.append jest bezpieczne między wątkami)

        def jeden(iid: str) -> bool:
            if self.przerwij_liste.is_set():
                return False
            utwor = self.wiersze_listy[iid]
            plik = spotify_lista.sciezka_pliku(utwor, lista, folder, "mp4" if wideo else "mp3")
            try:
                if plik.exists():
                    self.kolejka.put(("status", (iid, t("masz już"))))
                    return True
                if not utwor.youtube_id:  # Spotify: dopiero teraz szukamy odpowiednika w YouTube Music
                    self.kolejka.put(("status", (iid, t("szukam…"))))
                    if not spotify_lista.dopasuj(utwor, klient_yt_music()):
                        self.kolejka.put(("status", (iid, "✗ " + t("brak na YouTube"))))
                        return False
                plik.parent.mkdir(parents=True, exist_ok=True)
                if wideo:
                    komenda = komenda_wideo(utwor.youtube_id, plik, jakosc)
                else:
                    komenda = komenda_utworu(utwor.youtube_id, plik, z_okladka=lista.zrodlo == "youtube")
                proces = subprocess.Popen(komenda, stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, env=ENV_UTF8, creationflags=BEZ_OKNA)
                self.procesy_listy.add(proces)
                for linia in proces.stdout:
                    tekst = linia.decode("utf-8", errors="replace").strip()
                    if (procent := procent_postepu(tekst)) is not None:
                        self.kolejka.put(("status", (iid, t("pobieram {p} %").format(p=f"{procent:.0f}"))))
                kod = proces.wait()
                self.procesy_listy.discard(proces)
                if kod != 0 or not plik.exists():
                    self.kolejka.put(("status", (iid, "✗ " + t("przerwano" if self.przerwij_liste.is_set() else "błąd"))))
                    return False
                if not wideo:  # mp3: tagi i okładka ze Spotify albo poprawka tagów po yt-dlp (YouTube) + tekst piosenki
                    self.kolejka.put(("status", (iid, t("zapisuję…"))))
                    spotify_lista.otaguj(plik, utwor, lista)
                    nowe_mp3.append(iid)
                    if z_tekstami and teksty_piosenek.dodaj(
                            plik, utwor.wykonawcy[0] if utwor.wykonawcy else "", utwor.tytul, utwor.album, utwor.sekundy):
                        z_tekstem.append(iid)
                self.kolejka.put(("status", (iid, "✓ " + t("pobrano"))))
                return True
            except Exception as e:
                self.kolejka.put(("status", (iid, "✗ " + t("błąd"))))
                self.kolejka.put(("log", f"✖ {utwor.wykonawca} - {utwor.tytul}: {e}"))
                return False

        def w_tle():
            from concurrent.futures import ThreadPoolExecutor, as_completed
            udane, nieudane = [], []
            with ThreadPoolExecutor(ROWNOLEGLE_POBIERANIA) as pula:
                zadania = {pula.submit(jeden, iid): iid for iid in do_pobrania}
                for i, zadanie in enumerate(as_completed(zadania), 1):
                    (udane if zadanie.result() else nieudane).append(zadania[zadanie])
                    self.kolejka.put(("postep_listy", (i, len(do_pobrania))))
            if nowe_mp3 and z_tekstami:
                self.kolejka.put(("log", t("📝 Teksty piosenek: {n} z {m} nowych utworów (z LRCLIB).").format(
                    n=len(z_tekstem), m=len(nowe_mp3))))
            self.kolejka.put(("lista_koniec", (udane, nieudane)))
        threading.Thread(target=w_tle, daemon=True).start()

    def _koniec_listy(self, udane: list[str], nieudane: list[str]):
        self.pobieranie_listy = False
        for iid in udane:
            self._ustaw_zaznaczenie(iid, False)  # zostają zaznaczone tylko nieudane = „spróbuj ponownie”
        self._schowaj_postep()
        przerwane = self.przerwij_liste.is_set()
        self._dopisz(t("■ Zatrzymano. " if przerwane else "✔ Gotowe. ")
                     + t("Pobrano {n} z {m}.").format(n=len(udane), m=len(udane) + len(nieudane)))
        if nieudane and not przerwane:
            self._dopisz(t("Nie udało się {n} – zostały zaznaczone; kliknij „Pobierz zaznaczone”, "
                           "żeby spróbować jeszcze raz.").format(n=len(nieudane)))
        self.przycisk_pobierz.configure(text=t("Pobierz zaznaczone ({n})").format(n=len(self.zaznaczone)))
        if self.lista and self.lista.zrodlo == "youtube":
            self.przelacznik_trybu.configure(state="normal")  # lista Spotify zostaje przy mp3

    # ---------- odsłuch ----------

    def odsluchaj(self):
        if self.przycisk_odsluch.cget("text").startswith("■"):
            self._zatrzymaj_odsluch()
            return
        if not shutil.which("ffplay"):
            messagebox.showwarning(t("Odsłuch"), t("Brak ffplay (część ffmpeg) - zainstaluj program ponownie."))
            return
        utwor = None
        if self.lista:  # lista Spotify: odsłuch zaznaczonego wiersza (dopasowanie w YouTube Music w tle)
            wybrane = self.wyniki.selection()
            if not wybrane:
                messagebox.showinfo(t("Odsłuch"), t("Kliknij utwór na liście, który chcesz odsłuchać."))
                return
            utwor, link = self.wiersze_listy[wybrane[0]], ""
        else:
            link = self._link_do_pobrania()
            if rozpoznaj_zrodlo(link) != "youtube":
                messagebox.showinfo(t("Odsłuch"), t("Wybierz utwór z wyników albo wklej link z YouTube."))
                return
        self.odsluch_nr += 1
        self._pokaz_odsluch(True)

        def w_tle(nr: int, link: str):
            if utwor is not None:
                if not (utwor.youtube_id or spotify_lista.dopasuj(utwor, klient_yt_music())):
                    self.kolejka.put(("log", t("✖ Nie znalazłem „{tytul}” na YouTube Music.").format(tytul=utwor.tytul)))
                    if nr == self.odsluch_nr:
                        self.kolejka.put(("odsluch_koniec", None))
                    return
                link = f"https://music.youtube.com/watch?v={utwor.youtube_id}"
                # tekst do karaoke szukamy po danych ze Spotify - pewniejsze niż te z YouTube
                dane = (utwor.wykonawcy[0] if utwor.wykonawcy else "", utwor.tytul, utwor.album, utwor.sekundy)
                self._odsluch_w_tle(link, nr, dane)
            else:
                self._odsluch_w_tle(link, nr)
        threading.Thread(target=w_tle, args=(self.odsluch_nr, link), daemon=True).start()

    @staticmethod
    def _yt_dlp(*argumenty: str) -> subprocess.CompletedProcess:
        return subprocess.run([*narzedzie("yt-dlp"), "-q", "--no-warnings", "--ignore-config", *argumenty], capture_output=True,
                              text=True, encoding="utf-8", errors="replace", env=ENV_UTF8, creationflags=BEZ_OKNA)

    def _strumien(self, utwor: str) -> tuple[str | None, str, tuple | None, float]:
        """(tytuł, adres strumienia audio, dane do szukania tekstu, kiedy adres wydano) albo (None, błąd, None, 0)."""
        wynik = self._yt_dlp("--no-playlist", "-f", "bestaudio", *POLA_STRUMIENIA, "--", utwor)
        dane = dane_strumienia(wynik.stdout)
        if dane is None:
            return None, wynik.stderr.strip()[-200:], None, 0.0
        return (*dane, time.monotonic())

    def _odsluch_w_tle(self, link: str, nr: int, dane_utworu: tuple | None = None):
        """Utwór albo cały album/playlista po kolei. Gra ffplay bez okna; adres następnego utworu
        wyciągamy, gdy leci bieżący - bez kilkusekundowej dziury między utworami. Każdy utwór dostaje numer
        karaoke; ffplay -stats podaje na stderr bieżącą sekundę (_czytaj_pozycje - stderr trzeba czytać do końca,
        inaczej pełny bufor zatrzymałby odtwarzanie)."""
        try:
            if to_playlista_yt(link):
                lista = self._yt_dlp("--flat-playlist", "--print", "url", "--", link).stdout.split()
            else:
                lista = [link]
            nastepny = self._strumien(lista[0]) if lista else (None, t("pusta playlista"), None, 0.0)
            for i in range(len(lista)):
                tytul, adres, dane, wydany = nastepny
                if nr != self.odsluch_nr:
                    return  # w międzyczasie kliknięto Stop albo inny utwór
                if tytul is None:
                    self.kolejka.put(("log", t("✖ Nie da się odtworzyć: {blad}").format(blad=adres)))
                else:
                    numer = f"[{i + 1}/{len(lista)}] " if len(lista) > 1 else ""
                    self.kolejka.put(("log", f"🎧 {numer}{tytul}"))
                    self._karaoke_nr += 1
                    self.kolejka.put(("karaoke_utwor", (self._karaoke_nr, dane_utworu or dane)))
                    # świeży adres YouTube odpowiada 403 przez pierwsze ~3 s (sprawdzone 2026-11-11; 1.7.0 przez to
                    # milczała) - czekamy; następny utwór ma adres z wyprzedzeniem, więc on już nie czeka
                    if (zostalo := wydany + ODSLUCH_ADRES_GOTOWY_S - time.monotonic()) > 0:
                        time.sleep(zostalo)
                        if nr != self.odsluch_nr:
                            return
                    # -reconnect…: gdyby 3 s nie wystarczyły, ffplay sam ponawia (po 0, 1 i 3 s)
                    self.odsluch = subprocess.Popen(
                        ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", "-stats", "-reconnect", "1",
                         "-reconnect_on_http_error", "4xx,5xx", "-reconnect_delay_max", "4", adres],
                        stderr=subprocess.PIPE, creationflags=BEZ_OKNA)
                    threading.Thread(target=self._czytaj_pozycje, args=(self.odsluch, self._karaoke_nr),
                                     daemon=True).start()
                    if nr != self.odsluch_nr:  # Stop kliknięty w ułamku sekundy przed startem
                        self.odsluch.kill()
                        return
                nastepny = self._strumien(lista[i + 1]) if i + 1 < len(lista) else None
                if tytul is not None:
                    self.odsluch.wait()  # kończy się sam albo przez ⏭ (kill) - wtedy lecimy dalej
        except Exception as e:
            self.kolejka.put(("log", t("✖ Odsłuch nie działa: {e}").format(e=e)))
        finally:
            if nr == self.odsluch_nr:
                self.odsluch = None
                self.kolejka.put(("odsluch_koniec", None))

    def _pokaz_odsluch(self, gra: bool):
        """W trakcie grania „■ Stop” (różowy) i obok niego „Następny ›”; w spoczynku samo „▶ Odsłuchaj”."""
        if gra:
            self.przycisk_odsluch.configure(text=t("■  Stop"), fg_color=AKCENT, hover_color=AKCENT_NAJECHANY)
            self.przycisk_nastepny.pack(side="left", padx=(6, 0), after=self.przycisk_odsluch)
            self.przycisk_karaoke.pack(side="left", padx=(6, 0), after=self.przycisk_nastepny)
        else:
            self.przycisk_odsluch.configure(text=t("▶  Odsłuchaj"), fg_color=POLE, hover_color=OBRYS)
            self.przycisk_nastepny.pack_forget()
            self.przycisk_karaoke.pack_forget()

    def _nastepny(self):
        if self.odsluch:
            self.odsluch.kill()  # wątek odsłuchu sam przejdzie do kolejnego utworu

    def _zatrzymaj_odsluch(self):
        self.odsluch_nr += 1
        if self.odsluch:
            self.odsluch.kill()
            self.odsluch = None
        self._pokaz_odsluch(False)

    # ---------- karaoke przy odsłuchu (od 1.8.0) ----------

    def _czytaj_pozycje(self, proces: subprocess.Popen, nr: int):
        """Wątek: stderr ffplay do samego końca; z każdej paczki ostatnia linia stanu = bieżąca sekunda utworu nr."""
        bufor = b""
        try:
            while kawalek := proces.stderr.read1(4096):
                *linie, bufor = re.split(rb"[\r\n]", bufor + kawalek)
                for linia in reversed(linie):
                    if (sekunda := pozycja_ffplay(linia)) is not None:
                        self._karaoke_pozycja = (nr, sekunda, time.monotonic())
                        break
        except (OSError, ValueError):
            pass  # proces zabity (Stop, „Następny”)

    def _karaoke_otwarte(self) -> bool:
        return self.okno_karaoke is not None and self.okno_karaoke.winfo_exists()

    def _pokaz_karaoke(self):
        """Okno „Karaoke”: tekst grającego utworu z LRCLIB, bieżąca linijka podświetlona i trzymana na środku.
        Zostaje otwarte przy kolejnych utworach (album, „Następny”), zamknięcie nie zatrzymuje muzyki. Bez transient,
        żeby dało się je zmaksymalizować (np. na telewizorze) - litery rosną z oknem."""
        if self._juz_otwarte(self.okno_karaoke):
            return
        okno = self.okno_karaoke = ctk.CTkToplevel(self, fg_color=TLO)
        okno.title(t("Karaoke"))
        okno.geometry("620x560")
        okno.minsize(420, 360)
        okno.after(250, lambda: (okno.iconbitmap(str(ZASOBY / "ikona.ico")) if (ZASOBY / "ikona.ico").exists() else None,
                                 self._kolor_paska_tytulu(okno), okno.lift(), okno.focus_force()))
        self._k_tytul = ctk.CTkLabel(okno, text="", text_color=TEKST, font=ctk.CTkFont(FONT, 18, "bold"), anchor="w")
        self._k_tytul.pack(fill="x", padx=24, pady=(18, 0))
        self._k_wykonawca = ctk.CTkLabel(okno, text="", text_color=TEKST_SZARY, font=ctk.CTkFont(FONT, 13), anchor="w")
        self._k_wykonawca.pack(fill="x", padx=24)
        self._k_opis = ctk.CTkLabel(okno, text="", text_color=TEKST_SZARY, font=ctk.CTkFont(FONT, 12), anchor="w")
        self._k_opis.pack(fill="x", side="bottom", padx=24, pady=(6, 12))
        ramka = ctk.CTkFrame(okno, fg_color=KARTA, corner_radius=14)
        ramka.pack(fill="both", expand=True, padx=16, pady=(12, 0))
        # zwykły tk.Text: CTkTextbox nie pozwala na inną czcionkę w tagu, a bieżąca linijka ma być większa
        self._k_czcionka = tkfont.Font(okno, family=FONT, size=15)
        self._k_czcionka_biezaca = tkfont.Font(okno, family=FONT, size=19, weight="bold")
        tekst = self._k_tekst = tk.Text(ramka, bg=KARTA, fg=TEKST_SZARY, relief="flat", borderwidth=0,
                                        highlightthickness=0, wrap="word", cursor="arrow", padx=18, pady=18,
                                        font=self._k_czcionka, state="disabled")
        tekst.pack(fill="both", expand=True, padx=6, pady=6)
        tekst.tag_configure("linia", justify="center", spacing1=5, spacing3=5)
        tekst.tag_configure("biezaca", foreground=TEKST, font=self._k_czcionka_biezaca)
        tekst.tag_configure("komunikat", justify="center", spacing1=60)
        tekst.bind("<Configure>", self._karaoke_rozmiar, add="+")
        self._karaoke_rysuj()
        self._karaoke_szukaj()
        self._karaoke_tik()

    def _karaoke_rozmiar(self, zdarzenie):
        """Litery rosną z oknem: rozmiar z szerokości w pikselach logicznych (bez skali DPI)."""
        szer = zdarzenie.width / getattr(self, "_skala", 1.0)
        rozmiar = max(13, min(40, round(szer / 38)))
        if self._k_czcionka.cget("size") != rozmiar:
            self._k_czcionka.configure(size=rozmiar)
            self._k_czcionka_biezaca.configure(size=round(rozmiar * 1.3))
        # też przy pierwszym pokazaniu: wcześniej okno nie zna swojej wysokości i linijka lądowała na samej górze
        if self._karaoke_biezaca >= 0:
            self.after_idle(lambda: self._karaoke_otwarte() and self._karaoke_wysrodkuj(self._karaoke_biezaca))

    def _karaoke_szukaj(self):
        """Tekst bieżącego utworu: z pamięci albo z LRCLIB w tle. Tylko przy otwartym oknie „Karaoke” - bez niego
        dane słuchanych utworów nigdzie nie idą."""
        if not (self._karaoke_utwor and self._karaoke_otwarte()):
            return
        nr, dane = self._karaoke_utwor
        if (self._karaoke_slowa and self._karaoke_slowa[0] == nr) or self._karaoke_szukany == nr:
            return  # już jest, już wiadomo, że nie ma, albo właśnie szukamy
        if dane in self._teksty_odsluchu:
            self._karaoke_slowa = (nr, self._teksty_odsluchu[dane])
            self._karaoke_rysuj()
            return
        self._karaoke_szukany = nr

        def w_tle():
            try:
                self.kolejka.put(("karaoke_tekst", (nr, dane, teksty_piosenek.znajdz(*dane), False)))
            except Exception:  # brak sieci: nie zapamiętujemy „brak tekstu”, przy następnym razie spróbujemy znowu
                self.kolejka.put(("karaoke_tekst", (nr, dane, None, True)))
        threading.Thread(target=w_tle, daemon=True).start()

    def _karaoke_odebrany_tekst(self, nr: int, dane: tuple, slowa, blad: bool):
        if not blad:
            self._teksty_odsluchu[dane] = slowa
        if self._karaoke_szukany == nr:
            self._karaoke_szukany = None
        if self._karaoke_utwor and self._karaoke_utwor[0] == nr:
            self._karaoke_slowa = (nr, slowa)
            self._karaoke_rysuj(blad)

    def _karaoke_rysuj(self, blad_sieci: bool = False):
        """Tytuł, wykonawca i cały tekst bieżącego utworu albo komunikat; podświetlenie robi _karaoke_tik."""
        if not self._karaoke_otwarte():
            return
        tekst = self._k_tekst
        tekst.configure(state="normal")
        tekst.delete("1.0", "end")
        self._karaoke_czasy, self._karaoke_biezaca = [], -1
        opis = ""
        if not self._karaoke_utwor:
            self._k_tytul.configure(text=t("Karaoke"))
            self._k_wykonawca.configure(text="")
            tekst.insert("end", t("Włącz „Odsłuchaj”, a tekst piosenki pojawi się tutaj."), ("linia", "komunikat"))
        else:
            nr, (kto, co, _album, _sekundy) = self._karaoke_utwor
            self._k_tytul.configure(text=co)
            self._k_wykonawca.configure(text=kto)
            slowa = self._karaoke_slowa[1] if self._karaoke_slowa and self._karaoke_slowa[0] == nr else ...
            if slowa is ...:
                tekst.insert("end", t("Szukam tekstu…"), ("linia", "komunikat"))
            elif slowa is None:
                tekst.insert("end", t("Nie udało się połączyć z bazą tekstów.") if blad_sieci
                             else t("Nie znalazłem tekstu tej piosenki."), ("linia", "komunikat"))
            elif slowa.z_czasami:
                linie = teksty_piosenek.linie(slowa.z_czasami)
                self._karaoke_czasy = [ms for ms, _ in linie]
                tekst.insert("end", "\n".join(linia or "♪" for _, linia in linie) + "\n" * 8, "linia")
                opis = t("Tekst z LRCLIB – bieżąca linijka świeci się w rytm piosenki.")
            else:
                tekst.insert("end", slowa.zwykle, "linia")
                opis = t("Ta wersja piosenki nie ma czasów linijek, więc tekst się nie przewija.")
        tekst.configure(state="disabled")
        tekst.yview_moveto(0)
        self._k_opis.configure(text=opis)

    def _karaoke_tik(self):
        """Co 80 ms: która linijka leci (zegar audio z ffplay + czas od ostatniego odczytu), podświetlenie, środek.
        after na oknie głównym - after na zamkniętym okienku sypałby „invalid command name”."""
        if not self._karaoke_otwarte():
            return
        self.after(80, self._karaoke_tik)
        poz, utwor = self._karaoke_pozycja, self._karaoke_utwor
        if not (self._karaoke_czasy and poz and utwor and poz[0] == utwor[0]):
            return
        _, sekunda, kiedy = poz
        sekunda += min(time.monotonic() - kiedy, 0.3)  # ffplay pisze co ~30 ms; dłuższa cisza = koniec albo Stop
        biezaca = teksty_piosenek.indeks_linii(self._karaoke_czasy, int(sekunda * 1000))
        if biezaca == self._karaoke_biezaca:
            return
        self._k_tekst.tag_remove("biezaca", "1.0", "end")
        if biezaca >= 0:
            self._k_tekst.tag_add("biezaca", f"{biezaca + 1}.0", f"{biezaca + 1}.end")
            self._karaoke_wysrodkuj(biezaca)
        self._karaoke_biezaca = biezaca

    def _karaoke_wysrodkuj(self, biezaca: int):
        """Bieżąca linijka na ~40% wysokości okna: tyle linijek nad nią, ile się mieści, i ta pierwsza na górze.
        Całymi linijkami - przewijanie o piksele (yview_scroll … "pixels") ucinało lewy brzeg pogrubionego „ł”."""
        tekst = self._k_tekst
        wys_linii = self._k_czcionka.metrics("linespace") + 10  # + spacing1 i spacing3 tagu „linia”
        nad = max(0, int(tekst.winfo_height() * 0.4 / wys_linii) - 1)
        tekst.yview(f"{max(1, biezaca + 1 - nad)}.0")

    # ---------- pobieranie ----------

    def pobierz(self):
        if self.lista:  # tryb listy: pobierz zaznaczone (albo „Zatrzymaj”)
            self.pobierz_liste()
            return
        if self.proces:
            return
        link = self._link_do_pobrania()
        if not rozpoznaj_zrodlo(link):
            messagebox.showwarning(t("Zły link"), t("Wybierz coś z wyników albo wklej link z YouTube lub Spotify."))
            return
        if self._wczytaj_liste(link):  # Spotify i playlisty/albumy z YouTube zawsze przez listę
            return
        folder = Path(self._zmienna_folderu().get())
        folder.mkdir(parents=True, exist_ok=True)
        self._zapisz_ustawienia_pobierania()  # folder mógł być wpisany ręcznie
        jakosc = self._jakosc_wideo() if self._wideo() else None

        self.przycisk_pobierz.configure(state="disabled")
        self._ustaw_postep(None)
        if jakosc:
            self._dopisz(t("▶ Start (wideo {jakosc}): {link}").format(jakosc=NAZWY_JAKOSCI[jakosc].lower(), link=link))
        else:
            self._dopisz(t("▶ Start ({zrodlo}): {link}").format(zrodlo=rozpoznaj_zrodlo(link), link=link))
        threading.Thread(target=self._uruchom, args=(zbuduj_komende(link, folder, jakosc), self.z_tekstami.get()),
                         daemon=True).start()

    def _uruchom(self, komenda: list[str], z_tekstami: bool = True):
        try:
            self.proces = subprocess.Popen(
                komenda,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=ENV_UTF8,
                creationflags=BEZ_OKNA,
            )
            pliki = []
            for linia in self.proces.stdout:
                tekst = linia.decode("utf-8", errors="replace").rstrip()
                if tekst:
                    self._przetworz_linie(tekst)
                    if tekst.startswith("PLIK "):
                        pliki.append(Path(tekst[5:].strip()))
            kod = self.proces.wait()
            if kod == 0 and z_tekstami:
                for plik in pliki:  # mp3: tekst piosenki z LRCLIB po tagach, które wpisał yt-dlp (film mp4 bez tekstu)
                    if plik.suffix.lower() == ".mp3" and plik.exists():
                        slowa = teksty_piosenek.dodaj_z_tagow(plik)
                        if not slowa:
                            opis = t("Nie znalazłem tekstu tej piosenki.")
                        elif slowa.z_czasami:
                            opis = t("📝 Dodałem tekst piosenki z czasami linijek (plik .lrc obok mp3).")
                        else:
                            opis = t("📝 Dodałem tekst piosenki.")
                        self.kolejka.put(("log", opis))
            self.kolejka.put(("log", t("✔ Gotowe.") if kod == 0 else t("✖ Błąd (kod {kod}) - szczegóły wyżej.").format(kod=kod)))
        except Exception as e:
            self.kolejka.put(("log", t("✖ Nie udało się uruchomić: {e}").format(e=e)))
        finally:
            self.proces = None
            self.kolejka.put(("koniec", None))

    def _przetworz_linie(self, tekst: str):
        """Zamienia znaczniki z yt-dlp (POSTEP/UTWOR/PLIK) na pasek i krótkie wpisy; resztę przepuszcza."""
        if tekst.startswith("POSTEP "):
            if (procent := procent_postepu(tekst)) is not None:
                # 100% = plik ściągnięty, teraz ffmpeg konwertuje -> pasek „mielący”
                self.kolejka.put(("postep", procent if procent < 100 else None))
        elif tekst.startswith("UTWOR "):
            numer, _, tytul = tekst[6:].partition(" ")
            numer = "" if numer in ("/", "NA/NA") else f"[{numer}] "
            self.kolejka.put(("log", f"♪ {numer}{tytul}"))
        elif tekst.startswith("PLIK "):
            # plik gotowy - tytuł już wypisany przy UTWOR, więc tylko pasek wraca do „mielenia”
            self.kolejka.put(("postep", None))
        else:
            self.kolejka.put(("log", tekst))

    def _odbierz_logi(self):
        try:
            while True:
                rodzaj, wartosc = self.kolejka.get_nowait()
                if rodzaj == "koniec":
                    self._schowaj_postep()
                    self.przycisk_pobierz.configure(state="normal")
                elif rodzaj == "postep":
                    self._ustaw_postep(wartosc)
                elif rodzaj == "wyniki":
                    self._pokaz_wyniki(wartosc)
                elif rodzaj == "odsluch_koniec":
                    self._pokaz_odsluch(False)
                elif rodzaj == "karaoke_utwor":  # kolejny utwór w odsłuchu: nowy tekst w oknie „Karaoke”
                    self._karaoke_utwor = wartosc
                    self._karaoke_rysuj()
                    self._karaoke_szukaj()
                elif rodzaj == "karaoke_tekst":
                    self._karaoke_odebrany_tekst(*wartosc)
                elif rodzaj == "lista":
                    self._pokaz_liste(*wartosc)
                elif rodzaj == "status":
                    self._ustaw_status(*wartosc)
                elif rodzaj == "postep_listy":
                    zrobione, wszystkie = wartosc
                    self._ustaw_postep(100 * zrobione / wszystkie, f"{zrobione}/{wszystkie}")
                    self._ustaw_opis_listy(postep=f"{zrobione}/{wszystkie}")
                elif rodzaj == "lista_koniec":
                    self._koniec_listy(*wartosc)
                elif rodzaj == "raport":
                    self._pokaz_raport(wartosc)
                elif rodzaj == "nowa_wersja":
                    self._pokaz_nowa_wersje(wartosc)
                elif rodzaj == "aktualizacja_postep":
                    pasek, stan, procent = wartosc
                    if pasek.winfo_exists():
                        pasek.set(procent / 100)
                        stan.configure(text=t("Pobieram nową wersję… {p}%").format(p=f"{procent:.0f}"))
                elif rodzaj == "aktualizacja_gotowa":
                    self._zainstaluj_aktualizacje(wartosc)
                    return  # okno zamknięte - koniec pętli
                elif rodzaj == "aktualizacja_blad":
                    okno, blad = wartosc
                    if okno.winfo_exists():
                        okno.destroy()
                    messagebox.showerror(t("Aktualizacja"), t("Nie udało się pobrać aktualizacji:\n{blad}").format(blad=blad))
                else:
                    self._dopisz(wartosc)
        except queue.Empty:
            pass
        self.after(100, self._odbierz_logi)

    def _ustaw_postep(self, procent: float | None, tekst: str | None = None):
        """Liczba = pobieranie (pasek z procentami), None = konwersja/tagi (pasek „mielący”).
        Napis obok paska: domyślnie procent, lista podaje własny („3/12”)."""
        if not self._pasek_widoczny:  # kolory tylko przy pokazaniu - każde configure() przerysowuje pasek
            self._pasek_widoczny = True
            self.pasek.configure(fg_color=POLE, progress_color=AKCENT)
        napis = tekst if tekst is not None else ("" if procent is None else f"{procent:.0f} %")
        if napis != self.postep_tekst.cget("text"):
            self.postep_tekst.configure(text=napis)
        if procent is None:
            if self._tryb_paska != "indeterminate":
                self._tryb_paska = "indeterminate"
                self.pasek.configure(mode="indeterminate")
                self.pasek.start()
        else:
            if self._tryb_paska != "determinate":
                self._tryb_paska = "determinate"
                self.pasek.stop()
                self.pasek.configure(mode="determinate")
            self.pasek.set(procent / 100)

    def _schowaj_postep(self):
        """Koniec pracy: pasek pusty, w kolorze tła (niewidoczny), bez napisu."""
        if self._tryb_paska != "determinate":
            self._tryb_paska = "determinate"
            self.pasek.stop()
            self.pasek.configure(mode="determinate")
        self.pasek.set(0)
        self._pasek_widoczny = False
        self.pasek.configure(fg_color=TLO, progress_color=TLO)
        self.postep_tekst.configure(text="")

    def _zamknij(self):
        self._zapisz_ustawienia_pobierania()  # folder wpisany ręcznie
        self._zatrzymaj_odsluch()
        self.przerwij_liste.set()
        for p in [self.proces, *self.procesy_listy]:
            if p:
                p.kill()
        self.destroy()


def autotest() -> int:
    """Nutka.exe --autotest > raport.txt - sprawdza, czy wszystkie części są na miejscu i czy YouTube, Spotify, PyPI
    i GitHub nadal współpracują. Kod wyjścia 1 = coś nie działa (to samo sprawdza codziennie czujnik w GitHub Actions,
    .github/workflows/czujnik.yml). `--pobierz` = dodatkowo pełne pobranie jednego utworu z listy Spotify.
    Gdy YouTube odrzuca ten adres („Sign in to confirm you're not a bot” - tak traktuje serwerownie, w tym runnery
    GitHuba), linie wideo/pobieranie kończą się jako „nie dało się sprawdzić” i nie liczą się do kodu wyjścia."""
    wyjscie_utf8()
    bledy: list[str] = []
    nie_sprawdzono: list[str] = []
    print(f"Nutka {WERSJA} - autotest ({'exe' if SPAKOWANY else 'skrypt'}), MATCODE")
    print(f"pakiety  {aktualizacje.FOLDER} -> {aktualizacje._wczytaj_stan() or 'wbudowane w exe'}")
    log = aktualizacje.FOLDER / "aktualizacje.log"
    if log.exists():
        print("ostatnie aktualizacje:\n  " + "\n  ".join(log.read_text(encoding="utf-8").splitlines()[-5:]))
    for program in ("ffmpeg", "ffprobe", "ffplay", "deno"):
        gdzie = shutil.which(program)
        print(f"{program:8} {gdzie or 'BRAK!'}")
        if not gdzie:
            bledy.append(program)

    def blokada_youtube(nazwa: str, stderr: str) -> bool:
        """„Sign in to confirm you're not a bot” - YouTube odrzuca adresy serwerowni (m.in. runnery GitHub Actions,
        na których chodzi czujnik). To nie jest błąd Nutki, więc nie liczy się do wyniku - tylko „nie sprawdzono”."""
        if "confirm you" not in stderr or "not a bot" not in stderr:
            return False
        print(f"{nazwa:8} NIE SPRAWDZONO: YouTube żąda logowania z tego adresu (tak traktuje serwerownie)")
        nie_sprawdzono.append(nazwa)
        return True

    def yt_dlp(nazwa: str, *argumenty: str):
        r = subprocess.run([*narzedzie("yt-dlp"), *argumenty], capture_output=True, text=True, env=ENV_UTF8,
                           creationflags=BEZ_OKNA)
        if r.stdout.strip():
            print(f"{nazwa:8} {r.stdout.strip()}")
        elif not blokada_youtube(nazwa, r.stderr):
            print(f"{nazwa:8} BŁĄD: {r.stderr.strip()[-300:]}")
            bledy.append(nazwa)

    yt_dlp("yt-dlp", "--version")
    # wideo: czy YouTube nadal daje H.264 + AAC do 1080p (bez pobierania) - Big Buck Bunny, film na wolnej licencji
    yt_dlp("wideo", "--ignore-config", "--no-warnings", "-f", "bv*+ba/b", "-S", JAKOSCI_WIDEO["1080p"],
           "--merge-output-format", "mp4", "--simulate", "--print", "%(height)sp %(vcodec)s + %(acodec)s -> %(ext)s",
           "--", "https://www.youtube.com/watch?v=aqz-KE-bpKQ")
    try:
        wyniki = szukaj_yt_music("dawid podsiadło", "Utwory", 3)
        if not wyniki:
            raise ValueError("pusta lista wyników")
        print(f"szukanie OK: {', '.join(w['tytul'] for w in wyniki)}")
    except Exception as e:
        print(f"szukanie BŁĄD: {e!r}")
        bledy.append("szukanie")
    try:  # playlista/album z YouTube w trybie listy (yt-dlp --flat-playlist): ten sam album, co niżej ze Spotify
        lista_yt = lista_youtube("https://music.youtube.com/playlist?list=OLAK5uy_lVDcOS2vGKJxdNAMxFIsoR6SeaGwPZaJo")
        if len(lista_yt.utwory) < 3:
            raise ValueError(f"lista ma tylko {len(lista_yt.utwory)} poz.")
        print(f"lista_yt OK: {lista_yt.rodzaj} „{lista_yt.nazwa}” ({lista_yt.utwory[0].rok}), {len(lista_yt.utwory)} poz., "
              f"1. {lista_yt.utwory[0].wykonawca} - {lista_yt.utwory[0].tytul}")
    except Exception as e:
        if not blokada_youtube("lista_yt", str(e)):
            print(f"lista_yt BŁĄD: {e!r}")
            bledy.append("lista_yt")
    lista = None
    try:
        lista = spotify_lista.wczytaj("https://open.spotify.com/album/00hXe7ttZI4gjjWYqKAdMX")
        if len(lista.utwory) < 3:
            raise ValueError(f"album ma tylko {len(lista.utwory)} utw.")
        print(f"spotify  OK: album „{lista.nazwa}”, {len(lista.utwory)} utw.")
    except Exception as e:
        print(f"spotify  BŁĄD: {e!r}")
        bledy.append("spotify")
    if lista is not None and "--pobierz" in sys.argv:  # pełna ścieżka listy: dopasuj -> yt-dlp -> tagi, 1 utwór do %TEMP%
        import tempfile
        from mutagen.id3 import ID3
        folder = Path(tempfile.mkdtemp(prefix="nutka-test-"))
        try:
            utwor = lista.utwory[2]
            plik = spotify_lista.sciezka_pliku(utwor, lista, folder)
            plik.parent.mkdir(parents=True, exist_ok=True)
            print(f"dopasowanie: {spotify_lista.dopasuj(utwor, klient_yt_music())}")
            if not utwor.youtube_id:
                raise ValueError("nie znaleziono utworu w YouTube Music")
            r = subprocess.run(komenda_utworu(utwor.youtube_id, plik), capture_output=True, text=True, env=ENV_UTF8,
                               creationflags=BEZ_OKNA)
            if r.returncode != 0 or not plik.exists():
                if not blokada_youtube("pobieranie", r.stderr):
                    raise ValueError(f"yt-dlp kod {r.returncode}: {r.stderr.strip()[-300:]}")
            else:
                spotify_lista.otaguj(plik, utwor, lista)
                slowa = teksty_piosenek.dodaj(plik, utwor.wykonawcy[0], utwor.tytul, utwor.album, utwor.sekundy)
                tagi = ID3(plik)
                print(f"pobieranie OK: {plik.name}, {plik.stat().st_size // 1024} KB, tytuł={tagi.get('TIT2')}, "
                      f"okładka={len(tagi.getall('APIC')[0].data) // 1024 if tagi.getall('APIC') else 0} KB, "
                      f"tekst={'z czasami' if slowa and slowa.z_czasami else 'zwykły' if slowa else 'brak'}")
        except Exception as e:
            print(f"pobieranie BŁĄD: {e!r}")
            bledy.append("pobieranie")
        shutil.rmtree(folder, ignore_errors=True)
    try:  # teksty piosenek: czy LRCLIB odpowiada i czy nadal oddaje tekst z czasami linijek dla znanego utworu
        slowa = teksty_piosenek.znajdz("Queen", "Bohemian Rhapsody", "A Night At The Opera", 355)
        if not (slowa and slowa.z_czasami):
            raise ValueError("brak tekstu z czasami dla „Bohemian Rhapsody”")
        print(f"teksty   OK: LRCLIB, „Bohemian Rhapsody” - {len(teksty_piosenek.linie(slowa.z_czasami))} linijek z czasami")
    except Exception as e:
        print(f"teksty   BŁĄD: {e!r}")
        bledy.append("teksty")
    try:  # ciche aktualizacje: czy PyPI odpowiada i czy wybór wersji (nightly yt-dlp) nadal działa
        najnowsze = {p: aktualizacje._najnowsza(p) for p in aktualizacje.PAKIETY}
        print("pypi     " + ", ".join(f"{p} {w}" for p, w in najnowsze.items()))
    except Exception as e:
        print(f"pypi     BŁĄD: {e!r}")
        bledy.append("pypi")
    try:
        wydanie = aktualizacja_programu.najnowsze_wydanie(REPO_GITHUB)
        print(f"github   najnowsze wydanie: {wydanie['wersja'] if wydanie else 'brak'} (masz {WERSJA})")
        if wydanie and wydanie["podpis_url"]:  # sprawdza też, czy biblioteka podpisu działa w tym exe
            suma = aktualizacja_programu.sprawdz_podpis(aktualizacja_programu._pobierz_json(wydanie["podpis_url"]),
                                                        wydanie["wersja"])
            print(f"podpis   OK - wydanie {wydanie['wersja']} podpisane kluczem autora (SHA256 {suma[:16]}…)")
        elif wydanie:
            print("podpis   BRAK - wydanie bez Nutka-Setup.podpis.json, program go nie zaproponuje")
            bledy.append("podpis")
    except Exception as e:
        print(f"github   BŁĄD: {e!r}")
        bledy.append("github")
    stan = "NIE DZIAŁA: " + ", ".join(bledy) if bledy else ("działa" if nie_sprawdzono else "wszystko działa")
    if nie_sprawdzono:
        stan += " (nie dało się sprawdzić: " + ", ".join(nie_sprawdzono) + ")"
    print(f"\nWYNIK    {stan}")
    return 1 if bledy else 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        zamknij_ekran_startowy()
    if len(sys.argv) > 1 and sys.argv[1] == "--yt-dlp":
        uruchom_narzedzie(sys.argv[1], sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == "--autotest":
        sys.exit(autotest())
    elif len(sys.argv) > 1 and sys.argv[1] == "--wersje":  # test kandydata w aktualizacje.py
        wyjscie_utf8()
        sys.exit(aktualizacje.test_kandydata())  # zepsuty kandydat = kod 1, bez okna z tracebackiem
    else:
        Aplikacja().mainloop()
