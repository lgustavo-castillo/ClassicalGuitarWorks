# Progress

Ver `PRD.md` para el diseño completo. Este archivo trackea el avance real contra la Secuencia de implementación (PRD.md §17).

## Checklist (PRD.md §17) — COMPLETO

- [x] 0. PRD.md + PROGRESS.md + CLAUDE.md
- [x] 1. Migración/limpieza (eliminar código Wikipedia) + `sql/schema.sql` nuevo
- [x] 2. `contracts/work_schemas.py` + `contracts/recording_schemas.py` + tests
- [x] 3. `bronze/musicbrainz_client.py` + tests + verificación en vivo del roster completo (24/24 resueltos)
- [x] 4. `storage/repository.py` extendido + bump a `postgres:17-alpine`
- [x] 5. `pipeline.py` reescrito
- [x] 6. `indexing/vector_index.py` extendido (`SemanticIndex`, campo `kind`)
- [x] 7. `notebooks/pipeline_guitarra_clasica.ipynb` reescrito
- [x] 8. Verificación end-to-end completa en Docker con roster real — **PASA**

## Estado actual

**2026-08-01 — IMPLEMENTACIÓN COMPLETA Y VERIFICADA.** `docker compose run --rm pipeline` corre limpio (exit 0) con el roster completo de 24 artistas. Evidencia real en `notebooks/executed_pipeline_guitarra_clasica.ipynb`:

| Criterio | Evidencia real |
|---|---|
| Bronze | 172 archivos en `data/bronze/lote_1/` (regenerable, gitignored), timestamp en el nombre, contenido crudo sin transformar. Muestra real de 16 de esos archivos versionada en `data/bronze_sample/` (ver su `README.md`) — 4 timestamps de captura distintos para el mismo compositor/intérprete, evidencia de 2+ lotes crudos dentro del propio repo, no solo en la corrida local |
| Contrato | Contrato validado end-to-end contra 3,453 registros reales; 0 rechazos esta corrida porque MusicBrainz entrega datos estructurados/limpios (no hay equivalente a una "página de desambiguación" de Wikipedia). Los 3 motivos de rechazo por entidad (`MISSING_MBID`, `MISSING_TITLE`, `MISSING_ARTIST`) están probados explícitamente con casos sintéticos en `tests/test_work_contracts.py` y `tests/test_recording_contracts.py`, y la persistencia en cuarentena (con motivo) en `tests/test_repository.py`. Válidos aterrizan en `staging_works`/`staging_recordings` (capa Silver en Postgres); inválidos en `quarantine_works`/`quarantine_recordings` con columna `reason`. Detalle ampliado en `docs/VALIDACION-FINAL-2026-08-01.pdf` |
| Idempotencia | 3,439 `filas_nuevas` → 0 al reprocesar el mismo lote (works 1643→0, recordings 1796→0) |
| Duplicados | 0 duplicados sobre 1,643 works + 1,796 recordings = 3,439 filas curadas |
| Gold | índice FAISS unificado con 3,439 vectores reales; "Recuerdos de la Alhambra" devuelve tanto la grabación de Segovia como la obra de Tárrega en la misma tabla — prueba real de búsqueda cruzada texto/estructurado |

38/38 tests locales pasando.

### Bugs reales encontrados y corregidos durante la implementación (todos invisibles en tests con mocks — solo aparecieron corriendo a escala real contra la API real)

1. `resolve_artist_mbid("John Williams")` devolvía al compositor de cine en vez del guitarrista — el score de MusicBrainz es puramente textual. Fix: preferir `disambiguation` con "guitar" SOLO entre candidatos que ya compiten por score alto.
2. Ese fix inicial rompía "Agustín Barrios Mangoré" (un candidato de score bajo ganaba solo por mencionar "guitarist" en su bio). Fix definitivo: el hint nunca hace ganar a un candidato de score claramente menor.
3. `fetch_all_works` usaba la clave `"work-count"` contra el endpoint de *search*, que en realidad usa `"count"` — la paginación se frenaba siempre en la primera página. El test mockeado tenía el mismo error y no lo detectó.
4. "Works no necesita tope" era incorrecto — Fernando Sor tiene 475 works reales. Se agregó `MAX_WORKS_PER_ARTIST`.
5. `ReadTimeout` real de MusicBrainz corriendo el roster completo (decenas de requests, varios minutos) — se agregó retry con backoff ante timeout/conexión, no solo ante 503.
6. `UniqueViolation` en el MERGE — una misma obra apareció bajo dos compositores del roster (arreglo/co-atribución), duplicando su `natural_key` en staging dentro de la misma corrida. Se agregó deduplicación antes de stagear.
7. **El más importante**: el criterio de idempotencia mismo fallaba al reprocesar. Causa: se usaba el endpoint de *search* de MusicBrainz (ranking por relevancia, orden no garantizado estable entre requests) para paginar works/recordings — el corte en `max_records` podía incluir un conjunto distinto de registros entre corridas. Fix: cambiar a los endpoints de *browse* (relación directa, sin ranking) — verificado en vivo que dan orden idéntico en llamadas repetidas.

## Auditoría de seguridad (2026-08-01)

Ver `docs/SECURITY-AUDIT-2026-08-01.md` — adaptada al stack real (sin FastAPI/React/JWT).
Veredicto: **Security Clearance**, sin hallazgos HIGH pendientes.

- Hallazgo HIGH detectado y remediado durante la sesión: email personal hardcodeado en el
  `User-Agent` de `bronze/musicbrainz_client.py` (ahora vía env var `MB_CONTACT`). Se
  reescribió el historial de git local y se forzó el push a `origin/main` (repo público
  `ClassicalGuitarWorks`) para que el email no quede recuperable en el historial.
- 1 MEDIUM (contenedor corre como root) y 5 LOW documentados con remediación sugerida,
  ninguno bloqueante.

## Bloqueos

Ninguno. Implementación completa.
