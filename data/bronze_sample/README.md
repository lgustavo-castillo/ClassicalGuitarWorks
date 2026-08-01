# Muestra Bronze (evidencia versionada)

Estos 16 archivos son un **subconjunto real** de la salida cruda de Bronze —
copiados tal cual de `data/bronze/lote_1/` (que es el directorio completo,
regenerable, y por eso está en `.gitignore` junto con `data/gold/`: son datos
derivables, no fuente de verdad, y a escala completa (172 archivos, ~3,439
registros) engordarían el repo sin aportar nada que `docker compose run --rm
pipeline` no reproduzca).

Cubre un compositor (Fernando Sor, `works`) y un intérprete (Andrés Segovia,
`recordings`), con **4 timestamps de captura reales y distintos** por
página — evidencia de más de un lote crudo, tal cual llegó de la API de
MusicBrainz, sin transformar:

- `works_Fernando_Sor_page{0,1}__20260801T151343*.json` / `...T151613*.json` — implementación original (1ª pasada / reproceso)
- `works_Fernando_Sor_page{0,1}__20260801T162507*.json` / `...T162807*.json` — corrida de validación final (1ª pasada / reproceso)
- Mismo patrón para `recordings_Andrés_Segovia_page{0,1}`.

El contenido de cada archivo es el JSON crudo devuelto por
`GET /ws/2/{work|recording}?query=arid:{mbid}` — no se modificó nada al
copiarlo. Para el conjunto completo (todos los artistas del roster, 172
archivos), correr el pipeline localmente:

```
docker compose up --build -d postgres
docker compose run --rm pipeline
```

que regenera `data/bronze/lote_1/` completo con la misma estructura.
