from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from typing import Iterator, List, Optional

import requests

MB_API_URL = "https://musicbrainz.org/ws/2"
MB_CONTACT = os.environ.get("MB_CONTACT", "course-exercise")
USER_AGENT = f"Mod1-ClassicalGuitar-Pipeline/1.0 ( {MB_CONTACT} )"
RATE_LIMIT_SECONDS = 1.0  # verificado: política pública de MusicBrainz (1 req/s por IP)
PAGE_LIMIT = 100
MIN_ARTIST_MATCH_SCORE = 90
TIMEOUT_SECONDS = 20


MAX_RETRIES = 4


def _get(path: str, params: dict) -> dict:
    """Corrida real a este volumen implica decenas de requests secuenciales a
    lo largo de varios minutos — un timeout de red transitorio es esperable,
    no un bug (verificado en vivo: ocurrió un ReadTimeout real corriendo el
    roster completo). Reintenta con backoff creciente ante timeout/error de
    conexión, además del manejo ya existente de 503 (rate limit)."""
    last_exc: Optional[Exception] = None
    for attempt in range(MAX_RETRIES):
        time.sleep(RATE_LIMIT_SECONDS)
        try:
            resp = requests.get(
                f"{MB_API_URL}/{path}",
                params={**params, "fmt": "json"},
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT_SECONDS,
            )
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            last_exc = exc
            time.sleep(RATE_LIMIT_SECONDS * (attempt + 1))
            continue

        if resp.status_code == 503:
            time.sleep(RATE_LIMIT_SECONDS * (attempt + 2))
            continue

        resp.raise_for_status()
        return resp.json()

    raise ConnectionError(f"MusicBrainz no respondió tras {MAX_RETRIES} intentos: {path} {params}") from last_exc


STRONG_MATCH_SCORE = 85  # candidatos por encima de esto se consideran "competidores" genuinos por el nombre


def resolve_artist_mbid(name: str, disambiguation_hint: str = "guitar") -> Optional[dict]:
    """Resuelve un nombre a su artist MBID en MusicBrainz.

    El score de MusicBrainz es puramente textual (similitud de nombre), no
    contextual — nombres compartidos por dos personas reales pueden colapsar
    al candidato equivocado. Verificado en vivo: "John Williams" devuelve el
    compositor de bandas sonoras de Hollywood con score=100 ("American score
    composer and conductor") ANTES que al guitarrista clásico con score=86
    ("classical guitarist").

    La corrección NO puede ser "preferir cualquier candidato cuya
    disambiguation mencione la palabra clave" sin más — verificado en vivo que
    eso rompe otros casos: para "Agustín Barrios Mangoré" (score=100,
    disambiguation="Paraguayan composer", sin la palabra "guitar") existe un
    segundo resultado, "Richard D. Stover" (score=40, un investigador cuya
    propia bio dice "Guitarist, researcher... con énfasis en Agustín Barrios
    Mangoré") — un filtro ingenuo por substring elegiría al investigador, no
    al compositor. La regla correcta: el hint por disambiguation solo desempata
    entre candidatos que YA son competidores genuinos por score de nombre
    (>= STRONG_MATCH_SCORE); un candidato de score bajo nunca le gana a un
    candidato de score alto solo por tener la palabra clave en su bio.
    """
    data = _get("artist", {"query": f'"{name}"', "limit": 10})
    artists = data.get("artists", [])
    if not artists:
        return None

    top_score = max(a.get("score", 0) for a in artists)
    if top_score < MIN_ARTIST_MATCH_SCORE:
        return None

    strong_candidates = [a for a in artists if a.get("score", 0) >= STRONG_MATCH_SCORE]
    if len(strong_candidates) > 1:
        hinted = [a for a in strong_candidates if disambiguation_hint.lower() in a.get("disambiguation", "").lower()]
        if hinted:
            best = max(hinted, key=lambda a: a.get("score", 0))
            return {
                "mbid": best["id"], "name": best["name"], "score": best["score"],
                "disambiguation": best.get("disambiguation", ""),
            }

    best = max(artists, key=lambda a: a.get("score", 0))
    return {
        "mbid": best["id"], "name": best["name"], "score": best["score"],
        "disambiguation": best.get("disambiguation", ""),
    }


