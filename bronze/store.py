from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List

BRONZE_ROOT = Path(__file__).resolve().parent.parent / "data" / "bronze"


def _slugify(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")


def write_bronze_pages(pages: List[dict], lote_id: int, kind: str, artist_slug: str, root: Path = BRONZE_ROOT) -> Path:
    """Escribe cada página cruda de respuesta de la API tal cual llegó (sin
    transformar) a un archivo JSON individual con timestamp. A esta escala
    (miles de registros), un archivo por registro es innecesario y lento a
    nivel de filesystem — la unidad de captura es la página de respuesta
    (hasta 100 registros cada una), no el registro individual. Sigue siendo
    fiel al principio de Bronze = crudo e intacto: cada archivo ES la
    respuesta JSON real de MusicBrainz. Append-only: reprocesar un lote agrega
    archivos nuevos, nunca sobreescribe los anteriores."""
    lote_dir = root / f"lote_{lote_id}"
    lote_dir.mkdir(parents=True, exist_ok=True)

    slug = _slugify(artist_slug)
    for i, page in enumerate(pages):
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        path = lote_dir / f"{kind}_{slug}_page{i}__{ts}.json"
        path.write_text(
            json.dumps(page, default=str, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return lote_dir
