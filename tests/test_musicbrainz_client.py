from unittest.mock import MagicMock, patch

import requests

from bronze import musicbrainz_client as mb


def _mock_response(payload, status=200):
    resp = MagicMock()
    resp.status_code = status
    resp.json.return_value = payload
    resp.raise_for_status.side_effect = None
    return resp


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_get_retries_after_read_timeout_then_succeeds(mock_get, _sleep):
    # Caso real verificado en vivo: un ReadTimeout ocurrió corriendo el roster
    # completo (decenas de requests secuenciales a lo largo de varios
    # minutos) — un timeout transitorio de red es esperable a este volumen,
    # no un bug, y la carga "robusta" pedida explícitamente debe tolerarlo.
    mock_get.side_effect = [
        requests.exceptions.Timeout("boom"),
        _mock_response({"artists": [{"id": "x", "name": "X", "score": 100}]}),
    ]
    result = mb.resolve_artist_mbid("X")
    assert result["mbid"] == "x"
    assert mock_get.call_count == 2


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_get_raises_after_exhausting_retries(mock_get, _sleep):
    mock_get.side_effect = requests.exceptions.ConnectionError("boom")
    try:
        mb.resolve_artist_mbid("X")
        assert False, "debería haber levantado ConnectionError"
    except ConnectionError:
        pass
    assert mock_get.call_count == mb.MAX_RETRIES


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_resolve_artist_mbid_picks_highest_score_when_unambiguous(mock_get, _sleep):
    mock_get.return_value = _mock_response(
        {"artists": [{"id": "mbid-low", "name": "X", "score": 40}, {"id": "mbid-high", "name": "Fernando Sor", "score": 100}]}
    )
    result = mb.resolve_artist_mbid("Fernando Sor")
    assert result["mbid"] == "mbid-high"


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_resolve_artist_mbid_prefers_disambiguation_hint_over_raw_score(mock_get, _sleep):
    # Caso real verificado en vivo: "John Williams" el compositor de cine (score 100)
    # vs. el guitarrista clásico (score 86, disambiguation="classical guitarist").
    mock_get.return_value = _mock_response(
        {
            "artists": [
                {"id": "film-composer", "name": "John Williams", "score": 100, "disambiguation": "American score composer and conductor"},
                {"id": "guitarist", "name": "John Williams", "score": 86, "disambiguation": "classical guitarist"},
            ]
        }
    )
    result = mb.resolve_artist_mbid("John Williams", disambiguation_hint="guitar")
    assert result["mbid"] == "guitarist"


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_resolve_artist_mbid_hinted_match_below_min_score_returns_none(mock_get, _sleep):
    mock_get.return_value = _mock_response(
        {"artists": [{"id": "x", "name": "John Williams", "score": 50, "disambiguation": "classical guitarist"}]}
    )
    assert mb.resolve_artist_mbid("John Williams") is None


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_weak_hinted_candidate_does_not_beat_a_strong_unhinted_match(mock_get, _sleep):
    # Caso real verificado en vivo: para "Agustín Barrios Mangoré" (score=100,
    # disambiguation="Paraguayan composer", SIN la palabra "guitar") también
    # aparece "Richard D. Stover" (score=40, un investigador cuya bio dice
    # "Guitarist, researcher... con énfasis en Agustín Barrios Mangoré"). El
    # hint no debe hacer ganar a un candidato de score bajo solo por mencionar
    # la palabra clave — el compositor real (score alto, sin la palabra) debe
    # seguir ganando.
    mock_get.return_value = _mock_response(
        {
            "artists": [
                {"id": "barrios", "name": "Agustín Barrios Mangoré", "score": 100, "disambiguation": "Paraguayan composer"},
                {"id": "researcher", "name": "Richard D. Stover", "score": 40, "disambiguation": "Guitarist, researcher, author, and publisher with an emphasis on Agustin Barrios Mangoré"},
            ]
        }
    )
    result = mb.resolve_artist_mbid("Agustín Barrios Mangoré")
    assert result["mbid"] == "barrios"


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_resolve_artist_mbid_returns_none_below_threshold(mock_get, _sleep):
    mock_get.return_value = _mock_response({"artists": [{"id": "mbid-x", "name": "X", "score": 50}]})
    assert mb.resolve_artist_mbid("Nonexistent Guitarist XYZ") is None


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_resolve_artist_mbid_returns_none_when_no_results(mock_get, _sleep):
    mock_get.return_value = _mock_response({"artists": []})
    assert mb.resolve_artist_mbid("Nonexistent Guitarist XYZ") is None


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_fetch_all_works_single_page(mock_get, _sleep):
    # Endpoint de *browse* (?artist=<mbid>, no ?query=arid:<mbid>) — verificado
    # en vivo que el campo de conteo total es "work-count" en este endpoint.
    mock_get.return_value = _mock_response(
        {"work-count": 2, "works": [{"id": "w1", "title": "Etude Op.6 No.11"}, {"id": "w2", "title": "Gran Solo"}]}
    )
    records, pages = mb.fetch_all_works("Fernando Sor", "composer-mbid", lote_id=1, max_records=150)
    assert len(records) == 2
    assert len(pages) == 1
    assert records[0]["composer_name"] == "Fernando Sor"
    assert records[0]["mbid"] == "w1"
    # browse, no search: sin "query=arid:" en los params
    _, kwargs = mock_get.call_args
    assert kwargs["params"]["artist"] == "composer-mbid"
    assert "query" not in kwargs["params"]


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_fetch_all_works_paginates_until_exhausted(mock_get, _sleep):
    full_page = {"work-count": 150, "works": [{"id": f"w{i}", "title": f"Work {i}"} for i in range(100)]}
    last_page = {"work-count": 150, "works": [{"id": f"w{i}", "title": f"Work {i}"} for i in range(100, 150)]}
    mock_get.side_effect = [_mock_response(full_page), _mock_response(last_page)]

    records, pages = mb.fetch_all_works("Composer", "mbid", lote_id=1, max_records=150)
    assert len(records) == 150
    assert len(pages) == 2


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_fetch_all_works_respects_max_records_cap(mock_get, _sleep):
    # Caso real verificado en vivo: Fernando Sor tiene 475 works catalogadas —
    # sin tope, el corpus total dejaría de ser un volumen deliberado.
    page = {"work-count": 475, "works": [{"id": f"w{i}", "title": f"Work {i}"} for i in range(100)]}
    mock_get.return_value = _mock_response(page)

    records, _ = mb.fetch_all_works("Fernando Sor", "mbid", lote_id=1, max_records=150)
    assert len(records) == 150


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_fetch_all_recordings_respects_max_records_cap(mock_get, _sleep):
    page = {
        "recording-count": 2000,
        "recordings": [{"id": f"r{i}", "title": f"Recording {i}", "length": 200000} for i in range(100)],
    }
    mock_get.return_value = _mock_response(page)

    records, pages = mb.fetch_all_recordings("Andrés Segovia", "artist-mbid", lote_id=1, max_records=150)
    assert len(records) == 150  # tope respetado aunque MusicBrainz reporte recording-count=2000
    assert records[0]["artist_name"] == "Andrés Segovia"


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_fetch_all_recordings_extracts_linked_work_mbid(mock_get, _sleep):
    page = {
        "recording-count": 1,
        "recordings": [
            {
                "id": "r1",
                "title": "Recuerdos de la Alhambra",
                "length": 245000,
                "first-release-date": "1955",
                "relations": [{"work": {"id": "work-x"}}],
            }
        ],
    }
    mock_get.return_value = _mock_response(page)

    records, _ = mb.fetch_all_recordings("Andrés Segovia", "artist-mbid", lote_id=1, max_records=200)
    assert records[0]["work_mbid"] == "work-x"
    # inc=work-rels es lo que hace que "relations" venga poblado
    _, kwargs = mock_get.call_args
    assert kwargs["params"]["inc"] == "work-rels"


@patch("bronze.musicbrainz_client.time.sleep", return_value=None)
@patch("bronze.musicbrainz_client.requests.get")
def test_rate_limit_sleep_called_before_each_request(mock_get, mock_sleep):
    mock_get.return_value = _mock_response({"artists": [{"id": "x", "name": "X", "score": 100}]})
    mb.resolve_artist_mbid("X")
    mock_sleep.assert_called_with(mb.RATE_LIMIT_SECONDS)
