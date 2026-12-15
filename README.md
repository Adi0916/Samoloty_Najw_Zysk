# Samoloty – Największy Zysk

Projekt realizowany w ramach przedmiotu **Badania Operacyjne 2 (BO2)** na kierunku Automatyka i Robotyka (Semestr 5). Celem programu jest wyznaczanie optymalnych tras lotniczych generujących największy zysk.

Problem: jeden samolot startuje z bazy (domyślnie `EPWA`), wykonuje loty między lotniskami w horyzoncie 30 dni (2880 slotów po 15 min) i musi skończyć harmonogram w bazie. Maksymalizowany jest zysk operacyjny (przychód z biletów minus koszty zmienne lotów). Rozwiązujemy go dwiema metodami:

* **DP** (`exact.py`) – dokładny solver programowania dynamicznego (służy też jako wyrocznia w testach),
* **heurystyka** (`search.py`) – lokalne przeszukiwanie z wieloma startami (`empty`, `farthest`, `profit_cost`, `profit_time`) i czterema operatorami sąsiedztwa (`shift`, `loop`, `detour`, `remove`).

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
│       ├── exact.py           # Solver referencyjny DP
│       └── cli.py             # Uruchamianie obliczeń z terminala
├── tests/
│   ├── conftest.py                  # Dodaje src/ do sys.path
│   ├── helpers.py                   # make_problem(): Problem z tymczasowego CSV i zamrożonych stanów
│   ├── test_optimization.py         # Testy integracyjne (CSV -> problem -> DP -> CSV, mock API)
│   ├── test_unit_calculations.py    # Weryfikacja "ręczna": geometria, koszty, popyt, zysk, walidacja
│   ├── test_exact_vs_bruteforce.py  # (planowany) DP kontra brute force, instancje o znanym optimum
│   ├── test_invariants.py           # (planowany) niezmienniki: poprawność wyników, zysk heurystyki ≤ DP
│   ├── test_edge_cases.py           # (planowany) przypadki skrajne i błędne dane
│   └── test_nonfunctional.py        # (planowany) czas i pamięć w funkcji N i H
├── experiments/                     # (planowany) eksperymenty obliczeniowe do sprawozdania
│   ├── instances/                   # Pliki instancji testowych (CSV + stany + parametry)
│   ├── generate_instances.py        # Generator instancji z seedem
│   ├── run_experiments.py           # Runner: jeden wiersz = jedno uruchomienie
│   ├── analyze.py                   # Tabele zbiorcze i wykresy
│   └── results/                     # raw/, tables/, plots/
├── pyproject.toml             # Konfiguracja projektu i lista zależności
└── uv.lock                    # Plik blokady wersji pakietów
```

### Opis katalogów:

* **`src/dane/`** – przechowuje surowe dane wejściowe oraz testowe struktury tras. Plik `lotniska.csv` zawiera unikatowe lotniska wybrane losowo i posortowane alfabetycznie; jest przeznaczony do dalszego przetwarzania w `src/samoloty_najw_zysk/`. Plik `sciezka.py` służy obecnie jako przykładowa implementacja ścieżki do testów.
* **`src/sql/`** – pobieranie danych z OpenSky do bazy SQLite oraz eksport lotnisk do CSV.
* **`src/gui/`** – moduł odpowiedzialny za warstwę wizualną oraz interfejs użytkownika (okna aplikacji, wizualizacja tras).
* **`src/samoloty_najw_zysk/`** – pakiet logiki modelu, optymalizacji oraz CLI; `__init__.py` uruchamia GUI.
* **`tests/`** – testy automatyczne (poprawność implementacji, przypadki skrajne, złożoność).
* **`experiments/`** – instancje testowe, skrypty eksperymentów i ich wyniki (materiał do rozdziału „Testy” sprawozdania).

## 🛠️ Wymagania

* **Python** (wersja zgodna z `.python-version`, zostanie automatycznie pobrana)
* [**uv**](https://docs.astral.sh/uv/) – szybki menedżer pakietów i środowisk wirtualnych dla Pythona.


## 🚀 Uruchomienie projektu

Wszystkie poniższe polecenia należy wykonywać w **głównym katalogu repozytorium** (`Samoloty_Najw_Zysk/`) – działa to identycznie na systemach **Windows, Linux oraz macOS**:

1. **Pobranie zależności i utworzenie środowiska wirtualnego:**
   ```bash
   uv sync
   ```
   *(Komenda automatycznie pobierze odpowiednią wersję Pythona oraz zainstaluje wszystkie wymagane biblioteki w izolowanym środowisku `.venv`).*

2. **Pobranie danych:**
   ```bash
   uv run src/sql/scheduler.py
   ```

3. **Utworzenie CSV z surowymi danymi lotnisk:**
     ```bash
     uv run src/sql/queries.py
     ```
   *(Polecenie tworzy tylko `src/dane/lotniska.csv`; nie generuje tras, slotów, popytu ani zysków.)*

4. **Wyznaczenie harmonogramu lotów:**
   ```bash
   uv run python -m samoloty_najw_zysk.cli --method all
   ```
   *(Optymalizator wczytuje lotniska z `src/dane/lotniska.csv` i anonimowo pobiera bieżące stany z OpenSky REST API. Dopuszczalne kierunki tworzy ze wszystkich par w zasięgu 6150 km. Samoloty na ziemi w promieniu 10 km od lotnisk zwiększają bazowy popyt (do limitu modelu); dane API są bieżącą aktywnością, nie historią tras. Dostępne metody: `dp`, `heuristic` i `all`. Podsumowania i loty zapisuje do `src/dane/wynik_harmonogramu.csv` (kwoty w PLN, sloty oraz opis czasu).)*

5. **Uruchomienie GUI:**
   ```bash
   uv run src/samoloty_najw_zysk/__init__.py
   ```

## 🧪 Testy

Jednorazowo dodaj `pytest` jako zależność developerską (zapisze się w `pyproject.toml` i `uv.lock`):

```bash
uv add --dev pytest
```

Uruchamianie:

```bash
uv run pytest                                     # wszystkie testy
uv run pytest tests/test_unit_calculations.py -v  # jeden plik, szczegółowo
```

**Zakres testów:**

| Plik | Co sprawdza |
|---|---|
| `test_optimization.py` | Przepływ end-to-end na 3 lotniskach: CSV → problem → solver DP → zapis wyników; mock REST API OpenSky. |
| `test_unit_calculations.py` | „Ręczna symulacja” na 2 lotniskach na równiku: dystans (haversine, antypody, ±180°), czas lotu w slotach, koszt, popyt, cena biletu, zysk, limit pojemności i bonusu aktywności, ręcznie ułożony cykl A→B→A, harmonogramy niepoprawne odrzucane przez walidator. |

