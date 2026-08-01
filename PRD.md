# PRD: Arquitectura Medallón — Búsqueda Semántica sobre Guitarra Clásica (MusicBrainz)

> **Pivote de arquitectura**: la implementación previa (Bronze/Silver/Gold sobre Wikipedia, 23 tests, verificada end-to-end en Docker) se reemplaza por completo por una única fuente — **MusicBrainz** — con volumen real (miles de registros). No se mantienen ambas fuentes: Wikipedia se elimina, no queda como opción secundaria. Ver §15 para el detalle exacto de qué se borra del código actual.

## 1. Objetivo

Arquitectura medallón (Bronze → Silver → Gold) local, reproducible vía `docker-compose`, sobre una única fuente pública real de volumen genuino, con:

- Ingesta cruda auditable, sin autenticación.
- Contrato de datos explícito con cuarentena motivada.
- Carga idempotente por clave natural (staging + MERGE).
- Índice vectorial con miles de registros reales, consultable de verdad.

## 2. Requisitos (sin cambios desde el inicio)

1. **Bronze**: ingesta cruda desde una API pública real, sin autenticación. Al menos dos lotes, intactos, con timestamp.
2. **Silver**: contrato de datos (Pydantic). Válidos vs. inválidos, con motivo de rechazo.
3. **Carga idempotente**: staging + MERGE/UPSERT por clave natural. Reprocesar el mismo lote → `filas_nuevas = 0`.
4. **Gold**: embeddings + índice vectorial + función de búsqueda semántica.
5. **Entregable**: script(s) + `docker-compose`, ejecutado de punta a punta al menos dos veces sobre el mismo lote, con evidencia de que no hay duplicados y de que la búsqueda funciona.

## 3. Criterios de aceptación (sin cambios)

| Criterio | Mínimo |
|---|---|
| Bronze | 2+ lotes crudos, timestamp, sin transformar |
| Contrato | validación explícita, cuarentena con motivo |
| Idempotencia | reproceso da `filas_nuevas = 0` |
| Duplicados | `COUNT(*) > 1` por clave natural = 0 filas |
| Gold | índice vectorial funcional, 1+ consulta semántica demostrada |

## 4. Fuente de datos: MusicBrainz API

`https://musicbrainz.org/ws/2/{artist,work,recording}/` — JSON, sin autenticación (solo `User-Agent` descriptivo, misma buena práctica que antes). **Verificado en vivo**: `query=artist:"Andrés Segovia"` contra el endpoint `recording` devuelve `count: 2017` — más de dos mil grabaciones catalogadas para un solo intérprete real. **Límite de tasa verificado**: 1 request/segundo por IP para uso no autenticado (política pública de MusicBrainz; excederlo da 503).

## 5. Diseño en dos niveles: `works` + `recordings`

Ambos vienen del mismo MusicBrainz, pero representan cosas distintas y a distinta escala:

- **`curated_works`**: la composición en sí (ej. "Recuerdos de la Alhambra" como obra, independiente de quién la haya grabado). Catálogo — volumen moderado (decenas por compositor).
- **`curated_recordings`**: una grabación/interpretación específica de una obra, por un artista específico. Volumen real — cientos a miles por artista (verificado: 2017 para Segovia solo).

Es una fuente, dos entidades — no dos intentos de resolver lo mismo. `works` da la capa "catálogo/qué obras existen", `recordings` da el volumen real para "consultar de verdad".

**Resolución en dos pasos, no búsqueda de texto libre directa**: primero se resuelve cada nombre del roster (§6) a su `artist` MBID vía `GET /ws/2/artist/?query="{nombre}"` (evita falsos positivos — probé una búsqueda de texto libre por `composer:"Fernando Sor"` y el primer resultado fue basura con título literal `"Composer"`, un problema de parseo de la búsqueda Lucene de MusicBrainz con ese formato de query). Con el MBID del artista ya resuelto, `works`/`recordings` se consultan por `arid:<mbid>` — filtro estructurado, sin ambigüedad de texto.

