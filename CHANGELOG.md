# Historia zmian

Format: najnowsze na górze. Sekcja wersji jest jednocześnie opisem „Co nowego”, który program pokazuje
przy proponowaniu aktualizacji – pisz ją dla zwykłego użytkownika.

## [1.8.1] – w przygotowaniu

- **Koniec z oknem błędu przy starcie.** Od połowy listopada Nutka 1.8.0 przy każdym włączeniu pokazywała okno
  z niezrozumiałym błędem (nowa wersja jednej z bibliotek nie pasowała do programu). Nutka po cichu ją pomija,
  a okno już się nie pojawia.
- **YouTube znowu na bieżąco.** Przez ten sam kłopot Nutka przestała też dociągać poprawki pod zmiany
  w YouTube. Teraz każda część aktualizuje się osobno, więc jedna zepsuta nie blokuje pozostałych.

In English: **No more error window at startup** – since mid-November Nutka 1.8.0 showed a cryptic error window
every time it started (a new version of one of its libraries didn't fit the program); Nutka now skips it quietly.
**YouTube fixes flow again** – the same problem stopped Nutka from picking up fixes for YouTube changes; each part
now updates on its own, so one broken part no longer holds back the rest.

## [1.8.0] – 2026-11-11

- **Karaoke w Nutce.** W trakcie odsłuchu obok „Następny” jest przycisk „Karaoke”: okno z tekstem piosenki,
  w którym bieżąca linijka świeci się w rytm muzyki. Okno możesz powiększyć na cały ekran, a litery urosną razem
  z nim. Przy albumie tekst sam przechodzi na kolejny utwór.
- **Muzyka czy film – widać od razu.** Przełącznik „Muzyka (mp3) / Wideo (mp4)” stoi teraz na początku
  wiersza wyszukiwania, a nie na dole przy folderze, gdzie łatwo go było przeoczyć.
- **Teksty piosenek, kiedy chcesz.** Przy folderze jest przełącznik „Teksty do karaoke”. Wyłącz go, a Nutka
  przestanie dopisywać teksty do nowych mp3. Program zapamiętuje ten wybór. Znak „?” obok podpowiada, czym
  odtwarzać teksty i jak zrobić karaoke (to samo w instrukcji, w nowej części „Teksty i karaoke”).
- **Odsłuch znowu gra.** YouTube zaczął odrzucać odtwarzanie przez pierwsze sekundy, więc „Odsłuchaj” milczał.
  Nutka teraz chwilę czeka i w razie potrzeby próbuje jeszcze raz – pierwszy utwór rusza po kilku sekundach,
  kolejne z albumu bez przerwy.

In English: **Karaoke in Nutka** – while listening, the new “Karaoke” button opens the song's lyrics with the
current line lit up in time with the music; maximize the window and the letters grow with it. **Music or video
at a glance** – the “Music (mp3) / Video (mp4)” switch now sits at the start of the search row. **Lyrics when
you want them** – the “Lyrics for karaoke” switch next to the folder turns adding lyrics to new mp3 files on or
off, and the “?” next to it tells you how to play them. **Listening works again** – YouTube started refusing
playback for the first few seconds, so “Listen” stayed silent; Nutka now waits a moment and retries.

## [1.7.0] – 2026-11-06

- **Teksty piosenek.** Do każdego nowego mp3 Nutka dopisuje tekst piosenki z otwartej bazy LRCLIB, więc
  odtwarzacz pokaże go przy utworze. Gdy baza zna też czasy linijek, obok mp3 pojawia się plik .lrc, z którego
  tekst przewija się w rytm piosenki (np. w Poweramp albo AIMP). Nie każdy utwór jest w bazie – wtedy plik
  zostaje po prostu bez tekstu.
- **Silnik pobierania znowu aktualizuje się sam.** Od końca października Nutka po cichu odrzucała nowe wersje
  silnika pobierania, a bez nich YouTube prędzej czy później przestaje działać. Naprawione – po tej
  aktualizacji silnik znów odświeża się w tle.
- **O programie** – nowy link na dole okna: wersja, strona programu i licencje. Dolny pasek wygląda teraz jak
  w innych programach MATCODE: wersja po lewej, linki po prawej.

In English: **Song lyrics** – every new mp3 gets the lyrics from the open LRCLIB database, and when the line
timings are known, an .lrc file next to it lets your player (e.g. Poweramp or AIMP) scroll the lyrics in time
with the song. **The download engine updates itself again** – since late October Nutka quietly rejected new
versions of it, which sooner or later breaks YouTube downloads; fixed. **About** – a new link at the bottom of
the window with the version, the program website and licenses.

## [1.6.0] – 2026-10-15

- **Playlisty i albumy z YouTube pokazują się jako lista** – tak jak te ze Spotify. Wklej link do playlisty
  albo albumu (albo kliknij album z wyszukiwarki), a zobaczysz wszystkie pozycje z ptaszkami: odznacz, czego
  nie chcesz, i kliknij **Pobierz zaznaczone**. Nutka pobiera po 3 naraz, a przy każdej pozycji widać, co się
  dzieje.
- **Tylko nowe** – to, co już masz w folderze, jest oznaczone „masz już” i odznaczone. Wczytaj playlistę
  jeszcze raz, żeby dobrać nowe utwory albo filmy.
- **Muzyka albo wideo – jak chcesz.** Przełącznik **Muzyka / Wideo** działa też przy liście z YouTube: w trybie
  „Muzyka” pozycje pobierają się jako mp3 z okładką i tagami, w trybie „Wideo” jako filmy mp4 w wybranej
  jakości, do folderu filmów.
- **Jedno pole na wszystko.** Pole „Link” zniknęło – tytuł do wyszukania albo link z YouTube czy Spotify wpisujesz
  w to samo pole u góry (przycisk **Wklej** wkleja link ze schowka i od razu go sprawdza). Link do jednego filmu
  pokazuje się jako wiersz w tabeli, więc widzisz, co się pobierze. Przełącznik **Muzyka / Wideo** i jakość są
  teraz przy polu „Zapisz do”.
- **Prawy klik na wierszu** – kopiuj link, otwórz w YouTube albo Spotify, pokaż pobrany plik w folderze.
- **Zgłoś problem** w lewym dolnym rogu – Nutka sama sprawdza, co działa, kopiuje raport do schowka i otwiera
  stronę zgłoszenia na GitHubie z raportem w treści.
- Drobne: lepsze dopasowywanie utworów ze Spotify z literą „ł” w tytule.

In English: YouTube playlists and albums now open as a list, just like Spotify ones: paste the link (or pick
an album in the search), untick what you don't want and click **Download selected**. Items you already have
are marked “already yours”, so loading the playlist again picks up only the new ones. The **Music / Video**
switch works here too: mp3 with cover art and tags, or mp4 videos in the chosen quality. The “Link” field is gone:
titles and links go into the same box on top (the **Paste** button pastes and checks a link right away), a single
video shows up as a row in the table, and the **Music / Video** switch sits next to “Save to”. Right-click a row to
copy its link, open it in YouTube or Spotify or show the downloaded file. **Report a problem** in the bottom-left
corner runs a self-check and opens a GitHub issue page with the report inside.

## [1.5.0] – 2026-10-14

- **Nutka pobiera też filmy.** Obok pola „Link” jest przełącznik **Muzyka / Wideo**. W trybie „Wideo” link
  z YouTube (pojedynczy film albo cała playlista, także wielogodzinne nagrania) zapisuje się jako plik mp4,
  a obok wybierasz jakość: 1080p, 720p, 480p albo Najwyższa. Do 1080p Nutka bierze obraz H.264 i dźwięk AAC,
  więc plik gra na komputerze, telefonie i telewizorze bez dodatkowych kodeków.
- Filmy mają własny folder (domyślnie **Filmy \ Pobrane**), żeby nie mieszały się z muzyką. Pole „Zapisz do”
  pokazuje folder tego, co właśnie pobierasz.
- Nutka pamięta wybrane foldery, tryb i jakość między uruchomieniami.
- Ze Spotify, tak jak dotąd, pobiera się tylko muzyka – po wczytaniu listy program sam przełącza się na „Muzyka”.

In English: Nutka now downloads videos too. Next to the “Link” field there is a **Music / Video** switch: in “Video”
mode a YouTube link (a single video or a whole playlist, hours-long recordings included) is saved as an mp4 in the
quality you pick (1080p, 720p, 480p or Highest). Videos get their own folder (Videos \ Nutka by default), and Nutka
remembers your folders, mode and quality. Spotify stays music-only.

## [1.4.0] – 2026-10-09

- **Nutka mówi też po angielsku.** Na komputerze z Windowsem w innym języku niż polski program sam startuje
  po angielsku; język przełączysz przyciskiem „EN” / „PL” w prawym górnym rogu. Instrukcja jest w obu językach,
  a instalator pyta po angielsku, gdy Windows nie jest polski.
- Ekran startowy jest jeden dla obu języków, więc nie ma na nim polskich zdań.

In English: Nutka now speaks English. On a non-Polish Windows it starts in English; switch anytime with the
“EN” / “PL” button in the top-right corner. The guide and the installer are available in English as well.

## [1.3.0] – 2026-10-06

- **Spokojniejszy ekran**: pusty ekran i „Nic nie znaleziono” bez zbędnych nagłówków kolumn, pasek postępu
  pokazuje się tylko w trakcie pobierania (z procentem albo licznikiem „3/12” przy playliście), a „Następny”
  pojawia się dopiero podczas odsłuchu.
- Na dużym monitorze treść nie rozciąga się już na całą szerokość – okno wygląda dobrze zarówno
  zmaksymalizowane, jak i małe. Najmniejsze okno jest odrobinę większe, żeby wszystko się mieściło.
- Przyciski „Instrukcja” i „Postaw kawę autorowi” mają teraz ten sam, stonowany wygląd.
- „Sprawdź aktualizacje” w lewym dolnym rogu wygląda jak link – wcześniej trzeba było wiedzieć, że klika się
  w numer wersji.
- Drobiazgi: krótsza podpowiedź w wyszukiwarce, nazwa długiej playlisty skraca się do „…” zamiast zasłaniać
  przyciski, postęp utworu bez części dziesiętnej (64 % zamiast 64.0%), okno „Co nowego” bez pustego miejsca.
- **Instrukcja jako strona**: przycisk „Instrukcja” otwiera poradnik w przeglądarce – nadal działa bez internetu
  i jest ten sam, co na stronie programu.
- **Bezpieczniej**: każde wydanie jest podpisane cyfrowo kluczem autora – Nutka zainstaluje tylko wydanie
  z prawidłowym podpisem, pobrane z oficjalnego miejsca. Wklejony tekst traktuje jak link tylko wtedy, gdy
  naprawdę prowadzi do YouTube lub Spotify.

## [1.2.0] – 2026-10-05

- **Instrukcja w programie**: przycisk „Instrukcja” w prawym górnym rogu otwiera poradnik, jak korzystać
  z Nutki. Działa też bez internetu.
- Ładniejsza tabela wyników: za długie tytuły kończą się „…” zamiast uciętej litery, a utwory, których
  nie udało się pobrać, są wyróżnione na czerwono – od razu widać, co ponowić.
- Na liście mieści się więcej utworów, a pusty ekran podpowiada, od czego zacząć.
- Przycisk „Postaw kawę autorowi” dostał filiżankę i gładkie, zaokrąglone brzegi.

## [1.1.0] – 2026-10-02

- **Nowa nazwa: Nutka** (wcześniej Maestro), nowy nagłówek i ekran startowy. Przy pierwszej instalacji Nutka
  stoi obok starego programu – starego Maestro możesz odinstalować w Ustawieniach Windows.
- Podpowiedź w polu wyszukiwania mówi teraz wprost, co można wpisać albo wkleić (tytuł, wykonawca, link
  do utworu, albumu lub playlisty z YouTube i Spotify).
- W prawym górnym rogu jest przycisk „Postaw kawę autorowi” z podpisem MATCODE – całkowicie dobrowolny.
- **Playlisty i albumy ze Spotify**: wklej link, a Nutka pokaże listę utworów. Odznacz, czego nie chcesz,
  i kliknij „Pobierz zaznaczone”. Wczytanie playlisty trwa kilka sekund, pobieranie idzie po 3 utwory naraz.
- **Synchronizacja**: przy ponownym wczytaniu tej samej playlisty Nutka pokazuje, które utwory już masz,
  i pobiera tylko nowe.
- **Postęp i podsumowanie**: przy każdym utworze widać jego stan, a na końcu, ile się udało. Nieudane
  zostają zaznaczone – jedno kliknięcie i program próbuje jeszcze raz.
- Pliki ze Spotify mają dokładne tagi (tytuł, wykonawcy, album, numer, rok) i okładkę albumu.
- **Automatyczne aktualizacje programu**: gdy pojawi się nowa wersja, Nutka zaproponuje aktualizację
  i zainstaluje ją jednym kliknięciem. Ręcznie: kliknij numer wersji w lewym dolnym rogu.
- Odsłuch działa też dla utworów z listy Spotify.

## [1.0.0] – 2026-09-30

- Pierwsza wersja: wyszukiwarka YouTube Music, odsłuch (także całych albumów), pobieranie mp3 z YouTube
  i Spotify, ciemny motyw, ciche aktualizacje silnika pobierania.
