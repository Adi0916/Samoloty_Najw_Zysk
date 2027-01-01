# Samoloty – Największy Zysk

Projekt realizowany w ramach przedmiotu **Badania Operacyjne 2 (BO2)** na kierunku Automatyka i Robotyka (Semestr 5). Celem programu jest wyznaczanie optymalnych tras lotniczych generujących największy zysk.

Jeden samolot startuje z bazy (domyślnie `EPWA`), wykonuje loty między lotniskami w horyzoncie 30 dni (2880 slotów po 15 min) i musi skończyć harmonogram w bazie. Maksymalizowany jest zysk operacyjny (przychód z biletów minus koszty zmienne lotów). Dostępne są trzy metody.

* **DP** (`exact.py`) – dokładny solver programowania dynamicznego (służy też jako wyrocznia w testach),
* **heurystyka** (`search.py`) – lokalne przeszukiwanie z wieloma startami (`empty`, `farthest`, `profit_cost`, `profit_time`) i czterema operatorami sąsiedztwa (`shift`, `loop`, `detour`, `remove`).
* **symulowane wyżarzanie** (`annealing.py`) – te same ruchy, trzy krzywe chłodzenia, opcjonalny stały mnożnik temperatury oraz zapis najlepszego planu.

## Przycisk SA i wyniki bez window i retime

Z głównego katalogu repozytorium uruchom `uv run --frozen src/samoloty_najw_zysk/__init__.py`. Kliknij **Wyżarzanie SA…**, wybierz sieć, bazę, plan początkowy i parametry, następnie **Oblicz trasę SA**. Mapa pokazuje najlepszy znaleziony harmonogram. Po prawej są zysk, liczba przyjętych strat i godziny lotów. D1 oznacza dzień pierwszy.

[Okno parametrów](docs/sa-dlg.jpg) · [Przykładowy wynik na mapie](docs/sa-route.jpg) · [Raport PDF](output/pdf/SA-Synteza.pdf) · [Dane bez window i retime](research/classic)

Zachowano mapę i boczny panel z `master`. Przycisk zastąpił trzy niepodłączone przyciski. [Okno główne](src/gui/main_window.py) obsługuje mapę i odbiera wynik. [Formularz i wątek obliczeń](src/gui/sa_dialog.py) korzystają z lokalnego [zbioru lotnisk](research/dense/airports.csv) i tego samego modelu, startów oraz [solvera SA](src/samoloty_najw_zysk/annealing.py) co badania. Uruchom z pełnego repozytorium. Obliczenia nie wymagają API. Podkład mapy pobiera Leaflet i kafelki OpenStreetMap przez internet.

Przycisk **Dokładne DP** pod przyciskiem SA oblicza optimum dla tej samej sieci i bazy co ostatni uruchomiony SA (domyślnie EPWA, 200 × 7). Mapa pokazuje trasę optymalną, a panel wyników podaje lukę SA do optimum DP. **Wyczyść** usuwa trasę z mapy i wyniki, resetuje wybraną konfigurację i pozwala rozpocząć nowy bieg SA.

Przykład z raportu to EPWA, 200 × 7, `profit_time`, ziarno 60, 1200 prób, 10 prób na poziom, chłodzenie geometryczne od 10 000 do 100 zł, automatyczne α. Wagi `1 1 1 1 0 0 0` odpowiadają kolejno shift, loop, detour, remove, retime, replace, window. Wynik to 33 loty i 2 863 441,62 zł zysku operacyjnego. SA nie gwarantuje optimum. Do jego wyznaczenia służy DP.

**Raport, strony 38–59**. Przykład GUI jest na stronie 38. Rozdziały 10–12 obejmują 49 590 uruchomień, w tym 45 000 w strojeniu, 2 970 w niezależnej weryfikacji przy 1 200 próbach oraz 1 620 w sprawdzeniu krótszych budżetów. Przy wyłączonych window i retime dodatkowo wydzielamy replace, który sam dobiera godziny przez lokalne DP. W badaniu głównym porównujemy cztery ruchy klasyczne. Warianty z replace pokazano oddzielnie przy analizie wag.

Na 200 × 1 przy `random` dobór temperatury daje 10,00 p.p. przewagi nad LS10 i 10,02 p.p. nad kontrolą cold. Dla `profit_time` oba wyniki to 0,62 p.p. Na dłuższych horyzontach dla tych startów przy 1200 próbach prowadzi LS10. Dla 1000 × 30 i `random` przy 150 oraz 300 próbach bazowe SA wygrywa z LS10, ale przedziały względem cold obejmują zero. Sama wygrana z LS10 nie wystarcza do przypisania różnicy akceptacji strat.

