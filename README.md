# Arquitectura Medallón — Búsqueda Semántica sobre Guitarra Clásica

Pipeline Bronze → Silver → Gold, ejecutado de punta a punta vía `docker-compose`.

## Fuente de datos

MusicBrainz API (`musicbrainz.org/ws/2/{artist,work,recording}`), sin autenticación — solo un header `User-Agent` descriptivo y rate limit de 1 req/s. Roster de compositores e intérpretes de guitarra clásica, resuelto a MBID en dos pasos (artista → works/recordings por `arid`). Ver el PRD para el detalle completo del diseño.

## Ejecutar

```bash
docker compose build pipeline
docker compose run --rm pipeline
```

Esto levanta Postgres (con healthcheck), construye la imagen del pipeline (torch CPU + `sentence-transformers` + `faiss-cpu`), y ejecuta `notebooks/pipeline_guitarra_clasica.ipynb` de punta a punta vía `jupyter nbconvert --execute`, guardando el notebook ejecutado — con las evidencias de los 5 criterios de aceptación — en `notebooks/executed_pipeline_guitarra_clasica.ipynb`.

Para demostrar idempotencia también entre invocaciones separadas de `docker-compose` (no solo dentro de una corrida), se puede volver a correr el segundo comando sin borrar el volumen (`docker compose run --rm pipeline`, sin `-v` en ningún `down`).

## Estructura

- `bronze/` — cliente de la API de MusicBrainz (resolución de MBID, paginación, rate limit) + escritura de páginas crudas con timestamp (append-only)
- `contracts/` — contratos Pydantic (Silver) para `works` y `recordings`: válidos vs. cuarentena con motivo
- `storage/` — conexión a Postgres, staging + MERGE idempotente por clave natural (MBID), con detección de cambios
- `embeddings/` + `indexing/` — embeddings (`all-MiniLM-L6-v2`) + índice FAISS unificado (Gold), campo `kind` (`work`/`recording`)
- `pipeline.py` — orquesta Bronze → Silver → staging+MERGE para un lote, para ambas entidades
- `notebooks/` — notebook de evidencia, entregable principal
- `tests/` — pytest; los tests de `storage` necesitan Postgres accesible (se saltan si no lo está)
- `data/bronze_sample/` — muestra real y versionada de la salida Bronze (16 páginas JSON, 4 timestamps de captura distintos); el directorio completo (`data/bronze/`, regenerado por cada corrida) y `data/gold/` están en `.gitignore` por ser derivables — ver `data/bronze_sample/README.md`

## Desarrollo local

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
docker compose up -d postgres
.venv/bin/pytest tests/
```

Nota: en macOS Intel + Python 3.13, `sentence-transformers`/`torch` no tienen wheel disponible (PyTorch dejó de publicar builds x86_64 para macOS) — esa parte del pipeline se verifica dentro del contenedor Docker (Linux), no en el `.venv` local.
