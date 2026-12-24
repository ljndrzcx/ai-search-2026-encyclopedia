# Prompt Maestro — Enciclopedia CSV de AI Search (2026) + CLI para Agentes

> Copia y pega todo el contenido a partir de la sección **Misión** en tu agente de código (Antigravity, Claude Code, Codex, etc.).

---

## Misión

Construye una enciclopedia exhaustiva, verificada y estructurada en formato CSV con **todos los repositorios, modelos, servicios, apps y herramientas de IA** con opción gratuita o disponibles para consumidores individuales que hayan sido cubiertos en **TODOS los videos de recopilación semanal del año 2026** del canal de YouTube **AI Search** (`https://www.youtube.com/@theAIsearch`).

Además, construye un **script CLI en Python** diseñado específicamente para que otros agentes de IA puedan consultar esta enciclopedia de forma progresiva y filtrada **sin cargar el CSV completo en su ventana de contexto**.

---

## 1. Idioma y convenciones generales

- **Instrucciones y reporte de cobertura (`report.md`)**: pueden estar en español o inglés (preferencia: español para `report.md`; inglés para `AGENT_USAGE.md` por interoperabilidad con otros agentes).
- **Datos del CSV maestro (`ai_search_2026_encyclopedia.csv`)**: **todo en inglés** (encabezados, descripciones cortas, taxonomía, tags, detalles de costo, notas de historial y requisitos de hardware).
- **Rigor factual absoluto**: nunca inventes URLs, precios, licencias, estrellas ni fechas de salida. Si un campo aplica pero no puede verificarse tras revisar el video y la fuente oficial, escribe `unknown`. Si el campo no aplica (por ejemplo, `github_stars` en un SaaS cerrado), déjalo vacío (`""`).

---

## 2. Alcance exacto de videos fuente

- **Canal objetivo**: AI Search — `https://www.youtube.com/@theAIsearch`.
- **Ventana temporal**: videos publicados entre `2026-01-01` y `2026-12-31` (o hasta la fecha actual de ejecución).
- **Qué videos INCLUIR**: **todos** los videos de recopilación semanal multi-tema de 2026 (típicamente titulados con `: AI NEWS` o con formato de resumen semanal con múltiples capítulos/noticias/enlaces).
  - Debes listar **todas las subidas de 2026** del canal y cruzarlas con la playlist **`AI News & Research`** para asegurarte de no omitir ninguna recopilación semanal aunque tenga un título atípico.
- **Qué videos EXCLUIR**: tutoriales de instalación, reseñas o deep-dives dedicados a una sola herramienta.
- **Trazabilidad obligatoria**: guarda en `work/video_manifest.json` el listado completo de videos publicados por `@theAIsearch` en 2026, clasificando cada uno como `included_weekly_roundup` o `excluded_non_roundup` con su motivo breve.

---

## 3. Criterios de inclusión y exclusión de entradas

### INCLUIR
Repositorios, modelos (open-weights o cerrados), SaaS, apps (web/escritorio/móvil), APIs, frameworks, CLIs, extensiones o datasets usables que cumplan **al menos una** de estas condiciones:
- Open-source / open-weights descargables.
- Gratuitos o freemium con tier gratuito real.
- De pago o pago por uso (APIs/suscripciones) **accesibles directamente a individuos/consumidores** (registro autoservicio y precio público).

### EXCLUIR
- Servicios **solo B2B / Enterprise** (requieren "Contact Sales", contratos corporativos o no tienen acceso autoservicio para individuos).
- **Papers académicos o páginas de proyecto** sin código fuente, pesos ni demo interactiva pública utilizable.
- **Listas de espera cerradas** o betas privadas sin acceso público abierto.
- **Sponsors / anuncios pagados del video**, salvo que esa herramienta sea cubierta independientemente como segmento editorial de noticias.
- **Enlaces muertos o eliminados** sin reemplazo oficial verificable.

