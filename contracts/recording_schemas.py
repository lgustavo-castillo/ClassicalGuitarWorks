from __future__ import annotations

import hashlib
from datetime import datetime
from enum import Enum
from typing import Optional, Union

from pydantic import BaseModel, ConfigDict


class RecordingRejectionReason(str, Enum):
    MISSING_TITLE = "missing_title"
    MISSING_ARTIST = "missing_artist"
    MISSING_MBID = "missing_mbid"


class RawRecording(BaseModel):
    """Forma laxa, tal como llega de MusicBrainz — espejo casi literal del JSON Bronze."""

    model_config = ConfigDict(extra="allow")

    mbid: Optional[str] = None
    title: Optional[str] = None
    artist_name: Optional[str] = None
    artist_mbid: str
    work_mbid: Optional[str] = None
    length_ms: Optional[int] = None
    first_release_date: Optional[str] = None
    lote_id: int
    fetched_at: datetime


class ValidatedRecording(BaseModel):
    natural_key: str  # MusicBrainz recording MBID
    title: str
    artist_name: str
    artist_mbid: str
    work_mbid: Optional[str] = None
    length_ms: Optional[int] = None
    first_release_date: Optional[str] = None
    content_hash: str
    lote_id: int
    fetched_at: datetime


class RecordingQuarantineRecord(BaseModel):
    natural_key: str
    reason: RecordingRejectionReason
    detail: str
    lote_id: int
    fetched_at: datetime
    raw: dict


def _content_hash(title: str, artist_name: str, length_ms: Optional[int]) -> str:
    return hashlib.sha256(f"{title}|{artist_name}|{length_ms}".encode("utf-8")).hexdigest()


def apply_recording_contract(raw: RawRecording) -> Union[ValidatedRecording, RecordingQuarantineRecord]:
    """Valida un registro crudo de recording (MusicBrainz) contra el contrato de Silver."""
    raw_dict = raw.model_dump(mode="json")

    if not raw.mbid:
        return RecordingQuarantineRecord(
            natural_key=raw.title or "(sin título)",
            reason=RecordingRejectionReason.MISSING_MBID,
            detail="El registro no trae MBID de MusicBrainz",
            lote_id=raw.lote_id,
            fetched_at=raw.fetched_at,
            raw=raw_dict,
        )

    if not raw.title or not raw.title.strip():
        return RecordingQuarantineRecord(
            natural_key=raw.mbid,
            reason=RecordingRejectionReason.MISSING_TITLE,
            detail="El registro no trae título",
            lote_id=raw.lote_id,
            fetched_at=raw.fetched_at,
            raw=raw_dict,
        )

    if not raw.artist_name or not raw.artist_name.strip():
        return RecordingQuarantineRecord(
            natural_key=raw.mbid,
            reason=RecordingRejectionReason.MISSING_ARTIST,
            detail="El registro no trae nombre de artista",
            lote_id=raw.lote_id,
            fetched_at=raw.fetched_at,
            raw=raw_dict,
        )

    return ValidatedRecording(
        natural_key=raw.mbid,
        title=raw.title,
        artist_name=raw.artist_name,
        artist_mbid=raw.artist_mbid,
        work_mbid=raw.work_mbid,
        length_ms=raw.length_ms,
        first_release_date=raw.first_release_date,
        content_hash=_content_hash(raw.title, raw.artist_name, raw.length_ms),
        lote_id=raw.lote_id,
        fetched_at=raw.fetched_at,
    )
