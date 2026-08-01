from datetime import datetime, timezone

from contracts.work_schemas import (
    RawWork,
    ValidatedWork,
    WorkQuarantineRecord,
    WorkRejectionReason,
    apply_work_contract,
)

NOW = datetime(2026, 8, 1, tzinfo=timezone.utc)


def _raw(**overrides) -> RawWork:
    base = dict(
        mbid="11111111-1111-1111-1111-111111111111",
        title="Recuerdos de la Alhambra",
        composer_name="Francisco Tárrega",
        composer_mbid="22222222-2222-2222-2222-222222222222",
        lote_id=1,
        fetched_at=NOW,
    )
    base.update(overrides)
    return RawWork(**base)


def test_happy_path_returns_validated_work():
    result = apply_work_contract(_raw())
    assert isinstance(result, ValidatedWork)
    assert result.natural_key == "11111111-1111-1111-1111-111111111111"
    assert result.title == "Recuerdos de la Alhambra"
    assert len(result.content_hash) == 64  # sha256 hex digest


def test_missing_mbid_is_quarantined():
    result = apply_work_contract(_raw(mbid=None))
    assert isinstance(result, WorkQuarantineRecord)
    assert result.reason == WorkRejectionReason.MISSING_MBID


def test_missing_title_is_quarantined():
    result = apply_work_contract(_raw(title=None))
    assert isinstance(result, WorkQuarantineRecord)
    assert result.reason == WorkRejectionReason.MISSING_TITLE


def test_blank_title_is_quarantined():
    result = apply_work_contract(_raw(title="   "))
    assert isinstance(result, WorkQuarantineRecord)
    assert result.reason == WorkRejectionReason.MISSING_TITLE


def test_same_title_and_composer_produce_same_content_hash():
    a = apply_work_contract(_raw())
    b = apply_work_contract(_raw(mbid="33333333-3333-3333-3333-333333333333"))
    assert isinstance(a, ValidatedWork) and isinstance(b, ValidatedWork)
    assert a.content_hash == b.content_hash


def test_different_title_produces_different_content_hash():
    a = apply_work_contract(_raw())
    b = apply_work_contract(_raw(title="Gran Vals"))
    assert isinstance(a, ValidatedWork) and isinstance(b, ValidatedWork)
    assert a.content_hash != b.content_hash