## 6. Roster de compositores/intérpretes (a verificar cada uno contra la API real durante la implementación, mismo rigor que se aplicó antes a los títulos de Wikipedia)

```python
COMPOSITORES = ["Fernando Sor", "Francisco Tárrega", "Dionisio Aguado", "Agustín Barrios Mangoré",
                 "Heitor Villa-Lobos", "Mauro Giuliani", "Ferdinando Carulli", "Napoléon Coste",
                 "Matteo Carcassi", "Miguel Llobet", "Manuel Ponce", "Joaquín Rodrigo",
                 "Joaquín Turina", "Mario Castelnuovo-Tedesco", "Leo Brouwer"]

INTERPRETES = ["Andrés Segovia", "Julian Bream", "John Williams", "Christopher Parkening",
                "Manuel Barrueco", "Narciso Yepes", "Pepe Romero", "David Russell", "Sharon Isbin"]
```

Cada nombre se resuelve a MBID en la implementación; los que no tengan presencia clara en MusicBrainz (o resulten ambiguos entre varios artistas homónimos) se documentan como excluidos con motivo, no se fuerza una coincidencia dudosa.

## 7. Volumen objetivo — deliberado, no accidental

`MAX_RECORDINGS_PER_ARTIST = 200` — con 9 intérpretes, hasta ~1,800 grabaciones. **Corrección hecha durante la implementación**: la suposición original de que "works no necesita tope — el volumen natural por compositor son decenas" era incorrecta — verificado en vivo que Fernando Sor solo tiene **475 works reales** catalogadas en MusicBrainz. Se agregó `MAX_WORKS_PER_ARTIST = 150` con el mismo espíritu que el tope de recordings: con 15 compositores, hasta ~2,250 works. Total combinado: hasta ~4,000 registros reales, tope explícito en ambas entidades, no scraping sin límite.

## 8. Layout del repo (reemplaza el de la Parte 1 anterior)

```
Mod1/
├── .env.example  .gitignore  README.md  PRD.md  PROGRESS.md  CLAUDE.md
├── docker-compose.yml  Dockerfile  requirements.txt
├── pipeline.py                       # run_pipeline(conn, lote_id, artist_names) -> dict
├── bronze/{musicbrainz_client.py, store.py}
├── contracts/{work_schemas.py, recording_schemas.py}
├── storage/{db.py, repository.py}
├── embeddings/encoder.py             # se reutiliza tal cual (MiniLM, sin cambios)
├── indexing/vector_index.py          # se reutiliza el mismo patrón, extendido a dos "kind"
├── sql/schema.sql
├── data/                             # gitignored, bind-mount de bronze
├── notebooks/pipeline_guitarra_clasica.ipynb
└── tests/{test_work_contracts, test_recording_contracts, test_musicbrainz_client, test_repository, test_vector_index}.py
```

## 9. Bronze — `bronze/musicbrainz_client.py`

```python
MB_API_URL = "https://musicbrainz.org/ws/2"
RATE_LIMIT_SECONDS = 1.0   # verificado: política pública de MusicBrainz

def resolve_artist_mbid(name: str) -> dict | None:
    # GET /ws/2/artist/?query="{name}"&fmt=json — toma el primer match de score alto
    ...

def fetch_works_page(artist_mbid: str, offset: int, limit: int = 100) -> dict:
    # GET /ws/2/work/?query=arid:{artist_mbid}&fmt=json&limit=&offset=
    ...

def fetch_recordings_page(artist_mbid: str, offset: int, limit: int = 100) -> dict:
    # GET /ws/2/recording/?query=arid:{artist_mbid}&fmt=json&limit=&offset=
    ...
```

Un `time.sleep(RATE_LIMIT_SECONDS)` antes de cada request (o backoff exponencial ante 503). Mismo `User-Agent` descriptivo ya establecido en el proyecto.

