# Plan lotów i symulowane wyżarzanie | BO2

## 01 · Projekt · Co pokazuje doświadczenie

Zadanie polega na zaplanowaniu lotów jednego samolotu. W każdej chwili możemy poczekać albo polecieć do innego portu. Ostatnie lądowanie ma wypaść w bazie. Porównuję programowanie dynamiczne (DP), przeszukiwanie lokalne (LS) i dodane symulowane wyżarzanie (SA). Wszystkie trzy metody korzystają z identycznych cen, kosztów i ograniczeń w ramach danej instancji.

<!-- figure overview -->

|Porty × dni|Optimum DP w PLN|LS, luka|SA 500, luka|Najlepszy wariant SA¹|
|---|---|---|---|---|
|3 × 1|434 499,50|0,00%|0,00%|500 zł|
|5 × 7|2 895 426,74|10,99%|11,25%|500 zł|
|10 × 30|13 250 698,94|15,43%|14,52%|500 zł|
|100 × 1|555 960,37|28,25%|33,96%|odwrotne, 31,74%|

¹ Najniższa mediana luki przy 1200 próbach wśród zbadanych konfiguracji SA. Wiersz 5 × 7 służył do strojenia. Pozostałe były sprawdzianem na innych rozmiarach. W ostatnim wszyscy startowali od pustego planu.

### Co z tego wynika
Przy dziesięciu lotniskach i miesiącu SA 500 wygrywa z LS w 22 z 30 par uruchomień. DP osiąga wyższy wynik i zajmuje mniej czasu niż samo SA w tym przypadku. Na stu lotniskach LS ma przewagę nad każdą badaną wersją SA, choć osiąga wynik znacznie niższy od DP.

> Wynik opisuje model z mastera. Taryfy i liczby podróżnych są obliczane ze wzorów. Zakres badania obejmuje 1384 główne pomiary oraz osobno 120 kontroli mechanizmu akceptacji strat.

## 02 · Projekt · Jak uruchomić i odczytać wynik

Wszystkie przykłady zakładają katalog główny rozpakowanego projektu i PowerShell. Projekt wymaga Pythona 3.14 lub nowszego. Pliki pyproject.toml i uv.lock odziedziczono z mastera. Pierwsze utworzenie środowiska może pobrać zależności.

### Najkrótsza ścieżka bez API
```
uv sync --frozen
$env:PYTHONPATH = "src"
$py = ".\.venv\Scripts\python.exe"
& $py -m research.sa_demo
& $py -m pytest -q
```

Demonstracja buduje instancję 10 × 30, wybiera profit_time, T0 = 500 zł, Tk = 100 zł, 1200 prób, 10 prób na poziom, chłodzenie geometryczne i ziarno 30. Po instalacji działa bez sieci. Kolejne wywołanie zapisze ponownie pliki w tym samym katalogu. Opcja --out zmienia miejsce zapisu.

|Plik|Co powinno się w nim znaleźć|
|---|---|
|results/demo/plan.csv|1 podsumowanie i 156 odcinków. Wynik operacyjny 11 188 027,27 zł. Po kosztach załogi 10 738 027,27 zł.|
|results/demo/trace.csv|Stan początkowy i 1200 prób. Najwyższy wynik pojawia się po raz pierwszy w kroku 1197.|
|research/sa/raw-10x30.csv|Odszukaj variant = selected, seed = 30. Porównaj profit_grosz, flights i best_step.|
|research/sa/plans-10x30.csv|Po filtrze selected dostaniesz popyt, cenę i koszt każdego z tych lotów.|

### Zmień jeden parametr
```
& $py -m research.sa_demo --t0 10000 --out results/base
& $py -m research.sa_demo --t0 10000 --cooling linear --out results/lin
```

Porównaj oba pliki plan.csv. W śladach wyszukaj accept_worse, porównaj kwoty current_grosz i best_grosz, a potem sprawdź liczbę kroków od ostatniej poprawy. Jeden pokazowy przebieg może dać odwrotną kolejność metod niż mediana.

## 03 · Projekt · Zakres zmian względem mastera

Punktem wyjścia jest lokalny master 670afa5. Gałąź codex/master-sa powstała bezpośrednio na tym stanie. Eksperymenty wykorzystują metody i model z tej wersji, dzięki czemu wynik można sprawdzić niezależnie od wcześniejszej gałęzi rozwojowej.

|Ścieżka|Zmiana i rola|
|---|---|
|src/samoloty_najw_zysk/annealing.py|Nowy moduł. Konfiguracja, plan początkowy, temperatury, reguła Metropolisa, pętla SA, licznik decyzji i opcjonalny ślad.|
|src/samoloty_najw_zysk/cli.py|Import modułu, dwa tryby wyboru i parametry SA. Dodany wynik trafia do istniejącej klasy i funkcji eksportu.|
|tests/test_annealing.py|Nowe testy mechanizmu, granic, powtarzalności i zgodności CLI.|
|tests/test_sa_study.py|Kontrola dołączonych wyników, planów i logiki decyzji w śladach.|
|research/|Odseparowane skrypty demonstracji, danych, doświadczenia, kontroli i porównania. Folder sa zawiera wejście i wyniki.|
|README.md, docs/, output/pdf/|Instrukcja, dokumentacja badań oraz wersja do czytania i druku.|

### Co pozostało takie samo
W katalogu src zmianie uległ tylko istniejący cli.py i przybył jeden plik. Zachowano oryginalne algorytmy, ich ustawienia, wszystkie operatory, przeliczniki rynku, import OpenSky, schemat SQLite, format CSV, przykładową ścieżkę, wygląd i działanie GUI. Zachowano również pierwotne testy, pliki zależności i proces budowania pakietów.

```
git diff --stat master HEAD -- src
git diff master HEAD -- src/samoloty_najw_zysk/cli.py
git diff --exit-code master HEAD -- src/gui src/sql src/dane uv.lock
```

> Komendy Git wymagają repozytorium. Archiwum ZIP zawiera gotowy stan źródeł i wyniki. Funkcja ML z oddzielnej wersji nie wpływa na żaden pomiar w tym raporcie.

## 04 · Projekt · Droga danych przez aplikację

<!-- figure flow -->

### Uruchomienie na bieżących danych z mastera
Po ustawieniu zmiennych z instrukcji uruchomienia wykonaj poniższe polecenia. Ten wariant wymaga dostępu do OpenSky. Wygenerowane pomiary raportu korzystają wyłącznie z lokalnego wejścia.

```
& $py -m sql.scheduler
& $py -m sql.queries
& $py -m samoloty_najw_zysk.cli --method sa --sa-t0 500 --seed 30
& $py -m samoloty_najw_zysk.cli --method all-sa --seed 30 --iterations 30 --samples 10
```

### Dwa osobne odczyty stanów
Scheduler pobiera pozycje i historię lotów do SQLite. Polecenie queries wybiera porty i eksportuje współrzędne. CLI po wczytaniu CSV ponownie pobiera aktualne stany, gdy build_problem dostanie aircraft_states = None. Do funkcji można też wprost przekazać listę stanów. Z tej możliwości korzystają testy i badania.

Każde uruchomienie CLI może dostać inną sytuację na ziemi, nawet z identycznym seed. Ziarno steruje losowaniem sąsiadów i decyzjami SA. SQL RANDOM() oraz odpowiedzi serwera mają odrębne źródła zmienności. Do jednorazowego porównania na żywo służy all-sa, bo dzieli już zbudowany obiekt Problem.

> Plik src/dane/wynik_harmonogramu.csv jest otwierany do zapisu od początku. Przed kolejnym przebiegiem zachowaj poprzedni wynik, jeżeli ma być porównywany.

## 05 · Projekt · OpenSky, baza i wybór lotnisk

Moduły znajdują się w src/sql. Poniżej opisano wywołania obecne w kodzie. Do odtworzenia pomiarów nie trzeba wysyłać tych żądań.

|Etap|Zachowanie|
|---|---|
|api_client.fetch_states|GET https://opensky-network.org/api/states/all z opcjonalnym prostokątem. Limit czasu żądania 20 s. Sprawdza status i słownik JSON.|
|fetch_current_states|Wyciąga listę states. Brak lub null daje pustą listę. Zły typ listy albo jej elementu powoduje ValueError.|
|fetch_all_flights|GET /api/flights/all z begin i end w sekundach. Odpowiedź 404 zamienia w pustą listę. Pozostałe błędy HTTP podnosi.|
|scheduler.run_scheduler|Wywołuje create_tables i run_etl jeden raz. Kod tego wejścia nie zawiera pętli odświeżania.|
|etl.run_radar_etl|Pobiera stany bez ograniczenia bbox. Aktualizuje kraj i samolot, dopisuje pozycje z czasem UTC oraz informację o imporcie.|
|etl.run_flight_etl|Okno 4 h kończy się 2 h przed chwilą wywołania. Pierwsza i ostatnia obserwacja dają czasy odcinka. get_airport_info uzupełnia metadane portów.|
|link_location_to_flight|Osobno dostępna operacja wiązania pozycji z lotem. Sam run_etl wywołuje tylko import radaru i lotów.|

### Gdzie szukać danych
database.connect_db otwiera src/sql/opensky_data.db z kluczami obcymi i trybem WAL. create_tables definiuje continent, country, airport, aircraft, location, flight_data oraz import_log. Lotnisko ma odniesienie do kraju, lot do samolotu i portów, pozycja do samolotu. Pakiety airports i pycountry wspierają uzupełnianie słowników.

### Dlaczego w CSV może być mało portów
queries.get_lotniska wybiera z tabeli airport domyślnie najwyżej 10 rekordów, priorytet ma kod bazy. Losuje pozostałe, filtruje typy oraz współrzędne, usuwa powtórzenia i sortuje po nazwie. Nie tworzy brakującej bazy. export_airports_csv zapisuje 6 kolumn w UTF-8 z BOM. Do dalszej ścieżki wymagany jest obsługiwany typ także dla bazy.

## 06 · Projekt · Co dokładnie widzi użytkownik GUI

Polecenie uruchomienia w środowisku ze źródłami to uv run --no-sync samoloty-najw-zysk. Funkcja main w __init__.py dodaje src do ścieżki importu i tworzy QApplication oraz MainWindow. Zachowano układ okna Flight Analytics - Path Map o rozmiarze początkowym 1280 × 760.

<!-- figure gui -->

### Jak powstaje mapa
find_airports_csv przeszukuje katalogi nadrzędne pod kątem dane/lotniska.csv. load_airports_from_csv tworzy słownik po kodzie ICAO. Brak pliku daje pusty słownik. Błędne liczby lub puste kody są pomijane. Lista SCIEZKA w src/dane/sciezka.py dostarcza przykładową kolejność portów.

build_path_segments bierze pary kolejnych kodów, dołącza nazwy, pozycje, numer kroku i znacznik same_point. Para bez współrzędnych któregokolwiek końca jest pomijana. Po sygnale loadFinished metoda draw_path_from_csv przekazuje JSON do renderFlights w QWebEngineView. Skrypty Leaflet pochodzą z unpkg.com, warstwa mapy z tile.openstreetmap.org.

### Dlaczego może brakować trasy
Jeżeli lista przykładowa zawiera FNLU i FALW, a w pliku są inne porty, ta para nie utworzy odcinka. Brak internetu może dodatkowo uniemożliwić wczytanie podkładu.

> Trzy przyciski pozostają przykładowe, bez przypisanych operacji. SA uruchamia się w CLI. Widoczna ścieżka pochodzi z SCIEZKA. Wyniki optymalizacji należy odczytać z CSV. Opis GUI wynika z kodu, bez testu interaktywnego okna z mapą.

## 07 · Model i porównanie · Instancja i ograniczenia