[Plan badania](research/classic_design.py) wykorzystuje [siatkę nastaw](research/plain_design.py). W podkatalogach [200x1](research/classic/200x1), [200x7](research/classic/200x7) i [1000x30](research/classic/1000x30) połącz `axes.csv`, `summary.csv` i `raw.csv` przez `stage`, `start` i `key`. Kolumny `initial` i `best` są w groszach. Pliki `pairs.csv` i `short-pairs.csv` podają przewagę SA w punktach procentowych optimum, przedziały 95% i liczby zwycięstw, remisów i porażek. `thermal` oznacza dobór parametrów temperatury przy równych wagach. `full` rozszerza listę kandydatów o inne wagi ruchów klasycznych.

Pomiary można powtórzyć bez dostępu do OpenSky. Pliki robocze trafiają do `results/classic/tables`. Każdy proces utrzymuje osobny graf. Opcja `--refresh` ponawia również zapisane serie strojenia.

```powershell
uv run --frozen python -m research.classic_bench --jobs 1
uv run --frozen python -m research.classic_summary
uv run --frozen python -m research.classic_budget --jobs 1
uv run --frozen python -m pytest -q
```

[Odtworzenie przebiegu](research/classic_trace.py) przez `uv run --frozen python -m research.classic_trace` wykorzystuje wybór zapisany w repozytorium i aktualizuje `research/classic/200x1/trace.csv`. Odtworzenie nie zwiększa liczby niezależnych prób. Generator raportu czyta CSV z `research/classic` oraz `research/networks`.

## Raport zbiorczy SA dla trzech sieci i pięciu startów

[Raport PDF](output/pdf/SA-Synteza.pdf) · [Edytowalny Word](output/SA-Synteza.docx) · [Panel interaktywny](docs/Sieci-SA.html) · [94 wykresy i ilustracji PNG](output/SA-Synteza-wykresy.zip) · [Wyniki CSV](research/networks) · [Testy zgodności](tests/test_networks.py)

Pobierz plik `Sieci-SA.html` i otwórz go w przeglądarce. Panel działa offline. Wybierz start, parametr, miarę i punkt serii. Mniejsza luka do optimum DP oznacza lepszy wynik.

W każdej z trzech pełnych sieci **200 × 1, 200 × 7 i 1000 × 30** (lotniska × dni) wykonano ten sam zestaw 15 360 prób. Dodatkowe 540 prób obejmuje dziewięć pozostałych kombinacji rozmiaru i horyzontu. W rozdziałach 3–8 to **46 620 uruchomień**. Są to instancje obliczeniowe o pełnej siatce połączeń. Dane wejściowe i reguły budowy grafu opisują [generator](research/dense_model.py) i rozdział 3 raportu.

* **Strony 1–8** omawiają [algorytm SA](src/samoloty_najw_zysk/annealing.py), [ruchy klasyczne](src/samoloty_najw_zysk/moves.py), [lokalne DP](src/samoloty_najw_zysk/neighborhoods.py) i [wagi](src/samoloty_najw_zysk/weights.py). Punktem odniesienia jest W50 (`base`) z wagami `1 1 1 1 1 1 6`. Nazwa dotyczy ustawień algorytmu. Każdy start ma własny wynik W50.
* **Strony 9–23** pokazują pięć startów, skalę problemu i wpływ T₀, p₀, Tₖ, α, długości poziomu, krzywej chłodzenia oraz budżetu na jakość i czas. Start [random](research/random_profile.py) to losowy spójny plan. Dla niego i `profit_time` wykonano też przekroje wbudowanych trybów smart i window.
* **Strony 24–30** porównują ruchy pojedyncze, wagi, przebiegi poprawy, LS10 i kontrolę bez przyjmowania strat. Tryb window przydziela 50% prób czterem klasycznym ruchom, a 50% przebudowie okna. Sam operator window ma wagi `0 0 0 0 0 0 1`. Zysk z lokalnego DP w tym ostatnim wariancie nie dowodzi skuteczności akceptacji pogorszeń.
* **Strony 31–37** przedstawiają niezależną weryfikację, porównania parami i dobrane nastawy dla każdego startu oraz sieci. Przy 1 200 próbach wybrany wariant dla `profit_time` uzyskał kolejno średnie luki 3,75%, 3,69% i 5,74%, a dla `random` odpowiednio 4,14%, 8,48% i 21,54%. Dla jednego dnia oba przedziały 95% przewagi nad W50 obejmują zero.

### Jak odczytać i odtworzyć wyniki