**Bronze a escala — un archivo por página de respuesta, no por registro**: escribir miles de archivos JSON individuales es innecesario y lento a nivel de filesystem. Adaptación honesta del principio "Bronze = crudo e intacto": **un archivo por página de respuesta cruda** (hasta 100 registros cada uno, tal cual el JSON que devuelve MusicBrainz, sin transformar) — sigue siendo captura fiel e inmutable, solo que la unidad de captura es la página, no el registro individual. `data/bronze/lote_<id>/{works|recordings}_<artista>_page<N>__<timestamp>.json`.

## 10. Contrato Silver — dos contratos, mismo patrón que antes

`contracts/work_schemas.py` y `contracts/recording_schemas.py`, cada uno con la misma forma de 4 partes ya establecida: `Raw*` (laxo) → `apply_*_contract()` → `Validated*` | `*QuarantineRecord`.

```python
class WorkRejectionReason(str, Enum):
    MISSING_TITLE   = "missing_title"
    MISSING_MBID    = "missing_mbid"

class RecordingRejectionReason(str, Enum):
    MISSING_TITLE   = "missing_title"
    MISSING_ARTIST  = "missing_artist"
    MISSING_MBID    = "missing_mbid"
```

Clave natural en ambos casos = MBID (identificador global único que MusicBrainz mismo emite — cero ambigüedad, el caso más limpio posible para demostrar duplicados/idempotencia). Nota honesta: al ser datos estructurados y curados por MusicBrainz, se espera que la tasa de rechazo real sea baja (a diferencia de Wikipedia, no hay "página de desambiguación") — los `RejectionReason` funcionan más como red de seguridad estructural que como el corazón de la demostración, y eso está bien: el contrato debe existir y funcionar, no necesita generar muchos rechazos para ser válido.

## 11. Staging + MERGE idempotente (con las dos mejoras evaluadas antes)

Mismo patrón ya verificado (staging por lote + `MERGE INTO ... ON natural_key`), aplicado a `curated_works` y `curated_recordings`, con dos mejoras incorporadas desde el diseño (no como parche posterior):

- **Cuarentena idempotente**: `UNIQUE(natural_key, reason, lote_id)` + `INSERT ... ON CONFLICT DO UPDATE` en vez de `INSERT` plano — reprocesar el mismo lote no duplica filas de cuarentena.
- **MERGE con detección de cambios**: columna `content_hash` (sha256 de los campos relevantes), `WHEN MATCHED AND content_hash IS DISTINCT FROM ... THEN UPDATE`. Se sube `postgres:16-alpine` → `postgres:17-alpine` para poder usar `MERGE ... RETURNING merge_action()` y reportar `filas_nuevas` / `filas_actualizadas` / `filas_sin_cambio` como tres señales distintas de idempotencia, no solo una.

```sql
CREATE TABLE IF NOT EXISTS curated_works (
    id BIGSERIAL PRIMARY KEY,
    natural_key TEXT NOT NULL UNIQUE,      -- MusicBrainz work MBID
    title TEXT NOT NULL,
    composer_name TEXT NOT NULL,
    composer_mbid TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    lote_id INTEGER NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS curated_recordings (
    id BIGSERIAL PRIMARY KEY,
    natural_key TEXT NOT NULL UNIQUE,      -- MusicBrainz recording MBID
    title TEXT NOT NULL,
    artist_name TEXT NOT NULL,
    artist_mbid TEXT NOT NULL,
    work_mbid TEXT,                          -- puede no estar enlazado a un work
    length_ms INTEGER,
    first_release_date TEXT,
    content_hash TEXT NOT NULL,
    lote_id INTEGER NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- staging_works / staging_recordings: mismo shape sin first_seen_at/updated_at, con staged_at
-- quarantine_works / quarantine_recordings: natural_key, reason, detail, lote_id, fetched_at,
--                                            quarantined_at, raw_payload, UNIQUE(natural_key, reason, lote_id)
```

Evidencia de duplicados (por tabla): `SELECT natural_key, COUNT(*) FROM curated_recordings GROUP BY natural_key HAVING COUNT(*) > 1` → 0 filas esperado, ahora sobre miles de filas reales en vez de una docena — la prueba es la misma mecánica de siempre, pero a una escala donde "cero duplicados" realmente significa algo.

