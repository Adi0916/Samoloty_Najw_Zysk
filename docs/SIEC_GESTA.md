# Pełna sieć 1000 lotnisk | Aneks do badań BO2

## 01 · Pełne grafy · Wynik w skrócie

Jak zachowują się algorytmy, gdy z każdego portu można polecieć do każdego innego? Sprawdziłem cztery rozmiary sieci i trzy horyzonty. Największy graf ma 999 000 skierowanych krawędzi, a miesiąc to 2880 możliwych slotów wylotu na każdej z nich.

<!-- figure month -->

|Porty|Optimum DP w zł|Mediana LS w zł|Mediana SA 500 w zł|LS wygrywa¹|
|---|---|---|---|---|
|100|15 281 876,46|12 959 341|12 836 949|27/30|
|200|15 619 098,37|12 696 152|12 521 317|30/30|
|500|15 681 784,05|12 766 843|12 523 188|28/30|
|1000|15 685 577,42|12 718 559|12 507 038|27/30|

¹ Porównania po tym samym ziarnie dla LS i SA 500. Oba algorytmy dostały ten sam zamknięty plan profit_time oraz 1200 prób. Luka to procent zysku brakujący do optimum. Niższa wartość jest lepsza.

### Najważniejsza zmiana względem 10 lotnisk
Na 10 portach w poprzednim doświadczeniu SA 500 osiągało lepszą medianę od wielostartowego LS. Tutaj przy równym, pojedynczym starcie LS ma wyższą medianę na wszystkich czterech sieciach miesięcznych. Ponieważ zmieniła się też procedura startowa, samo zwiększenie liczby portów nie wyjaśnia całej różnicy.

> Wśród wariantów SA na 30 dni najlepszą medianę przy 1200 próbach uzyskuje za każdym razem chłodzenie geometryczne od 500 do 100 zł. Dla 1000 portów wynik pozostaje o 20,26% poniżej optimum.

## 02 · Pełne grafy · Co oznacza pełna sieć

Baza EPWA jest jednym z n lotnisk. Dla każdej pary różnych portów zapisujemy oba kierunki. Połączenia A → A są wykluczone. Dla każdej pary sprawdzono dodatni dystans i zasięg 6150 km. W każdym teście liczba kierunków jest dokładnie równa n × (n − 1), co oznacza gęstość 100%.

|Porty|Duże|Średnie|Kierunki|Najdalej w km|Stany naziemne|
|---|---|---|---|---|---|
|100|100|0|9 900|3 283,6|140|
|200|130|70|39 800|3 413,0|173|
|500|130|370|249 500|3 465,2|176|
|1000|130|870|999 000|3 490,7|183|

### Pochodzenie współrzędnych
To ta sama archiwalna baza SQLite projektu, plik src/sql/opensky_data.db z commitu 3d169d8. Współrzędne i typy pochodzą z tabeli airport. Dane aktywności pochodzą z location, z minuty rozpoczynającej się o 17:07 UTC dnia 20 listopada 2026 r.

Zastosowano wcześniejszy obszar 36–60° szerokości i od −9 do 30° długości geograficznej. Otrzymano 130 dużych i 911 średnich lotnisk z czteroznakowym kodem. Zachowano pierwsze 100 z badania podstawowego. Dalej dodano 30 pozostałych dużych według ICAO. Listę średnich posortowano po ICAO, przetasowano Random(42) i użyto pierwszych 870.

### Dlaczego są cztery kolumny aktywności
Z każdego samolotu bierzemy ostatnią pozycję w minucie i filtrujemy on_ground. Każdy z 810 stanów naziemnych przypisujemy do najbliższego portu w promieniu 10 km. Wyliczenie powtórzono dla każdego n. Po rozszerzeniu z 200 do 500 portów przy LEMD pozostało 0 zamiast 3 stanów. Dla 1000 portów przy EBBR został 1 zamiast 2.

> Dane wejściowe portów pochodzą z bazy projektu. Pełny graf opisuje dopuszczalne przeloty w modelu. Nie potwierdza istnienia komercyjnego rejsu na każdej z 999 000 tras. Ceny i popyt nadal oblicza model z mastera.

## 03 · Pełne grafy · Jak porównałem algorytmy