[Projekt badania](research/synthesis_design.py) ustala wspólną siatkę parametrów. Seria `fit` obejmuje 346 konfiguracji ze startami, `modes` dodaje 124, a `context` kolejne 12. Każdą porównano na 30 ziarnach 60–89. W ramach pary ten sam start i ziarno obowiązują dla wszystkich nastaw. Osobno dla każdej sieci i startu wybieramy najmniejszą średnią lukę przy 1 200 próbach, raz z wagami W50, raz z możliwością zmiany ruchów. W `check` weryfikujemy 6 wariantów × 5 startów na rozłącznych ziarnach 910000–910029. To powtórzenia na tych samych sieciach. Porównanie 200 × 7 z 1000 × 30 zmienia również liczbę dni.

W katalogu [200x1](research/networks/200x1), [200x7](research/networks/200x7) lub [1000x30](research/networks/1000x30) znajdź parametr i nastawę w `*-axes.csv`. Pola `source_stage`, `start` i `key` wskazują wiersz w `*-summary.csv` oraz próby w `*-raw.csv`. Wspólne punkty kilku osi korzystają z jednego pomiaru. Pola `initial`, `best`, `dp` są w groszach. `seed` steruje wyszukiwaniem, a `profile` losowaniem planu. `gap` i `sd` to średnia luka w procentach i jej odchylenie w punktach procentowych. Czasy CPU i zegarowy w ms dotyczą wyszukiwania bez generowania grafu i startu. Zależą od komputera i równoległego obciążenia.

[Zakresy wrażliwości](research/networks/effects.csv) to różnice maksimum i minimum średniej luki w obrębie osi. Plik `choices.csv` zawiera wybór z serii fit. W `pairs.csv` dodatnie `adv_pp` oznacza przewagę wariantu `run` nad `vs`. Osobne pliki `scale-*.csv` służą wyłącznie do porównania skali przy W50.

Kontrolę danych uruchamia `uv run --frozen python -m pytest -q tests/test_networks.py`. Pełne obliczenia wykorzystują lokalną migawkę bez pobierania danych z API. Wyniki robocze trafiają do `results/networks`. Podział na procesy umożliwiają opcje `--jobs J --part I` z kolejnymi I od 0 do J−1. Przed podsumowaniem należy ukończyć wszystkie części etapu. Każdy proces utrzymuje własny graf w pamięci.

```powershell
uv run --frozen --with numpy==2.5.5 python -m research.network_bench
uv run --frozen --with numpy==2.5.5 python -m research.network_summary
uv run --frozen --with numpy==2.5.5 python -m research.network_bench --stages check
uv run --frozen --with numpy==2.5.5 python -m research.network_summary --check
uv run --frozen --with numpy==2.5.5 python -m research.network_scale
```

Generatory czytają opublikowane CSV z `research/networks`. Raport korzysta też z przykładów ruchów i śladów przebiegów z `research/sa_grid` oraz `research/synthesis`. Do odtworzenia Worda i grafik potrzebne są czcionki Arial i Times New Roman w Windows. Eksport PDF wykonano w Wordzie.

```powershell
uv run --frozen python docs/network_panel.py
uv run --frozen --with python-docx --with pillow python docs/raport_synteza.py
```

## Losowy start i SA bez window i retime

[Raport PDF](output/pdf/SA-losowy-start.pdf) · [Word](output/SA-losowy-start.docx) · [Wyniki CSV](research/plain) · [Plan doświadczeń](research/plain_design.py) · [Testy](tests/test_plain.py)

Na stronie 1 znajdziesz porównanie SA i LS10 na 12 pełnych grafach. Strony 2–3 wyjaśniają rolę akceptacji pogorszeń. Strony 4–10 pokazują wykresy temperatur, prawdopodobieństwa, mnożnika chłodzenia, budżetu i czasu. Strony 11–14 dotyczą ruchów, wag oraz wrażliwości, a strony 15–16 pokazują sprawdzenie na nowych planach i wnioski.

W tej serii **bazowe SA** startuje z [losowego spójnego planu](research/random_profile.py). Losowanie kierunku i oczekiwania nie odczytuje zysków. Ustawienia to 1 200 prób, 10 prób na poziom, chłodzenie geometryczne z 10 000 do 100 zł i wagi `1 1 1 1 0 0 0`. Dodatkowy ruch `replace` z lokalnym doborem godzin występuje jedynie w badaniu operatorów. Badanie korzysta z osobnych wywołań solverów.

Każda grupa ma 30 startów. Numer profilu i mieści się w przedziale 0–29.