Pliki models.py, data_loader.py i validation.py określają wspólny problem. Lotnisko jest wierzchołkiem, a dozwolony bezpośredni przelot skierowaną krawędzią. Ta sama krawędź ma różne zyski w zależności od slotu wylotu.

|Obiekt|Pola i interpretacja|
|---|---|
|Airport|code, name, airport_type, latitude, longitude. Kluczem słownika jest kod ICAO.|
|Route|origin, destination, distance_km, duration_slots, variable_cost_grosz, airport_activity. Dane niezależne od godziny.|
|MarketData|Trzy krotki długości H. demand, ticket_price_grosz i profit_grosz, indeksowane slotem wylotu.|
|Problem|hub, airports, routes, market, outgoing, live_aircraft_states oraz parameters. Klucz trasy ma postać (skąd, dokąd).|
|Flight|origin, destination i departure_slot. Przylot jest obliczany z czasu trasy.|
|FlightSchedule|Niemutowalna krotka flights. Długość zwraca liczbę odcinków. Pusty plan jest dozwolony.|

### Co sprawdza walidacja
Dla każdego lotu j port wylotu musi odpowiadać bieżącej pozycji maszyny. Zaczynamy w bazie o czasie 0. Wymagany jest odcinek w grafie i spełnienie poniższych warunków.

```
0 <= start[j] < H
koniec[j] = start[j] + czas[odcinek[j]] <= H
start[j+1] >= koniec[j] + 8
początek planu = koniec planu = EPWA
```

Po ostatnim lądowaniu w bazie nie trzeba rezerwować dalszych ośmiu slotów. Można wrócić wcześniej, czekać, ponownie wystartować lub zakończyć cały plan. Lotniska mogą występować wielokrotnie. Nie ma narzuconej listy obowiązkowych wizyt.

> validate_schedule zwraca listę opisów błędów. is_schedule_valid upraszcza ją do wartości logicznej. validate_route i validate_routes sprawdzają własności krawędzi, w tym zasięg, dodatni czas i nieujemne koszty.

## 08 · Model i porównanie · Od współrzędnych do czasu i kosztu

_read_airports wymaga pól icao_code, airport_name, type, latitude i longitude. Ujednolica kod do wielkich liter, odrzuca duplikaty oraz brakujące i nieskończone lub nieokreślone współrzędne lub wartości spoza zakresów. Dopuszcza large_airport i medium_airport. build_problem sprawdza istnienie bazy, potem wszystkie uporządkowane pary różnych portów.

|Parametr w Parameters|Domyślnie|Znaczenie|
|---|---|---|
|horizon_slots|2880|30 dni po 96 kwadransów.|
|slot_length_hours|0,25 h|Krok planowania. Rynek zakłada 4 sloty na godzinę.|
|turnaround_slots|8|Dwie godziny między lotami.|
|maximum_range_km|6150|Wymagany dodatni dystans do tego progu włącznie.|
|cruise_speed_kmh|680|Czas w powietrzu w godzinach to dystans / 680.|
|aircraft_capacity|180|Górna granica płacących podróżnych.|
|fuel_burn_liters_per_hour|2400|Spalanie na godzinę lotu.|
|fuel_price_grosz_per_liter|580|5,80 zł za litr.|
|crew_cost_grosz|45 000 000|450 000 zł odejmowane od wyniku miesiąca.|

### Geometria i dyskretyzacja
Funkcja great_circle_distance_coordinates_km przelicza stopnie na radiany i stosuje wzór haversine z promieniem 6371 km. Dla a = sin²(Δφ/2) + cos φ1 cos φ2 sin²(Δλ/2) kąt środkowy wynosi 2 atan2(√a, √(1 − a)). Dystans d to iloczyn kąta i promienia. flight_duration_slots zaokrągla d / 680 / 0,25 w górę.

### Koszt zmienny jednego odcinka
```
h = d / 680
C = round(h × 2400 × 580 + opłata A + opłata B + 120000 × h + 50 × d)
```

Wszystkie składniki C są w groszach. Każdy duży port kosztuje 225 000 gr, średni 140 000 gr. Koszt wykorzystuje czas ciągły h. Zaokrąglenie do slotów obowiązuje w kalendarzu.

## 09 · Model i porównanie · Jak powstają ceny i popyt

_airport_activity odrzuca stany bez prawidłowych współrzędnych oraz maszyny poza ziemią. Sprawdza state[8], długość geograficzną [5] i szerokość [6]. Jeden stan trafia do najbliższego portu oddalonego najwyżej o 10 km. Przy identycznej odległości rozstrzyga ostatni pasujący port w iteracji.

### Współczynnik rynku m
Wartość m to iloczyn współczynnika godziny i dnia. Dla dnia o indeksie 0, 4 lub 6 w tygodniowym cyklu stosuje się 1,15, w pozostałe dni 0,95. Dzień 0 to pierwszy dzień modelu. Kod nie ustala lokalnej strefy czasowej dla każdego portu.

|Godziny wylotu|00–05|06–09|10–16|17–20|21–23|
|---|---|---|---|---|---|
|Mnożnik godziny|0,24|1,35|1,04|1,35|0,70|
|m dla dnia 0|0,276|1,5525|1,196|1,5525|0,805|

```
Aktywność = liczba maszyn przy A + liczba maszyn przy B
D = round((95 + min(60, Aktywność)) × m)
P = round((220 + 0,42 × round(d, 2)) × (0,85 + 0,20 × m) × 100)
Z = min(180, D) × P − C
```

D oznacza liczbę chętnych w modelu. Cena P, koszt C oraz zysk Z są w groszach. build_market_data wylicza te wielkości dla każdego możliwego wylotu. schedule_profit_grosz sumuje Z po odcinkach planu. Cena jest zaokrąglana przed pomnożeniem przez liczbę obsłużonych pasażerów.

### Co to znaczy dla interpretacji
Dwa kierunki tej samej pary mają tu identyczną ekonomię w danym slocie. Każdy odlot korzysta z pełnego modelowego popytu. Kolejny lot nie wyczerpuje wspólnej puli klientów. Brakuje rezerwacji i faktycznych taryf. Zmienna aktywności jest pojedynczym pomiarem używanym przez cały horyzont.

> W tej gałęzi żaden model ML nie wyznacza popytu, ceny ani kolejnego ruchu. Historyczna baza OpenSky wpływa na lokalizacje i liczbę maszyn na ziemi.

## 10 · Model i porównanie · Jeden lot policzony od początku

Weźmy pierwszy odcinek z przykładu EPWA → EGLL w slocie 24. W pierwszej dobie odpowiada to godzinie 06:00. Wartości można sprawdzić w plans-5x7.csv, filtrując wariant base i indeks 1.

|Wielkość|Rachunek|Wynik|
|---|---|---|
|Dystans|Haversine ze współrzędnych w airports.csv|1469,423 km|
|Czas ciągły|1469,423 / 680|2,1609 h|
|Kalendarz|Zaokrąglenie 8,644 slotu w górę|9 slotów|
|Lądowanie|24 + 9 = 33|08:15|
|Gotowość|33 + 8 = 41|10:15|
|Aktywność|EPWA 3, EGLL 13|16|
|Mnożnik|1,15 × 1,35|1,5525|
|Popyt|round(111 × 1,5525)|172 osoby|
|Cena bazowa|220 + 0,42 × 1469,42|837,1564 zł|
|Bilet|round(837,1564 × 1,1605 × 100)|97 152 gr|
|Przychód|172 × 971,52|167 101,44 zł|
|Koszt|Paliwo, opłaty obu portów i pozostałe koszty|37 907,76 zł|
|Zysk|167 101,44 − 37 907,76|129 193,68 zł|

### Ten sam samolot wraca później
Start EGLL → EPWA w slocie 41 przypada na inny przedział mnożnika. Przy m = 1,196 model przewiduje 133 chętnych, a cena wynosi 911,83 zł. Koszt trasy pozostaje równy 37 907,76 zł. Drugi lot daje 83 365,63 zł. Para zamyka się w slocie 50 z łącznym zyskiem 212 559,31 zł.

> Stały koszt załogi obciąża cały miesiąc tylko raz. Dla porównań z dobą i tygodniem raport stosuje zysk operacyjny, dzięki czemu nie odejmuje pełnej miesięcznej kwoty od krótkich planów.

## 11 · Model i porównanie · Skąd wiadomo, ile można zarobić

Programowanie dynamiczne w exact.py wykorzystuje fakt, że przyszłe przychody w modelu zależą tylko od miejsca i chwili gotowości. Dwa różne plany prowadzące do tego samego stanu mają te same możliwości dalszego zarobku.

### Rekurencja solve_exact
V(a,t) oznacza największy przyszły zysk, gdy samolot jest gotowy w porcie a w slocie t. Na końcu V(EPWA,H) = 0. Pozostałe wartości końcowe są nieosiągalne i w kodzie zapisane przez None.

```
czekaj = V(a, t + 1)
lądowanie = t + czas(a,b)
gotowość = lądowanie + 8
lot = Z(a,b,t) + V(b, gotowość)
V(a,t) = max(czekaj, wszystkie dozwolone loty)
```

Jeśli lądowanie przekracza H, kandydat odpada. Przy lądowaniu w bazie do H i gotowości po H przyszły zysk wynosi 0. W innym porcie taki stan odpada. Wartość None nie konkuruje z legalnym wynikiem, nawet ujemnym.

### Jak odtwarza się decyzje
Pętla przechodzi od H − 1 do 0, więc odwołania do przyszłości są już obliczone. Każda legalna kontynuacja zaczyna się albo od czekania, albo od lotu. Wybranie lepszej decyzji z dokładnymi wartościami dalszej części zachowuje optymalność. Przy remisie kod zachowuje wcześniejszy wybór, w tym czekanie.

_reconstruct_schedule rusza z bazy w slocie 0 i odczytuje choices. None oznacza krok czekania. Kod celu dodaje lot i przesuwa czas o lot i obsługę. Następnie solver waliduje plan i sumuje zysk jego lotów.

### Koszt obliczeniowy
Przy V portach, E kierunkach i H slotach tablice DP wymagają O(HV) pamięci. Przegląd decyzji kosztuje O(H(V + E)). Wspólny rynek potrzebuje dodatkowo O(HE). Dla 100 portów i doby to 950 400 kombinacji kierunku i slotu.

> Optimum odnosi się do zdefiniowanego modelu. Zysk większy niż DP dla tych samych danych byłby sygnałem błędu.

## 12 · Model i porównanie · Cztery sposoby rozpoczęcia

initial_schedule w annealing.py korzysta z istniejących konstruktorów initial.py. Każdy zwraca zamknięty plan. Powtarzalny start pozwala badać oddzielnie wpływ temperatury i jakości punktu wyjścia.

|Nazwa|Reguła wyboru|
|---|---|
|empty|Pusta krotka lotów w bazie. Pierwszą skuteczną rozbudową może być tylko pętla.|
|farthest|construct_greedy wybiera najdłuższy dopuszczalny kierunek do nieodwiedzonego portu i startuje po uzyskaniu gotowości.|
|profit_cost|Ten sam mechanizm, ranking według ilorazu zysku lotu do kosztu zmiennego. Kolejne kryteria to zysk i kod celu.|
|profit_time|construct_profit_time ocenia dodatnie zyski dla każdego kierunku i opóźnienia od 0 do 32 slotów włącznie. Dopuszcza powroty do odwiedzonych portów.|

### Jak powstaje profit_time
Dla każdego kandydata mianownik to czekanie do wylotu + czas lotu + obsługa naziemna. Licznikiem jest zysk pojedynczego lotu. Remis rozstrzyga większy zysk, potem wcześniejszy start. Maksymalnie 33 terminy na kierunek pozwalają przeczekać część nocy.

