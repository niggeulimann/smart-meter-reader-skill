#!/usr/bin/env python3
"""
FastAPI REST-API für den Stromzähler.
Startet den D0-Reader als Background-Thread und liefert Daten per REST.
"""

import os
import threading
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
import uvicorn

import config
import database
import reader

logger = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startet den D0-Reader beim API-Start."""
    database.init_db()
    thread = threading.Thread(target=reader.run, daemon=True, name="d0-reader")
    thread.start()
    logger.info("D0-Reader gestartet, API bereit auf Port %d", config.API_PORT)
    yield
    logger.info("API wird beendet")


app = FastAPI(
    title="Stromzähler API",
    description="REST-API für Elster AS1440 Stromzähler",
    version="2.0.0",
    lifespan=lifespan,
)

# --- Statische Dateien ---
static_dir = os.path.join(config.BASE_DIR, "static")
if os.path.isdir(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


def enrich_value(obis_code: str, value: float, unit: str, timestamp: str) -> dict:
    """Ergänzt einen OBIS-Wert mit Beschreibung und Metadaten aus der Config."""
    meta = config.OBIS_CODES.get(obis_code)
    description = meta[0] if meta else obis_code   # Fallback: Code selbst
    is_counter = meta[2] if meta and len(meta) > 2 else False
    return {
        "obis_code": obis_code,
        "description": description,
        "value": value,
        "unit": unit,
        "is_counter": is_counter,
        "timestamp": timestamp,
    }


@app.get("/")
async def index():
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return JSONResponse({"message": "API läuft. Frontend nicht gefunden."})


@app.get("/api/current")
async def get_current():
    """
    Aktuelle Messwerte.
    Quelle: Reader-RAM (live) wenn verfügbar, sonst Datenbank.
    Nur Codes aus config.OBIS_CODES werden zurückgegeben.
    """
    if reader.current_values:
        result = [
            enrich_value(code, val, unit, ts)
            for code, (val, unit, ts) in reader.current_values.items()
            if code in config.OBIS_CODES   # Nur bekannte Codes
        ]
        return {"values": result, "source": "live",
                "read_interval": config.READ_INTERVAL}

    # Fallback: DB — ebenfalls nur bekannte Codes, mit Beschreibung
    db_values = database.get_current_values()
    result = [
        enrich_value(row["obis_code"], row["value"], row["unit"], row["timestamp"])
        for row in db_values
        if row["obis_code"] in config.OBIS_CODES
    ]
    return {"values": result, "source": "database",
            "read_interval": config.READ_INTERVAL}


@app.get("/api/history")
async def get_history(
    obis: str = Query("2.7.0", description="OBIS-Code"),
    from_ts: str = Query(None, alias="from"),
    to_ts: str = Query(None, alias="to"),
    limit: int = Query(2000, description="Max. Datenpunkte"),
):
    data = database.get_history(obis, from_ts, to_ts, limit)
    return {"obis_code": obis, "count": len(data), "data": data}


@app.get("/api/stats")
async def get_stats(
    obis: str = Query("2.8.0", description="OBIS-Code"),
    period: str = Query("day", description="day, week, month"),
):
    return database.get_stats(obis, period)


@app.get("/api/health")
async def health():
    has_values = bool(reader.current_values)
    return {
        "status": "ok",
        "serial_connected": has_values,
        "db_path": config.DB_PATH,
        "read_interval": config.READ_INTERVAL,
        "known_codes": list(reader.current_values.keys()) if has_values else [],
    }


if __name__ == "__main__":
    uvicorn.run(
        "api:app",
        host=config.API_HOST,
        port=config.API_PORT,
        log_level=config.LOG_LEVEL.lower(),
    )