def fetch_works_page(artist_mbid: str, offset: int, limit: int = PAGE_LIMIT) -> dict:
    # Browse (relación directa artista->work), no search: verificado en vivo
    # que da orden estable entre requests separados (ver fetch_all_works).
    return _get("work", {"artist": artist_mbid, "limit": limit, "offset": offset})


def fetch_recordings_page(artist_mbid: str, offset: int, limit: int = PAGE_LIMIT) -> dict:
    return _get("recording", {"artist": artist_mbid, "limit": limit, "offset": offset, "inc": "work-rels"})


def fetch_all_works(artist_name: str, artist_mbid: str, lote_id: int, max_records: int) -> tuple[List[dict], List[dict]]:
    """Pagina works de un artista hasta max_records o agotar resultados.

    Usa el endpoint de *browse* (`?artist=<mbid>`), no el de *search*
    (`?query=arid:<mbid>`) — verificado en vivo que importa: search es
    ranking por relevancia (Lucene) y, corriendo el pipeline dos veces
    seguidas sobre el mismo roster para probar idempotencia, el corte en
    max_records terminó incluyendo un conjunto de registros ligeramente
    distinto la segunda vez (`filas_nuevas != 0` en el reproceso — rompía el
    criterio de idempotencia). Browse es una relación directa sin ranking;
    confirmado en vivo que el mismo offset/limit devuelve exactamente el
    mismo orden en llamadas separadas.

    También verificado en vivo que "el volumen natural por compositor son
    decenas" era una suposición incorrecta: Fernando Sor solo tiene 475 works
    reales catalogadas en MusicBrainz — por eso este endpoint también
    necesita un tope explícito (igual que fetch_all_recordings).
    """
    records: List[dict] = []
    pages: List[dict] = []
    offset = 0
    while offset < max_records:
        page = fetch_works_page(artist_mbid, offset)
        pages.append(page)
        works = page.get("works", [])
        if not works:
            break
        for w in works:
            records.append(
                {
                    "mbid": w.get("id"),
                    "title": w.get("title"),
                    "composer_name": artist_name,
                    "composer_mbid": artist_mbid,
                    "lote_id": lote_id,
                    "fetched_at": datetime.now(timezone.utc),
                }
            )
        offset += len(works)
        # Campo de conteo del endpoint de *browse* de work: "work-count"
        # (verificado en vivo — distinto del "count" que usa el endpoint de
        # *search*, que este cliente ya no usa para este propósito).
        if offset >= page.get("work-count", offset) or len(works) < PAGE_LIMIT:
            break
    return records[:max_records], pages


def fetch_all_recordings(
    artist_name: str, artist_mbid: str, lote_id: int, max_records: int
) -> tuple[List[dict], List[dict]]:
    """Pagina recordings de un artista hasta max_records o agotar resultados.
    Mismo endpoint de *browse* que fetch_all_works, por la misma razón
    (orden estable entre corridas — ver docstring de fetch_all_works)."""
    records: List[dict] = []
    pages: List[dict] = []
    offset = 0
    while offset < max_records:
        page = fetch_recordings_page(artist_mbid, offset)
        pages.append(page)
        recordings = page.get("recordings", [])
        if not recordings:
            break
        for r in recordings:
            work_mbid = None
            for rel in r.get("relations", []):
                if rel.get("work", {}).get("id"):
                    work_mbid = rel["work"]["id"]
                    break
            records.append(
                {
                    "mbid": r.get("id"),
                    "title": r.get("title"),
                    "artist_name": artist_name,
                    "artist_mbid": artist_mbid,
                    "work_mbid": work_mbid,
                    "length_ms": r.get("length"),
                    "first_release_date": r.get("first-release-date"),
                    "lote_id": lote_id,
                    "fetched_at": datetime.now(timezone.utc),
                }
            )
        offset += len(recordings)
        # Campo de conteo del endpoint de *browse* de recording: "recording-count".
        if offset >= page.get("recording-count", offset) or len(recordings) < PAGE_LIMIT:
            break
    return records[:max_records], pages