### Dlaczego konstruktor sprawdza powrót
fastest_returns przeszukuje ścieżki bez powtórzeń do trzech lotów w głąb, minimalizując czas lotów i przesiadek. Dla bazy zwraca pustą ścieżkę. _close_schedule dodaje powrót i uruchamia repair. Ranking odcinka decyduje o rozszerzeniu prefiksu, lecz zwracany jest najlepszy cały zamknięty plan napotkany podczas budowy.

|Start na 5 × 7|Loty|Zysk operacyjny PLN|Czas budowy ms|
|---|---|---|---|
|empty|0|0,0|0,0069|
|farthest|5|157220,3|0,5322|
|profit_cost|5|132877,31|0,4266|
|profit_time|32|2458308,18|86,9613|

> Wybór dobrego startu ma koszt. Dla 10 × 30 sam profit_time trwał 2719,97 ms. Ten czas pokazano oddzielnie od pomiaru pętli SA.

## 13 · Model i porównanie · Jak LS korzysta z tych samych ruchów

search.improve zaczyna od planu i jego zysku. W każdej iteracji losuje grupę sąsiadów aktualnego planu. Wybiera tylko ścisłą poprawę, największą w całej grupie. Gdy nie ma poprawy, pozostaje w miejscu. history_grosz zawiera wartość startową i wynik po każdej iteracji.

```
dla każdego startu:
    bieżący = start
    powtórz I razy:
        najlepszy = bieżący
        powtórz S razy:
            kandydat = sample_neighbor(problem, bieżący, rng)
            jeśli dopuszczalny i lepszy od najlepszego:
                najlepszy = kandydat
        bieżący = najlepszy
wybierz najlepszy wynik ze startów
```

|Cecha|LS|SA|
|---|---|---|
|Punkt wyjścia|Zwykle cztery starty|Jeden z czterech|
|Decyzja|Najlepsza poprawa w grupie|Natychmiast po wylosowaniu|
|Inny plan z tym samym zyskiem|Zostaje przy dotychczasowym|Przechodzi do nowego|
|Strata|Odrzuca|Porównuje los z exp(Δ/T)|
|Wynik|Najlepszy końcowy ze startów|Rekord całej trajektorii|
|Budżet w CLI domyślnie|4 × 600 × 24 = 57 600|1200 prób|

### Jak wyrównano budżet w eksperymencie
Dla 3, 5 i 10 lotnisk LS wykonuje 4 × 30 × 10 = 1200 prób ze wspólnym generatorem dla kolejnych startów, SA wykonuje 1200 pojedynczych decyzji. Przy 100 lotniskach LS wykonuje 120 × 10 z pustego startu. Skrypt przechowuje konstrukcje poza pomiarem. Dla pierwszego ziarna w każdym wariancie wielostartowym sprawdza zgodność z search.optimize.

> Liczba wywołań sample_neighbor jest porównywalna. Liczba poprawnych kandydatów i koszt jednego wywołania zależą od bieżącego planu.

## 14 · Symulowane wyżarzanie · Pętla wyżarzania od wejścia do wyniku

SA utrzymuje dwie informacje. Bieżący plan określa miejsce, z którego zostanie wylosowany sąsiad. Rekord jest najlepszym dopuszczalnym planem dotychczas znalezionym. Można stracić część bieżącego zysku, zachowując możliwość oddania wcześniejszego rekordu.

<!-- figure sa -->

```
sprawdź start i utwórz własny Random(seed)
bieżący = start
rekord = lepszy ze startu i pustego planu
dla i od 0 do N − 1:
    T = config.temperature(i)
    propozycja = sample_neighbor(problem, bieżący, rng)
    jeśli brak lub identyczna: zlicz i przejdź dalej
    Δ = zysk(propozycji) − zysk(bieżącego)          # w groszach
    jeśli Δ >= 0 lub los < exp((Δ / 100) / T):
        bieżący = propozycja
        jeśli zysk(bieżącego) > zysk(rekordu): zapisz rekord
sprawdź poprawność rekordu i zwróć SAResult
```

### Co kończy obliczenia
Pętla wykonuje dokładnie N losowań sąsiada. Każde zużywa próbę także wtedy, gdy jest niewykonalne. Brak kryterium wczesnego stopu upraszcza kontrolę budżetu. Opcja record zapisuje dodatkowo stan przed pierwszą decyzją i po każdej próbie.

> Decyzja o stracie zależy od różnicy względem bieżącego planu. Porównanie z rekordem odbywa się dopiero po przyjęciu kandydata.

## 15 · Symulowane wyżarzanie · Interfejs i znaczenie parametrów

SAConfig jest niemutowalną klasą danych. Konstruktor __post_init__ sprawdza poprawność ustawień. W CLI błędna konfiguracja SA kończy się błędem parsera przed budowaniem problemu i pobieraniem stanów.

|Argument CLI|Pole / domyślna wartość|Reguła|
|---|---|---|
|--sa-steps|steps = 1200|Dodatnia liczba całkowita. Liczy wszystkie próby.|
|--sa-t0|initial_pln = 10000|Skończona temperatura początkowa w złotych.|
|--sa-end|final_pln = 100|Dodatnia i najwyżej T0. Cel końcowy lub dolny próg dla alpha.|
|--sa-level|per_level = 10|Dodatnia całkowita liczba prób na poziom.|
|--sa-cooling|cooling = geometric|geometric, linear albo reciprocal.|
|--sa-alpha|alpha = None|Wyłącznie dla geometric. Wymaga 0 < alpha ≤ 1.|
|--sa-start|profit_time|empty, farthest, profit_cost lub profit_time.|
|--seed|None|Całkowite ziarno dla lokalnego generatora. Bez ziarna przebiegi mogą się różnić.|
|--hub|EPWA|Wymagany w pliku lotnisk. Nie zmienia eksportu SQL wykonanego wcześniej.|

### Wywołanie funkcji z poziomu Pythona
```
from research.sa_study import problem_for
from samoloty_najw_zysk.annealing import SAConfig, anneal, initial_schedule

p = problem_for(5, 7)
cfg = SAConfig(steps=1200, initial_pln=10000, final_pln=100)
s = initial_schedule(p, "profit_time")
r = anneal(p, s, cfg, seed=0, record=True)
print(r.operating_profit_grosz / 100, r.best_step)
print(r.trace[28])
```

Wynik tego przykładu to 2 562 987,13 zł i krok 962. Przy braku record krotka trace jest pusta. Konstruktor planu i generator ruchów pozostają współdzielone z implementacją LS.

## 16 · Symulowane wyżarzanie · Kiedy zaakceptować stratę

Dla maksymalizacji dodatnia różnica oznacza poprawę. Inny plan o wartości równej bieżącej także jest przyjmowany. Tylko przy stracie funkcja anneal losuje liczbę U z przedziału od 0 włącznie do 1 wyłącznie. Jeżeli U < p, przechodzi do nowego planu.

```
Δ = (Z_kandydata_gr − Z_bieżącego_gr) / 100
p = 1 dla Δ >= 0
p = exp(Δ / T) dla Δ < 0
```

<!-- figure prob -->

|Strata|T = 500|T = 2 000|T = 10 000|T = 200 000|
|---|---|---|---|---|
|500 zł|36,788%|77,880%|95,123%|99,750%|
|2000 zł|1,832%|36,788%|81,873%|99,005%|
|10000 zł|< 0,001%|0,674%|36,788%|95,123%|
|50000 zł|< 0,001%|< 0,001%|0,674%|77,880%|

### Jak dobrać skalę bez zgadywania
Jeżeli dla straty L chcemy początkowej szansy p, rozwiązujemy T0 = −L / ln(p). Dla L = 10 000 zł i p = 0,20 otrzymujemy około 6213,35 zł. To przykład interpretacji skali, niezależny od sposobu wyboru zwycięzcy w eksperymencie.

> Przy T = 1000 zł i stracie 100 000 gr poprawny wykładnik wynosi −1. Pominięcie przeliczenia groszy na złote dałoby −100 i praktycznie uniemożliwiłoby pogorszenia. Test waluty chroni przed tym błędem.

## 17 · Symulowane wyżarzanie · Trzy przebiegi temperatury

Wszystkie trzy warianty używają tej samej pętli i sąsiedztwa. Zmienia się funkcja temperatury. Dla próby i numerowanej od zera poziom j = floor(i/L). Numer ostatniego poziomu K = floor((N − 1)/L). Gdy K > 0, postęp u = j/K. Dla jednego poziomu temperatura pozostaje równa T0.

<!-- figure cool -->

|Wariant|Wzór|Konsekwencja|
|---|---|---|
|geometric|T0 × (Tk / T0)^u|Stały stosunek kolejnych poziomów. Pośrodku średnia geometryczna.|
|linear|(1 − u) × T0 + u × Tk|Stała różnica między poziomami. Najdłużej utrzymuje wysoką temperaturę spośród tych trzech.|
|reciprocal|1 / ((1 − u) / T0 + u / Tk)|Liniowo zmienia odwrotność temperatury. Przy dużej rozpiętości szybko ogranicza straty.|

### Wartości dla połowy postępu
Przy T0 = 10 000 zł i Tk = 100 zł dla u = 0,5 otrzymujemy kolejno 1000 zł, 5050 zł oraz 198,02 zł. Dla tej samej straty 2000 zł daje to około 13,53%, 67,30% oraz 0,0041% szansy przejścia.

N = 1200 i L = 10 daje 120 poziomów o numerach 0–119. Połowa postępu wypada między poziomami 59 i 60. Dla testu N = 21 i L = 10 środkowy poziom rzeczywiście ma u = 0,5. Ostatni trwa tylko jedną próbę.

> Po podaniu alpha gałąź geometryczna używa innego wzoru. Temperatura może pozostać powyżej Tk po wykorzystaniu całego budżetu.

## 18 · Symulowane wyżarzanie · Stały mnożnik i poziomy

Podanie --sa-alpha ustawia zależność T(j) = max(Tk, T0 × alpha^j). Wtedy Tk jest dolnym ograniczeniem. Dla alpha = 1 temperatura jest stała. Jeżeli podamy alpha razem z linear lub reciprocal, walidator zwróci błąd.

|alpha|Poziom 0|Poziom 10|Poziom 60|Poziom 119|Próg 100 od j|
|---|---|---|---|---|---|
|0,9|10000,00|3486,78|100,00|100,00|44|
|0,95|10000,00|5987,37|460,70|100,00|90|
|0,98|10000,00|8170,73|2975,53|903,45|228|
|0,995|10000,00|9511,10|7402,61|5507,40|919|
|1|10000,00|10000,00|10000,00|10000,00|nigdy|

### Dlaczego alpha, L i N są powiązane
Gdy L rośnie przy tym samym N, wykonujemy mniej zmian temperatury. Dla mnożnika 0,95 i 1200 prób poziom 90 wypada po 900 próbach przy L = 10. Dla L = 50 cały przebieg ma tylko 24 poziomy i nie osiąga progu. Bez alpha wzór normalizuje postęp do ostatniego poziomu.

```
N = 1200, L = 10, K = 119
alpha automatyczne = (100 / 10000)^(1 / 119) ≈ 0,96204
próby 1–10      j = 0       T = 10 000 zł
próby 11–20     j = 1       T ≈ 9620,40 zł
próby 1191–1200 j = 119     T = 100 zł
```

### Przypadki graniczne w kodzie
Przed wyliczeniem u funkcja zwraca T0 dla poziomu 0. Unika dzielenia przez zero przy L ≥ N. W trybie automatycznym zwraca dokładnie Tk na ostatnim poziomie, aby nie kumulować błędu numerycznego. Próba odczytu indeksu ujemnego lub równego N skutkuje IndexError.

> Temperatura steruje wyłącznie przejściem do gorszego, poprawnego planu. Żadna wartość temperatury nie legalizuje zbyt wczesnego wylotu ani lądowania po końcu horyzontu.