* `validation` obejmuje 100, 200, 500 i 1 000 lotnisk na 1, 7 i 30 dni. Ziarno startu to 301000 + i, a wyszukiwania 401000 + 2i oraz kolejna liczba. Panel `confirm` sprawdza na tych samych planach sam shift oraz sam replace.
* `sweep` porównuje parametry na 200 × 1, 200 × 7 oraz 1 000 × 30. Ziarna wynoszą 501000 + i i 601000 + i. Panel `p0` ponownie używa tych samych par i przelicza prawdopodobieństwo przyjęcia straty 10 000 zł na temperaturę początkową.
* `holdout` sprawdza wybrane ustawienia na tych trzech sieciach przy nowych ziarnach 701000 + i oraz 801000 + i. Największa przewaga nad LS10 wystąpiła na jednej dobie przy liniowym chłodzeniu z 200 000 do 100 zł. Dla tygodnia i miesiąca lepszą średnią miało LS10.

### Odtworzenie pomiarów

Uruchom w katalogu projektu. Wystarczy dołączony wycinek [lotnisk](research/dense/airports.csv) i [wartości DP](research/dense/info.csv). Nie potrzeba bazy SQLite ani połączenia z OpenSky. NumPy służy do obliczeń na dużych grafach. Krótka próba obejmuje jeden profil i sześć konfiguracji, każdą z dwoma ziarnami wyszukiwania.

```powershell
uv run --frozen --with numpy==2.5.5 python -m research.plain_bench --cases 200x1 --profiles 0 --panels validation --out results/plain/demo
uv run --frozen python -m pytest -q
```

Pełna seria obejmuje 15 300 wywołań. Pierwsze polecenie może pracować długo. Wyniki trafią do `results/plain`, a dołączona seria w `research/plain` pozostanie bez zmian.

```powershell
uv run --frozen --with numpy==2.5.5 python -m research.plain_bench
uv run --frozen python -m research.plain_summary
uv run --frozen --with numpy==2.5.5 python -m research.plain_curves
```

* [plain_bench.py](research/plain_bench.py) sprawdza każdy start i wynik. [raw.csv](research/plain/raw.csv) przechowuje `initial`, `best`, `dp` i `final_grosz` w groszach. `cpu_ms` i `wall_ms` mierzą czas procesora i czas rzeczywisty wywołania. Podczas badania równolegle pracowało kilka procesów. Do porównania jakości obie metody dostają tyle samo prób.
* [plain_summary.py](research/plain_summary.py) łączy wyniki po `case, panel, run`. [axes.csv](research/plain/axes.csv) przypisuje nastawę do konfiguracji. Wspólne konfiguracje kilku wykresów są mierzone jednokrotnie w danym panelu. W [summary.csv](research/plain/summary.csv) pole `gap` jest średnią luką do DP w procentach, `sd` odchyleniem standardowym luk pojedynczych biegów, `losses` średnią liczbą przyjętych pogorszeń, a `accept_pct` udziałem przyjętych pogorszeń we wszystkich propozycjach pogarszających zysk.
* [pairs.csv](research/plain/pairs.csv) podaje przewagę SA wobec `vs` przy tym samym budżecie i wagach. Pola `ref_panel, ref_run` wskazują konkurenta. `adv_pp` to 100 × (zysk SA − zysk konkurenta) / DP. `wins, ties, losses` liczą porównania po uśrednieniu w obrębie startu. Przedziały `low_pp, high_pp` pochodzą z 5 000 losowań całych profili z powtórzeniami, ziarno 8011.
* [plain_curves.py](research/plain_curves.py) zapisuje co 50 prób zysk bieżący i rekord w plikach `curves-*.csv`. [curves.csv](research/plain/curves.csv) pokazuje uśrednione luki do DP. Odtworzenia sprawdzają rekord każdego przebiegu względem pomiaru bez zapisu śladu.

Raport i osobne obrazy można ponownie wygenerować na Windows z fontami Arial poleceniem `uv run --frozen --with python-docx --with pillow python docs/raport_plain.py`. Skrypt czyta serię z `research/plain`, odtwarza DOCX w `output` i zapisuje obrazy w `results/plain/wykresy`. Komentarze liczbowe dotyczą opublikowanej tu serii. PDF wyeksportowano z Worda.

## Analiza wrażliwości SA

[Raport PDF](output/pdf/Wrazliwosc-SA.pdf) · [Word](output/Wrazliwosc-SA.docx) · [Atlas ruchów PDF](output/pdf/Atlas-ruchow-SA.pdf) · [Atlas Word](output/Atlas-ruchow-SA.docx) · [Interaktywne wykresy](docs/Wykresy-SA.html) · [Wyniki CSV](research/sa_grid)