### Regla especial para proyectos *"code coming soon"*
En las recopilaciones de AI Search es común que al grabarse el video un proyecto diga *"code/weights coming soon"*.
- **Debes visitar el enlace oficial HOY** durante la verificación.
- Si al verificar hoy el código, los pesos o el acceso público **ya fueron liberados**, **INCLÚYELO**.
- Si sigue sin acceso público o el enlace está caído, **EXCLÚYELO**.

### Log obligatorio de descartes
Cada herramienta/proyecto mencionado en los videos que sea descartado debe registrarse en `work/excluded.jsonl` con: `name`, `source_video_id`, `source_video_date`, `url`, `reason` (`enterprise_only` | `paper_no_code` | `closed_waitlist` | `sponsor` | `dead_link` | `coming_soon_unreleased` | `not_a_tool_or_service`) y `notes`.

---

## 4. Verificación externa obligatoria

No te limites a lo que dice la descripción del video:
1. Extrae candidatos cruzando **descripción (capítulos + enlaces)** y **transcripción completa** de cada video (para capturar herramientas nombradas verbalmente, resolver acortadores y entender su contexto).
2. **Visita cada fuente oficial** (página principal, página de precios, repositorio de GitHub, página de Hugging Face o blog de lanzamiento) para verificar y enriquecer:
   - URL oficial canónica y URL de repositorio/pesos si existe.
   - Precio real actual y detalle del plan gratuito / planes de consumidor / tarifas API.
   - Fecha real de lanzamiento (`release_date`), no solo la fecha del video de YouTube.
   - Licencia real (SPDX o descripción clara) y estado `open_source`.
   - Requisitos de hardware/VRAM si puede correr en local (cuando estén documentados en README/model card o citados en el video).
   - `github_stars` (vía API de GitHub o scraping ligero con caché para respetar rate limits).

---

## 5. Deduplicación, superposición y excepción por cambio de reglas

Procesa e integra las entradas en **orden cronológico** (del video más antiguo de 2026 al más reciente):

1. **Regla general (superposición)**:
   - Misma familia de modelo, producto o repositorio = **1 sola fila canónica**.
   - Si el mismo producto/familia aparece de nuevo en un video posterior con una actualización o nueva versión, **sobrescribe la fila con los datos más nuevos y actualizados**.
   - Conserva el rastro en `version_history_notes` (indicando versiones anteriores reemplazadas y cambios clave) y acumula todos los videos fuente en `source_video_dates` y `source_video_urls` (ordenados cronológicamente, sin duplicados).

2. **EXCEPCIÓN CRÍTICA — Divergencia de reglas de acceso/licencia/despliegue**:
   - Si una nueva versión de la misma familia **cambia sustancialmente las reglas de disponibilidad para el usuario** respecto a una versión previa —por ejemplo, las versiones anteriores son *open-weights* descargables en local o gratuitas, mientras que la última versión pasa a ser cerrada, solo en la nube o de pago—, **MANTÉN AMBAS FILAS** en el CSV:
     - Una fila para la **última versión vigente bajo el régimen abierto/local/gratuito** (ej. `example-model-v2-open`).
     - Una fila para la **última versión vigente bajo el régimen cerrado/cloud/de pago** (ej. `example-model-v3-cloud`).
   - Enlaza explícitamente ambos `id` en `version_history_notes` de ambas filas (ej. `Latest local open-weights release; newer closed cloud release tracked separately under id: example-model-v3-cloud`).

---

## 6. Esquema estricto del CSV maestro (`ai_search_2026_encyclopedia.csv`)

- **Formato**: UTF-8 (sin BOM), delimitador `,`, comillas estándar RFC 4180 (`csv.QUOTE_MINIMAL`), saltos de línea `\n` (sin saltos de línea crudos dentro de celdas).
- **Campos multivalor**: separados por `|` sin espacios alrededor (ej. `local|api|self_hosted`).
- **Orden de filas**: por `release_date` descendente (o `source_video_dates` más reciente si `release_date` es `unknown`), desempatando por `name` ascendente.

### Columnas exactas (20 columnas, en este orden)

