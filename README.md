# Samoloty – Największy Zysk

Projekt realizowany w ramach przedmiotu **Badania Operacyjne 2 (BO2)** na kierunku Automatyka i Robotyka (Semestr 5). Celem programu jest wyznaczanie optymalnych tras lotniczych generujących największy zysk.

## 📁 Struktura projektu (do updatu)

```text
Samoloty_Najw_Zysk/
├── src/
│   ├── dane/
│   │   ├── lotniska.csv       # Baza wszystkich dostępnych lotnisk (pobrane dane)
│   │   └── sciezka.py         # Przykładowa definicja trasy/ścieżki (wersja testowa)
│   ├── gui/
│   │   └── main_window.py     # Interfejs graficzny aplikacji (GUI)
│   └── samoloty_najw_zysk/
│       ├── __init__.py        # Główny punkt startowy programu (main)
│       ├── models.py          # Definicje klas i struktur danych
│       ├── validation.py
│       └── calculations.py    # Funkcje obliczające parametry lotów
├── pyproject.toml             # Konfiguracja projektu i lista zależności
└── uv.lock                    # Plik blokady wersji pakietów
```

### Opis katalogów w `src/`: (do updatu)

* **`dane/`** – przechowuje zbiory danych wejściowych oraz testowe struktury tras. Plik `lotniska.csv` zawiera pełną listę dostępnych lotnisk, natomiast `sciezka.py` służy obecnie jako przykładowa implementacja ścieżki do testów.
* **`gui/`** – moduł odpowiedzialny za warstwę wizualną oraz interfejs użytkownika (okna aplikacji, wizualizacja tras).
* **`samoloty_najw_zysk/`** – główny pakiet aplikacji zawierający skrypt startowy (`__init__.py`), który spina logikę obliczeniową z interfejsem.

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

3. **Utworzenie .csv:**
     ```bash
     uv run src/sql/queries.py
     ```

4. **Uruchomienie gui:**
   ```bash
   uv run src/samoloty_najw_zysk/__init__.py
   ```
