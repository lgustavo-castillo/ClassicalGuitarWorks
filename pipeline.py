from __future__ import annotations

from typing import List, TypeVar

import psycopg

from bronze import musicbrainz_client as mb
from bronze import store as bronze_store
from contracts.recording_schemas import RawRecording, ValidatedRecording, apply_recording_contract
from contracts.work_schemas import RawWork, ValidatedWork, apply_work_contract
from storage import repository

MAX_RECORDINGS_PER_ARTIST = 200
# Verificado en vivo: Fernando Sor solo tiene 475 works catalogadas en
# MusicBrainz — "decenas por compositor" era una suposición incorrecta, así
# que works también necesita un tope deliberado (mismo espíritu que
# MAX_RECORDINGS_PER_ARTIST: el volumen total del corpus debe ser una
# decisión, no un accidente de qué tan prolífico resultó cada compositor).
MAX_WORKS_PER_ARTIST = 150

T = TypeVar("T")


def _dedupe_by_natural_key(records: List[T]) -> List[T]:
    """Un mismo work/recording real puede aparecer bajo más de un artista del
    roster (ej. una pieza arreglada por dos compositores que consultamos por
    separado) — verificado en vivo: corriendo el roster completo, Postgres
    rechazó el MERGE con UniqueViolation porque staging traía dos filas con
    el mismo natural_key en la misma corrida (MERGE no puede resolver dos
    filas de origen contra la misma fila de destino en un solo statement).
    Última ocurrencia gana; el contenido debería ser equivalente de todas
    formas al tratarse del mismo registro real."""
    return list({r.natural_key: r for r in records}.values())


def run_pipeline(
    conn: psycopg.Connection,
    lote_id: int,
    composer_names: List[str],
    performer_names: List[str],
    max_recordings_per_artist: int = MAX_RECORDINGS_PER_ARTIST,
    max_works_per_artist: int = MAX_WORKS_PER_ARTIST,
) -> dict:
    """Corre Bronze -> Silver -> staging+MERGE para un lote, sobre dos
    entidades de MusicBrainz: works (por compositor) y recordings (por
    intérprete). Se puede llamar más de una vez con el mismo lote_id/roster:
    la segunda vez filas_nuevas debe dar 0 (idempotencia), ya que el MERGE es
    por clave natural (MBID)."""
    raw_works: List[dict] = []
    raw_recordings: List[dict] = []
    artistas_no_resueltos: List[str] = []

    for name in composer_names:
        artist = mb.resolve_artist_mbid(name)
        if artist is None:
            artistas_no_resueltos.append(name)
            continue
        records, pages = mb.fetch_all_works(name, artist["mbid"], lote_id, max_works_per_artist)
        bronze_store.write_bronze_pages(pages, lote_id, kind="works", artist_slug=name)
        raw_works.extend(records)

    for name in performer_names:
        artist = mb.resolve_artist_mbid(name)
        if artist is None:
            artistas_no_resueltos.append(name)
            continue
        records, pages = mb.fetch_all_recordings(name, artist["mbid"], lote_id, max_recordings_per_artist)
        bronze_store.write_bronze_pages(pages, lote_id, kind="recordings", artist_slug=name)
        raw_recordings.extend(records)

    validated_works: List[ValidatedWork] = []
    quarantined_works = []
    for record in raw_works:
        result = apply_work_contract(RawWork(**record))
        if isinstance(result, ValidatedWork):
            validated_works.append(result)
        else:
            quarantined_works.append(result)

    validated_recordings: List[ValidatedRecording] = []
    quarantined_recordings = []
    for record in raw_recordings:
        result = apply_recording_contract(RawRecording(**record))
        if isinstance(result, ValidatedRecording):
            validated_recordings.append(result)
        else:
            quarantined_recordings.append(result)

    if quarantined_works:
        repository.insert_work_quarantine(conn, quarantined_works)
    if quarantined_recordings:
        repository.insert_recording_quarantine(conn, quarantined_recordings)

    repository.replace_staging_works(conn, lote_id, _dedupe_by_natural_key(validated_works))
    works_stats = repository.merge_works_into_curated(conn, lote_id)

    repository.replace_staging_recordings(conn, lote_id, _dedupe_by_natural_key(validated_recordings))
    recordings_stats = repository.merge_recordings_into_curated(conn, lote_id)

    return {
        "lote_id": lote_id,
        "artistas_no_resueltos": artistas_no_resueltos,
        "works_fetched": len(raw_works),
        "works_validated": len(validated_works),
        "works_quarantined": len(quarantined_works),
        "works": works_stats,
        "recordings_fetched": len(raw_recordings),
        "recordings_validated": len(validated_recordings),
        "recordings_quarantined": len(quarantined_recordings),
        "recordings": recordings_stats,
        "filas_nuevas": works_stats["filas_nuevas"] + recordings_stats["filas_nuevas"],
        "filas_actualizadas": works_stats["filas_actualizadas"] + recordings_stats["filas_actualizadas"],
        "filas_sin_cambio": works_stats["filas_sin_cambio"] + recordings_stats["filas_sin_cambio"],
    }
