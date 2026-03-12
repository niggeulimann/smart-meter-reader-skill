"""
SQLite-Datenbankzugriff für Stromzähler-Messwerte.
Thread-safe durch check_same_thread=False und Verwendung von Kontextmanagern.
"""

import sqlite3
import os
from datetime import datetime, timedelta
from typing import Optional
from contextlib import contextmanager

import config


def init_db():
    """Erstellt die Datenbank und Tabellen falls sie nicht existieren."""
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)

    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                obis_code TEXT NOT NULL,
                value REAL NOT NULL,
                unit TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_readings_ts
                ON readings(timestamp);

            CREATE INDEX IF NOT EXISTS idx_readings_obis
                ON readings(obis_code, timestamp);
        """)


@contextmanager
def get_connection():
    """Kontextmanager für DB-Verbindungen."""
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def insert_reading(obis_code: str, value: float, unit: str = None,
                   timestamp: str = None):
    """Fügt einen neuen Messwert in die Datenbank ein."""
    if timestamp is None:
        timestamp = datetime.now().isoformat()

    with get_connection() as conn:
        conn.execute(
            "INSERT INTO readings (timestamp, obis_code, value, unit) "
            "VALUES (?, ?, ?, ?)",
            (timestamp, obis_code, value, unit)
        )


def get_current_values() -> list[dict]:
    """Gibt den jeweils letzten Messwert pro OBIS-Code zurück."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT r.obis_code, r.value, r.unit, r.timestamp
            FROM readings r
            INNER JOIN (
                SELECT obis_code, MAX(timestamp) as max_ts
                FROM readings
                GROUP BY obis_code
            ) latest ON r.obis_code = latest.obis_code
                    AND r.timestamp = latest.max_ts
        """).fetchall()

    return [dict(row) for row in rows]


def get_history(obis_code: str, from_ts: Optional[str] = None,
                to_ts: Optional[str] = None,
                limit: int = 1000) -> list[dict]:
    """Gibt eine Zeitreihe für einen bestimmten OBIS-Code zurück."""
    if from_ts is None:
        from_ts = (datetime.now() - timedelta(hours=24)).isoformat()
    if to_ts is None:
        to_ts = datetime.now().isoformat()

    with get_connection() as conn:
        rows = conn.execute(
            "SELECT timestamp, value, unit FROM readings "
            "WHERE obis_code = ? AND timestamp >= ? AND timestamp <= ? "
            "ORDER BY timestamp ASC LIMIT ?",
            (obis_code, from_ts, to_ts, limit)
        ).fetchall()

    return [dict(row) for row in rows]


def get_stats(obis_code: str, period: str = "day") -> dict:
    """
    Gibt Statistiken für einen OBIS-Code zurück.
    Für Zählerstände (1.8.0 etc.): Differenz zwischen erstem und letztem Wert.
    Für Momentanwerte (16.7.0): Durchschnitt, Min, Max.
    """
    now = datetime.now()

    if period == "day":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now
    elif period == "yesterday":
        start = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "7days":
        start = (now - timedelta(days=7)).replace(hour=0, minute=0, second=0, microsecond=0)
        end = now
    elif period == "week":
        start = now - timedelta(days=now.weekday())
        start = start.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now
    elif period == "month":
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = now
    else:
        start = now - timedelta(hours=24)
        end = now

    start_ts = start.isoformat()
    end_ts = end.isoformat()

    with get_connection() as conn:
        # Für Zählerstände: Verbrauch = letzter - erster Wert
        first_row = conn.execute(
            "SELECT value FROM readings "
            "WHERE obis_code = ? AND timestamp >= ? "
            "ORDER BY timestamp ASC LIMIT 1",
            (obis_code, start_ts)
        ).fetchone()

        last_row = conn.execute(
            "SELECT value FROM readings "
            "WHERE obis_code = ? AND timestamp <= ? "
            "ORDER BY timestamp DESC LIMIT 1",
            (obis_code, end_ts)
        ).fetchone()

        # Statistiken
        stats_row = conn.execute(
            "SELECT AVG(value) as avg_val, MIN(value) as min_val, "
            "MAX(value) as max_val, COUNT(*) as count "
            "FROM readings "
            "WHERE obis_code = ? AND timestamp >= ? AND timestamp <= ?",
            (obis_code, start_ts, end_ts)
        ).fetchone()

    result = {
        "obis_code": obis_code,
        "period": period,
        "from": start_ts,
        "to": end_ts,
        "count": stats_row["count"] if stats_row else 0,
    }

    if first_row and last_row:
        result["first_value"] = first_row["value"]
        result["last_value"] = last_row["value"]
        result["consumption"] = last_row["value"] - first_row["value"]

    if stats_row and stats_row["count"] > 0:
        result["avg"] = round(stats_row["avg_val"], 2)
        result["min"] = stats_row["min_val"]
        result["max"] = stats_row["max_val"]

    return result
