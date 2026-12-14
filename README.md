# Samoloty – Największy Zysk

Projekt realizowany w ramach przedmiotu **Badania Operacyjne 2 (BO2)** na kierunku Automatyka i Robotyka (Semestr 5). Celem programu jest wyznaczanie optymalnych tras lotniczych generujących największy zysk.

## 📁 Struktura projektu

```text
Samoloty_Najw_Zysk/
├── src/
│   ├── dane/
│   │   ├── lotniska.csv       # Surowe dane unikatowych lotnisk wybranych losowo
│   │   └── sciezka.py         # Przykładowa definicja trasy/ścieżki (wersja testowa)
│   ├── gui/
│   │   └── main_window.py     # Interfejs graficzny aplikacji (GUI)
│   └── samoloty_najw_zysk/
│       ├── __init__.py        # Główny punkt startowy programu (main)
│       ├── models.py          # Modele lotnisk, tras i harmonogramu
│       ├── data_loader.py     # CSV i dane OpenSky REST
│       ├── calculations.py    # Ekonomia i popyt
│       ├── validation.py      # Walidacja tras i harmonogramów
│       ├── initial.py         # Konstrukcje rozwiązań początkowych
│       ├── moves.py           # Ruchy lokalne i naprawa harmonogramu
│       ├── search.py          # Przeszukiwanie lokalne
│       ├── exact.py           # Solver referencyjny DP
│       └── cli.py             # Uruchamianie obliczeń z terminala
├── pyproject.toml             # Konfiguracja projektu i lista zależności
└── uv.lock                    # Plik blokady wersji pakietów
```

### Opis katalogów w `src/`:

* **`dane/`** – przechowuje surowe dane wejściowe oraz testowe struktury tras. Plik `lotniska.csv` zawiera unikatowe lotniska wybrane losowo i posortowane alfabetycznie; jest przeznaczony do dalszego przetwarzania w `src/samoloty_najw_zysk/`. Plik `sciezka.py` służy obecnie jako przykładowa implementacja ścieżki do testów.
* **`gui/`** – moduł odpowiedzialny za warstwę wizualną oraz interfejs użytkownika (okna aplikacji, wizualizacja tras).
* **`samoloty_najw_zysk/`** – pakiet logiki modelu, optymalizacji oraz CLI; `__init__.py` uruchamia GUI.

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