Na pierwszej stronie raportu jest ranking wrażliwości. Strony 3–8 pokazują wpływ ruchów, wag, startu, temperatur, chłodzenia i budżetu. Strony 9–11 zestawiają SA i LS. Atlas pokazuje zmiany tras oraz czasy operatorów. Panel HTML działa po otwarciu z dysku. W widoku 200 × 7 lub 1000 × 30 kliknij wybrany ruch, aby zobaczyć również porównanie z LS.

Wagi SA podaje się w kolejności `shift loop detour remove retime replace window`. Domyślne tryby sprzed rozszerzenia nadal działają. Przy jawnych wagach zero wyklucza ruch nawet wtedy, gdy pozostałe nie mogą zbudować planu. W przypadku pustego startu dopuszczaj `loop`. Opcja `--sa-weights` dotyczy wyłącznie SA. Badanie LS korzysta z osobnego wywołania funkcji `improve` z tym samym wektorem.

```powershell
uv sync --frozen
uv run --frozen python -m pytest -q
uv run --frozen python -m research.sa_demo --t0 10000 --sa-weights 1 1 1 1 1 1 6 --out results/demo-M50
uv run --frozen python -m research.sa_demo --sa-weights 0 0 0 0 0 0 1 --out results/only-window
uv run --frozen python -m research.sa_demo --start empty --t0 10000 --sa-weights 0 1 0 0 0 0 9 --out results/loop-window
```

W demonstracji używamy 10 portów. Pełne badania odtwarza się oddzielnie. Poniższe polecenia należy wykonać po kolei z katalogu projektu. Wykorzystują zapisane dane i dokładne wyniki DP z `research/dense`. Obliczenia na dużych grafach wymagają więcej czasu i pamięci.

```powershell
uv run --frozen --with numpy==2.5.5 python -m research.sa_factorial
uv run --frozen --with numpy==2.5.5 python -m research.sa_replay
uv run --frozen python -m research.sa_summary
uv run --frozen --with numpy==2.5.5 python -m research.sa_context
```

Własne wyniki trafiają do `results/sa_grid`. W repozytorium pozostaje sprawdzona seria w `research/sa_grid`. Plik `groups.csv` wiąże wykres i wartość parametru z parą `case, label` w `summary.csv`. Ten sam klucz z ziarnem identyfikuje przebieg w `raw.csv`. W `context.csv` klucz obejmuje też metodę. Czas CPU serii głównej uwzględnia tworzenie śladu. Porównanie SA i LS w `context-summary.csv` używa odrębnych pomiarów bez tego śladu. Czasy zależą od sprzętu i obciążenia.

Do odtworzenia panelu z załączonych CSV użyj `python docs/wykresy_sa.py`. Do odtworzenia dokumentów i PNG w Windows służy `uv run --frozen --with python-docx --with pillow python docs/raport_sa.py` z zainstalowanymi czcionkami Arial. To polecenie odtwarza oba pliki DOCX w `output` i archiwa ilustracji w `results/sa_grid`. PDF wyeksportowano przez Word. Numery wierszy w starszych sprawozdaniach dotyczą wcześniejszych rewizji. Aktualny przewodnik HTML wskazuje kod dołączony do tej wersji.

## Badania ruchów, losowych startów i przyjmowania strat

[Sprawozdanie Word](output/Sprawozdanie-BO2.docx) · [PDF z 18 wykresami](output/pdf/Sprawozdanie-BO2.pdf) · [Przewodnik po 18 plikach kodu](docs/Kod-krok-po-kroku.html) · [Wyniki CSV](research/moves)

Otwórz przewodnik HTML w przeglądarce lokalnie. Wybierz plik oraz objaśnienie, żeby zobaczyć odpowiadające mu wiersze. W sprawozdaniu strony 4–9 opisują losowy start, LS, ruchy i SA, strony 10–21 eksperymenty, a od strony 25 znajduje się komentarz do kodu.

Opcja `--moves` dla LS i SA zachowuje domyślne `classic`. Warianty `retime` (zmiana godzin), `replace` (podmiana portu) i `window` (lokalne DP) losują wskazany ruch w połowie prób, a w pozostałych stosują klasykę. Wariant `smart` daje każdej z czterech rodzin prawdopodobieństwo 25%. Dla planu z mniej niż dwoma lotami zawsze działa klasyka.

Wcześniejszy wariant `base` używa domyślnych ustawień SA, w tym 10 000 zł na początku, 100 zł na końcu i 1200 prób. W serii diagnostycznej `base` opisuje ustawienia temperatury i budżetu przy ruchach podanych w kolumnie `mode`. Wariant `cold` zachowuje remisy i odrzuca każde pogorszenie.