Każdy z 12 problemów ma jedno odniesienie DP. Dla każdej metody przybliżonej zastosowałem 30 ziaren od 30 do 59. Algorytmy korzystają z identycznego rynku oraz planu początkowego w danej grupie. Główny zestaw obejmuje 12 grup ze startem profit_time i 4 dodatkowe grupy z pustym startem dla jednej doby.

|Etykieta|Ustawienia|Co porównujemy|
|---|---|---|
|DP|Dokładna rekurencja czasowa|Górna granica zysku dla tej instancji.|
|LS|120 iteracji × 10 propozycji|Oryginalna funkcja search.improve. Jedna konstrukcja startowa.|
|SA500|Geometryczne, T0 = 500 zł|Konfiguracja wybrana w badaniu 5 × 7, bez ponownego strojenia.|
|geo|Geometryczne, T0 = 10 000 zł|Domyślna konfiguracja SA.|
|linear|Liniowe, T0 = 10 000 zł|Stały spadek temperatury na poziom.|
|reciprocal|Odwrotne, T0 = 10 000 zł|Stały przyrost odwrotności temperatury.|

Każde SA ma Tk = 100 zł, 10 prób na poziom i automatyczny przebieg do Tk. Wspólny budżet to 1200 propozycji na przebieg. Niewykonalny ruch również zużywa próbę. Każdy przebieg SA wywołuje niezmienione annealing.anneal. Wszystkie heurystyki korzystają z oryginalnego moves.sample_neighbor.

### Łączna wielkość badania
16 grup × 5 metod × 30 ziaren daje 2400 głównych uruchomień LS i SA. Osobno wykonano 150 przebiegów przy 4800 próbach dla największej miesięcznej instancji. Łącznie 2550 wyników heurystyk i 3 600 000 prób ruchu. Powtórne obliczenie optimum w serii dodatkowej pozostaje punktem kontrolnym tej samej instancji.

> Miarą jakości jest 100 × (DP − zysk) / DP. Mediana dotyczy 30 niezależnie inicjalizowanych generatorów. Ziarna są wspólne między metodami. Różne decyzje mogą prowadzić do innych kolejnych losowań.

## 04 · Pełne grafy · Jak zmieścić obliczenia w pamięci

Pełny miesiąc na 1000 lotniskach daje 999 000 × 2880 = 2 877 120 000 kombinacji kierunku i slotu. Oryginalny loader tworzy dla każdego z nich popyt, cenę i zysk. Już trzy tablice po 8 bajtów na liczbę zajęłyby około 64,3 GiB, pomijając narzut obiektów Pythona.

### Wykorzystanie powtórzeń wzoru z mastera
Czas wpływa na rynek tylko przez market_multiplier(t). Występują cztery różne mnożniki godzinowe i dwa rodzaje dnia. Po ustaleniu trasy daje to do ośmiu różnych wartości zysku. Skrypt dense_model.py oblicza je z tych samych wzorów i odczytuje odpowiedni wynik przez indeks przedziału. Doba ma 4 odrębne mnożniki, tydzień i miesiąc mają po 8.

```
m = market_multiplier(slot)
D = round((95 + min(60, aktywność)) × m)
P = round((220 + 0,42 × round(km, 2)) × (0,85 + 0,20 × m) × 100)
Z = min(180, D) × P − koszt_zmienny_gr
```

Dla 1000 portów tablica zysku int64 ma 8 × 1000 × 1000 elementów i zajmuje około 61 MiB z przekątną. To wielkość tej tablicy, bez słowników tras, macierzy DP, obiektów i buforów roboczych. Struktura Market udostępnia tylko dane zysku wymagane przez solvery badawcze.

### Dokładne DP na większej sieci
solve_dense przetwarza kolejne sloty od końca i dla wszystkich kierunków naraz porównuje lot z czekaniem. Wartość przyszła pochodzi z chwili lądowania powiększonej o obsługę. W bazie dodatkowe 8 indeksów końcowych o wartości zero dopuszcza powrót z lądowaniem do H. Przekątna i nieosiągalne stany są wykluczone. Remis z czekaniem zachowuje czekanie, a między lotami decyduje porządek ICAO.

> NumPy działa wyłącznie w narzędziach badawczych. Kod aplikacji, GUI i obliczenia na żywo pozostały bez zmian. Czas przyspieszonego DP poniżej dotyczy skryptu badawczego.