## 19 · Symulowane wyżarzanie · Co zapisuje jedna próba

Każdy wpis Step zawiera step, temperature_pln, candidate_grosz, delta_grosz, probability, draw, decision, current_grosz i best_grosz. Numer 0 jest stanem początkowym. Numer k w śladzie odpowiada wywołaniu temperature(k − 1). Puste pole w CSV oznacza brak danej wartości.

|decision|Warunek|Skutek|
|---|---|---|
|start|Przed pierwszym losowaniem|Porównanie startu z pustym planem o wartości zero.|
|invalid|sample_neighbor zwraca None|Bez liczenia zysku i bez losu akceptacji.|
|unchanged|Kandydat identyczny z bieżącym planem|Brak przejścia. Różni się od remisu dwóch różnych planów.|
|improve|Δ > 0|Przejście zawsze. Rekord rośnie, jeśli wynik przewyższa dotychczasowy rekord.|
|tie|Δ = 0, harmonogram się zmienia|Zachowuje wartość i otwiera inne możliwości ruchu.|
|accept_worse|Δ < 0 i U < p|Bieżący zysk spada. Rekord bez zmian.|
|reject|Δ < 0 i U ≥ p|Plan, zysk i rekord bez zmian.|

### Zawartość SAResult
schedule i operating_profit_grosz opisują rekord. final_grosz to zysk ostatniego stanu. best_step wskazuje pierwsze osiągnięcie najwyższego rekordu. Przy braku poprawy pozostaje 0. trace jest krotką kroków lub pustą krotką.

```
invalid + unchanged + improved + tied + worse = steps
0 <= accepted_worse <= worse
liczba odrzuconych strat = worse − accepted_worse
liczba przejść = improved + tied + accepted_worse
```

### Koszt jednego przebiegu
Dla F lotów w planie i V lotnisk losowanie z doborem portu pośredniego, naprawa oraz pełne przeliczenie zysku wymagają zwykle najwyżej O(F + V) na próbę. Przy N próbach daje to O(N × (Fmax + V)) bez budowy startu i rynku. Ślad wymaga O(N) dodatkowej pamięci. Nie kopiuje całego planu do każdego kroku.

## 20 · Ruchy i decyzje · Jak losuje się sąsiada

sample_neighbor w moves.py losuje nazwę spośród shift, loop, detour i remove z równą szansą 1/4. Następnie wybiera pozycję i parametry ruchu. Rozkład na gotowych harmonogramach nie jest jednostajny, bo różne ruchy mają różną liczbę możliwych parametrów i szansę naprawienia planu.

<!-- figure operators -->

### Wspólna naprawa repair
Naprawa zaczyna w EPWA z gotowością 0. Dla każdej pozycji sprawdza ciągłość i istnienie kierunku. Wylot ustawia na maksimum żądanego terminu i gotowości. Dodaje czas lotu, sprawdza granicę horyzontu i przesuwa gotowość o obsługę naziemną. Na końcu wymaga powrotu do bazy.

```
wylot naprawiony = max(wylot żądany, gotowość)
lądowanie = wylot naprawiony + czas trasy
gotowość następnego lotu = lądowanie + 8
```

### Znaczenie dla algorytmu
Ruch wpływa również na kolejne loty, gdy plan zawiera za mało przerw. Naprawa przesuwa je w przód. Nie wyszukuje lepszych cen, nie przyspiesza samoczynnie i nie usuwa ostatniego lotu, gdy się nie mieści. Niewykonalna próba zwraca None.

> W przykładach A oznacza EPWA, B oznacza EGLL, X oznacza EPKK. Wszystkie kwoty i czasy poniżej policzono w modelu 5 × 7. Dla czytelności użyto krótkiego planu dwóch lotów.

## 21 · Ruchy i decyzje · Shift i loop na osi czasu

<!-- figure timeline -->

### shift_flight(problem, plan, 0, 4)
Ruch przesuwa pierwszy start z 24 do 28, czyli o godzinę. Lądowanie przesuwa się z 33 na 37. Po obsłudze gotowość wynosi 45, więc wcześniejszy powrót w 41 odpada. repair przesuwa go na 45. Oba wyloty pozostają w swoich przedziałach cenowych. Zysk nadal wynosi 212 559,31 zł. SA może przejść do nowego planu przez tie.

Losowany jest istniejący indeks, znak oraz wielkość 1–8 slotów. Wywołanie shift_flight(problem, plan, 1, −1) dla wyjściowego planu żąda powrotu w 40 przy gotowości 41. Funkcja odrzuca tę zmianę przed naprawą.

### insert_loop(problem, plan, 1, "EPKK")
Po przylocie do EGLL wstawiamy EGLL → EPKK → EGLL. Nowe odcinki dostają żądany start 0. Naprawa wyznacza możliwe terminy i przesuwa powrót do EPWA. Występują oba kierunki do i z EPKK.

|Odcinek po loop|Wylot|Przylot|Zysk PLN|
|---|---|---|---|
|EPWA → EGLL|24|33|129 193,68|
|EGLL → EPKK|41|50|78 200,78|
|EPKK → EGLL|58|67|78 200,78|
|EGLL → EPWA|75|84|129 193,68|

> Zysk rośnie do 414 788,92 zł. Oprócz dwóch nowych lotów zmieniła się wartość starego powrotu. Liczenie tylko dodanych odcinków pominęłoby ten efekt.

## 22 · Ruchy i decyzje · Detour i remove na osi czasu

<!-- figure detour -->

### detour(problem, plan, 0, "EPKK")
Jeden odcinek EPWA → EGLL zastępujemy dwiema krawędziami przez EPKK. Pierwszy lot zachowuje termin, drugi początkowo otrzymuje tę samą godzinę. Dopiero repair uwzględnia rzeczywistą gotowość. Liczba lotów rośnie o jeden.

|Po zmianie|Wylot|Przylot|Zysk PLN|
|---|---|---|---|
|EPWA → EPKK|24|26|46 995,98|
|EPKK → EGLL|34|43|122 831,93|
|EGLL → EPWA|51|60|83 365,63|

Łącznie plan daje 253 193,54 zł, o 40 634,23 zł więcej od wyjściowego. W odróżnieniu od pętli pośredni port prowadzi dalej do pierwotnego celu. Wymagane są obie krawędzie nowej ścieżki.

### remove_subsequence(problem, plan, first, last)
Zakres jest domknięty. Generator wybiera pierwszy indeks, potem ostatni w przedziale od pierwszego do końca. Przy równych końcach geograficznych usuwa cykl. Przy różnych wstawia bezpośredni skrót, o ile istnieje. Zachowuje termin pierwszego usuwanego lotu.

Usunięcie pozycji 0–1 po detour tworzy EPWA → EGLL o 24. Powrót pozostaje w 51, bo repair nie cofa zaplanowanych wylotów. Usunięcie pozycji 0–1 z pierwotnego cyklu daje pusty plan z zyskiem 0 zł. Zakres długości jeden może odtworzyć ten sam lot i dać unchanged.

> Wylosowanie i cofnięcie zmiany struktury nie musi odtworzyć godzin wcześniejszego planu. Jest to jeden z powodów, dla których kolejność ruchów ma znaczenie.

## 23 · Ruchy i decyzje · Decyzja numer 28 pod lupą

Przebieg 5 × 7, wariant base, seed = 0. Zestawienie pochodzi z trace-5x7-base.csv i moves-5x7-base.csv. Kolumna index w pliku ruchów liczy od zera. Wiersz 28 opisuje próbę po przejściu 27 poprzednich prób.

|Krok|Ruch|Δ w zł|p|Los U|Decyzja|
|---|---|---|---|---|---|
|24|detour|+23 847,00|1|—|improve|
|25|shift|—|—|—|invalid|
|26|loop|−56 535,31|0,002224|0,117134|reject|
|27|loop|—|—|—|invalid|
|28|detour|−17 307,18|0,154125|0,100608|accept_worse|
|29|loop|−38 628,87|0,015395|0,817120|reject|
|34|shift|0,00|1|—|tie|
|35|detour|−19 496,98|0,111949|0,071972|accept_worse|

### Pełny rachunek
Na pozycji 27 występuje EPWA → EGLL ze startem w slocie 533. Generator wskazuje EDDF. Po detour plan ma 36 lotów zamiast 35. Zysk całego kandydata jest niższy od bieżącego.

```
T = 9255,2159 zł      j = floor(27 / 10) = 2
Z przed = 2 525 136,12 zł
Z po    = 2 507 828,94 zł
Δ       = −17 307,18 zł
p       = exp(−17307,18 / 9255,2159) = 0,15412489
U       = 0,10060752 < p
```

Bieżący plan zmienia się. Rekord pozostaje 2 525 136,12 zł. Następna strata jest liczona od nowej kwoty 2 507 828,94 zł. Krok 34 przesuwa drugi wylot EGLL → EPWA z 41 do 43 bez utraty zysku.

> Przy T = 500 zł dokładnie taka strata dawałaby prawdopodobieństwo około 9,3 × 10^−16. Zmiana temperatury może jednak wcześniej zmienić cały przebieg, więc jest to porównanie jednej decyzji.

## 24 · Ruchy i decyzje · Jak zmieniał się rekord

<!-- figure trace -->

|Próba|Ruch zapisujący rekord|Loty|Nowy rekord PLN|
|---|---|---|---|
|0|profit_time|32|2 458 308,18|
|6|detour przez EHAM|33|2 482 155,18|
|12|detour przez EPKK|34|2 501 289,12|
|24|detour przez EHAM|35|2 525 136,12|
|234|detour przez EPKK|40|2 543 490,15|
|962|remove na pozycjach 4–5|39|2 562 987,13|

### Dlaczego na wykresie są dwie linie
Po krokach 28 i 35 bieżąca wartość spada o łączną kwotę 36 804,16 zł. Kolejne poprawy mogą wciąż mieścić się pod dotychczasowym rekordem. Dopiero krok 234 go przekracza. W kroku 962 usunięcie fragmentu przez EDDF zastępuje dwa kolejne odcinki połączeniem EPWA → EGLL i daje ostatnie 19 496,98 zł poprawy.

Od kroku 962 do 1200 pozostaje 238 prób bez kolejnego rekordu. Temperatura opada, liczba możliwych zmian jest ograniczona przez wykorzystany horyzont. Sam wykres nie rozstrzyga, czy bez przejściowych strat uzyskalibyśmy lepszy wynik.

> Dla tego samego ziarna 0 wariant 500 zł osiągnął 2 580 251,14 zł. Poprawa po przyjęciu straty w pokazanym przebiegu nie dowodzi, że strata była konieczna.

## 25 · Ruchy i decyzje · Które ruchy naprawdę działały

Dla każdego z dwóch przebiegów odtworzono wszystkie decyzje z tym samym ziarnem 0. Kolumny oznaczają liczbę prób, niewykonalne ruchy, identyczne plany, poprawy bieżącego zysku, remisy, przyjęte straty, odrzucone straty i nowe rekordy. Rekord jest podzbiorem popraw.

### T0 = 10 000 zł
|Ruch|N|Błąd¹|Ten sam|Lepiej|Remis|Strata +|Strata −|Rekord|
|---|---|---|---|---|---|---|---|---|
|shift|285|145|0|1|21|0|118|0|
|loop|303|134|0|0|0|0|169|0|
|detour|329|80|0|6|0|2|241|4|
|remove|283|0|33|1|0|0|249|1|

### T0 = 200 000 zł
|Ruch|N|Błąd¹|Ten sam|Lepiej|Remis|Strata +|Strata −|Rekord|
|---|---|---|---|---|---|---|---|---|
|shift|310|220|0|1|18|5|66|0|
|loop|314|283|0|3|0|3|25|0|
|detour|289|216|0|9|0|4|60|0|
|remove|287|0|33|6|0|2|246|0|

