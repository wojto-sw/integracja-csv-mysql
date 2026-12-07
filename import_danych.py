"""
Jednokierunkowa integracja danych: plik CSV -> baza MySQL.

Skrypt czyta produkty z pliku CSV, sprawdza poprawność każdego wiersza
i zapisuje poprawne rekordy do tabeli `produkty` w bazie MySQL.

Uruchomienie:
    python import_danych.py                 # jednorazowy import
    python import_danych.py --interwal 60   # import co 60 sekund (cyklicznie)
"""

import argparse
import configparser
import csv
import logging
import sys
import time

import mysql.connector
from mysql.connector import Error as MySQLError

PLIK_KONFIGURACJI = "config.ini"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("import.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)


def wczytaj_konfiguracje(sciezka):
    """Wczytuje ustawienia bazy i ścieżkę pliku źródłowego z config.ini."""
    config = configparser.ConfigParser()
    if not config.read(sciezka, encoding="utf-8"):
        raise FileNotFoundError(f"Nie znaleziono pliku konfiguracyjnego: {sciezka}")
    return config


def sprawdz_wiersz(wiersz, numer):
    """Sprawdza i konwertuje jeden wiersz CSV. Zwraca krotkę lub None, gdy wiersz jest błędny."""
    try:
        id_produktu = int(wiersz["id"])
        nazwa = wiersz["nazwa"].strip()
        cena = float(wiersz["cena"].replace(",", "."))
        ilosc = int(wiersz["ilosc"])

        if not nazwa:
            raise ValueError("pusta nazwa")
        if cena < 0 or ilosc < 0:
            raise ValueError("cena i ilość nie mogą być ujemne")

        return (id_produktu, nazwa, cena, ilosc)
    except (KeyError, ValueError, AttributeError) as e:
        log.warning("Pominięto wiersz %d (%s): %s", numer, e, wiersz)
        return None


def wczytaj_csv(sciezka):
    """Czyta plik CSV i zwraca listę poprawnych rekordów."""
    rekordy = []
    with open(sciezka, newline="", encoding="utf-8") as plik:
        czytnik = csv.DictReader(plik, delimiter=";")
        wymagane = {"id", "nazwa", "cena", "ilosc"}
        if not czytnik.fieldnames or not wymagane.issubset(czytnik.fieldnames):
            raise ValueError(f"Plik CSV musi mieć kolumny: {', '.join(sorted(wymagane))}")

        for numer, wiersz in enumerate(czytnik, start=2):  # wiersz 1 to nagłówek
            rekord = sprawdz_wiersz(wiersz, numer)
            if rekord:
                rekordy.append(rekord)
    log.info("Wczytano %d poprawnych rekordów z pliku %s", len(rekordy), sciezka)
    return rekordy


def zapisz_do_bazy(rekordy, ustawienia_bazy):
    """Zapisuje rekordy do MySQL. Istniejące rekordy (to samo id) są aktualizowane."""
    polaczenie = None
    try:
        polaczenie = mysql.connector.connect(
            host=ustawienia_bazy["host"],
            port=int(ustawienia_bazy.get("port", "3306")),
            user=ustawienia_bazy["user"],
            password=ustawienia_bazy.get("password", ""),
            database=ustawienia_bazy["database"],
        )
        kursor = polaczenie.cursor()

        kursor.execute(
            """
            CREATE TABLE IF NOT EXISTS produkty (
                id INT PRIMARY KEY,
                nazwa VARCHAR(100) NOT NULL,
                cena DECIMAL(10, 2) NOT NULL,
                ilosc INT NOT NULL,
                data_importu TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    ON UPDATE CURRENT_TIMESTAMP
            )
            """
        )

        kursor.executemany(
            """
            INSERT INTO produkty (id, nazwa, cena, ilosc)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                nazwa = VALUES(nazwa),
                cena = VALUES(cena),
                ilosc = VALUES(ilosc)
            """,
            rekordy,
        )
        polaczenie.commit()
        log.info("Zapisano %d rekordów do bazy danych", len(rekordy))
    except MySQLError as e:
        if polaczenie is not None and polaczenie.is_connected():
            polaczenie.rollback()
        log.error("Błąd bazy danych, wycofano zmiany: %s", e)
        raise
    finally:
        if polaczenie is not None and polaczenie.is_connected():
            polaczenie.close()


def uruchom_import(config):
    """Jeden pełny przebieg importu. Zwraca True, gdy się udał."""
    try:
        rekordy = wczytaj_csv(config["zrodlo"]["plik_csv"])
        if not rekordy:
            log.warning("Brak poprawnych danych do zapisania")
            return False
        zapisz_do_bazy(rekordy, config["baza"])
        return True
    except FileNotFoundError as e:
        log.error("Nie znaleziono pliku: %s", e)
    except ValueError as e:
        log.error("Niepoprawny format pliku: %s", e)
    except MySQLError:
        pass  # błąd już zalogowany w zapisz_do_bazy
    except KeyError as e:
        log.error("Brak ustawienia w config.ini: %s", e)
    return False


def main():
    parser = argparse.ArgumentParser(description="Import danych z CSV do MySQL")
    parser.add_argument(
        "--interwal",
        type=int,
        default=0,
        help="co ile sekund powtarzać import (0 = tylko raz)",
    )
    args = parser.parse_args()

    try:
        config = wczytaj_konfiguracje(PLIK_KONFIGURACJI)
    except FileNotFoundError as e:
        log.error(e)
        sys.exit(1)

    if args.interwal <= 0:
        sys.exit(0 if uruchom_import(config) else 1)

    log.info("Tryb cykliczny: import co %d s (Ctrl+C kończy)", args.interwal)
    try:
        while True:
            uruchom_import(config)
            time.sleep(args.interwal)
    except KeyboardInterrupt:
        log.info("Zatrzymano import")


if __name__ == "__main__":
    main()