### Odtworzenie doświadczeń bez OpenSky

```powershell
uv sync --frozen
uv run --frozen python -m pytest -q
uv run --frozen python -m research.sa_demo --moves window --out results/demo-window
uv run --frozen python -m research.barrier
uv run --frozen --with numpy==2.5.5 python -m research.move_bench
uv run --frozen --with numpy==2.5.5 python -m research.move_budget
uv run --frozen --with numpy==2.5.5 python -m research.move_temperature
uv run --frozen --with numpy==2.5.5 python -m research.ls_walk
uv run --frozen --with numpy==2.5.5 python -m research.move_random
uv run --frozen --with numpy==2.5.5 python -m research.move_acceptance
uv run --frozen --with numpy==2.5.5 python -m research.move_acceptance --random-start
```

Wyniki trafiają do `results/moves`, a dane porównawcze znajdują się w `research/moves`. W każdej z sześciu instancji `move_random` buduje 30 losowych, ciągłych harmonogramów od EPWA do EPWA. Plik `starts.csv` zawiera ich odcinki. Wszystkie metody dostają wspólny plan dla danego ziarna. Profil losowy jest częścią eksperymentu.

## Wersja lokalna z wyżarzaniem

[Raport PDF z wykresami](output/pdf/Master-SA.pdf) · [Dokumentacja w Markdown](docs/RAPORT.md) · [Dane i wyniki](research/sa)

**Rozszerzone badanie pełnych grafów** obejmuje 100, 200, 500 i 1000 portów oraz horyzonty 1, 7 i 30 dni. [Aneks PDF](output/pdf/Siec-1000.pdf) · [Opis metod i wyników](docs/SIEC_GESTA.md) · [Tabele CSV](research/dense)

Duże scenariusze działają w osobnym skrypcie z NumPy. Po przygotowaniu zależności skrypt korzysta z lokalnej kopii danych. Poniższe polecenia wykonują pełne badanie i sprawdzają wyniki. Krótszą próbę uruchomisz przez dodanie `--sizes 100 200 --days 1 7` do pierwszego polecenia. Weryfikacja `check_dense` wymaga pełnej serii głównej.

```bash
uv run --frozen --with numpy==2.5.5 python -m research.dense_bench
uv run --frozen --with numpy==2.5.5 python -m research.check_dense
```

Wyniki nowych uruchomień znajdziesz w `results/dense`. Plik `research/dense/summary.csv` zawiera oryginalne pomiary dla 1200 prób. W `research/dense/extra` znajdziesz dodatkowe 4800 prób na przebieg dla miesiąca na 1000 lotniskach. Sieć obejmuje wszystkie kierunki mieszczące się w zasięgu, bez wymogu obserwacji rejsu na każdej trasie.

Gałąź `codex/master-sa` bazuje na `670afa5`. Zachowuje model cen i popytu z mastera oraz format eksportu. Na gałęzi `anneling_numeric_tests` SA można uruchomić również przyciskiem w GUI. Wydania z GitHuba opisane niżej dotyczą projektu bazowego.

### Przykład bez pobierania danych z API

W katalogu projektu w PowerShell uruchom poniższe polecenia. Po przygotowaniu środowiska obliczenia są lokalne.

```powershell
uv sync --frozen
$env:PYTHONPATH = "src"
$py = ".\.venv\Scripts\python.exe"
& $py -m research.sa_demo
& $py -m pytest -q
```

W `results/demo/plan.csv` znajdziesz 156 lotów i 11 188 027,27 zł zysku operacyjnego, a w `results/demo/trace.csv` wszystkie decyzje. Demo używa T0 = 500 zł i ziarna 30. Dla bazowej konfiguracji uruchom `& $py -m research.sa_demo --t0 10000 --out results/base`.

### Badanie parametrów bez sieci

```powershell
& $py -m research.sa_study --out results/sa --repeats 30
& $py -m research.sa_control --out results/sa --repeats 30
& $py -m research.sa_analysis --out results/sa
& $py -m research.sa_moves --out results/sa
```

Główne pomiary są w `research/sa/raw-*.csv`, zestawienia w `summary-*.csv`, dodatkowe próby w `control.csv`. Dane wejściowe `airports.csv` pochodzą z archiwalnej bazy projektu. Opcjonalne `& $py -m research.check_snapshot` wymaga pełnej historii Git. W ZIP wystarczają dołączone dane.

### Wyżarzanie w CLI z aktualnymi stanami