¹ Błąd oznacza niewykonalnego sąsiada. Jest przewidzianym wynikiem losowania. W pierwszej tabeli detour dał 4 z 5 rekordów, a loop nie został ani razu zaakceptowany. W drugiej tabeli mimo 19 popraw bieżącego planu żaden ruch nie przekroczył wyniku startowego.

### Jak odtworzono operator
research/sa_moves.py używa LoggedRandom do rejestrowania choice, randrange i randint. Wywołuje oryginalne sample_neighbor i porównuje wynik, los, zmianę i rekord z plikiem trace. Kolumna other_draws oznacza znak i rozmiar przesunięcia, port pośredni lub ostatni indeks. before i proposed opisują pierwszy odcinek w miejscu ingerencji.

> Zestawienie dotyczy dwóch konkretnych ścieżek. Nie stanowi rankingu uniwersalnej przydatności ruchów. Operatory korzystają z planów o różnych długościach i rezerwach czasu.

## 26 · Badania numeryczne · Pochodzenie próby kontrolowanej

Dla wszystkich prób zamrożono ten sam zbiór wejściowy w research/sa/airports.csv. Obejmuje kod, nazwę, typ, współrzędne oraz ground_count. Pozwala odtworzyć eksperyment bez przechowywania identyfikatorów maszyn i bez ponownego pobierania danych.

### Oryginał w lokalnej historii Git
```
plik      src/sql/opensky_data.db
commit    3d169d8a790b0c73366621741f05ecc38e74de09
obiekt    cfd8bbe565b7e7acd14030b6b7f0ca885522d333
kontrola  python -m research.check_snapshot
```

Skrypt odczytuje obiekt przez git cat-file blob. SQLite deserializuje go w pamięci, z trybem nagłówka WAL zmienionym tylko w tej kopii. Ustawia query_only. Weryfikacja pochodzenia wymaga pełnej historii, w tym obiektu bazy. Zwykłe uruchomienie eksperymentu w ZIP korzysta z gotowego CSV.

### Wybór portów
Z tabeli airport wybrano 130 dużych portów w prostokącie szerokości 36–60° oraz długości −9–30°. Pierwsze dziesięć ustalono jawnie, następne 90 pochodzi z porządku alfabetycznego ICAO po wyłączeniu wybranej dziesiątki. Próby są zagnieżdżone. To dobór celowy, bez losowania populacyjnego.

|Port|EPWA|EPKK|EGLL|EDDF|EHAM|LFPG|LIRF|LEMD|LOWW|EKCH|
|---|---|---|---|---|---|---|---|---|---|---|
|Liczba|3|0|13|6|5|0|0|3|11|5|

### Pojedyncza minuta UTC
Z location pobrano przedział od 17:07:00 włącznie do 17:08:00 wyłącznie dnia 20.11.2026. Dla każdej maszyny wybrano ostatnią pozycję w tej minucie, następnie tylko stany naziemne. Z 810 takich rekordów 140 przypisano do wybranych 100 lotnisk. Dla każdego podzbioru niezależnie sprawdzono przydziały w promieniu 10 km.

> problem_for odtwarza tyle wpisów w centrum każdego portu, ile wynosi ground_count. Geometria poszczególnych pozycji została zastąpiona agregatem. Dla tego modelu daje to te same liczby aktywności.

## 27 · Badania numeryczne · Plan eksperymentu

|Porty × dni|Sloty|Kierunki|Stany|Ziarna|Budowa ms|Cel|
|---|---|---|---|---|---|---|
|5 × 7|672|20|27|0–29|61,92|Strojenie|
|3 × 1|96|6|16|30–59|33,92|Mała kontrola|
|10 × 30|2880|90|46|30–59|247,61|Horyzont z mastera|
|100 × 1|96|9900|140|30–59|1045,36|Skala grafu|

Każda instancja ma n(n − 1) krawędzi. Taki graf wynika z położenia lotnisk i zasięgu 6150 km. Nie oznacza obserwacji regularnego rejsu na każdej parze. Gotowy rynek w pamięci jest ten sam dla wszystkich metod danej instancji.

### Ile wykonano pomiarów
|Etap|SA|LS|DP|Razem|
|---|---|---|---|---|
|5 × 7, 30 konfiguracji × 30|900|30|1|931|
|3 × 1, 4 konfiguracje × 30|120|30|1|151|
|10 × 30, 4 konfiguracje × 30|120|30|1|151|
|100 × 1, 4 konfiguracje × 30|120|30|1|151|
|Razem główne|1260|120|4|1384|
|Kontrola bez akceptacji strat|120|0|0|120|

Główne przebiegi SA wykonały 1 611 000 prób. LS wykonało 144 000 prób. Kontrola to dodatkowe 144 000 prób. Powtórki diagnostyczne, dodatkowe wyliczenia DP do kontroli, budowa wejścia i testy jednostkowe pozostają poza tym rachunkiem.

### Zasada strojenia
Konfiguracja bazowa ma start profit_time, T0 = 10 000, Tk = 100, N = 1200, L = 10, chłodzenie geometryczne bez wymuszonego mnożnika. Zmieniano jeden czynnik, z dwoma dodatkowymi wariantami krzywych dla T0 = 200 000. Wybór przy stałym N = 1200 minimalizuje medianę luki, następnie średnią lukę i nazwę.

> Przy 100 portach ograniczono oba algorytmy przybliżone do empty. Koszt wielokrotnej konstrukcji ścieżki powrotnej rósłby wraz z liczbą kierunków. Wynik dotyczy właśnie tak przygotowanego startu.

## 28 · Badania numeryczne · Jak czytać miary i czas

Każdy wiersz raw opisuje jeden przebieg. Dla metod losowych raport podaje zwykle 30 powtórzeń. DP jest deterministyczne, dlatego obliczono jeden punkt odniesienia na instancję. Czasy pochodzą z jednego środowiska Windows, Python 3.14.11, z pomiaru perf_counter.

|Kolumna w summary|Definicja|
|---|---|
|mean_pln, median_pln|Średnia i mediana najlepszego zwróconego wyniku. Mediana 30 wartości jest średnią 15. i 16. po sortowaniu.|
|sd_pln, min_pln, max_pln|Odchylenie standardowe z próby, minimum i maksimum. Zero dla pojedynczego pomiaru DP jest konwencją zapisu.|
|median_gap, mean_gap|Luka jednego planu to 100 × (DP − wynik) / DP. Dla DP = 0 kod przypisuje 0 po weryfikacji granic.|
|optima|Liczba trafień wartości DP co do grosza. Kolejność lotów może być inna.|
|median_ms|Mediana czasu samego rozwiązywania. Wiersz DP podaje jeden czas.|
|no_change_pct|100 × suma(invalid + unchanged) / suma(prób). Remisy i odrzucone straty są osobnymi zdarzeniami.|
|accept_worse_pct|100 × suma(accepted_worse) / suma(worse). Mianownikiem są wyłącznie propozycje pogorszenia.|
|mean_best_step|Średnia numeru pierwszego osiągnięcia rekordu. Start ma numer 0.|

### Co wchodzi do pomiaru
Czasy budowy problemu i startów zapisano oddzielnie. Pętla SA jest mierzona z wewnętrznymi kontrolami startu oraz zwracanego rekordu, bez zapisywania kroków. LS korzysta z przygotowanych planów. Dodatkowe kontrole badania, zapis CSV, diagnostyczny replay oraz rendering dokumentacji są poza odcinkiem pomiaru.

> W tabelach parametrów „Przyj. %” opisuje przyjęte pogorszenia, a „Brak %” ruchy niewykonalne lub identyczne. Wartości są wyświetlane z zaokrągleniem. Rankingi i trafienia należy weryfikować z plików CSV.

## 29 · Badania numeryczne · Temperatura początkowa

Zmieniono wyłącznie T0, przy stałych Tk = 100 zł, 1200 próbach i starcie profit_time. Wariant base to T0 = 10 000 zł. Każdy punkt odpowiada 30 przebiegom na 5 × 7.

<!-- figure initial -->

|Wariant|Mediana PLN|Luka %|Przyj. %|Brak %|ms|
|---|---|---|---|---|---|
|initial_pln=500|2 569 668|11,251|0,000|33,40|74,02|
|initial_pln=2000|2 567 742|11,317|0,067|35,12|74,08|
|base|2 560 905|11,553|0,310|40,23|73,60|
|initial_pln=50000|2 504 826|13,490|1,888|58,14|71,34|
|initial_pln=200000|2 463 747|14,909|5,485|63,83|73,25|
|initial_pln=1000000|2 458 308|15,097|17,812|56,26|73,66|

### Wynik zależy od kryterium
Najmniejsza mediana luki przypada na 500 zł. Zysk medianowy jest wyższy o 8763,04 zł niż w bazie. Przy kryterium średniej korzystniejsze byłoby 2000 zł, które daje 2 570 192,18 zł wobec 2 568 218,44 zł dla 500 zł. Wybrano wcześniej określoną medianę.

### Co robi wysoka temperatura
Przy 1 000 000 zł mediana jest równa zyskowi początkowemu 2 458 308,18 zł. Algorytm często przyjmuje gorszy plan. W ustalonym budżecie nie zawsze odzyskuje początkowy poziom. Rekord chroni start przed utratą w wyniku końcowym.

> Dla 500 zł zaakceptowano 0 z 22 966 propozycji strat. W tym zestawie temperatura działa jak praktyczne wyłączenie pogorszeń. Dlatego wykonano dodatkowe doświadczenie kontrolne.

## 30 · Badania numeryczne · Temperatura końcowa i długość poziomu

Pierwsza seria zmienia Tk, zachowując T0 = 10 000 zł i L = 10. Ustawienie base kończy na 100 zł. Przy automatycznym chłodzeniu zmiana Tk wpływa na wszystkie pośrednie temperatury.

|Wariant|Mediana PLN|Luka %|Przyj. %|Brak %|ms|
|---|---|---|---|---|---|
|final_pln=1|2 560 905|11,553|0,240|40,92|72,62|
|final_pln=10|2 560 905|11,553|0,283|39,62|73,77|
|base|2 560 905|11,553|0,310|40,23|73,60|
|final_pln=1000|2 552 024|11,860|0,541|44,73|73,19|
|final_pln=5000|2 540 248|12,267|0,872|47,27|70,50|

### Kiedy końcowe schłodzenie pomaga
Wartości 1, 10 i 100 zł mają jednakową medianę luki. Ich średnie luki wynoszą odpowiednio 11,643%, 11,756% i 11,773%. Wyższe Tk = 5000 zł pozwala przyjmować straty częściej i zwiększa lukę medianową o 0,713 punktu procentowego względem bazy.

### Długość poziomu przy N = 1200
|Wariant|Mediana PLN|Luka %|Przyj. %|Brak %|ms|
|---|---|---|---|---|---|
|per_level=1|2 560 905|11,553|0,310|40,23|71,90|
|per_level=5|2 560 905|11,553|0,310|40,23|70,89|
|base|2 560 905|11,553|0,310|40,23|73,60|
|per_level=50|2 562 529|11,497|0,343|40,07|71,76|
|per_level=100|2 550 815|11,902|0,386|41,49|71,67|

L = 1, 5 i 10 daje tutaj takie same zbiorcze wyniki jakości. Dla L = 50 mediana luki jest niższa od bazowej o 0,056 p.p. Zmiana jest niewielka względem zmienności między uruchomieniami. Dla L = 100 powstaje 12 poziomów i początkowa temperatura pozostaje stała aż przez 100 prób.

> Identyczna mediana nie oznacza identycznych harmonogramów. Dwa różne plany mogą mieć ten sam zysk w granicach jednego przedziału cenowego.

## 31 · Badania numeryczne · Współczynnik alpha i rodzaj krzywej

