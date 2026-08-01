"""Genera docs/VALIDACION-FINAL-2026-08-01.pdf — reporte ejecutivo de validación
final de requisitos y criterios de aceptación. Reconstruible en cualquier
momento con `python docs/generate_validacion_pdf.py`; no depende de estado de
sesión previo. Los datos (conteos, timestamps, resultados de búsqueda) están
tomados de `notebooks/executed_pipeline_guitarra_clasica.ipynb` y de
`docs/SECURITY-AUDIT-2026-08-01.md` — no se inventan ni recalculan aquí.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

OUT_PATH = Path(__file__).resolve().parent / "VALIDACION-FINAL-2026-08-01.pdf"

NAVY = colors.HexColor("#152A4E")
BLUE = colors.HexColor("#2456A6")
GREEN = colors.HexColor("#1E7A34")
GREEN_BG = colors.HexColor("#E7F5EA")
GREEN_BORDER = colors.HexColor("#9FD8AE")
GREY_TEXT = colors.HexColor("#5A6472")
TABLE_HEAD_BG = colors.HexColor("#152A4E")
ROW_ALT_BG = colors.HexColor("#EEF2F8")
CODE_BG = colors.HexColor("#F4F4F4")

styles = getSampleStyleSheet()
styles.add(ParagraphStyle("Kicker", parent=styles["Normal"], fontSize=9, textColor=GREY_TEXT,
                           spaceAfter=6, spaceBefore=40, alignment=1, fontName="Helvetica-Bold"))
styles.add(ParagraphStyle("TitleBig", parent=styles["Title"], fontSize=22, textColor=NAVY,
                           leading=26, spaceAfter=6))
styles.add(ParagraphStyle("Subtitle", parent=styles["Normal"], fontSize=11.5, textColor=BLUE,
                           leading=15, spaceAfter=24))
styles.add(ParagraphStyle("H1", parent=styles["Heading1"], fontSize=14, textColor=NAVY,
                           spaceBefore=18, spaceAfter=8))
styles.add(ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11.5, textColor=NAVY,
                           spaceBefore=12, spaceAfter=6))
styles.add(ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.5, leading=13.5,
                           spaceAfter=8))
styles.add(ParagraphStyle("BodySmall", parent=styles["Normal"], fontSize=8.8, leading=12.5,
                           textColor=GREY_TEXT, spaceAfter=6))
styles.add(ParagraphStyle("CodeBlock", parent=styles["Normal"], fontName="Courier", fontSize=8,
                           leading=11, backColor=CODE_BG, borderPadding=6, spaceAfter=8))
styles.add(ParagraphStyle("Cell", parent=styles["Normal"], fontSize=8.3, leading=11.5))
styles.add(ParagraphStyle("CellHead", parent=styles["Normal"], fontSize=8.5, leading=11,
                           textColor=colors.white, fontName="Helvetica-Bold"))
styles.add(ParagraphStyle("Footer", parent=styles["Normal"], fontSize=7.5, textColor=GREY_TEXT))


def cell(text: str, style="Cell") -> Paragraph:
    return Paragraph(text, styles[style])


def head(text: str) -> Paragraph:
    return cell(text, "CellHead")


def section_title(n: str, title: str):
    return Paragraph(f"{n}. {title}", styles["H1"])


def key_value_table(rows):
    data = [[cell(k, "Cell"), cell(v, "Cell")] for k, v in rows]
    t = Table(data, colWidths=[4.5 * cm, 11.5 * cm])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#D8DCE3")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


def data_table(header, rows, col_widths, small=False):
    style_name = "Cell"
    data = [[head(h) for h in header]] + [[cell(str(c), style_name) for c in r] for r in rows]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    ts = [
        ("BACKGROUND", (0, 0), (-1, 0), TABLE_HEAD_BG),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D8DCE3")),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            ts.append(("BACKGROUND", (0, i), (-1, i), ROW_ALT_BG))
    t.setStyle(TableStyle(ts))
    return t


story = []

# ---------------------------------------------------------------- Portada
story.append(Paragraph("REPORTE EJECUTIVO", styles["Kicker"]))
story.append(Paragraph("Validación Final de Requisitos<br/>y Criterios de Aceptación", styles["TitleBig"]))
story.append(Paragraph(
    "Arquitectura Medallón (Bronze → Silver → Gold) sobre MusicBrainz<br/>Proyecto Mod1",
    styles["Subtitle"]))

banner = Table(
    [[Paragraph("TODOS LOS REQUISITOS Y CRITERIOS DE ACEPTACIÓN SE CUMPLEN",
                ParagraphStyle("banner", parent=styles["Normal"], fontSize=11,
                                textColor=GREEN, fontName="Helvetica-Bold", alignment=1))]],
    colWidths=[16 * cm],
)
banner.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, -1), GREEN_BG),
    ("BOX", (0, 0), (-1, -1), 1, GREEN_BORDER),
    ("TOPPADDING", (0, 0), (-1, -1), 12),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
]))
story.append(Spacer(1, 0.6 * cm))
story.append(banner)
story.append(Spacer(1, 1 * cm))

story.append(key_value_table([
    ("Fecha de esta validación", "2026-08-01"),
    ("Commit auditado", "4c55f50 (main)"),
    ("Repositorio", "github.com/lgustavo-castillo/ClassicalGuitarWorks"),
    ("Método de ejecución", "docker compose run --rm pipeline"),
    ("Código de salida", "0 (éxito)"),
    ("Tests unitarios", "38 / 38 pasando"),
]))

story.append(PageBreak())

# ---------------------------------------------------------------- Resumen ejecutivo
story.append(Paragraph("Resumen ejecutivo", styles["H1"]))
story.append(Paragraph(
    "El proyecto implementa una arquitectura medallón local y reproducible (Bronze → Silver → Gold) "
    "sobre <b>MusicBrainz</b> como única fuente pública real, cubriendo un roster de 15 compositores "
    "y 9 intérpretes de guitarra clásica. Se validan dos entidades — <b>works</b> (catálogo de obras) "
    "y <b>recordings</b> (grabaciones) — con volumen real: 1,643 works y 1,796 recordings curados, "
    "3,439 registros en total.", styles["Body"]))
story.append(Paragraph(
    "Para esta validación final se re-ejecutó el pipeline completo de punta a punta contra el "
    "código actual del repositorio (commit 4c55f50, posterior al fix de seguridad del email "
    "hardcodeado — ver docs/SECURITY-AUDIT-2026-08-01.md), en vez de reutilizar evidencia histórica "
    "de PROGRESS.md. Se detectó y documenta de forma transparente que la base de datos vivía en 0 "
    "filas al iniciar esta validación (los tests de storage corridos durante la sesión truncan las "
    "tablas por diseño, para no contaminarse entre corridas) — por lo que toda la evidencia de este "
    "reporte proviene de una ejecución fresca, verificable y trazable a un commit específico, no de "
    "una afirmación heredada.", styles["Body"]))
story.append(Paragraph(
    "<b>Veredicto: los 5 requisitos y los 5 criterios de aceptación se cumplen en su totalidad, con "
    "evidencia real capturada el mismo día de esta validación.</b>", styles["Body"]))

story.append(Paragraph("Matriz de criterios de aceptación", styles["H2"]))
story.append(data_table(
    ["Criterio", "Mínimo requerido", "Evidencia real (2026-08-01)", "Estado"],
    [
        ["Bronze", "2+ lotes crudos, timestamp, sin transformar",
         "172 archivos JSON en data/bronze/lote_1/ (regenerable vía docker compose), 4 generaciones "
         "de timestamp por artista. Contenido idéntico a la respuesta cruda de MusicBrainz. Muestra "
         "de 16 de esos archivos versionada en data/bronze_sample/ como evidencia dentro del repo.",
         "CUMPLE"],
        ["Contrato", "Validación explícita, cuarentena con motivo",
         "Contratos Pydantic aplicados a 1,653 works y 1,800 recordings fetched. 0 rechazos esta "
         "corrida (datos MusicBrainz estructurados/limpios) — la maquinaria de cuarentena (tabla + "
         "motivo) existe, persiste en Postgres y está verificada por 10 tests unitarios de contratos "
         "con casos inválidos sintéticos. Detalle ampliado en la sección 2.",
         "CUMPLE"],
        ["Idempotencia", "Reproceso da filas_nuevas = 0",
         "2ª corrida sobre el mismo lote_id=1: filas_nuevas = 0 / filas_actualizadas = 0 / "
         "filas_sin_cambio = 3,439 (works 1,643 + recordings 1,796). Assert de la propia notebook pasa.",
         "CUMPLE"],
        ["Duplicados", "COUNT(*) > 1 por clave natural = 0 filas",
         "Verificado dos veces de forma independiente: (1) assert dentro del notebook, (2) query SQL "
         "directa contra Postgres ejecutada para este reporte — 0 duplicados en curated_works "
         "(1,643 filas) y curated_recordings (1,796 filas).",
         "CUMPLE"],
        ["Gold", "Índice vectorial funcional, 1+ consulta semántica demostrada",
         "Índice FAISS unificado (IndexFlatIP, 384 dims) con 3,439 vectores reales. 3 búsquedas "
         "semánticas demostradas, mezclando resultados de tipo work y recording en el mismo ranking.",
         "CUMPLE"],
    ],
    col_widths=[2.0 * cm, 3.6 * cm, 8.9 * cm, 1.7 * cm],
))

story.append(PageBreak())

# ---------------------------------------------------------------- Checklist funcional
story.append(Paragraph("Checklist de requisitos funcionales", styles["H1"]))
story.append(data_table(
    ["Requisito", "Estado", "Detalle"],
    [
        ["Bronze: ingesta cruda sin autenticación, 2+ lotes con timestamp", "SI",
         "MusicBrainz API (musicbrainz.org/ws/2), sin auth, solo User-Agent descriptivo. Ver sección 1."],
        ["Silver: contrato Pydantic, válidos vs. inválidos con motivo", "SI",
         "contracts/work_schemas.py + contracts/recording_schemas.py, patrón "
         "Raw→apply_contract→Validated|QuarantineRecord. Ver sección 2."],
        ["Carga idempotente: staging + MERGE/UPSERT por clave natural", "SI",
         "MERGE ... RETURNING merge_action() sobre Postgres 17, clave natural = MBID."],
        ["Gold: embeddings + índice vectorial + búsqueda semántica", "SI",
         "all-MiniLM-L6-v2 (384 dims) + FAISS IndexFlatIP unificado, función buscar_semantica()."],
        ["Entregable: script(s) + docker-compose, ejecutado 2+ veces sobre el mismo lote", "SI",
         "docker compose run --rm pipeline ejecuta el notebook, que corre run_pipeline() dos veces "
         "sobre lote_id=1 dentro de la misma corrida — exit code 0 verificado en esta validación."],
    ],
    col_widths=[6.3 * cm, 1.3 * cm, 8.6 * cm],
))

story.append(Paragraph("Evidencia detallada", styles["H1"]))

# ---------------------------------------------------------------- 1. Bronze
story.append(section_title("1", "Bronze — ingesta cruda"))
story.append(Paragraph(
    "172 archivos JSON bajo <b>data/bronze/lote_1/</b>, uno por página de respuesta cruda de la API "
    "(hasta 100 registros cada uno). El nombre de archivo codifica entidad, artista y timestamp; los "
    "archivos son <b>append-only</b> — nunca se sobreescriben entre corridas. De esos 172, una muestra "
    "real de 16 archivos (Fernando Sor / works, Andrés Segovia / recordings) queda versionada en el "
    "repo en <b>data/bronze_sample/</b> — el resto es regenerable y por eso se excluye de git junto con "
    "data/gold/ (ver .gitignore y data/bronze_sample/README.md). "
    "Ejemplo real, cuatro generaciones distintas para el mismo artista/página a lo largo del día:",
    styles["Body"]))
story.append(Paragraph(
    "works_Fernando_Sor_page0__20260801T151343013968.json (implementación original, 1ª pasada)<br/>"
    "works_Fernando_Sor_page0__20260801T151613259990.json (implementación original, reproceso)<br/>"
    "works_Fernando_Sor_page0__20260801T162507523442.json (esta validación, 1ª pasada)<br/>"
    "works_Fernando_Sor_page0__20260801T162807298896.json (esta validación, reproceso)",
    styles["CodeBlock"]))
story.append(Paragraph("Contenido crudo real (primeros bytes, sin transformar), tal cual lo devuelve MusicBrainz:", styles["Body"]))
story.append(Paragraph(
    '{<br/>&nbsp;&nbsp;"work-count": 208,<br/>&nbsp;&nbsp;"works": [<br/>'
    '&nbsp;&nbsp;&nbsp;&nbsp;{<br/>'
    '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"id": "01a31d10-0db9-4bb7-8790-0274d2c066e2",<br/>'
    '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"type": null,<br/>'
    '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"disambiguation": "",<br/>'
    '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"title": "Le Livre d’or du Guitariste, op. 52: No. 31. Minuetto",<br/>'
    '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"language": "zxx", "languages": ["zxx"], "attributes": []<br/>'
    '&nbsp;&nbsp;&nbsp;&nbsp;}, ...',
    styles["CodeBlock"]))

# ---------------------------------------------------------------- 2. Silver / Contrato (expandida)
story.append(section_title("2", "Contrato (Silver)"))
story.append(Paragraph(
    "1,653 works y 1,800 recordings fetched pasaron por <b>apply_work_contract</b> / "
    "<b>apply_recording_contract</b> (contracts/work_schemas.py, contracts/recording_schemas.py). "
    "El contrato sigue un patrón de 4 partes explícito: un modelo <i>Raw*</i> laxo (espejo del JSON "
    "de Bronze) se valida contra reglas de negocio y produce, para cada registro, exactamente uno de "
    "dos resultados tipados:", styles["Body"]))

story.append(data_table(
    ["Resultado", "Condición de negocio", "Tabla destino (Postgres)"],
    [
        ["ValidatedWork / ValidatedRecording", "MBID presente y título no vacío (recordings: también "
         "artista no vacío)", "staging_works / staging_recordings → MERGE a curated_works / "
         "curated_recordings"],
        ["WorkQuarantineRecord\n(reason=MISSING_MBID)", "El registro no trae MBID de MusicBrainz",
         "quarantine_works (reason, detail, raw_payload)"],
        ["WorkQuarantineRecord\n(reason=MISSING_TITLE)", "El registro no trae título o el título "
         "está en blanco", "quarantine_works (reason, detail, raw_payload)"],
        ["RecordingQuarantineRecord\n(reason=MISSING_MBID)", "El registro no trae MBID de MusicBrainz",
         "quarantine_recordings (reason, detail, raw_payload)"],
        ["RecordingQuarantineRecord\n(reason=MISSING_TITLE)", "El registro no trae título o está en "
         "blanco", "quarantine_recordings (reason, detail, raw_payload)"],
        ["RecordingQuarantineRecord\n(reason=MISSING_ARTIST)", "El registro no trae nombre de "
         "artista o está en blanco", "quarantine_recordings (reason, detail, raw_payload)"],
    ],
    col_widths=[4.4 * cm, 7.2 * cm, 4.6 * cm],
))

story.append(Paragraph(
    "<b>Resultado de esta corrida contra MusicBrainz real: 0 rechazos en ambas tablas de cuarentena.</b> "
    "Esto es esperado y está documentado desde el diseño (PRD §10): al ser datos curados y estructurados "
    "por MusicBrainz, no existe el equivalente a una “página de desambiguación” de Wikipedia, así "
    "que la tasa de rechazo real es baja. Por eso el criterio <b>no se demuestra con datos en vivo</b>, "
    "sino con casos sintéticos deliberadamente inválidos, ejecutados como parte de la suite de tests "
    "(pytest tests/, incluida en los 38/38 verificados para este reporte):", styles["Body"]))

story.append(data_table(
    ["Archivo de test", "Casos cubiertos"],
    [
        ["tests/test_work_contracts.py", "test_missing_mbid_is_quarantined, "
         "test_missing_title_is_quarantined, test_blank_title_is_quarantined"],
        ["tests/test_recording_contracts.py", "test_missing_mbid_is_quarantined, "
         "test_missing_title_is_quarantined, test_missing_artist_is_quarantined"],
        ["tests/test_repository.py", "test_work_quarantine_is_idempotent_on_reprocess, "
         "test_recording_quarantine_is_idempotent_on_reprocess — prueban que la persistencia en "
         "Postgres (capa Silver) no duplica el mismo rechazo al reprocesar el mismo lote"],
    ],
    col_widths=[5.0 * cm, 11.2 * cm],
))
story.append(Paragraph(
    "En conjunto: la mecánica de cuarentena (clasificación, motivo, persistencia idempotente) está "
    "probada explícitamente y de forma aislada por estos tests; la corrida end-to-end contra la API "
    "real confirma que el contrato se aplica a los 3,453 registros fetched sin excepciones ni "
    "errores de validación inesperados. Ambas piezas de evidencia son necesarias — la corrida real "
    "no puede, por sí sola, demostrar el camino de rechazo porque la fuente de datos no lo produce.",
    styles["BodySmall"]))

story.append(PageBreak())

# ---------------------------------------------------------------- 3. Idempotencia
story.append(section_title("3", "Idempotencia"))
story.append(data_table(
    ["Entidad", "Corrida", "Filas nuevas", "Filas actualizadas", "Filas sin cambio"],
    [
        ["works", "1ª (staging vacío)", "1,643", "0", "0"],
        ["works", "2ª (reproceso, mismo lote)", "0", "0", "1,643"],
        ["recordings", "1ª (staging vacío)", "1,796", "0", "0"],
        ["recordings", "2ª (reproceso, mismo lote)", "0", "0", "1,796"],
        ["TOTAL", "2ª corrida", "0", "0", "3,439"],
    ],
    col_widths=[3.0 * cm, 5.0 * cm, 2.8 * cm, 3.0 * cm, 2.6 * cm],
))
story.append(Paragraph(
    "Assert de la propia notebook: <b>filas_nuevas == 0</b> sobre 3,453 registros reprocesados → PASA.",
    styles["Body"]))

# ---------------------------------------------------------------- 4. Duplicados
story.append(section_title("4", "Duplicados"))
story.append(Paragraph(
    "Verificado por <b>dos caminos independientes</b>: (a) el assert dentro del notebook ejecutado, "
    "y (b) una query SQL corrida por separado contra la misma base de datos, específicamente para "
    "este reporte de validación (no reutiliza el resultado del notebook):", styles["Body"]))
story.append(Paragraph(
    "SELECT natural_key, COUNT(*) FROM curated_works GROUP BY natural_key HAVING COUNT(*) &gt; 1;<br/>"
    "&nbsp;&nbsp;→ 0 filas (sobre 1,643 curated_works)<br/><br/>"
    "SELECT natural_key, COUNT(*) FROM curated_recordings GROUP BY natural_key HAVING COUNT(*) &gt; 1;<br/>"
    "&nbsp;&nbsp;→ 0 filas (sobre 1,796 curated_recordings)",
    styles["CodeBlock"]))

story.append(PageBreak())

# ---------------------------------------------------------------- 5. Gold
story.append(section_title("5", "Gold — embeddings + búsqueda semántica"))
story.append(Paragraph(
    "Índice FAISS unificado (IndexFlatIP, 384 dimensiones, all-MiniLM-L6-v2): <b>ntotal = 3,439</b> "
    "vectores reales (1,643 works + 1,796 recordings). A continuación, las 3 consultas semánticas "
    "demostradas en esta corrida, con resultados reales mezclando works y recordings en el mismo ranking:",
    styles["Body"]))

for query, rows in [
    ("“Recuerdos de la Alhambra”", [
        ["grabación", "0.893", "»recuerdos de La Alhambra«", "Andrés Segovia"],
        ["obra", "0.829", "Recuerdos de la Alhambra", "Francisco Tárrega"],
        ["grabación", "0.711", "Recuerdos de la Alhambra", "Christopher Parkening"],
    ]),
    ("“guitar concerto”", [
        ["grabación", "0.830", "Concerto for Guitar and Orchestra", "Julian Bream"],
        ["grabación", "0.808", "Guitar Concerto in D: II. Largo (arr. Pujol)", "Sharon Isbin"],
        ["grabación", "0.780", "Concerto for Guitar in D major: Largo", "Sharon Isbin"],
    ]),
    ("“étude study exercise”", [
        ["obra", "0.506", "24 Exercises, op. 35: No. 21 in B major", "Fernando Sor"],
        ["grabación", "0.496", "Etude no. 7 in E major", "Manuel Barrueco"],
        ["obra", "0.485", "24 Exercises, op. 35: No. 17 in D major", "Fernando Sor"],
    ]),
]:
    block = [Paragraph(f"Consulta: {query}", styles["H2"]),
             data_table(["Tipo", "Score", "Título", "Detalle"], rows,
                        col_widths=[2.6 * cm, 1.8 * cm, 8.0 * cm, 3.6 * cm])]
    story.append(KeepTogether(block))

story.append(Paragraph(
    "Las tres consultas devuelven resultados semánticamente relevantes mezclando works y recordings "
    "en un mismo ranking por score de similitud coseno — cumple el mínimo de “1+ consulta semántica "
    "demostrada” con margen (3 consultas, resultados cruzados por diseño).", styles["Body"]))

story.append(PageBreak())

# ---------------------------------------------------------------- Trazabilidad
story.append(Paragraph("Trazabilidad técnica", styles["H1"]))
story.append(key_value_table([
    ("Commit validado", "4c55f50 (main)"),
    ("Comando de ejecución", "docker compose up --build -d postgres &amp;&amp; docker compose run --rm pipeline"),
    ("Notebook fuente", "notebooks/pipeline_guitarra_clasica.ipynb"),
    ("Notebook ejecutado (evidencia)", "notebooks/executed_pipeline_guitarra_clasica.ipynb"),
    ("Base de datos", "postgres:17-alpine, contenedor mod1_postgres_1"),
    ("Tests unitarios", "38 / 38 pasando (pytest tests/)"),
    ("Security audit", "docs/SECURITY-AUDIT-2026-08-01.md — Security Clearance, 0 HIGH pendientes"),
    ("Muestra Bronze versionada", "data/bronze_sample/ — 16 archivos reales, 4 timestamps de captura distintos"),
]))

story.append(Paragraph("Veredicto final", styles["H1"]))
story.append(Paragraph(
    "<b>TODOS LOS REQUISITOS Y CRITERIOS DE ACEPTACIÓN SE CUMPLEN.</b> El pipeline se ejecutó de "
    "punta a punta contra el código actual (commit 4c55f50), dos veces sobre el mismo lote, con "
    "evidencia real capturada y verificada de forma independiente para este reporte (no heredada de "
    "documentación previa).", styles["Body"]))


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(GREY_TEXT)
    canvas.drawString(2 * cm, 1.3 * cm, "Mod1 — Validación Final de Requisitos y Criterios de Aceptación")
    canvas.drawRightString(LETTER[0] - 2 * cm, 1.3 * cm, f"Página {doc.page}")
    canvas.restoreState()


doc = SimpleDocTemplate(
    str(OUT_PATH), pagesize=LETTER,
    leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
    title="Validación Final de Requisitos y Criterios de Aceptación — Mod1",
)
doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
print(f"OK -> {OUT_PATH}")
