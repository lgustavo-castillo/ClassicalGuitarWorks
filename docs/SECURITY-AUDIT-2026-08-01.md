# Security Audit — Mod1 (2026-08-01)

## Nota sobre el alcance de este audit

La tarea original que disparó este audit describe una aplicación **FastAPI + React** con
`backend/app/auth.py`, `frontend/src/`, JWT, roles admin, `docs/system-heartbeat.md` y
`docs/ARCHITECTURE.md`. **Ninguno de esos artefactos existe en este repositorio.** Mod1 es
un pipeline de datos (arquitectura medallón Bronze→Silver→Gold sobre MusicBrainz, ver
`PRD.md`), sin servidor HTTP, sin frontend, sin autenticación ni usuarios. Este documento
reinterpreta cada sección del checklist original contra lo que **sí** existe acá — las
secciones que no aplican se marcan explícitamente como N/A en vez de omitirse, para dejar
constancia de que se consideraron.

## 1. Mapeo de la superficie de ataque

- No hay API HTTP expuesta. El "servicio" es un job batch (`docker compose run --rm pipeline`)
  que ejecuta `notebooks/pipeline_guitarra_clasica.ipynb` de punta a punta y termina.
- Único sistema externo consumido (no expuesto, solo consumido por nosotros):
  `musicbrainz.org/ws/2/*` — API pública, sin autenticación, de solo lectura.
- Persistencia: Postgres 17 vía `docker-compose`, volumen nombrado `pgdata`, puerto `5432`
  publicado al host.
- Fuente de verdad de qué está activo: `PRD.md` §8 (layout del repo) y `PROGRESS.md`
  (checklist de implementación) — no existen `docs/system-heartbeat.md` ni
  `docs/ARCHITECTURE.md` en este proyecto.
- No hay JWT, sesiones, ni roles — no existe concepto de usuario en este sistema.

## 2. Escaneo de secretos y hardcoding

- **Hallazgo ya remediado durante esta sesión, antes de este audit formal**: el email
  personal del autor estaba hardcodeado en texto plano en el header `User-Agent` de
  `bronze/musicbrainz_client.py`. Se corrigió reemplazándolo por la variable de entorno
  `MB_CONTACT` (default no identificable `"course-exercise"`), y se **reescribió el
  historial de git y se forzó el push** al remoto público (`ClassicalGuitarWorks`) para que
  el email no quede recuperable vía `git log -p` / `git blame`. Verificado con
  `git log -p --all | grep gustt097` → 0 coincidencias, tanto en local como en `origin/main`.
- `.env` nunca fue trackeado en git (`git log --all -- .env` → vacío) y está en `.gitignore`.
- `.env` también está excluido del *build context* de Docker vía `.dockerignore` — evita
  hornear secretos dentro de la imagen si alguna vez se agregara algo sensible a `.env`.
- `POSTGRES_PASSWORD=guitar_pass` es un default de desarrollo local documentado en
  `.env.example`, no una credencial real — aceptable para el alcance de este proyecto
  (pipeline académico, un solo entorno local), ver hallazgo LOW en §3 sobre el puerto
  publicado.
- No aplica `SECRET_KEY` / `backend/app/auth.py` — no existe sistema de autenticación en
  este proyecto.

## 3. Auditoría de configuración

| Ítem del checklist original | Aplica | Resultado |
|---|---|---|
| CORS (`allow_origins`) | No | N/A — no hay servidor HTTP |
| `/docs` y `/redoc` de FastAPI | No | N/A — no hay FastAPI |
| Duración/revocación de JWT | No | N/A — no hay auth |
| `.gitignore` cubre lo necesario | Sí | Ver detalle abajo |

**Gitignore real del proyecto** (`.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.env`,
`data/bronze/`, `data/gold/`, `.ipynb_checkpoints/`, `*.egg-info/`, `.DS_Store`) cubre lo
relevante para este stack: no hay `node_modules/`/`dist/` porque no hay frontend, no hay
`*.db` porque la persistencia es Postgres en un volumen Docker, no un archivo local.

