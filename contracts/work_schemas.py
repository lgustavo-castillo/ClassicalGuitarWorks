from __future__ import annotations

import hashlib
from datetime import datetime
from enum import Enum
from typing import Optional, Union

from pydantic import BaseModel, ConfigDict


class WorkRejectionReason(str, Enum):
    MISSING_TITLE = "missing_title"
    MISSING_MBID = "missing_mbid"


class RawWork(BaseModel):
    """Forma laxa, tal como llega de MusicBrainz — espejo casi literal del JSON Bronze."""

    model_config = ConfigDict(extra="allow")

    mbid: Optional[str] = None
    title: Optional[str] = None
    composer_name: str
    composer_mbid: str
    lote_id: int
    fetched_at: datetime


class ValidatedWork(BaseModel):
    natural_key: str  # MusicBrainz work MBID
    title: str
    composer_name: str
    composer_mbid: str
    content_hash: str
    lote_id: int
    fetched_at: datetime


class WorkQuarantineRecord(BaseModel):
    natural_key: str
    reason: WorkRejectionReason
    detail: str
    lote_id: int
    fetched_at: datetime
    raw: dict


def _content_hash(title: str, composer_name: str) -> str:
    return hashlib.sha256(f"{title}|{composer_name}".encode("utf-8")).hexdigest()


def apply_work_contract(raw: RawWork) -> Union[ValidatedWork, WorkQuarantineRecord]:
    """Valida un registro crudo de work (MusicBrainz) contra el contrato de Silver."""
    raw_dict = raw.model_dump(mode="json")

    if not raw.mbid:
        return WorkQuarantineRecord(
            natural_key=raw.title or "(sin título)",
            reason=WorkRejectionReason.MISSING_MBID,
            detail="El registro no trae MBID de MusicBrainz",
            lote_id=raw.lote_id,
            fetched_at=raw.fetched_at,
            raw=raw_dict,
        )

    if not raw.title or not raw.title.strip():
        return WorkQuarantineRecord(
            natural_key=raw.mbid,
            reason=WorkRejectionReason.MISSING_TITLE,
            detail="El registro no trae título",
            lote_id=raw.lote_id,
            fetched_at=raw.fetched_at,
            raw=raw_dict,
        )

    return ValidatedWork(
        natural_key=raw.mbid,
        title=raw.title,
        composer_name=raw.composer_name,
        composer_mbid=raw.composer_mbid,
        content_hash=_content_hash(raw.title, raw.composer_name),
        lote_id=raw.lote_id,
        fetched_at=raw.fetched_at,
    )