| # | Columna | Reglas / Vocabulario controlado |
|---|---------|----------------------------------|
| 1 | `id` | Slug estable único en minúsculas (`a-z`, `0-9`, `-`), ej. `kling-4-5`, `qwen-4-open`. |
| 2 | `name` | Nombre canónico y versión vigente (ej. `Kling 4.5`, `Qwen 4`). |
| 3 | `entity_type` | Uno de: `model`, `repo`, `saas`, `app`, `api`, `framework`, `dataset`, `extension`, `cli`. |
| 4 | `category` | Categoría principal (una sola): `llm`, `image_gen`, `video_gen`, `audio_music`, `voice_tts`, `coding`, `agents`, `3d_world`, `robotics`, `search_rag`, `productivity`, `vision_ocr`, `data_eval`, `infra_runtime`, `science_med`, `security`, `other`. |
| 5 | `tags` | 2 a 6 etiquetas específicas en minúsculas separadas por `|` (ej. `open-weights|video-editing|comfyui|multimodal`). |
| 6 | `short_description` | Resumen factual conciso en inglés (1–2 frases, **máx. 240 caracteres**, sin adjetivos de marketing vacío). |
| 7 | `primary_url` | URL oficial verificada (`https://...`). |
| 8 | `repo_or_weights_url` | URL de GitHub / Hugging Face / ModelScope si existe y es distinta de `primary_url` (vacío si no aplica). |
| 9 | `pricing_model` | Uno de: `free_oss`, `free`, `freemium`, `paid_consumer`, `usage_based_api`. |
| 10 | `cost_details` | Detalle breve y concreto en inglés (ej. `Free (Apache-2.0); hosted API $0.40/1M input tokens` o `Free tier (50 credits/day); Pro $12/mo`). |
| 11 | `open_source` | Uno de: `true` (código abierto OSI), `open_weights` (pesos descargables con licencia personalizada o no-OSI), `false`. |
| 12 | `license` | Identificador SPDX o etiqueta clara (ej. `MIT`, `Apache-2.0`, `AGPL-3.0`, `Custom Non-Commercial`, `Proprietary`, `unknown`). |
| 13 | `deployment` | Valores separados por `|` de: `local`, `cloud_web`, `api`, `self_hosted`, `desktop`, `mobile`, `cli`. |
| 14 | `hardware_requirements` | Requisitos si corre local/self-hosted (ej. `10GB VRAM (Q4)`, `24GB VRAM`, `CPU only`, `Cloud only`, `unknown`). |
| 15 | `release_date` | Fecha verificada de lanzamiento en ISO `YYYY-MM-DD` (o `YYYY-MM` si solo consta mes; `unknown` si no verificable). |
| 16 | `github_stars` | Número entero de estrellas en GitHub al momento de verificación (vacío si no tiene repo en GitHub). |
| 17 | `version_history_notes` | Versiones previas sobrescritas, referencias cruzadas por cambio de reglas (`id: ...`) y limitaciones clave. |
| 18 | `source_video_dates` | Fechas ISO (`YYYY-MM-DD`) de todos los videos de AI Search donde apareció, separadas por `|`. |
| 19 | `source_video_urls` | URLs de YouTube correspondientes (idealmente con `&t=<segundos>` al capítulo/mención), separadas por `|`. |
| 20 | `last_verified` | Fecha ISO (`YYYY-MM-DD`) en que se verificó el enlace y los datos. |

---

## 7. Pipeline de ejecución por fases (reanudable y sin saturar contexto)

**Regla crítica de ingeniería**: procesar ~50 videos largos (~30–40 min c/u) y cientos de enlaces saturará tu ventana de contexto si intentas cargar todo en memoria. Trabaja **siempre por fases con persistencia en disco y checkpoints reanudables**, apoyándote en scripts auxiliares en Python.

### Estructura de archivos esperada
```text
.
├── ai_search_2026_encyclopedia.csv   # CSV maestro (única fuente de verdad)
├── query_encyclopedia.py             # CLI Python stdlib + SQLite FTS5 para agentes
├── AGENT_USAGE.md                    # Guía corta (<80 líneas) para agentes consumidores
├── report.md                         # Reporte de cobertura 2026, métricas y descartes
├── tests/
│   └── test_query_encyclopedia.py    # Tests automatizados de CLI + validación CSV
└── work/                             # Artefactos intermedios y checkpoints (reanudables)
    ├── video_manifest.json
    ├── state.json
    ├── excluded.jsonl
    ├── http_cache/
    ├── videos/<video_id>/            # metadata.json, description.txt, transcript.txt
    └── extracted/<video_id>.jsonl    # registros extraídos y verificados por video
```

