from __future__ import annotations

import json
from typing import Iterable, List

import psycopg

from contracts.recording_schemas import RecordingQuarantineRecord, ValidatedRecording
from contracts.work_schemas import ValidatedWork, WorkQuarantineRecord

# ---------------------------------------------------------------------------
# Works
# ---------------------------------------------------------------------------


def replace_staging_works(conn: psycopg.Connection, lote_id: int, works: Iterable[ValidatedWork]) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM staging_works WHERE lote_id = %s", (lote_id,))
        for w in works:
            cur.execute(
                """
                INSERT INTO staging_works
                    (natural_key, title, composer_name, composer_mbid, content_hash, lote_id, fetched_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (w.natural_key, w.title, w.composer_name, w.composer_mbid, w.content_hash, w.lote_id, w.fetched_at),
            )
    conn.commit()


def merge_works_into_curated(conn: psycopg.Connection, lote_id: int) -> dict:
    """MERGE con detección de cambios: solo actualiza si content_hash difiere.
    Requiere Postgres 17+ (MERGE ... RETURNING merge_action())."""
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM staging_works WHERE lote_id = %s", (lote_id,))
        total_staged = cur.fetchone()[0]

        cur.execute(
            """
            WITH merge_result AS (
                MERGE INTO curated_works AS tgt
                USING (SELECT * FROM staging_works WHERE lote_id = %(lote_id)s) AS src
                ON tgt.natural_key = src.natural_key
                WHEN MATCHED AND tgt.content_hash IS DISTINCT FROM src.content_hash THEN
                    UPDATE SET title = src.title, composer_name = src.composer_name,
                               composer_mbid = src.composer_mbid, content_hash = src.content_hash,
                               lote_id = src.lote_id, updated_at = now()
                WHEN MATCHED THEN
                    DO NOTHING
                WHEN NOT MATCHED THEN
                    INSERT (natural_key, title, composer_name, composer_mbid, content_hash,
                            lote_id, first_seen_at, updated_at)
                    VALUES (src.natural_key, src.title, src.composer_name, src.composer_mbid,
                            src.content_hash, src.lote_id, now(), now())
                RETURNING merge_action() AS action
            )
            SELECT action, COUNT(*) FROM merge_result GROUP BY action
            """,
            {"lote_id": lote_id},
        )
        action_counts = {row[0]: row[1] for row in cur.fetchall()}
    conn.commit()

    filas_nuevas = action_counts.get("INSERT", 0)
    filas_actualizadas = action_counts.get("UPDATE", 0)
    return {
        "filas_nuevas": filas_nuevas,
        "filas_actualizadas": filas_actualizadas,
        "filas_sin_cambio": total_staged - filas_nuevas - filas_actualizadas,
    }


def count_curated_works(conn: psycopg.Connection) -> int:
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM curated_works")
        return cur.fetchone()[0]


def insert_work_quarantine(conn: psycopg.Connection, records: Iterable[WorkQuarantineRecord]) -> None:
    with conn.cursor() as cur:
        for r in records:
            cur.execute(
                """
                INSERT INTO quarantine_works
                    (natural_key, reason, detail, lote_id, fetched_at, raw_payload)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (natural_key, reason, lote_id) DO UPDATE
                    SET detail = EXCLUDED.detail, raw_payload = EXCLUDED.raw_payload,
                        fetched_at = EXCLUDED.fetched_at, quarantined_at = now()
                """,
                (r.natural_key, r.reason.value, r.detail, r.lote_id, r.fetched_at, json.dumps(r.raw, default=str)),
            )
    conn.commit()


def fetch_all_curated_works(conn: psycopg.Connection) -> List[dict]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, natural_key, title, composer_name, composer_mbid FROM curated_works ORDER BY id"
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def find_duplicate_work_keys(conn: psycopg.Connection) -> List[dict]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT natural_key, COUNT(*) AS n FROM curated_works GROUP BY natural_key HAVING COUNT(*) > 1"
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def fetch_work_quarantine(conn: psycopg.Connection) -> List[dict]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT natural_key, reason, detail, lote_id, quarantined_at FROM quarantine_works ORDER BY quarantined_at"
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


# ---------------------------------------------------------------------------
# Recordings
# ---------------------------------------------------------------------------


def replace_staging_recordings(conn: psycopg.Connection, lote_id: int, recordings: Iterable[ValidatedRecording]) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM staging_recordings WHERE lote_id = %s", (lote_id,))
        for r in recordings:
            cur.execute(
                """
                INSERT INTO staging_recordings
                    (natural_key, title, artist_name, artist_mbid, work_mbid, length_ms,
                     first_release_date, content_hash, lote_id, fetched_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    r.natural_key, r.title, r.artist_name, r.artist_mbid, r.work_mbid, r.length_ms,
                    r.first_release_date, r.content_hash, r.lote_id, r.fetched_at,
                ),
            )
    conn.commit()