Porównanie mnożników przy 1200 próbach i 10 próbach na poziom. Wariant base skaluje przebieg do końca horyzontu. Liczba zmian temperatury wynosi 119.

|Wariant|Mediana PLN|Luka %|Przyj. %|Brak %|ms|
|---|---|---|---|---|---|
|alpha=0.9|2 567 515|11,325|0,195|40,51|71,51|
|alpha=0.95|2 560 905|11,553|0,290|40,18|73,72|
|base|2 560 905|11,553|0,310|40,23|73,60|
|alpha=0.98|2 552 024|11,860|0,530|44,69|73,31|
|alpha=0.995|2 540 248|12,267|0,952|48,57|70,30|
|alpha=1.0|2 537 802|12,351|1,210|50,43|69,17|

### Interpretacja
Spośród wymuszonych mnożników najlepszą medianę uzyskuje 0,90. W tym przypadku dolny próg działa od poziomu 44. Dla alpha = 1 przebieg utrzymuje 10 000 zł przez wszystkie próby. Średni krok rekordu to wtedy 210,5 wobec 621,1 dla 0,90. Wcześniejszy rekord może oznaczać utknięcie przy niższej wartości.

### Trzy krzywe przy dwóch temperaturach startowych
|Wariant|Mediana PLN|Luka %|Przyj. %|Brak %|ms|
|---|---|---|---|---|---|
|base|2 560 905|11,553|0,310|40,23|73,60|
|cooling=linear|2 546 395|12,055|0,674|45,66|72,37|
|cooling=reciprocal|2 567 218|11,335|0,093|37,65|71,44|
|initial_pln=200000|2 463 747|14,909|5,485|63,83|73,25|
|hot-linear|2 463 747|14,909|21,006|61,33|76,33|
|hot-reciprocal|2 481 244|14,305|0,537|49,64|71,49|

Pierwsze trzy wiersze mają T0 = 10 000 zł, ostatnie trzy T0 = 200 000 zł. W obu grupach najlepszą medianę daje reciprocal. Przy wysokim T0 linear akceptuje aż 21,006% pogorszeń, geometric 5,485%, a reciprocal 0,537%.

> Wysoki start liniowy i geometryczny mają taką samą medianę. Różne współczynniki akceptacji pokazują, że porównanie wyłącznie ostatecznego rekordu pomija dużą część zachowania algorytmu.

## 32 · Badania numeryczne · Budżet i koszt dodatkowych prób

Wariant base ma 1200 kroków. Dla każdego N temperatura dochodzi do 100 zł na ostatnim poziomie. Czas na osi wykresu oznacza medianę samej pętli z weryfikacją wyniku.

<!-- figure budget -->

|Wariant|Mediana PLN|Luka %|Przyj. %|Brak %|ms|
|---|---|---|---|---|---|
|steps=300|2 552 162|11,855|0,610|34,92|18,09|
|steps=600|2 557 389|11,675|0,460|38,54|35,68|
|base|2 560 905|11,553|0,310|40,23|73,60|
|steps=2400|2 554 047|11,790|0,285|47,01|146,93|
|steps=4800|2 558 352|11,642|0,220|48,95|291,36|

### Czy warto czterokrotnie zwiększyć budżet
Wzrost z 1200 do 4800 prób zwiększa czas z 73,60 do 291,36 ms. Mediana luki rośnie z 11,553% do 11,642%, natomiast średnia spada z 11,773% do 11,650%. Najwyższy indywidualny wynik 4800 prób wyniósł 2 625 333,78 zł. To inna statystyka niż wynik typowego uruchomienia.

### Dlaczego dłuższy przebieg bywa gorszy
Rekord w obrębie jednej trajektorii nigdy nie maleje. Przy zmianie N zmienia się K i przez to temperatura w środku przebiegu. Nawet przy tym samym ziarnie droga pierwszych 1200 prób w dłuższym biegu może się rozgałęzić. Nie porównujemy wyłącznie dłuższego prefiksu tej samej historii.

> Udział prób niewykonalnych albo identycznych rośnie tu z 34,92% do 48,95%. Więcej prób daje coraz więcej pracy z planami, których duża część modyfikacji jest niedopuszczalna lub niczego nie zmienia.

## 33 · Badania numeryczne · Wpływ planu początkowego

Porównanie wykorzystuje bazową temperaturę, krzywą i budżet 1200. Dla trzech pierwszych wariantów pozycje w planie powstają od zera lub z krótkiej trasy. Czwarty start od razu zawiera 32 loty.

|Wariant|Mediana PLN|Luka %|Przyj. %|Brak %|ms|
|---|---|---|---|---|---|
|start=empty|2 190 363|24,351|0,888|53,61|75,88|
|start=farthest|2 195 654|24,168|0,756|56,32|77,33|
|start=profit_cost|2 184 690|24,547|0,772|53,51|76,23|
|base|2 560 905|11,553|0,310|40,23|73,60|

|Start|Wynik początkowy|Średnia po SA|Przyrost średni|SD po SA|
|---|---|---|---|---|
|empty|0|2 199 079|2 199 079|94 468|
|farthest|157 220|2 189 447|2 032 227|89 419|
|profit_cost|132 877|2 179 295|2 046 418|90 142|
|profit_time|2 458 308|2 554 544|96 236|28 583|

### Co zyskuje dobry konstruktor
Dla profit_time średni przyrost po SA wynosi 96 235,71 zł. Trzy pozostałe starty uzyskują dużo większy przyrost, ale wszystkie kończą przeciętnie poniżej samej konstrukcji profit_time. Mediana luki dla pustego planu wynosi 24,351%, podczas gdy dla profit_time wynosi 11,553%.

### Koszty zmieniają ocenę metody
Do 73,60 ms samego SA na 5 × 7 trzeba doliczyć około 86,96 ms na profit_time. Pusty start jest praktycznie natychmiastowy. Wspólny czas budowy problemu dochodzi do wszystkich rozwiązań. W tej instancji DP liczone po utworzeniu rynku zajęło tylko 9,45 ms.

> Wpływ konstrukcji początkowej na medianę luki jest znacznie większy niż różnica między startową temperaturą 500 a 10 000 zł. Przy interpretacji wyników trzeba zawsze podać start.

## 34 · Badania numeryczne · Kontrola mechanizmu przyjmowania strat

Dodatkowe 120 uruchomień w research/sa_control.py sprawdza pytanie, czy wzrost wyniku wynika z przejść do gorszego planu. Kontrola zachowuje tę samą pętlę, losowanie, start, budżet i akceptację remisów. Ustawia T0 = Tk = 0,00001 zł. Dla najmniejszej straty 0,01 zł wartość exp(−1000) w obliczeniach zmiennoprzecinkowych wynosi 0.

|Porty × dni|SA 500 lepsze|Remis|Gorsze|Śr. różnica PLN|95% od|95% do|
|---|---|---|---|---|---|---|
|5x7|0|30|0|0,00|0,00|0,00|
|3x1|0|30|0|0,00|0,00|0,00|
|10x30|6|16|8|-2 671,25|-19 985,88|13 431,44|
|100x1|4|26|0|3 260,21|1,63|7 926,89|

### Wnioski ze wspólnych ziaren
Przy 5 × 7 i 3 × 1 wszystkie wyniki zrównują się z kontrolą. W tej próbie wyłączenie akceptacji strat nie kosztuje ani grosza. Przy 10 × 30 średnia SA 500 jest o 2671,25 zł niższa od kontroli i przedział różnicy obejmuje zero. Sama mediana SA 500 pozostaje nieznacznie wyższa.

Dla 100 × 1 cztery przebiegi mają przewagę i 26 jest remisowych. Dolny kraniec przedziału jest bliski zeru. Zaledwie pięć akceptacji pogorszeń na 6701 takich propozycji nie uzasadnia uogólnienia na inne lotniska i horyzonty.

### Co kontrola pozwala powiedzieć o LS
LS porównuje grupy kandydatów i ignoruje remisy. Nawet SA praktycznie bez pogorszeń przyjmuje remisy, rusza natychmiast po pojedynczej propozycji i inaczej rozdziela budżet między starty. Różnica SA względem LS nie izoluje działania temperatury.

> Wynik doświadczenia potwierdza działanie reguły Metropolisa. Nie ma podstaw, aby przypisać jej całą przewagę nad LS w miesięcznym scenariuszu.

## 35 · Wyniki i weryfikacja · Trzy porty i ostatnie lądowanie

Instancja kontrolna obejmuje EPWA, EPKK i EGLL, sześć kierunków i jedną dobę. W tabeli selected oznacza 500 zł, base 10 000 zł, a linear i reciprocal stosują 10 000 zł ze zmienioną krzywą. control to wyłączenie strat. Luka jest medianą procentów względem DP.

|Metoda|Mediana PLN|Luka %|SD PLN|Trafienia|ms|
|---|---|---|---|---|---|
|DP|434 499,50|0,000|0|1/1|0,39|
|LS|434 499,50|0,000|0|30/30|12,01|
|base|425 118,62|2,159|4 667|13/30|17,75|
|linear|425 118,62|2,159|4 667|13/30|18,17|
|reciprocal|425 118,62|2,159|4 667|13/30|17,82|
|selected|434 499,50|0,000|4 760|16/30|17,54|
|control|434 499,50|0,000|4 760|16/30|16,63|

### Dokładny plan z DP
|Odcinek|Wylot|Przylot|Pasażerowie|Zysk PLN|
|---|---|---|---|---|
|EPWA → EGLL|26|35|172|129 193,68|
|EGLL → EPWA|43|52|133|83 365,63|
|EPWA → EGLL|60|69|133|83 365,63|
|EGLL → EPKK|77|86|168|122 831,93|
|EPKK → EPWA|94|96|79|15 742,63|

### Dlaczego mediana 0% nie wystarcza
LS osiąga optimum we wszystkich 30 próbach. SA 500 trafia w 16 z 30. Pozostałe 14 planów kończy z wynikiem 425 118,62 zł. Wynik medianowy odpowiada optimum, a średni wciąż ma lukę 1,008%. Takie rozróżnienie jest ważne przy rozwiązaniach dyskretnych.

Pierwszy przebieg SA 500 z ziarnem 30 wraca wprost z EGLL do EPWA i kończy w slocie 84. DP korzysta z EPKK na powrocie i ląduje dokładnie na granicy doby. Zysk dwóch ostatnich lotów DP jest o 9380,88 zł wyższy od bezpośredniego powrotu.

> Test dobrze pokazuje rolę końcowego warunku DP. Wymuszenie dodatkowej obsługi po ostatnim lądowaniu wykluczyłoby widoczny tu plan optymalny.

## 36 · Wyniki i weryfikacja · Dziesięć portów i pełny miesiąc

To scenariusz najbliższy domyślnemu rozmiarowi problemu. Każdy kierunek ma 2880 możliwych slotów wylotu w tabeli rynku. Horyzont i czasy lotu decydują o dopuszczalności konkretnego odlotu.

|Metoda|Mediana PLN|Luka %|SD PLN|Trafienia|ms|
|---|---|---|---|---|---|
|DP|13 250 698,94|0,000|0|1/1|178,65|
|LS|11 206 583,98|15,426|107 538|0/30|80,24|
|base|11 141 987,59|15,914|111 651|0/30|278,61|
|linear|11 125 375,73|16,039|120 493|0/30|268,23|
|reciprocal|11 268 094,18|14,962|103 280|0/30|264,44|
|selected|11 326 471,93|14,522|95 800|0/30|263,70|
|control|11 318 316,82|14,583|106 022|0/30|269,21|

### Co mówi porównanie
SA 500 osiąga medianę o 119 887,95 zł wyższą od LS, co zmniejsza lukę o 0,905 p.p. Różnica średnich to 84 853,12 zł. Najlepszy pojedynczy wynik LS wynosi 11 469 175,73 zł, a SA 500 osiąga maksymalnie 11 463 568,05 zł. Metody mogą zatem zamienić się miejscami po zmianie kryterium.