- **LOW** — `.claude/settings.local.json` no se trackea solo gracias al `core.excludesFile`
  global de esta máquina (`~/.config/git/ignore`), **no** por el `.gitignore` del propio
  repo. En otra máquina o para un colaborador que clone el repo, ese archivo sí quedaría
  sujeto a `git add -A`.
- **LOW** — `docker-compose.yml` publica Postgres en `"5432:5432"` (todas las interfaces),
  con la password de desarrollo por defecto. Aceptable en una laptop aislada; sería un
  problema si el compose se corriera alguna vez en un host con red compartida.
- **LOW/MEDIUM** — el `Dockerfile` no declara `USER`, por lo que el contenedor `pipeline`
  corre como `root`.
- **LOW** — `requirements.txt` fija versiones con `>=`, no exactas — build no 100%
  reproducible, riesgo de supply chain si una dependencia transitiva publica una versión
  con un problema.

## 4. Análisis de vulnerabilidades en dependencias (SCA)

- **Backend (único stack real de este proyecto)**: se instaló y corrió `pip-audit` sobre el
  entorno virtual del proyecto (`pip-audit -r requirements.txt` falla por conflicto de
  resolución esperado — `torch` debe instalarse primero desde el índice CPU, tal cual ya
  documenta el propio `Dockerfile`; se auditó en su lugar el entorno ya instalado, cobertura
  equivalente):

  ```
  Found 6 known vulnerabilities in 1 package
  Name Version ID              Fix Versions
  ---- ------- --------------- ------------
  pip  25.2    PYSEC-2026-196  26.1.2
  pip  25.2    PYSEC-2026-1795 25.3
  pip  25.2    PYSEC-2026-1796 26.0
  pip  25.2    PYSEC-2026-2875 26.1
  pip  25.2    PYSEC-2026-2876 26.1
  ```

  **0 vulnerabilidades** en las dependencias reales del proyecto (`requests`, `pydantic`,
  `sentence-transformers`, `faiss-cpu`, `psycopg[binary]`, `pandas`, `numpy`, `nbconvert`,
  `ipykernel`, `pytest`, `pytest-cov`, `torch`). El único hallazgo es `pip` mismo (la
  herramienta de instalación, no una dependencia empaquetada en el runtime) — **LOW**.

- **Frontend**: N/A — no existe `frontend/` ni `package.json` en este repositorio.

## 5. Análisis estático de seguridad (SAST)

- **SQL Injection**: revisados `storage/repository.py` (241 líneas) y `storage/db.py`
  completos. **100% de las queries usan parámetros** (`%s` / `%(nombre)s`) vía `psycopg` —
  cero interpolación de f-strings o concatenación de valores externos dentro de SQL.
  `ensure_schema()` ejecuta `sql/schema.sql` como DDL estático versionado en el propio repo
  (no es input externo), por lo que no es una superficie de inyección. ✅
- **XSS**: N/A — no hay frontend, no hay `dangerouslySetInnerHTML` ni `innerHTML`.
- **Autorización de endpoints admin**: N/A — no hay endpoints ni roles.
- **Privacidad entre usuarios**: N/A — no hay modelo de usuarios/partidos/predicciones; los
  datos son el catálogo público de MusicBrainz, sin PII de terceros.
- **Hallazgo adicional, fuera del checklist original pero relevante para este stack**:
  `bronze/musicbrainz_client.py:78` construye un query Lucene embebiendo el nombre del
  artista sin escapar (`f'"{name}"'`) — inyección de sintaxis Lucene hacia el buscador
  público de MusicBrainz. **Severidad LOW**: los nombres provienen únicamente del roster
  hardcodeado en `pipeline.py`/`PRD.md` §6, no hay ninguna ruta de input de usuario o de red
  en este pipeline batch; el peor caso posible es manipular resultados de una búsqueda de
  solo lectura contra un sistema externo, no comprometer este sistema.
- **Path traversal**: `bronze/store.py:_slugify()` sanitiza el nombre del artista a
  `[A-Za-z0-9_]` antes de usarlo en el nombre de archivo (`re.sub(r"[^A-Za-z0-9]+", "_",
  name)`) — sin riesgo de escapar `data/bronze/`. ✅