### Fases de ejecución

1. **Fase 1 — Inventario de videos 2026**
   - Usa `yt-dlp` (instálalo si no está disponible) para obtener metadatos de las subidas 2026 de `https://www.youtube.com/@theAIsearch/videos` y de la playlist `"AI News & Research"`.
   - Clasifica cada video 2026 en `work/video_manifest.json` (`included_weekly_roundup` vs `excluded_non_roundup`).

2. **Fase 2 — Descarga a disco de descripciones y transcripciones**
   - Para cada video incluido, descarga metadatos completos (`--dump-json`), descripción, capítulos y subtítulos en inglés (`--write-sub --write-auto-sub --sub-lang en --skip-download`).
   - Limpia los subtítulos `.vtt`/`.srt` a texto plano sin líneas duplicadas en `work/videos/<video_id>/transcript.txt`.
   - No leas múltiples transcripciones completas en un mismo turno; procesa en lotes pequeños.

3. **Fase 3 — Extracción y verificación externa por lotes**
   - Procesa de **1 a 3 videos por lote**.
   - Escribe scripts Python para extraer y expandir enlaces de las descripciones, consultar APIs públicas (GitHub API, Hugging Face API) y cachear respuestas HTTP en `work/http_cache/` (respetando rate limits y usando backoff).
   - Combina los enlaces con los hallazgos de la transcripción, aplica los criterios de la Sección 3 y verifica cada enlace oficial.
   - Guarda inmediatamente `work/extracted/<video_id>.jsonl`, agrega descartes a `work/excluded.jsonl` y actualiza `work/state.json`. Si el proceso se interrumpe, reanuda desde el siguiente video pendiente en `work/state.json`.

4. **Fase 4 — Fusión cronológica, deduplicación y validación**
   - Consolida `work/extracted/*.jsonl` en orden cronológico aplicando estrictamente la Sección 5 (superposición + excepción por cambio de reglas).
   - Exporta `ai_search_2026_encyclopedia.csv`.
   - Ejecuta una validación estricta (esquema de 20 columnas, `id` únicos, vocabularios controlados, URLs válidas `https://`, fechas ISO válidas, `short_description <= 240`, cero filas corruptas).

5. **Fase 5 — CLI para agentes, documentación, reporte y tests**
   - Construye `query_encyclopedia.py`, `AGENT_USAGE.md`, `report.md` y `tests/test_query_encyclopedia.py`.
   - Ejecuta la validación y toda la suite de tests hasta que pasen al 100%.

---

## 8. Especificación del script para agentes (`query_encyclopedia.py`)

El objetivo de este script es que **otros agentes de IA puedan explorar y extraer solo la información relevante gastando el mínimo de tokens**.

### Requisitos técnicos
- **Python 3 estándar únicamente (solo stdlib)**: cero dependencias externas (`csv`, `sqlite3`, `argparse`, `json`, `hashlib`, `pathlib`, etc.).
- **Fuente única de verdad**: `ai_search_2026_encyclopedia.csv`.
- **Índice SQLite FTS5 autogestionado**:
  - Genera automáticamente un caché local `.encyclopedia_cache.sqlite` con tabla virtual `FTS5` (ranking BM25 sobre `name`, `short_description`, `tags`, `category`, `cost_details`, `version_history_notes`) + tabla estructurada para filtros exactos.
  - Detecta cambios en el CSV (por `mtime`/`size`/SHA-256) y reconstruye el índice automáticamente de forma transparente (también soporta `--rebuild-index`).
  - Incluye fallback automático a escaneo en memoria si el entorno SQLite no tiene FTS5 compilado.