## 12. Gold — embeddings + índice unificado

**Se reutiliza `embeddings/encoder.py` sin cambios** (`all-MiniLM-L6-v2`, 384 dims, local, `normalize_embeddings=True`) — sin CLIP, sin imágenes, sin el problema de límite de tokens que motivó esa complejidad antes. El texto de cada `work`/`recording` es naturalmente corto (`"{título} — {compositor}"` / `"{título} — {artista}"`), encaja bien dentro de lo que MiniLM maneja cómodo (hasta 256 tokens).

`indexing/vector_index.py` se extiende (mismo archivo, no uno nuevo — ya no hace falta separar por modalidad): la clase gana un campo `kind` por entrada (`"work"` | `"recording"`) junto a la clave natural, para que un resultado de búsqueda diga de qué tabla viene. Un solo índice FAISS `IndexFlatIP(384)` sobre ambas, miles de vectores — sigue siendo exacto/brute-force (FAISS maneja esto sin problema a esta escala, no hace falta IVF/HNSW).

```python
def buscar_semantica(query: str, k: int = 5) -> list[dict]:
    # embebe la consulta con el mismo modelo, busca en el índice unificado,
    # devuelve [{"kind": "work"|"recording", "natural_key": ..., "score": ..., "titulo": ...}, ...]
```

## 13. Docker / docker-compose

Igual que antes en estructura (`postgres` + `pipeline`, healthcheck, volúmenes nombrados `pgdata`/`hf_cache`), simplificado en contenido: **sin `Pillow`, sin `pymupdf`** (ya no hay imágenes ni PDFs). `postgres:17-alpine` (por el `MERGE ... RETURNING merge_action()` de §11). El `Dockerfile` mantiene `libgomp1` (`faiss-cpu`) y el torch-CPU-primero (sigue siendo necesario para `sentence-transformers`/MiniLM). `--ExecutePreprocessor.timeout` en 1200s (margen prudente: paginar ~2,000-4,000 registros a 1 req/s son un par de minutos, más al ejecutarse dos veces para la prueba de idempotencia).

## 14. Notebook — solo orquestación y evidencia, cero lógica de negocio

Confirmando explícitamente el criterio: el notebook **no contiene lógica de negocio**. Todo el trabajo real vive en los módulos Python normales de §8 (`bronze/`, `contracts/`, `storage/`, `embeddings/`, `indexing/`, `pipeline.py`) — son código importable, testeado independientemente por `pytest` en `tests/`, sin depender del notebook para nada. El notebook solo:

1. Importa esos módulos (`from pipeline import run_pipeline`, etc.).
2. Llama las funciones con los parámetros del lote.
3. Imprime/muestra (`display(pd.DataFrame(...))`) los resultados como evidencia.

Estructura de celdas:
1. Setup + conexión a Postgres.
2. Definición del roster (§6) → `run_pipeline(lote_id=1, artist_names=...)` — primera corrida.
3. Evidencia Bronze: listado de páginas crudas con timestamp.
4. Evidencia Contrato: tablas de cuarentena (works + recordings).
5. Evidencia Idempotencia: segunda corrida del mismo lote; `filas_nuevas / filas_actualizadas / filas_sin_cambio`; `assert filas_nuevas == 0`.
6. Evidencia Duplicados: `GROUP BY natural_key HAVING COUNT(*) > 1` en ambas tablas; `assert` 0 filas.
7. Evidencia Gold: construir el índice unificado (miles de vectores), correr 2-3 búsquedas semánticas mostrando resultados mezclados `work`/`recording` con su `kind` visible.
8. Checklist final.

## 15. Migración — qué se elimina del código actual

La implementación previa (Wikipedia) está completa y funcionando, pero se reemplaza por completo, no queda como alternativa:

- **Eliminar**: `bronze/wikipedia_client.py`, `contracts/schemas.py` (versión Wikipedia), las tablas `staging_articles`/`curated_articles`/`quarantine_articles` de `sql/schema.sql`, las funciones correspondientes en `storage/repository.py`, `tests/test_contracts.py`, `tests/test_wikipedia_client.py`, el contenido actual de `notebooks/pipeline_guitarra_clasica.ipynb` y su ejecutado.
- **Se mantiene y reutiliza sin cambios**: `storage/db.py` (conexión/retry/`ensure_schema`), `embeddings/encoder.py` (MiniLM), el patrón general de `indexing/vector_index.py` (se extiende, no se reemplaza), `bronze/store.py` (se generaliza para escribir páginas crudas, ya no artículos individuales), la estructura de `docker-compose.yml`/`Dockerfile` (se ajustan dependencias, no la arquitectura de servicios).
- **Se reescribe**: `pipeline.py` (misma forma — `run_pipeline(conn, lote_id, ...) -> dict` con `filas_nuevas` — pero orquestando MusicBrainz en vez de Wikipedia), `sql/schema.sql`, `notebooks/pipeline_guitarra_clasica.ipynb`.

## 16. Arnés de ejecución: loop autónomo con heartbeat + contexto persistente entre sesiones

`/loop` en modo dinámico: cada heartbeat retoma el primer paso pendiente de §17, implementa y prueba tanto como pueda completarse con solidez, verifica contra el sistema real, reporta estado breve, se detiene solo cuando §18 pasa completa. El checklist y el PRD viven en este repo (no solo en el archivo de plan de la sesión de planificación ni en el `TodoWrite` en memoria, que se pierden si la sesión se cierra):

- **`PRD.md`** (este archivo) — fuente de verdad del diseño.
- **`PROGRESS.md`** — checklist vivo, actualizado en cada heartbeat.
- **`CLAUDE.md`** — cargado automáticamente por Claude Code al iniciar sesión en este directorio, apunta a los dos anteriores.

## 17. Secuencia de implementación

0. `PRD.md` + `PROGRESS.md` + `CLAUDE.md` — antes que cualquier código.
1. Migración/limpieza (§15) + `sql/schema.sql` nuevo.
2. `contracts/work_schemas.py` + `contracts/recording_schemas.py` + tests (lógica pura).
3. `bronze/musicbrainz_client.py` (resolución de MBID, paginación, rate limit) + tests con mock + verificación en vivo contra la API real para el roster completo de §6.
4. Extender `storage/repository.py`: CRUD de works/recordings, cuarentena idempotente, MERGE con detección de cambios. Bump a `postgres:17-alpine`.
5. `pipeline.py` reescrito.
6. Extender `indexing/vector_index.py` (campo `kind`); `embeddings/encoder.py` sin cambios.
7. `notebooks/pipeline_guitarra_clasica.ipynb` reescrito.
8. `requirements.txt`/`Dockerfile` ajustados (quitar Pillow/pymupdf si se habían agregado, confirmar `postgres:17-alpine` en compose).

Cada paso completado actualiza `PROGRESS.md`, como parte del propio heartbeat, no como tarea aparte.

## 18. Verificación end-to-end

1. `docker compose up --build` — corre el pipeline completo dos veces sobre el mismo lote (roster completo) dentro de una sola ejecución del notebook.
2. Código de salida 0 del servicio `pipeline` (los `assert` del notebook fallan la corrida si algo no cumple).
3. Inspeccionar el notebook ejecutado — cada sección debe mostrar evidencia real, con miles de filas en `curated_recordings`.
4. `pytest` local — tests de contratos/cliente/índice sin Docker; tests de repositorio se saltan si Postgres no está accesible.

## 19. Archivos críticos

- `bronze/musicbrainz_client.py` — resolución de MBID, paginación, rate limit
- `contracts/work_schemas.py`, `contracts/recording_schemas.py` — contratos Pydantic
- `storage/repository.py` — MERGE con detección de cambios, cuarentena idempotente
- `sql/schema.sql` — `curated_works`/`curated_recordings` + staging + quarantine
- `indexing/vector_index.py` — índice unificado con campo `kind`
- `notebooks/pipeline_guitarra_clasica.ipynb` — entregable, solo orquestación + evidencia
