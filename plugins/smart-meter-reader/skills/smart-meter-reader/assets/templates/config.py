"""
Konfiguration für den Stromzähler-Ausleseservice (D0-Protokoll).
Elster AS1440 mit Hichi IR-Lesekopf (HB0015).
"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# --- Serielle Schnittstelle ---
# D0-Protokoll: 300 Baud, 7 Datenbits, Even Parity, 1 Stoppbit
SERIAL_PORT = os.environ.get("SZ_SERIAL_PORT", "/dev/ttyUSB0")
SERIAL_TIMEOUT = 5  # Sekunden pro ser.read()-Aufruf

# --- Leseintervall ---
# Zeit (Sekunden) zwischen zwei Lesezyklen NACH Abschluss einer Lesung.
# Die Lesung selbst dauert ~80s (2300 Bytes bei 300 Baud),
# d.h. bei 120s Intervall wird ca. alle 3–4 Minuten ein neuer Wert geschrieben.
READ_INTERVAL = 120

# --- Datenbank ---
DB_PATH = os.environ.get(
    "SZ_DB_PATH",
    os.path.join(BASE_DIR, "data", "meter.db")
)

# --- OBIS-Codes ---
# Kurzform nach dem Doppelpunkt (ohne Tariff-Suffix).
# Format: {code: (Beschreibung, Einheit, ist_Zählerstand)}
#
# Der Zähler sendet manche Codes mit Tariff-Suffix (*83, *82 etc.)
# für historische Abrechnungszeiträume und manche ohne (= aktueller Stand).
# Der Reader strippt das Suffix und bevorzugt Plain-Codes.
OBIS_CODES = {
    # Bezug (Import aus dem Netz)
    "1.8.0":  ("Bezug gesamt",          "kWh", True),
    "1.8.1":  ("Bezug Tarif 1",         "kWh", True),
    "1.8.2":  ("Bezug Tarif 2",         "kWh", True),
    # Einspeisung (Export ins Netz / Solar)
    "2.8.0":  ("Einspeisung gesamt",    "kWh", True),
    "2.8.1":  ("Einspeisung Tarif 1",   "kWh", True),
    "2.8.2":  ("Einspeisung Tarif 2",   "kWh", True),
    # Momentanleistung
    "1.7.0":  ("Aktueller Bezug",       "kW",  False),
    "2.7.0":  ("Aktuelle Einspeisung",  "kW",  False),
    "16.7.0": ("Saldierte Leistung",    "kW",  False),
}

# --- API ---
API_HOST = "0.0.0.0"
API_PORT = int(os.environ.get("SZ_API_PORT", "8080"))

# --- Logging ---
LOG_LEVEL = os.environ.get("SZ_LOG_LEVEL", "INFO")
LOG_FILE = os.environ.get(
    "SZ_LOG_FILE",
    os.path.join(BASE_DIR, "data", "stromzaehler.log")
)
