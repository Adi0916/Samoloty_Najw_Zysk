# FlightOps BO2 v0.5

Aplikacja desktopowa i CLI do optymalizacji 30-dniowego harmonogramu jednego samolotu. Projekt na przedmiot Badania Operacyjne 2 na AGH.

## Aplikacja desktopowa

Wymagany jest Python 3.10 lub nowszy. Zalecana wersja to 3.12.

```bash
uv sync --extra gui
uv run samoloty-najw-zysk
```

Zamiast uv można użyć `python -m pip install ".[gui]"` i uruchomić `samoloty-najw-zysk` w tym samym środowisku.

1. Wprowadź bazę ICAO i od 2 do 30 lotnisk, w tym bazę.
2. Wprowadź dane klienta OAuth2 [OpenSky](https://opensky-network.org/) w GUI lub ustaw zmienne `OPENSKY_CLIENT_ID` i `OPENSKY_CLIENT_SECRET`.
3. Kliknij **Pobierz historię + wygeneruj model**. Program pobierze globalne okno z poprzedniego dnia od 08:00 do 10:00 UTC lub użyje danych z lokalnego cache.
4. Wybierz metodę i kliknij **Optymalizuj**. Wynik pojawi się w tabeli i na mapie. Gdy mapa internetowa jest niedostępna, aplikacja pokazuje schemat tras. Harmonogram można zapisać jako plik CSV.

Zapisany model można wczytać przez **Wczytaj ostatni kompletny model**. Przycisk **Otwórz folder modelu** przyjmuje folder zapisanego modelu z plikiem `parametry_ogolne.csv`. Dane OAuth2 pozostają w pamięci procesu.

## CLI

```bash
uv sync
uv run flightops-cli prepare --hub EPWA --airports EPWA EPKK EDDF EHAM
uv run flightops-cli solve --method all --out results
```

`prepare` odczytuje dane OAuth2 ze zmiennych środowiskowych. `solve` używa ostatniego kompletnego modelu lub modelu z folderu podanego przez `--data`. Dostępne metody to `profit_time` (konstrukcja zysk/czas), `heuristic` (heurystyka wielostartowa) i `exact` (programowanie dynamiczne).

## Dane

Historia OpenSky wyznacza kierunki lotów i ich zaobserwowaną częstotliwość. Częstotliwość dobowa jest ekstrapolacją z dwugodzinnej próbki. Ceny i popyt wynikają z modelu projektowego. Cache oraz zapisane modele znajdują się domyślnie w `~/.flightops`. Katalog można wskazać przez `FLIGHTOPS_HOME`.