## 05 · Pełne grafy · Jedna doba i rola startu

<!-- figure warm -->

|Porty|LS od zera|LS z planu|SA 500 od zera|SA 500 z planu|Poprawy¹|
|---|---|---|---|---|---|
|100|28,25%|21,75%|33,96%|21,75%|0/30|
|200|26,13%|18,45%|31,09%|18,45%|0/30|
|500|31,17%|17,98%|33,14%|17,98%|12/30|
|1000|31,22%|18,18%|37,35%|18,16%|15/30|

¹ Liczba przebiegów SA 500, w których wynik przekraczał zysk gotowego startu. Wszystkie luki to mediany. Widać, że dobra wartość końcowa może pochodzić niemal w całości z konstrukcji planu.

### Jak został przyspieszony profit_time
W pełnym grafie o odległościach po wielkim kole najkrótszy czas powrotu do bazy daje lot bezpośredni. Nierówność trójkąta i zaokrąglanie czasów w górę wykluczają krótsze połączenie z przesiadką. Przesiadka dodatkowo kosztuje 8 slotów. direct_start może więc od razu sprawdzić dostępność powrotu.

W oknie 0–32 sloty czekania dla tej samej trasy i tego samego mnożnika wcześniejszy wylot ma identyczny dodatni zysk, mniejszy mianownik i co najmniej tyle czasu na powrót. Wystarczy pierwszy taki termin. Zachowano ranking zysku względem zajętego czasu, reguły remisów i najlepszy zamknięty prefiks.

> Dla 1000 portów z dobrym startem aż 83,56% prób SA 500 było niedopuszczalnych albo odtwarzało pierwotny plan. Tylko 15 z 30 przebiegów poprawiło start. Mediana luki spadła mimo tego o 19,19 punktu procentowego w porównaniu ze startem pustym.

## 06 · Wyniki · Od doby do pełnego miesiąca

Tabele prezentują optymalny zysk operacyjny w złotych oraz medianę luki do DP dla każdego algorytmu przy 1200 próbach i starcie profit_time. Ostatnie trzy kolumny różnią się wyłącznie krzywą chłodzenia. Wszystkie trzy zaczynają z temperaturą 10 000 zł.

### 1 dzień
|Porty|DP w zł|LS|SA500|geo|linear|reciprocal|
|---|---|---|---|---|---|---|
|100|555 960|21,75%|21,75%|21,75%|21,75%|21,75%|
|200|560 345|18,45%|18,45%|18,45%|18,45%|18,45%|
|500|562 290|17,98%|17,98%|17,98%|17,98%|17,98%|
|1000|563 636|18,18%|18,16%|18,18%|18,18%|18,16%|

### 7 dni
|Porty|DP w zł|LS|SA500|geo|linear|reciprocal|
|---|---|---|---|---|---|---|
|100|3 512 746|16,87%|16,94%|17,44%|17,13%|17,23%|
|200|3 591 394|18,06%|19,45%|20,44%|20,40%|19,60%|
|500|3 603 519|18,02%|19,22%|19,80%|19,92%|19,64%|
|1000|3 606 460|18,81%|19,12%|20,03%|20,31%|19,68%|

### 30 dni
|Porty|DP w zł|LS|SA500|geo|linear|reciprocal|
|---|---|---|---|---|---|---|
|100|15 281 876|15,20%|16,00%|16,58%|16,99%|16,02%|
|200|15 619 098|18,71%|19,83%|20,69%|20,90%|20,14%|
|500|15 681 784|18,59%|20,14%|20,98%|21,26%|20,59%|
|1000|15 685 577|18,92%|20,26%|21,02%|21,14%|20,61%|

### Jak czytać różnice
W dobowym scenariuszu wiele median jest identycznych z zyskiem startu. Po wydłużeniu horyzontu wszystkie pięć metod przybliżonych w każdym przebiegu tygodniowym i miesięcznym poprawia start. LS osiąga wtedy najmniejszą medianę luki, a wśród wariantów SA wygrywa 500 zł.

Dla tygodnia i miesiąca krzywa odwrotna daje lepszą medianę niż liniowa we wszystkich czterech rozmiarach. Porównanie dotyczy ustalonej skali temperatur i konkretnego budżetu. Rezultaty poszczególnych ziaren różnią się.