### Zestawienie czasu
|Operacja|Czas ms|Jak liczono|
|---|---|---|
|Budowa problemu|247,61|Wspólny plik, aktywność i rynek.|
|DP|178,65|Jeden przebieg, łącznie z odtworzeniem planu.|
|Start profit_time|2719,97|Pomiar konstruktora wykonywanego raz.|
|SA 500|263,70|Mediana bez konstruktora.|
|LS|80,24|Mediana bez czterech konstruktorów.|

Suma budowy danych, startu i mediany pętli SA daje orientacyjnie 3,23 s. Analogicznie DP z przygotowaniem rynku to 0,43 s. Są to sumy składników z osobnych pomiarów, bez czasu sieci i eksportu.

> Przy tym modelu DP jest praktycznym wyborem dla miesiąca na 10 portach. W porównaniu heurystyk SA 500 daje wyższą medianę, ale wymaga dłuższej pętli niż LS.

## 37 · Wyniki i weryfikacja · Sto portów i 9900 kierunków

Eksperyment sprawdza duży, gęsty graf na jednej dobie. Obie heurystyki zaczynają z pustym planem. Miarą sukcesu jest największy zysk dopuszczalnego harmonogramu. Nie wymagamy odwiedzenia wszystkich 100 portów.

|Metoda|Mediana PLN|Luka %|SD PLN|Trafienia|ms|
|---|---|---|---|---|---|
|DP|555 960,37|0,000|0|1/1|644,75|
|LS|398 902,10|28,250|33 671|0/30|24,10|
|base|363 963,70|34,534|47 777|0/30|29,89|
|linear|367 511,80|33,896|47 714|0/30|30,07|
|reciprocal|379 480,42|31,743|38 236|0/30|30,34|
|selected|367 139,41|33,963|35 669|0/30|28,23|
|control|360 437,31|35,169|35 309|0/30|28,35|

### Gdzie ginie budżet
|Wariant|invalid|unchanged|Poprawy|Remisy|Straty|Przyjęte|
|---|---|---|---|---|---|---|
|base|24 337|3642|212|1178|6631|73|
|reciprocal|24 620|3427|174|1009|6770|20|
|selected|24 963|3275|158|903|6701|5|

Każdy wiersz obejmuje 36 000 losowań. W SA 500 aż 28 238 prób nie daje innego wykonalnego planu. Krótki horyzont i wiele możliwych lotnisk pośrednich utrudniają wstawianie dodatkowych odcinków. Powód pojedynczego odrzucenia wymaga odtworzenia ruchu. Liczniki same w sobie nie rozdzielają wszystkich przyczyn.

### Który wariant wybrać
Spośród trzech krzywych najlepsza jest reciprocal. Luka 31,743% pozostaje o około 3,49 p.p. większa od LS. DP osiąga pełną wartość 555 960,37 zł, przy czasie około 645 ms wobec 24–30 ms pętli metod przybliżonych.

> Wynik nie opisuje miesiąca na 100 lotniskach. Taka tablica rynku miałaby 28 512 000 kombinacji kierunku i slotu, trzydzieści razy więcej niż tu. Model utrzymuje trzy wartości rynkowe na każdą kombinację.

## 38 · Wyniki i weryfikacja · Porównania i niepewność

W obrębie jednej instancji zestawiono uruchomienia o tym samym numerze ziarna. A oznacza wybrane SA 500, B oznacza metodę odniesienia. Zysk dodatni oznacza przewagę A. Kolumna W/R/P podaje wygrane, remisy i porażki spośród 30 par.

|Rozmiar|B|W/R/P|Średnia A − B|95% od PLN|95% do PLN|
|---|---|---|---|---|---|
|5x7|base|20/3/7|13 674,55|1 091,17|27 001,37|
|5x7|LS|17/0/13|-8 283,14|-22 137,18|4 957,07|
|3x1|base|3/26/1|772,36|-184,47|1 876,18|
|3x1|LS|0/16/14|-4 377,74|-5 941,22|-2 814,26|
|10x30|base|24/1/5|140 156,80|89 076,84|193 518,29|
|10x30|LS|22/0/8|84 853,12|37 088,63|134 930,61|
|100x1|base|18/2/10|13 062,93|-8 647,19|34 020,03|
|100x1|LS|7/0/23|-24 279,18|-42 371,94|-5 948,85|

### Jak powstały przedziały
research/sa_analysis.py tworzy pary według posortowanego seed i różnice w groszach. Dla każdego porównania inicjuje Random(42). Losuje 10 000 prób bootstrap, po 30 różnic ze zwracaniem. Każdą sumę dzieli przez liczbę par i 100. Z uporządkowanych średnich bierze obserwacje 250 i 9750 liczone od jedynki.

Przedział dotyczy średniej różnicy, a nie mediany ani pojedynczego przyszłego lotu. Te same ziarna nie gwarantują identycznych propozycji, bo historie planów rozchodzą się i zużywają losy w różnym tempie. Na 5 × 7 to samo wejście służyło również do wyboru parametrów, co sprzyja wybranemu wariantowi.

### Zakres wnioskowania
Na 10 × 30 przedział dla przewagi SA 500 nad LS leży powyżej zera. Na 100 × 1 jest poniżej zera. Różne rozmiary współdzielą dane portów i minutę obserwacji. Brak wielu dni wejściowych i korekty porównań wielokrotnych ogranicza siłę wniosku.

> Są to przedziały opisujące wrażliwość na losowanie w konkretnym zadaniu. Nie mierzą ryzyka rzeczywistej działalności linii lotniczej.

## 39 · Wyniki i weryfikacja · Testy poprawności projektu

W kompletnym uruchomieniu pytest przeszło 138 przypadków. Testy pierwotne zajmują trzy pliki i obejmują 76 przypadków. W tej wersji dodano 48 przypadków dla wyżarzania oraz 14 kontroli danych wynikowych.

|Plik w tests/|Liczba|Sprawdzana właściwość|
|---|---|---|
|test_unit_calculations.py|18|Geometria równika i antypodów, zmiana długości na ±180°, koszt, zakres, popyt, pojemność i legalność planu.|
|test_exact_vs_bruteforce.py|52|Ręcznie obliczone przykłady oraz 48 małych losowych instancji porównujących DP z niezależnym przeglądem.|
|test_optimization.py|6|Wczytanie wejścia, optymalizacja, walidacja i eksport, kontrolowane odpowiedzi klienta OpenSky.|
|test_annealing.py|48|Konfiguracja, prawdopodobieństwa, replay, granice jakości i zgodność CLI.|
|test_sa_study.py|14|Cztery zestawy tabel oraz dziesięć pełnych śladów po 1200 prób.|

### Dlaczego warto mieć niezależną wyrocznię
helpers.make_problem tworzy wejście z pliku tymczasowego z przekazanymi stanami. oracle.brute_force_optimum wyznacza wartość na bardzo małym problemie niezależnie od tablic DP. Losowe lotniska i stany daje oracle.random_airports i random_states. Weryfikacja górnej granicy zysku SA uzupełnia sprawdzanie czasów i powrotu do bazy.

```
& $py -m pytest -q
& $py -m pytest tests/test_annealing.py -v
& $py -m pytest tests/test_sa_study.py -v
& $py -m pytest tests/test_exact_vs_bruteforce.py -q
```

> Testy z podstawionymi stanami i odpowiedziami nie sprawdzają dostępności serwera ani współczesnych limitów API. Widok GUI nie należy do zestawu testów interaktywnych.

## 40 · Wyniki i weryfikacja · Testy mechanizmu SA

|Nazwa testu po test_|N|Co dokładnie wykrywa|
|---|---|---|
|bad_parameters|14|Zera, ujemne i niecałkowite długości, nieskończone i nieokreślone temperatury, odwrócone końce, nieznane chłodzenie i zły mnożnik.|
|endpoints_and_level_midpoint|3|T0 w pierwszych 10 próbach, wartość środkowa dla każdej krzywej, Tk na końcu, błąd indeksu poza zakresem.|
|fixed_alpha_floor_and_single_level|1|Sekwencja 10000, 1000, 100, 100, 100 dla alpha 0,1. Także stałe T oraz pojedynczy krok.|
|currency_and_metropolis|1|Jednostki, exp(−1), monotoniczność przy temperaturze i stracie, remis, poprawa i duża strata.|
|accept_or_reject_and_retain_best|2|Zastąpienie sąsiada pustym planem przy starcie z optimum. Temperatura 0,001 i 10^12. Ten sam los, odmienne decyzje i identyczny rekord.|
|neutral_change_and_non_moves|1|Wymuszona kolejność None, kopia, inny remis, kopia. Test sprawdza rzeczywistą zmianę planu po remisie.|
|replay_budget_and_bound|12|Cztery starty × trzy krzywe. 121 losowań, poziomy po 7, identyczny replay, granica DP, rosnący lub stały rekord.|
|independent_enumeration_bound|8|Ziarna 0–7, trzy porty, 28 slotów, 3 sloty obsługi, 150 prób SA. Weryfikacja niezależnym przeglądem.|
|no_edges_and_invalid_start|1|Brak krawędzi prowadzi do 20 prób invalid. Otwarty plan i nieznany start wywołują błąd.|
|negative_start_has_empty_alternative|1|Wymuszenie wysokiego kosztu paliwa. Plan pusty chroni granicę zysku 0.|
|cli_methods_keep_master_csv|3|Tryby all, sa i all-sa oraz zapis według istniejącego kontraktu.|
|invalid_cli_rejected_before_network|1|Błędna konfiguracja zatrzymuje CLI przed budową problemu.|

> Żaden z testów losowych nie wymaga sztucznie, by SA zawsze osiągnęło optimum. Wymagana jest legalność, prawidłowe rozliczenie wartości i brak przekroczenia niezależnej granicy.

## 41 · Wyniki i weryfikacja · Jak odtworzyć pełne badanie

Ustaw zmienną $py jak na stronie z instrukcją. Katalog results/sa jest oddzielony od dołączonych wyników w research/sa. Badanie korzysta tylko z modułów projektu i standardowych bibliotek Pythona po instalacji zależności.

```
& $py -m research.sa_study --out results/sa --repeats 30
& $py -m research.sa_control --out results/sa --repeats 30
& $py -m research.sa_analysis --out results/sa
& $py -m research.sa_moves --out results/sa
& $py -m pytest -q
```

### Kontrole w trakcie wykonywania
run_case sprawdza każdy zwrócony harmonogram przez validate_schedule, ponownie sumuje zyski i wymaga przedziału od zera do optimum. Po pierwszym przebiegu SA w każdym wariancie włącza trace i sprawdza identyczność wyniku po pominięciu śladu. Dla LS ze wszystkimi startami porównuje także pierwsze ziarno z optimize.

### Kontrole plików
test_study_consistency czyta dołączone dane research/sa dla czterech rozmiarów. Sprawdza liczby powtórzeń, różne ziarna, mediany luki, trafienia, podział decyzji i zysk przykładowych planów. Ponownie liczy zyski z popytu, ceny i kosztu, ciągłość, czasy i bazę.

test_trace_decisions odtwarza 12 000 decyzji dziesięciu śladów. Dla każdego kandydata oblicza Δ, prawdopodobieństwo i decyzję. Odtwarza stan bieżący, rekord oraz zgodność wartości na końcu z raw. Dodatkowy skrypt sa_moves odtwarza rzeczywiste propozycje sąsiadów na dwóch ścieżkach.

### Jak porównywać nowe wyjście
Przy tej samej wersji Pythona i danych porównuj klucze case, variant i seed oraz profit_grosz, best_step, liczniki i loty. Czasy ms i build_ms naturalnie się zmieniają. Przy zmianie repeats zmianie ulega też zakres ziaren sprawdzających i może zmienić się zwycięzca.

