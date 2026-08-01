from datetime import datetime, timezone

from contracts.recording_schemas import (
    RawRecording,
    RecordingQuarantineRecord,
    RecordingRejectionReason,
    ValidatedRecording,
    apply_recording_contract,
)

NOW = datetime(2026, 8, 1, tzinfo=timezone.utc)


def _raw(**overrides) -> RawRecording:
    base = dict(
        mbid="44444444-4444-4444-4444-444444444444",
        title="Recuerdos de la Alhambra",
        artist_name="Andrés Segovia",
        artist_mbid="55555555-5555-5555-5555-555555555555",
        work_mbid="11111111-1111-1111-1111-111111111111",
        length_ms=245000,
        first_release_date="1955",
        lote_id=1,
        fetched_at=NOW,
    )
    base.update(overrides)
    return RawRecording(**base)


def test_happy_path_returns_validated_recording():
    result = apply_recording_contract(_raw())
    assert isinstance(result, ValidatedRecording)
    assert result.natural_key == "44444444-4444-4444-4444-444444444444"
    assert result.artist_name == "Andrés Segovia"
    assert len(result.content_hash) == 64


def test_missing_mbid_is_quarantined():
    result = apply_recording_contract(_raw(mbid=None))
    assert isinstance(result, RecordingQuarantineRecord)
    assert result.reason == RecordingRejectionReason.MISSING_MBID


def test_missing_title_is_quarantined():
    result = apply_recording_contract(_raw(title=None))
    assert isinstance(result, RecordingQuarantineRecord)
    assert result.reason == RecordingRejectionReason.MISSING_TITLE


def test_missing_artist_is_quarantined():
    result = apply_recording_contract(_raw(artist_name=None))
    assert isinstance(result, RecordingQuarantineRecord)
    assert result.reason == RecordingRejectionReason.MISSING_ARTIST


def test_recording_without_linked_work_is_still_valid():
    result = apply_recording_contract(_raw(work_mbid=None))
    assert isinstance(result, ValidatedRecording)
    assert result.work_mbid is None