> Żadne z 2400 głównych uruchomień przybliżonych nie trafiło w wartość DP. Przedstawione luki dotyczą dokładnej wartości z tego samego modelu, liczonej osobno dla każdej instancji.

## 07 · Wyniki · Jak zmienia się skala problemu

<!-- figure scale -->

Wykres pokazuje wariant SA 500 i dobrą konstrukcję początkową. W tygodniu i miesiącu na 100 lotniskach luka jest niższa niż przy 1000 portów. Różnice między większymi sieciami są mniejsze. Zestaw nie jest losową próbą wszystkich możliwych sieci i zmienia się udział średnich portów.

|Porty|Kierunki|DP miesiąc, loty|Odwiedzone porty|Zmiana optimum¹|
|---|---|---|---|---|
|100|9 900|124|11|—|
|200|39 800|167|13|337 221,91 zł|
|500|249 500|169|13|62 685,68 zł|
|1000|999 000|169|14|3 793,37 zł|

¹ Zmiana względem poprzedniego wiersza. Między 500 i 1000 portów liczba kierunków rośnie ponad czterokrotnie. Zysk miesięcznego optimum rośnie o 3793,37 zł, czyli około 0,024%. Przy przypisaniu stanów naziemnych zmienił się też jeden z wcześniejszych portów, więc jest to porównanie całych instancji.

### Dlaczego wzrost liczby portów ma ograniczony wpływ na optimum
Jedna maszyna ma do dyspozycji nadal 2880 slotów. W modelu istnieje możliwość wielokrotnej realizacji atrakcyjnego odcinka bez zmniejszenia dostępnej liczby pasażerów. Nowy port ma znaczenie, jeśli poprawia dalszą sekwencję odlotów i przylotów.

> Przy 1000 lotniskach 1200 prób modyfikacji planu pozostaje niewielką liczbą względem niemal miliona kierunków. Nie oznacza to przetestowania 1200 unikatowych krawędzi. Każda próba dotyczy ruchu w harmonogramie.

## 08 · Wyniki · Największy przypadek krok po kroku

Pełny graf 1000 portów, 30 dni. Wspólny start profit_time zawiera 91 lotów i daje 11 811 406,29 zł zysku operacyjnego. Optimum DP to 15 685 577,42 zł. W tabeli widać rozrzut najlepszych zwróconych zysków dla 30 ziaren, w pełnych złotych.

|Wariant|Minimum|Mediana|Maksimum|SD|Luka|
|---|---|---|---|---|---|
|LS|12 517 549|12 718 559|13 140 877|142 109|18,916%|
|SA500|12 390 552|12 507 038|12 718 690|85 516|20,264%|
|geo|12 248 194|12 389 173|12 640 924|112 105|21,016%|
|linear|12 077 526|12 369 376|12 539 065|105 017|21,142%|
|reciprocal|12 274 599|12 453 344|12 736 126|90 603|20,606%|

### Co robi temperatura w 36 000 próbach na wariant
|Wariant|Bez zmiany¹|Propozycje strat|Przyjęte straty|Udział²|Śr. krok rekordu|
|---|---|---|---|---|---|
|SA500|14,45%|28 226|12|0,0425%|936,2|
|geo|14,77%|28 191|151|0,5356%|965,8|
|linear|14,95%|28 194|240|0,8512%|904,2|
|reciprocal|14,64%|28 225|54|0,1913%|881,0|

¹ Niewykonalna propozycja lub identyczny plan. ² Odsetek przyjętych spośród wszystkich zaproponowanych pogorszeń. Przy temperaturze startowej 500 zł zaledwie 12 z 28 226 propozycji strat zostało zaakceptowanych. SA może też przyjmować inne plany z równym zyskiem.

### Wspólne ziarna
W 27 z 30 par LS uzyskało wyższy wynik od SA 500. Różnica średnich to 222 392,36 zł na rzecz LS. Różnica median wynosi około 211 521 zł. Wyższa mediana LS występuje mimo zbliżonej liczby lotów, odpowiednio 131,5 i 131. Ułamek w medianie wynika z uśrednienia dwóch środkowych obserwacji.

> Wariant preferujący małe straty poradził sobie najlepiej spośród czterech SA. Wynik nie wyodrębnia przyczynowej korzyści z przyjmowania strat. LS i SA mają też odmienne zasady przechodzenia do kolejnego planu.

