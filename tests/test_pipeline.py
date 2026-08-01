from datetime import datetime, timezone

from contracts.work_schemas import ValidatedWork
from pipeline import _dedupe_by_natural_key

NOW = datetime(2026, 8, 1, tzinfo=timezone.utc)


def _work(mbid: str, composer: str) -> ValidatedWork:
    return ValidatedWork(
        natural_key=mbid, title="Some Piece", composer_name=composer, composer_mbid=f"mbid-{composer}",
        content_hash="h", lote_id=1, fetched_at=NOW,
    )


def test_dedupe_collapses_same_work_seen_under_two_composers():
    # Caso real verificado en vivo: una pieza arreglada/co-atribuida aparece
    # bajo dos compositores distintos del roster -> mismo MBID, dos entradas.
    works = [_work("w1", "Composer A"), _work("w1", "Composer B"), _work("w2", "Composer A")]

    deduped = _dedupe_by_natural_key(works)

    assert len(deduped) == 2
    assert {w.natural_key for w in deduped} == {"w1", "w2"}


def test_dedupe_is_noop_when_no_duplicates():
    works = [_work("w1", "A"), _work("w2", "B"), _work("w3", "C")]
    assert len(_dedupe_by_natural_key(works)) == 3
