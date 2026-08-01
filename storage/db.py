from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Optional

import psycopg
from dotenv import load_dotenv

load_dotenv()

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"


def _dsn() -> str:
    return (
        f"host={os.environ.get('POSTGRES_HOST', 'localhost')} "
        f"port={os.environ.get('POSTGRES_PORT', '5432')} "
        f"dbname={os.environ.get('POSTGRES_DB', 'guitar_pipeline')} "
        f"user={os.environ.get('POSTGRES_USER', 'guitar_user')} "
        f"password={os.environ.get('POSTGRES_PASSWORD', 'guitar_pass')}"
    )


def get_connection(retries: int = 10, delay_seconds: float = 2.0) -> psycopg.Connection:
    """Conecta con reintentos — defensa ante el arranque en dos fases de la
    imagen oficial de Postgres (se reinicia una vez en su primer boot)."""
    last_error: Optional[Exception] = None
    for _ in range(retries):
        try:
            return psycopg.connect(_dsn(), autocommit=False)
        except psycopg.OperationalError as exc:
            last_error = exc
            time.sleep(delay_seconds)
    raise ConnectionError(f"No se pudo conectar a Postgres tras {retries} intentos") from last_error


def ensure_schema(conn: psycopg.Connection) -> None:
    ddl = SCHEMA_PATH.read_text()
    with conn.cursor() as cur:
        cur.execute(ddl)
    conn.commit()