- **Separación limpia de flujos**: datos estructurados por `stdout`; metadatos de paginación o avisos por `stderr` (o envoltorio JSON con `--with-meta`). Códigos de salida claros (`0` éxito, `1` error de datos/validación, `2` error de uso).

### Subcomandos de descubrimiento progresivo

1. **`summary`**:
   - Devuelve en ~20–40 líneas: total de entradas, rango de fechas cubierto, conteos por `category`, `pricing_model`, `entity_type`, `open_source` y lista de columnas disponibles.
2. **`facets --field <campo> [--top N]`**:
   - Lista los valores existentes y sus conteos para `category`, `tags`, `pricing_model`, `deployment`, `entity_type`, `license`, `open_source`, para que el agente conozca los filtros exactos antes de consultar.
3. **`query [TEXTO]`**:
   - Búsqueda full-text BM25 opcional combinable con filtros estructurados:
     - `--category` (múltiple / separado por comas)
     - `--entity-type` (múltiple)
     - `--tag` (repetible; AND por defecto, `--any-tag` para OR)
     - `--pricing` (múltiple) y atajo `--free-only` (filtra `free_oss`, `free`, `freemium`)
     - `--open-source` (`true`, `open_weights`, `any_open`, `false`)
     - `--deployment` (ej. `local`, `api`, `self_hosted`)
     - `--released-after YYYY-MM-DD` / `--released-before YYYY-MM-DD`
     - `--min-stars N`
     - `--sort relevance|release_date|github_stars|name`
     - `--fields`: lista personalizada de columnas o presets:
       - `compact` (**por defecto**): `id,name,category,pricing_model,open_source,deployment,primary_url,short_description`
       - `pricing`: `id,name,pricing_model,cost_details,license,primary_url`
       - `local`: `id,name,open_source,license,hardware_requirements,repo_or_weights_url,short_description`
       - `full`: las 20 columnas
     - `--limit N` (**por defecto `10`** para proteger el contexto) y `--offset N`
     - `--format jsonl|md|csv|ids` (**por defecto `jsonl`**)
   - Si hay más coincidencias que `--limit`, informar en `stderr` (ej. `Showing 10 of 47 matches. Refine filters or pass --offset 10.`).
4. **`get ID [ID ...] [--format json|md]`**:
   - Devuelve el registro completo (las 20 columnas) únicamente para los IDs exactos seleccionados por el agente.
5. **`validate`**:
   - Valida esquema, unicidad de `id`, enums, fechas, longitudes y URLs del CSV maestro; devuelve código de salida distinto de `0` si encuentra cualquier error.

---

## 9. Entregables y definición de "Terminado"

El trabajo solo se considera terminado cuando todos los entregables existan y hayan sido verificados:
1. `ai_search_2026_encyclopedia.csv` — poblado con todos los videos de recopilación semanal 2026 de `@theAIsearch` y validado sin errores.
2. `query_encyclopedia.py` — ejecutable, autodocumentado (`--help` con ejemplos) y 100% stdlib.
3. `AGENT_USAGE.md` — guía ultra-concisa (máx. 80 líneas, en inglés) explicando el patrón en 3 pasos (`summary` → `query` con preset `compact` → `get <id>`) para que cualquier agente la consuma en segundos.
4. `report.md` — tabla de cobertura de todos los videos 2026 procesados y excluidos, conteo total de registros, fusiones por superposición, casos separados por cambio de reglas, resumen de descartes por motivo y cualquier incidencia/limitación encontrada durante la verificación.
5. `tests/test_query_encyclopedia.py` — pruebas automatizadas que cubran validación del CSV, reconstrucción automática del índice FTS5 al modificar el CSV, filtros (`--free-only`, `--category`, `--tag`, `--deployment`, `--open-source`, rangos de fecha, `--min-stars`), proyección `--fields`, paginación, `get`, `summary` y `facets`.
6. **Verificación final ejecutada**:
   - `python3 query_encyclopedia.py validate` pasa con salida `0`.
   - La suite de tests pasa al 100%.
   - Ejecutar y verificar al menos 3 consultas de ejemplo (`summary`, una búsqueda filtrada `query --free-only --deployment local`, y un `get <id>`).
