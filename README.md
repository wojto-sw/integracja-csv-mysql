# Integracja jednokierunkowa: CSV → MySQL

## Opis działania

Skrypt `import_danych.py` przenosi dane o produktach z pliku CSV (system źródłowy)
do relacyjnej bazy danych MySQL (system docelowy). Transfer odbywa się w jedną stronę.

Przebieg importu:
1. Wczytanie ustawień z pliku `config.ini` (dane do bazy i ścieżka do pliku CSV).
2. Odczyt pliku CSV i sprawdzenie każdego wiersza: czy `id` i `ilosc` są liczbami całkowitymi,
   czy `cena` jest liczbą, czy nazwa nie jest pusta i czy wartości nie są ujemne.
   Błędne wiersze są pomijane i zapisywane w logu jako ostrzeżenie.
3. Połączenie z bazą, utworzenie tabeli `produkty` (jeśli nie istnieje)
   i zapis poprawnych rekordów. Rekord o istniejącym `id` jest aktualizowany,
   więc skrypt można uruchamiać wiele razy bez duplikatów.
4. Przy błędzie bazy zmiany są wycofywane (rollback).

Wszystkie zdarzenia są wypisywane na ekran i zapisywane w pliku `import.log`.

## Obsługa wyjątków

| Sytuacja | Zachowanie |
|---|---|
| Brak pliku `config.ini` lub pliku CSV | komunikat błędu, koniec programu |
| Brak wymaganych kolumn w CSV | komunikat o niepoprawnym formacie |
| Błędna wartość w wierszu (np. tekst zamiast liczby) | wiersz pominięty, ostrzeżenie w logu |
| Brak połączenia z bazą / błąd SQL | komunikat błędu, wycofanie zmian |

## Format pliku CSV

Separator: średnik `;`, kodowanie UTF-8, przecinek lub kropka w cenie.

```
id;nazwa;cena;ilosc
1;Klawiatura;89,99;15
```

Przykładowy plik `produkty.csv` zawiera celowo dwa błędne wiersze (pusta nazwa
i cena `abc`), żeby pokazać obsługę błędów.

## Struktura tabeli

| Kolumna | Typ |
|---|---|
| id | INT, klucz główny |
| nazwa | VARCHAR(100) |
| cena | DECIMAL(10,2) |
| ilosc | INT |
| data_importu | TIMESTAMP, ustawiana automatycznie |

## Uruchomienie

1. Zainstaluj Pythona 3 i uruchom MySQL (np. z XAMPP).
2. Utwórz bazę danych:
   ```sql
   CREATE DATABASE integracja;
   ```
3. Zainstaluj bibliotekę:
   ```
   pip install -r requirements.txt
   ```
4. W razie potrzeby popraw dane logowania w `config.ini`.
5. Uruchom import:
   ```
   python import_danych.py
   ```
   lub cyklicznie, np. co 60 sekund:
   ```
   python import_danych.py --interwal 60
   ```

## Pliki

- `import_danych.py` – skrypt importujący
- `config.ini` – konfiguracja bazy i pliku źródłowego
- `produkty.csv` – przykładowe dane źródłowe
- `requirements.txt` – wymagane biblioteki