## 09 · Wyniki · Co daje 4800 prób zamiast 1200

Dodatkowa seria wykorzystuje tę samą instancję 1000 × 30, plan początkowy i ziarna. W LS zwiększono liczbę iteracji ze 120 do 480, po 10 propozycji. W SA wydłużono schładzanie ze 120 do 480 poziomów po 10 prób. Temperatury na obu końcach pozostają bez zmian.

<!-- figure more -->

|Metoda|Luka 1200|Luka 4800|Zmiana mediany zł|Czas 4800 ms|Lepsze¹|
|---|---|---|---|---|---|
|LS|18,916%|18,359%|87 248|1 461,7|30/30|
|SA500|20,264%|19,752%|80 257|1 588,6|27/30|
|geo|21,016%|20,768%|38 856|1 576,2|19/30|
|linear|21,142%|21,291%|-23 339|1 436,2|14/30|
|reciprocal|20,606%|20,254%|55 251|1 591,1|23/30|

¹ Liczba ziaren, dla których przy większym budżecie otrzymano ściśle wyższy wynik. Czas jest medianą działania solvera. Podane różnice median obliczono przed zaokrągleniem.

### Największy zysk nadal daje DP
Przy 4800 próbach LS osiąga medianę około 12 805 807 zł, a SA 500 około 12 587 295 zł. Luka SA spada o około 0,51 p.p., pozostając na poziomie 19,75%. Wariant liniowy uzyskuje gorszą medianę.

> Przy automatycznym chłodzeniu większa liczba kroków zmienia temperaturę także w pierwszych 1200 próbach. Rekord w jednym przebiegu nie maleje, ale zmieniony harmonogram chłodzenia może prowadzić do słabszej trajektorii.

## 10 · Wyniki · Jak wygląda optymalny miesiąc

<!-- figure network -->

Rozmieszczenie według współrzędnych geograficznych, z osobną skalą dla obu osi. Pokazano tylko połączenia użyte przez DP. Grubość linii rośnie wraz z częstotliwością. Kierunki powrotne mogą się nakładać. Kody opisują wybrane porty.

|Lot|Odcinek|Slot wylotu|Slot przylotu|Zysk w zł|
|---|---|---|---|---|
|1|EPWA → EYPA|3|6|-3 514,02|
|2|EYPA → EEKE|14|16|-1 042,54|
|3|EEKE → LOWW|24|31|107 084,22|
|4|LOWW → EIDW|39|49|150 865,74|
|5|EIDW → LFPO|57|62|58 284,86|
|6|LFPO → EIDW|70|75|89 299,60|

### Dlaczego dwa pierwsze loty są stratne
EPWA → EYPA oraz EYPA → EEKE razem kosztują 4556,56 zł netto w wyniku operacyjnym tych dwóch odcinków. Drugi lot kończy się w slocie 16. Po ośmiu slotach obsługi maszyna jest gotowa do wylotu z EEKE w slocie 24, czyli o 06:00. Lot do LOWW daje wtedy 107 084,22 zł. DP porównuje całe kontynuacje od danego stanu. Konstruktor profit_time pomija kandydatów o niedodatnim zysku pojedynczego lotu.

W całym planie są 3 stratne loty, 14 odwiedzonych portów i 22 różne kierunki. LGRD → LGKO występuje 28 razy, a EGLL → LGRD 27 razy. Ostatni odcinek LEBL → EPWA kończy się w slocie 2879, kwadrans przed końcem miesiąca.

> Zysk ujemny pojedynczego lotu w rozwiązaniu DP i przyjęcie gorszego harmonogramu w SA to różne zjawiska. Jedno dotyczy odcinka, drugie wartości całego planu po ruchu.

## 11 · Wyniki · Czas obliczeń i weryfikacja

Pomiary wykonano pod Windows, z Pythonem 3.14.11 i NumPy 2.5.5. Część serii pracowała równolegle. Czasy mają charakter orientacyjny i mogą zależeć od obciążenia komputera. Każdy wiersz podaje czas budowy i DP z jednego przebiegu oraz medianę z 30 uruchomień LS i SA 500 przy starcie profit_time.

