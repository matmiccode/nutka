# Hook "Stop" Claude Code: po odpowiedzi sprawdza, czy w repo sa niezacommitowane zmiany
# i czy ostatni commit jest starszy niz KONIEC_SESJI_MINUTY (domyslnie 20).
# Jesli tak - kaze Claude'owi nadpisac STAN w PROGRESS.md, zrobic commit i push przed zakonczeniem.
# Zabezpieczenia: nie dziala, gdy to juz kontynuacja po tym hooku (stop_hook_active), gdy nie ma gita,
# gdy katalog projektu nie jest znany.
$wejscie = [Console]::In.ReadToEnd()
try { $d = $wejscie | ConvertFrom-Json } catch { exit 0 }
if ($d.stop_hook_active -eq $true) { exit 0 }

$dir = $env:CLAUDE_PROJECT_DIR
if (-not $dir) { exit 0 }
if (-not (Test-Path (Join-Path $dir '.git'))) { exit 0 }
Set-Location $dir

$minuty = 20
if ($env:KONIEC_SESJI_MINUTY) { $minuty = [int]$env:KONIEC_SESJI_MINUTY }

$status = git status --porcelain 2>$null
if (-not $status) { exit 0 }

$ostatni = git log -1 --format=%ct 2>$null
$teraz = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
if ($ostatni -and (($teraz - [int]$ostatni) -lt ($minuty * 60))) { exit 0 }

$n = @($status).Count
$powod = "W repo sa niezacommitowane zmiany ($n plikow), a ostatni commit jest starszy niz $minuty min. " +
         "Zasada projektu: nadpisz blok STAN w PROGRESS.md (jesli istnieje), zrob commit po polsku i push. Potem zakoncz."
$wynik = @{ decision = 'block'; reason = $powod } | ConvertTo-Json -Compress
Write-Output $wynik
exit 0