### Wynik powtórnego uruchomienia

Po zakończeniu prac ponownie wykonano pełne badanie w oddzielnym katalogu. Zgodne były wszystkie 22 508 wierszy w 35 tabelach wynikowych oraz metadane study.json po wyłączeniu pomiarów czasu. Drugi przebieg służy wyłącznie do sprawdzenia powtarzalności i nie zwiększa liczby niezależnych obserwacji.

> pytest weryfikuje archiwalne CSV w research/sa. Uruchomione od nowa skrypty zapisują odrębne wyniki w results/sa. To chroni oryginalną próbę przed przypadkowym nadpisaniem.

## 42 · Wyniki i weryfikacja · Gdzie szukać każdej liczby

Wszystkie przedstawione pomiary znajdują się w research/sa. Rozmiar w nazwie, np. 10x30, podaje liczbę lotnisk i liczbę dni. Pliki korzystają z przecinka jako separatora pól i kropki dziesiętnej. Większość tabel zapisano w UTF-8 z BOM.

|Plik lub wzorzec|Jak go użyć|
|---|---|
|airports.csv|Jedno wspólne wejście. Pierwsze n rekordów określa zbiór portów. Kolejność ma znaczenie.|
|study.json|Wersja Pythona, system, powtórzenia, wybrana konfiguracja, liczby kierunków, stanów, pierwsze ziarna oraz czas build_ms.|
|starts-*.csv|Każdy dostępny start, liczba lotów, zysk i osobny koszt konstrukcji.|
|raw-*.csv|Wszystkie 1384 główne obserwacje. Filtr po wariancie i ziarnie daje parametry, budżet, temperaturę końcową, wynik, ostatni stan, liczniki i czas.|
|summary-*.csv|Wiersz na konfigurację. Rozkład wyników i czasy. Stąd pochodzą tabele wrażliwości.|
|plans-*.csv|Odcinki DP oraz pierwszego ziarna każdej konfiguracji. Popyt, obsłużeni, cena, koszt i zysk. To przykładowe plany.|
|curves-*.csv|Pierwsze ziarno każdego wariantu SA. Próbki co około 1% budżetu. Możliwe pominięcie krótkich spadków.|
|trace-*.csv|10 pełnych śladów. Numer próby, T, kandydat, zmiana, p, U, decyzja i obie wartości po kroku.|
|moves-5x7-*.csv|Dwa szczegółowe odtworzenia. Połącz z trace według step i tej samej nazwy wariantu.|
|control.csv, control-summary.csv|120 dodatkowych przebiegów bez przyjmowania strat i ich podsumowanie.|
|pairs.csv|16 zestawień wspólnych ziaren. A minus B, wygrane, remisy, porażki i przedziały bootstrap.|

> W raw przy LS pole start wskazuje zwycięzcę. Zera w polach liczników SA dla innych metod są wartościami technicznymi. Nie należy z nich wyprowadzać liczby odrzuconych propozycji w LS.

## 43 · Przewodnik po kodzie · Mapa wywołań aplikacji

Punktem wejścia do obliczeń jest src/samoloty_najw_zysk/cli.py. Poniżej kolejność, w jakiej warto czytać pliki, aby prześledzić jedno wywołanie all-sa. Numery dotyczą tej wersji, z uwzględnieniem dodanych importów.

|Moduł i linie|Co jest przekazywane dalej|
|---|---|
|cli.py 108–193|main czyta args, konstruuje SAConfig, buduje problem, uruchamia wybrane metody i zbiera listę OptimizationResult.|
|data_loader.py 29–179|CSV → słownik Airport. Lista stanów → aktywność. Pary lotnisk → Route i MarketData. Zwraca Problem.|
|calculations.py 39–131|Geometria, czas, zaokrąglenie slotów, koszt zmienny i mnożnik rynku. Oblicza tablice przed uruchomieniem solverów.|
|exact.py 13–98|solve_exact i _reconstruct_schedule. Zwracany ExactSolution zawiera harmonogram i grosze.|
|search.py 18–88|optimize wywołuje improve z kolejnymi startami. SearchResult przechowuje także nazwę startu i historię wartości.|
|initial.py 6–207|fastest_returns, construct_greedy, construct_profit_time i _close_schedule tworzą zamknięte starty.|
|moves.py 6–182|repair i cztery operatory zwracają FlightSchedule lub None. sample_neighbor dostaje własny generator od LS lub SA.|
|annealing.py 18–186|Wyznacza najlepszy plan według temperatury i decyzji Metropolisa. SAResult jest tłumaczony na wspólny OptimizationResult.|
|validation.py 4–78|Funkcje sprawdzają warunki tras i harmonogramów. Lista błędów pusta dla poprawnego planu.|
|cli.py 37–105|write_results_csv zapisuje summary, potem flight dla każdego odcinka. _format_money_for_csv i _format_slot nadają format.|

> Domyślne all zachowuje DP i LS. dp i heuristic wybierają pojedynczą metodę z mastera. sa dodaje wybór pojedynczego wyżarzania, all-sa uruchamia wszystkie trzy metody.

## 44 · Przewodnik po kodzie · Jak czytać nowy moduł linia po linii

Plik src/samoloty_najw_zysk/annealing.py ma 186 linii. Nie importuje klienta API ani bazy. Potrzebuje gotowego Problem, dopuszczalnego FlightSchedule, konfiguracji i opcjonalnego ziarna.

|Linie|Fragment|Co warto sprawdzić w debuggerze|
|---|---|---|
|1–17|Importy i stałe|STARTS oraz COOLING są także źródłami dozwolonych wartości argparse. Funkcja sample_neighbor pochodzi z moves.|
|18–59|SAConfig|Walidacja przed pętlą. W temperature sprawdź level, last i u. Przy alpha sterowanie przechodzi do osobnej gałęzi.|
|63–72|Step|Dane jednej decyzji. Pola opcjonalne rozróżniają brak kandydata od prawidłowej różnicy 0.|
|76–87|SAResult|Rekord, ostatnia wartość, liczniki, pierwsze wystąpienie maksimum i krotka śladu.|
|90–95|initial_schedule|Dla empty tworzy pustą strukturę. Pozostałe nazwy deleguje do właściwych funkcji initial.py.|
|98–102|acceptance_probability|Wartość ze znakiem w groszach. Temperatura dodatnia i skończona. Dla straty jedno dzielenie przez 100.|
|105–126|anneal, wejście|Walidacja planu, Random(seed), wartość startowa, zabezpieczenie pustym planem i opcjonalny krok zero.|
|127–159|anneal, ruch|Prześledź current, candidate, value, score, delta, probability oraz draw. Los akceptacji powstaje tylko przy ujemnej różnicy.|
|160–186|anneal, zapis i wyjście|Końcowe pola kroku, kontrola najlepszego planu i ponowne przeliczenie zysku przed zwrotem.|

### Przydatne punkty zatrzymania
Ustaw warunek i == 27 wewnątrz pętli dla 5 × 7, seed 0, base. Po sample_neighbor zobaczysz plan z dodatkowym lotem. Drugi punkt ustaw przy score > high. Dzięki temu łatwo rozróżnić poprawę po stracie od pierwszego osiągnięcia nowego rekordu.

> Wybór record=True nie wykonuje dodatkowych losowań. Zmiana seed wpływa na propozycje oraz losy akceptacji, zachowując obliczony rynek.

## 45 · Przewodnik po kodzie · Skrypty badań i format aplikacji

|W research/|Kolejność i odpowiedzialność|
|---|---|
|__init__.py|Dodaje src projektu do ścieżki modułów przy uruchomieniu przez python -m research.…|
|sa_study.py 28–75|write_csv zapisuje pola słownika, problem_for odtwarza zamrożone wejście, settings zwraca nazwy i konfiguracje siatki.|
|sa_study.py 78–119|ls używa improve na wspólnych startach. summary wylicza miary jakości, akceptacji i czasu.|
|sa_study.py 122–280|run_case buduje problem, oblicza DP i starty, uruchamia LS i SA. Lokalna funkcja add sprawdza wyniki oraz zbiera plany.|
|sa_study.py 283–328|study steruje kolejnością, wybiera konfigurację i zapisuje study.json.|
|sa_control.py|control uruchamia bardzo niską stałą temperaturę i kontroluje zerową liczbę przyjętych strat.|
|sa_analysis.py|read, compare i analyze wczytują wyniki, weryfikują pary ziaren i obliczają przedziały.|
|sa_moves.py|LoggedRandom rejestruje wybory. segment opisuje lot. replay weryfikuje krok po kroku. analyze wybiera dwa ślady.|
|sa_demo.py|main czyta argumenty i na miesięcznej instancji zapisuje plan w oryginalnym formacie oraz pełny ślad.|
|check_snapshot.py|Opcjonalne porównanie pól CSV i przypisania aktywności z historycznym SQLite.|

### Jak czytać wynik_harmonogramu.csv
Pole method rozdziela dp, heuristic i sa. W record_type = summary znajdują się m.in. heuristic_start, flight_count, operating_profit_pln, monthly_result_pln, hub_icao, airport_count, route_count i live_aircraft_state_count. Dla SA pole heuristic_start opisuje konstruktor.

W record_type = flight indeks flight_number zaczyna się od jedynki, origin_icao i destination_icao określają trasę, a departure_slot i arrival_slot są czasami całkowitymi. Dwie dodatkowe kolumny tekstowe opisują dzień i godzinę. Wariant demo ma 30 dni zgodnie z formatowaniem w masterze. Dla krótszych doświadczeń pliki plans zachowują sloty.

## 46 · Przewodnik po kodzie · Wnioski i granice badania

Wszystkie trzy metody rozwiązują to samo dyskretne zadanie. Optimum DP daje punkt odniesienia do oceny wartości harmonogramu. Każdy pomiar przeszedł kontrolę legalności oraz niezależne ponowne sumowanie należności za odcinki.

### Co pokazało wyżarzanie
Na pięciu portach obniżenie temperatury startowej z 10 000 do 500 zł zmniejsza medianę luki z 11,553% do 11,251%. Największa różnica w badanych parametrach pochodzi z konstrukcji startu. Algorytm potrzebuje odpowiednio dużo miejsca w planie i prób, aby po przyjęciu straty zbudować lepszy harmonogram.

Na dziesięciu portach i miesiącu zbadane SA 500 osiąga lepszą medianę od LS. Kontrola przyjmująca tylko poprawy i remisy osiąga podobny wynik. Na stu portach i jednej dobie lepsza od SA 500 okazuje się krzywa odwrotna, a od niej LS. Każdy z tych wniosków dotyczy konkretnego budżetu.

### Czego wyniki nie rozstrzygają
Pomiar jednej minuty nie charakteryzuje sezonowości ani struktury popytu. Różne rozmiary wykorzystują częściowo te same porty. Procedura doboru temperatury testuje skończony zestaw wartości i nie szuka wszystkich interakcji. Pora dnia w modelu ma wspólny zegar. Koszt oczekiwania, dostępność załogi, sloty lotniskowe i zakłócenia rozkładu nie stanowią osobnych ograniczeń.

### Jak zaprezentować projekt
Najpierw pokaż przykład jednego lotu. Następnie zaprezentuj działanie shift i detour oraz warunek naprawy. W kroku 28 przejdź od różnicy zysków do rzeczywistego losu. Porównaj rekord ze stanem końcowym. Dopiero wtedy odczytaj parametry, 30 powtórzeń, kontrolę bez strat i lukę do DP.

> Jeśli celem jest największy zysk na przetestowanych instancjach, wybór pada na DP. Jeśli celem jest analiza heurystyk, szczególnie pouczające są porównania 500 zł z kontrolą, trzech krzywych i czterech punktów startowych.
