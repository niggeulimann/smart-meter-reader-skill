#!/usr/bin/env python3
"""
D0-Reader für den Elster AS1440 Stromzähler (IEC 62056-21 Protokoll).

Protokollablauf:
  1. Wakeup-Telegramm senden: /?!\r\n (300 Baud, 7E1)
  2. Identifikationszeile lesen: /ELS5\@V9.36 \r\n
  3. ACK senden: \x06000\r\n (= 300 Baud beibehalten, Readout-Modus)
  4. Datenblock empfangen (OBIS-Werte), endet mit !\r\n\x03 + BCC
  5. Daten parsen und in SQLite-DB schreiben

Ohne ACK antwortet der Zähler nur bei jedem zweiten Anlauf.
"""

import sys
import re
import time
import signal
import logging
from datetime import datetime

import serial

import config
import database

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(config.LOG_FILE, encoding="utf-8"),
    ]
)
logger = logging.getLogger("reader")

# OBIS-Daten im D0-Format: "1-1:2.8.0*83(0017060.700*kWh)\r\n"
# Gruppen: (1) OBIS-Code inkl. Prefix und opt. Tariff  (2) Wert  (3) Einheit
OBIS_PATTERN = re.compile(
    r'([\d\-]+:[\w\.]+(?:\*\w+)?)\(([^*\)]+)(?:\*([^\)]*))?\)'
)

_running = True
current_values: dict = {}


def signal_handler(signum, frame):
    global _running
    logger.info("Signal %s empfangen, beende...", signum)
    _running = False


signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)


def read_meter() -> dict:
    """
    Kompletter D0-Lesezyklus: Wakeup → Ident → ACK → Daten.
    Gibt geparste OBIS-Werte als dict zurück.
    """
    ser = serial.Serial(
        port=config.SERIAL_PORT,
        baudrate=300,
        bytesize=7,
        parity='E',
        stopbits=1,
        timeout=config.SERIAL_TIMEOUT,
    )
    try:
        # Alten Puffer leeren (Reste vom letzten Zyklus)
        ser.reset_input_buffer()

        # --- Phase 1: Wakeup-Telegramm ---
        ser.write(b'/?!\r\n')
        logger.debug("Wakeup gesendet")

        # --- Phase 2: Identifikationszeile lesen ---
        # Zähler antwortet z.B. mit "/ELS5\@V9.36 \r\n" (~20 Bytes bei 300 Baud ≈ 0.7s)
        ident = ser.readline()  # Liest bis \n oder Timeout
        logger.debug("Identifikation: %r", ident)

        if not ident or b'/' not in ident:
            logger.warning("Keine gültige Identifikation: %r", ident)
            return {}

        # --- Phase 3: ACK senden (IEC 62056-21) ---
        # Format: \x06 + Baudrate('0'=300) + Modus('0'=Readout) + Reserved('0') + \r\n
        time.sleep(0.2)
        ser.write(b'\x06000\r\n')
        logger.debug("ACK gesendet (300 Baud, Readout-Modus)")

        # --- Phase 4: Datenblock empfangen ---
        # Bei 300 Baud und ~2300 Bytes dauert die Übertragung ca. 77 Sekunden.
        # Jeder ser.read(500) wartet max. SERIAL_TIMEOUT (5s) auf neue Daten.
        all_data = b''
        for i in range(60):
            chunk = ser.read(500)
            if not chunk:
                logger.debug("Chunk %d: Timeout nach %d Bytes gesamt", i + 1, len(all_data))
                break
            all_data += chunk
            if b'!\r\n' in chunk:
                logger.debug("Ende-Zeichen nach %d Bytes", len(all_data))
                break

        if len(all_data) < 100:
            logger.warning("Zu wenig Daten: nur %d Bytes empfangen", len(all_data))
            return {}

        logger.info("Datenblock empfangen: %d Bytes", len(all_data))
        return parse_d0(all_data.decode('ascii', errors='replace'))

    except serial.SerialException as e:
        logger.error("Serieller Fehler: %s", e)
        return {}
    finally:
        ser.close()


def parse_d0(data: str) -> dict:
    """
    Parst D0-OBIS-Daten.

    Der Elster AS1440 sendet OBIS-Codes in zwei Varianten:
      - Mit Tariff-Suffix: 1-1:2.8.0*83(0017060.700*kWh)  → Abrechnungszeitraum
      - Plain (ohne):      1-1:2.8.0(0018342.225*kWh)      → aktueller Zählerstand

    Strategie: Plain-Codes haben Vorrang (= aktuelle Werte).
    Tariff-Codes dienen als Fallback, falls kein Plain-Code existiert.
    """
    values_plain = {}
    values_tariff = {}

    for match in OBIS_PATTERN.finditer(data):
        obis_full = match.group(1)    # "1-1:2.8.0" oder "1-1:2.8.0*83"
        raw_value = match.group(2)    # "0017060.700"
        unit = match.group(3) or ""   # "kWh"

        # Kurzcode: "1-1:2.8.0*83" → short_with_tariff="2.8.0*83" → base="2.8.0"
        short_with_tariff = obis_full.split(':')[-1] if ':' in obis_full else obis_full
        has_tariff = '*' in short_with_tariff
        base_code = short_with_tariff.split('*')[0]

        if base_code not in config.OBIS_CODES:
            continue

        try:
            value = float(raw_value)
        except ValueError:
            logger.warning("Ungültiger Wert für %s: %r", base_code, raw_value)
            continue

        if not has_tariff:
            values_plain[base_code] = (value, unit)
            logger.debug("OBIS plain  %s = %s %s", base_code, value, unit)
        elif base_code not in values_tariff:
            values_tariff[base_code] = (value, unit)
            logger.debug("OBIS tariff %s (%s) = %s %s",
                         base_code, short_with_tariff, value, unit)

    # Plain hat Vorrang, Tariff ist Fallback
    result = {**values_tariff, **values_plain}

    if not result:
        logger.warning("Keine OBIS-Werte gefunden (%d Zeichen Rohdaten)", len(data))
        logger.debug("Erste 300 Zeichen: %r", data[:300])
    else:
        logger.info("Gefunden: %s", {k: v[0] for k, v in result.items()})

    return result


def write_to_db(values: dict):
    global current_values
    timestamp = datetime.now().isoformat()
    for obis_code, (value, unit) in values.items():
        current_values[obis_code] = (value, unit, timestamp)
        try:
            database.insert_reading(obis_code, value, unit, timestamp)
        except Exception as e:
            logger.error("DB-Fehler (%s): %s", obis_code, e)


def run():
    logger.info("=== Stromzähler D0-Reader gestartet ===")
    database.init_db()
    logger.info("DB: %s | Intervall: %ds | Port: %s",
                config.DB_PATH, config.READ_INTERVAL, config.SERIAL_PORT)

    while _running:
        try:
            values = read_meter()
            if values:
                write_to_db(values)
                logger.info("OK: %d Werte geschrieben", len(values))
            else:
                logger.warning("Lesung fehlgeschlagen")
        except Exception as e:
            logger.error("Fehler: %s", e, exc_info=True)

        # Warten (unterbrechbar durch Signal)
        for _ in range(config.READ_INTERVAL):
            if not _running:
                break
            time.sleep(1)

    logger.info("=== Reader beendet ===")


if __name__ == "__main__":
    run()