Po wygenerowaniu `src/dane/lotniska.csv` przez `& $py -m sql.scheduler` i `& $py -m sql.queries` można wykonać poniższe polecenia. Każde wywołanie ponownie pobiera stany OpenSky i nadpisuje `src/dane/wynik_harmonogramu.csv`.

```powershell
& $py -m samoloty_najw_zysk.cli --method sa --sa-steps 1200 --sa-t0 500 --sa-end 100 --sa-level 10 --sa-cooling geometric --seed 30
& $py -m samoloty_najw_zysk.cli --method all-sa --iterations 30 --samples 10 --seed 30
```

`--method all` zachowuje DP i LS. `--method all-sa` dodaje SA. Domyślne SA stosuje start `profit_time`, T0 = 10 000 zł i Tk = 100 zł. Szczegóły opcji `--sa-start`, `--sa-cooling` i `--sa-alpha` znajdziesz w `--help` oraz w raporcie.

## 📦 Gotowe pliki do pobrania

Gotową aplikację, bez uruchamiania projektu ze źródeł, można pobrać z zakładki **Releases** na GitHubie:

👉 **https://github.com/Adi0916/Samoloty_Najw_Zysk/releases**

W najnowszym wydaniu (sekcja *Assets*) dostępne są pliki dla poszczególnych systemów:

| Plik | System | Instalacja / uruchomienie |
|---|---|---|
| `.exe` | Windows | Pobranie i uruchomienie pliku (instalator lub program, zależnie od wydania). |
| `.deb` | Debian, Ubuntu i pochodne | `sudo apt install ./nazwa_pliku.deb` |
| `.AppImage` | Większość dystrybucji Linuksa | `chmod +x nazwa_pliku.AppImage`, potem `./nazwa_pliku.AppImage` |

Pliki są budowane dla konkretnych wydań, dlatego należy wybrać wydanie z najwyższym numerem wersji. Uruchamianie ze źródeł (poniżej) jest potrzebne tylko do pracy nad kodem, testów i eksperymentów.

## 📁 Struktura projektu

```text
Samoloty_Najw_Zysk/
├── src/
│   ├── dane/
│   │   ├── lotniska.csv       # Surowe dane unikatowych lotnisk wybranych losowo
│   │   ├── sciezka.py         # Przykładowa definicja trasy/ścieżki (wersja testowa)
│   │   └── wynik_harmonogramu.csv  # Wynik optymalizacji (generowany przez CLI)
│   ├── sql/
│   │   ├── scheduler.py       # Punkt startowy pobierania danych (tabele + ETL)
│   │   ├── etl.py             # ETL: stany samolotów, loty, lotniska (OpenSky)
│   │   ├── api_client.py      # Klient OpenSky REST API
│   │   ├── database.py        # Połączenie z SQLite i schemat tabel
│   │   └── queries.py         # Eksport lotnisk z bazy do lotniska.csv
│   ├── gui/
│   │   ├── sa_dialog.py       # Parametry i obliczenia SA w tle
│   │   └── main_window.py     # Interfejs graficzny aplikacji (GUI, mapa Leaflet)
│   └── samoloty_najw_zysk/
│       ├── __init__.py        # Główny punkt startowy programu (main, GUI)
│       ├── models.py          # Modele lotnisk, tras i harmonogramu
│       ├── data_loader.py     # CSV i dane OpenSky REST
│       ├── calculations.py    # Ekonomia i popyt
│       ├── validation.py      # Walidacja tras i harmonogramów
│       ├── initial.py         # Konstrukcje rozwiązań początkowych
│       ├── moves.py           # Ruchy lokalne i naprawa harmonogramu
│       ├── search.py          # Przeszukiwanie lokalne
│       ├── annealing.py       # Symulowane wyżarzanie
│       ├── exact.py           # Solver referencyjny DP
│       └── cli.py             # Uruchamianie obliczeń z terminala
├── tests/
│   ├── conftest.py                  # Dodaje src/ do sys.path
│   ├── helpers.py                   # make_problem(): Problem z tymczasowego CSV i zamrożonych stanów
│   ├── oracle.py                    # Wyrocznia: brute force, generator losowych lotnisk i stanów
│   ├── test_optimization.py         # Testy integracyjne (CSV -> problem -> DP -> CSV, mock API)
│   ├── test_unit_calculations.py    # Weryfikacja "ręczna": geometria, koszty, popyt, zysk, walidacja
│   └── test_exact_vs_bruteforce.py  # Instancje o znanym optimum oraz DP kontra brute force
├── pyproject.toml             # Konfiguracja projektu i lista zależności
└── uv.lock                    # Plik blokady wersji pakietów
```

### Opis katalogów:

* **`src/dane/`** – przechowuje surowe dane wejściowe oraz testowe struktury tras. Plik `lotniska.csv` zawiera unikatowe lotniska wybrane losowo i posortowane alfabetycznie; jest przeznaczony do dalszego przetwarzania w `src/samoloty_najw_zysk/`. Plik `sciezka.py` służy obecnie jako przykładowa implementacja ścieżki do testów.
* **`src/sql/`** – pobieranie danych z OpenSky do bazy SQLite oraz eksport lotnisk do CSV.
* **`src/gui/`** – moduł odpowiedzialny za warstwę wizualną oraz interfejs użytkownika (okna aplikacji, wizualizacja tras).
* **`src/samoloty_najw_zysk/`** – pakiet logiki modelu, optymalizacji oraz CLI; `__init__.py` uruchamia GUI.
* **`tests/`** – testy automatyczne (poprawność implementacji, przypadki skrajne, złożoność).

## 🛠️ Wymagania

*(Dotyczy uruchamiania ze źródeł. Gotowe pliki z sekcji „Gotowe pliki do pobrania” nie wymagają instalacji Pythona ani `uv`.)*

* **Python** (wersja zgodna z `.python-version`, zostanie automatycznie pobrana)
* [**uv**](https://docs.astral.sh/uv/) – szybki menedżer pakietów i środowisk wirtualnych dla Pythona.


## 🚀 Uruchomienie projektu

Poniższe polecenia wykonaj w **głównym katalogu repozytorium** w Bash. Polecenia PowerShell znajdziesz na początku pliku.

1. **Pobranie zależności i utworzenie środowiska wirtualnego:**
   ```bash
   uv sync
   ```
   *(Komenda automatycznie pobierze odpowiednią wersję Pythona oraz zainstaluje wszystkie wymagane biblioteki w izolowanym środowisku `.venv`).*

2. **Pobranie danych:**
   ```bash
   PYTHONPATH=src uv run python -m sql.scheduler
   ```

3. **Utworzenie CSV z surowymi danymi lotnisk:**
     ```bash
     PYTHONPATH=src uv run python -m sql.queries
     ```
   *(Polecenie tworzy tylko `src/dane/lotniska.csv`; nie generuje tras, slotów, popytu ani zysków.)*

4. **Wyznaczenie harmonogramu lotów:**
   ```bash
   uv run python -m samoloty_najw_zysk.cli --method all
   ```
   *(Optymalizator wczytuje lotniska z `src/dane/lotniska.csv` i anonimowo pobiera bieżące stany z OpenSky REST API. Dopuszczalne kierunki tworzy ze wszystkich par w zasięgu 6150 km. Samoloty na ziemi w promieniu 10 km od lotnisk zwiększają bazowy popyt do limitu modelu. Dostępne są `dp`, `heuristic`, `all`, `sa` i `all-sa`. Podsumowania i loty zapisuje do `src/dane/wynik_harmonogramu.csv` (kwoty w PLN, sloty oraz opis czasu).)*

5. **Uruchomienie GUI:**
   ```bash
   uv run src/samoloty_najw_zysk/__init__.py
   ```

## 🧪 Testy

`pytest` znajduje się w grupie zależności deweloperskich w `pyproject.toml`.

Uruchamianie:

```bash
uv run pytest                                     # wszystkie testy
uv run pytest tests/test_unit_calculations.py -v  # jeden plik, szczegółowo
uv run pytest tests/test_exact_vs_bruteforce.py -v
```

**Zakres testów:**

| Plik | Co sprawdza |
|---|---|
| `test_annealing.py` | Parametry i przebieg SA, legalność harmonogramów, powtarzalność, granice oraz zgodność CLI. |
| `test_sa_study.py` | Pomiary, harmonogramy i decyzje z dołączonych śladów. |
| `test_optimization.py` | Przepływ end-to-end na 3 lotniskach: CSV → problem → solver DP → zapis wyników; mock REST API OpenSky. |
| `test_unit_calculations.py` | „Ręczna symulacja” na 2 lotniskach na równiku: dystans (haversine, antypody, ±180°), czas lotu w slotach, koszt, popyt, cena biletu, zysk, limit pojemności i bonusu aktywności, ręcznie ułożony cykl A→B→A, harmonogramy niepoprawne odrzucane przez walidator. |
| `test_exact_vs_bruteforce.py` | Instancje ze znanym optimum liczonym ręcznie (jeden cykl, dwa cykle, same trasy nieopłacalne) oraz porównanie solvera DP z niezależnym brute force (`oracle.py`) na 48 losowych małych instancjach (2–4 lotnisk). |