|Porty × dni|Budowa ms|DP ms|Start ms|LS ms|SA 500 ms|
|---|---|---|---|---|---|
|100x1|35,5|6,8|5,0|12,3|12,9|
|100x7|31,3|34,5|2,8|37,9|41,8|
|100x30|53,6|182,5|10,2|128,2|140,6|
|200x1|109,5|17,6|1,4|19,0|19,7|
|200x7|120,9|114,2|6,6|46,4|49,0|
|200x30|125,1|506,2|21,3|140,0|156,2|
|500x1|731,8|142,8|10,8|48,0|49,2|
|500x7|845,5|1 136,1|24,0|94,9|94,4|
|500x30|851,2|4 658,2|58,4|191,9|202,5|
|1000x1|3 369,8|577,7|17,3|119,7|123,3|
|1000x7|3 834,1|4 852,4|73,9|311,3|269,6|
|1000x30|3 530,5|19 419,9|157,0|324,5|432,3|

### Jak sprawdziłem zgodność
Na 100 × 1 porównałem 9900 kierunków i wszystkie 950 400 wartości rynku bezpośrednio z loaderem mastera. Zgodne były cztery kompletne ślady dla ziarna 30 oraz 150 wyników ze wcześniejszego badania przy pustym starcie. Z oryginalnym solve_exact porównałem wartość i plan dla 3 × 1, 5 × 7, 10 × 30, 100 × 1, 100 × 7, 200 × 1 oraz 100 × 30. Dla ostatnich trzech użyto wspólnej oszczędnej reprezentacji rynku.

Dla 1000 × 30 osobna pętla skalarna sprawdziła wszystkie 7 992 000 par kierunku i mnożnika zysku. Dla każdego planu sprawdzono poprawność lotów, zysk i granicę DP. Na trzech małych instancjach przyspieszony profit_time zwrócił ten sam plan co oryginalny konstruktor.

> Dla 1000 × 30 czas 19,42 s dotyczy wektorowego DP. Pełny solver referencyjny z mastera nie był uruchamiany na tym największym przypadku. Budowę danych i startu mierzono osobno.

## 12 · Wyniki · Jak odtworzyć eksperyment

Do odczytu wyników i testów projektu wystarczą pliki z archiwum i zależności mastera. Obliczenie dużych macierzy dodatkowo wykorzystuje NumPy. Opcja --with dołącza je do polecenia bez modyfikowania pyproject.toml i uv.lock. Przy pierwszym uruchomieniu uv może pobrać pakiety. Do badania nie jest potrzebny dostęp do OpenSky.

```
uv sync --frozen
uv run --frozen --with numpy==2.5.5 python -m research.dense_bench
uv run --frozen --with numpy==2.5.5 python -m research.check_dense
uv run --frozen python -m pytest -q
```

Wyniki nowego uruchomienia trafiają do results/dense. Krótszy test można wybrać przez --sizes 100 200 --days 1 7. Pojedynczy przebieg całego zestawu może trwać kilka minut. Dodatkową serię największego przypadku uruchamia także --extra-only.

|Gdzie zajrzeć|Zawartość|
|---|---|
|research/dense_snapshot.py|Odczyt archiwalnej bazy i odtworzenie liczb naziemnych. Weryfikacja wymaga historii Git.|
|research/dense_model.py|Budowa grafu, tablica zysku, kontrola wartości, start i wektorowe DP.|
|research/dense_bench.py|Pętle metod i ziaren, pomiary czasu, weryfikacja startu, zysków i agregacja.|
|research/check_dense.py|Porównania z kodem bazowym i sprawdzenie wszystkich wartości dużej macierzy.|
|research/dense/|airports.csv to wejście. info.csv i run.json opisują warunki. raw.csv zawiera 2400 prób, summary.csv ich podsumowania, a pairs.csv porównania z LS.|
|plans.csv, extra/, checks.csv|Plany DP, starty i przykładowe harmonogramy dla pierwszego ziarna, 150 dodatkowych wyników oraz 18 sprawdzeń zgodności.|
|tests/test_dense_results.py|Dziewięć testów danych i planów. Łącznie 147 zaliczonych testów projektu.|

> Zakres wniosków ograniczają pojedyncza minuta aktywności, zagnieżdżone zbiory portów, wzory rynku i brak wymogu odwiedzania wszystkich lotnisk. Mierzone zyski to wyniki modelu BO2.
