from datetime import datetime, timezone

from contracts.recording_schemas import RecordingQuarantineRecord, RecordingRejectionReason, ValidatedRecording
from contracts.work_schemas import ValidatedWork, WorkQuarantineRecord, WorkRejectionReason
from storage import repository

NOW = datetime(2026, 8, 1, tzinfo=timezone.utc)


def _work(mbid: str, title: str = "Recuerdos de la Alhambra", composer: str = "Francisco Tárrega") -> ValidatedWork:
    return ValidatedWork(
        natural_key=mbid,
        title=title,
        composer_name=composer,
        composer_mbid="composer-mbid-1",
        content_hash=f"hash-{title}-{composer}",
        lote_id=1,
        fetched_at=NOW,
    )


def _recording(mbid: str, title: str = "Recuerdos de la Alhambra", artist: str = "Andrés Segovia") -> ValidatedRecording:
    return ValidatedRecording(
        natural_key=mbid,
        title=title,
        artist_name=artist,
        artist_mbid="artist-mbid-1",
        work_mbid=None,
        length_ms=245000,
        first_release_date="1955",
        content_hash=f"hash-{title}-{artist}",
        lote_id=1,
        fetched_at=NOW,
    )


# ---------------------------------------------------------------------------
# Works
# ---------------------------------------------------------------------------


def test_merge_works_inserts_new_rows_then_zero_on_reprocess(pg_conn):
    works = [_work("w1"), _work("w2")]

    repository.replace_staging_works(pg_conn, lote_id=1, works=works)
    stats = repository.merge_works_into_curated(pg_conn, lote_id=1)
    assert stats["filas_nuevas"] == 2
    assert repository.count_curated_works(pg_conn) == 2

    # reprocesar el mismo lote -> filas_nuevas debe ser 0, todo "sin cambio"
    repository.replace_staging_works(pg_conn, lote_id=1, works=works)
    stats2 = repository.merge_works_into_curated(pg_conn, lote_id=1)
    assert stats2["filas_nuevas"] == 0
    assert stats2["filas_actualizadas"] == 0
    assert stats2["filas_sin_cambio"] == 2


def test_merge_works_reports_updated_when_content_hash_changes(pg_conn):
    repository.replace_staging_works(pg_conn, lote_id=1, works=[_work("w1", title="Old Title")])
    repository.merge_works_into_curated(pg_conn, lote_id=1)

    changed = _work("w1", title="New Title")
    repository.replace_staging_works(pg_conn, lote_id=1, works=[changed])
    stats = repository.merge_works_into_curated(pg_conn, lote_id=1)

    assert stats["filas_nuevas"] == 0
    assert stats["filas_actualizadas"] == 1
    rows = repository.fetch_all_curated_works(pg_conn)
    assert rows[0]["title"] == "New Title"


def test_no_duplicate_work_keys_after_repeated_merge(pg_conn):
    works = [_work("w1"), _work("w2")]
    repository.replace_staging_works(pg_conn, lote_id=1, works=works)
    repository.merge_works_into_curated(pg_conn, lote_id=1)
    repository.replace_staging_works(pg_conn, lote_id=1, works=works)
    repository.merge_works_into_curated(pg_conn, lote_id=1)

    assert repository.find_duplicate_work_keys(pg_conn) == []


def test_work_quarantine_is_idempotent_on_reprocess(pg_conn):
    record = WorkQuarantineRecord(
        natural_key="bad-work", reason=WorkRejectionReason.MISSING_TITLE, detail="sin título",
        lote_id=1, fetched_at=NOW, raw={"title": None},
    )
    repository.insert_work_quarantine(pg_conn, [record])
    repository.insert_work_quarantine(pg_conn, [record])  # mismo lote, mismo motivo -> no debe duplicar

    rows = repository.fetch_work_quarantine(pg_conn)
    assert len(rows) == 1


# ---------------------------------------------------------------------------
# Recordings
# ---------------------------------------------------------------------------


def test_merge_recordings_inserts_new_rows_then_zero_on_reprocess(pg_conn):
    recordings = [_recording("r1"), _recording("r2")]

    repository.replace_staging_recordings(pg_conn, lote_id=1, recordings=recordings)
    stats = repository.merge_recordings_into_curated(pg_conn, lote_id=1)
    assert stats["filas_nuevas"] == 2

    repository.replace_staging_recordings(pg_conn, lote_id=1, recordings=recordings)
    stats2 = repository.merge_recordings_into_curated(pg_conn, lote_id=1)
    assert stats2["filas_nuevas"] == 0
    assert stats2["filas_sin_cambio"] == 2


def test_no_duplicate_recording_keys_after_repeated_merge(pg_conn):
    recordings = [_recording("r1"), _recording("r2")]
    repository.replace_staging_recordings(pg_conn, lote_id=1, recordings=recordings)
    repository.merge_recordings_into_curated(pg_conn, lote_id=1)
    repository.replace_staging_recordings(pg_conn, lote_id=1, recordings=recordings)
    repository.merge_recordings_into_curated(pg_conn, lote_id=1)

    assert repository.find_duplicate_recording_keys(pg_conn) == []


def test_recording_quarantine_is_idempotent_on_reprocess(pg_conn):
    record = RecordingQuarantineRecord(
        natural_key="bad-rec", reason=RecordingRejectionReason.MISSING_ARTIST, detail="sin artista",
        lote_id=1, fetched_at=NOW, raw={"title": "X"},
    )
    repository.insert_recording_quarantine(pg_conn, [record])
    repository.insert_recording_quarantine(pg_conn, [record])

    rows = repository.fetch_recording_quarantine(pg_conn)
    assert len(rows) == 1