- No se encontró `eval`/`exec`/`pickle`/`subprocess`/`os.system` en ningún módulo propio
  (`bronze/`, `contracts/`, `storage/`, `embeddings/`, `indexing/`, `pipeline.py`). ✅
- El `Dockerfile` hace `COPY . .` **después** de que `.dockerignore` excluye `.env` — los
  secretos no quedan horneados dentro de la imagen. ✅

## 6. Matriz de severidad

### HIGH
Ninguno pendiente. El único hallazgo HIGH real detectado en esta sesión — email personal
del autor expuesto en el `User-Agent` y en el historial de git de un repo público — ya fue
remediado y verificado (código corregido, historial reescrito, push forzado al remoto)
**antes** de este audit formal. Ver §2.

### MEDIUM
| # | Hallazgo | Archivo | Remediación sugerida |
|---|---|---|---|
| M1 | El contenedor `pipeline` corre como `root` (sin `USER` en el Dockerfile) | `Dockerfile` | Agregar `RUN useradd -m appuser` y `USER appuser` antes del `CMD`, ajustando permisos de `/app` |

### LOW
| # | Hallazgo | Archivo | Remediación sugerida |
|---|---|---|---|
| L1 | Postgres publicado en `0.0.0.0:5432` con password de dev por defecto | `docker-compose.yml` | Cambiar a `"127.0.0.1:5432:5432"`, o quitar el mapeo de puerto por completo (el servicio `pipeline` ya lo alcanza por la red interna de compose sin necesidad de publicarlo al host) |
| L2 | Dependencias sin versión exacta (`>=`) | `requirements.txt` | Fijar versiones exactas o generar un lockfile (`pip-compile`/`uv pip compile`) para builds reproducibles y auditables |
| L3 | `pip` 25.2 con 6 CVEs conocidas (herramienta de build, no dependencia runtime) | entorno virtual | `pip install --upgrade pip` en el `Dockerfile`/`venv` |
| L4 | `.claude/` solo se ignora vía config global de esta máquina, no vía el `.gitignore` del repo | `.gitignore` | Agregar `.claude/settings.local.json` (o `.claude/`) al `.gitignore` del proyecto para que la protección viaje con el repo |
| L5 | Inyección de sintaxis Lucene hacia la búsqueda de MusicBrainz (`f'"{name}"'` sin escapar) | `bronze/musicbrainz_client.py:78` | Escapar comillas dobles en `name` antes de interpolar, o usar el parámetro `query` de forma estructurada; impacto real bajo porque no hay input externo en este pipeline |

## Lo que está bien ✅

- Todas las queries SQL parametrizadas de punta a punta — cero concatenación de inputs en
  `storage/repository.py` y `storage/db.py`.
- `.env` nunca commiteado (ni ahora ni en el historial), excluido tanto de git como del
  build context de Docker.
- Sanitización de nombres de archivo (`_slugify`) previene path traversal al escribir
  páginas Bronze.
- Sin `eval`/`exec`/`pickle`/`subprocess`/`os.system` en ningún módulo propio.
- **0 vulnerabilidades** en las dependencias runtime reales del proyecto (`pip-audit`).
- El único hallazgo HIGH real de esta sesión (email personal en `User-Agent`, expuesto en
  el historial de un repo público) fue detectado, corregido y su historial reescrito +
  forzado en el remoto **antes** de este audit — no queda pendiente.
- Clave natural = MBID (identificador global inmutable de MusicBrainz) para idempotencia,
  sin ambigüedad ni necesidad de heurísticas de deduplicación frágiles.

## Veredicto de seguridad

**No hay hallazgos HIGH sin corregir.** El reporte contiene únicamente 1 MEDIUM y 5 LOW,
todos con remediación sugerida y ninguno bloqueante para este proyecto (pipeline batch
local/educativo, sin datos de usuarios ni superficie de red expuesta más allá de un
Postgres de desarrollo).

**✅ Security Clearance otorgado.** Se recomienda atender M1 (usuario no-root en Docker)
antes de cualquier escenario donde este contenedor corra en un host compartido, pero no
bloquea el uso actual del pipeline.