def merge_recordings_into_curated(conn: psycopg.Connection, lote_id: int) -> dict:
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM staging_recordings WHERE lote_id = %s", (lote_id,))
        total_staged = cur.fetchone()[0]

        cur.execute(
            """
            WITH merge_result AS (
                MERGE INTO curated_recordings AS tgt
                USING (SELECT * FROM staging_recordings WHERE lote_id = %(lote_id)s) AS src
                ON tgt.natural_key = src.natural_key
                WHEN MATCHED AND tgt.content_hash IS DISTINCT FROM src.content_hash THEN
                    UPDATE SET title = src.title, artist_name = src.artist_name, artist_mbid = src.artist_mbid,
                               work_mbid = src.work_mbid, length_ms = src.length_ms,
                               first_release_date = src.first_release_date, content_hash = src.content_hash,
                               lote_id = src.lote_id, updated_at = now()
                WHEN MATCHED THEN
                    DO NOTHING
                WHEN NOT MATCHED THEN
                    INSERT (natural_key, title, artist_name, artist_mbid, work_mbid, length_ms,
                            first_release_date, content_hash, lote_id, first_seen_at, updated_at)
                    VALUES (src.natural_key, src.title, src.artist_name, src.artist_mbid, src.work_mbid,
                            src.length_ms, src.first_release_date, src.content_hash, src.lote_id, now(), now())
                RETURNING merge_action() AS action
            )
            SELECT action, COUNT(*) FROM merge_result GROUP BY action
            """,
            {"lote_id": lote_id},
        )
        action_counts = {row[0]: row[1] for row in cur.fetchall()}
    conn.commit()

    filas_nuevas = action_counts.get("INSERT", 0)
    filas_actualizadas = action_counts.get("UPDATE", 0)
    return {
        "filas_nuevas": filas_nuevas,
        "filas_actualizadas": filas_actualizadas,
        "filas_sin_cambio": total_staged - filas_nuevas - filas_actualizadas,
    }


def count_curated_recordings(conn: psycopg.Connection) -> int:
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM curated_recordings")
        return cur.fetchone()[0]


def insert_recording_quarantine(conn: psycopg.Connection, records: Iterable[RecordingQuarantineRecord]) -> None:
    with conn.cursor() as cur:
        for r in records:
            cur.execute(
                """
                INSERT INTO quarantine_recordings
                    (natural_key, reason, detail, lote_id, fetched_at, raw_payload)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (natural_key, reason, lote_id) DO UPDATE
                    SET detail = EXCLUDED.detail, raw_payload = EXCLUDED.raw_payload,
                        fetched_at = EXCLUDED.fetched_at, quarantined_at = now()
                """,
                (r.natural_key, r.reason.value, r.detail, r.lote_id, r.fetched_at, json.dumps(r.raw, default=str)),
            )
    conn.commit()


def fetch_all_curated_recordings(conn: psycopg.Connection) -> List[dict]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, natural_key, title, artist_name, artist_mbid, work_mbid
            FROM curated_recordings ORDER BY id
            """
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def find_duplicate_recording_keys(conn: psycopg.Connection) -> List[dict]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT natural_key, COUNT(*) AS n FROM curated_recordings GROUP BY natural_key HAVING COUNT(*) > 1"
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def fetch_recording_quarantine(conn: psycopg.Connection) -> List[dict]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT natural_key, reason, detail, lote_id, quarantined_at
            FROM quarantine_recordings ORDER BY quarantined_at
            """
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
