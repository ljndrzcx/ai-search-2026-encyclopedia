# AI Search 2026 Encyclopedia

Enciclopedia verificada y depurada en CSV con **389 herramientas, modelos y servicios de IA** (en 12 categorías) cubiertos en las 51 recopilaciones semanales de 2026 del canal de YouTube **AI Search** (`@theAIsearch`), acompañada de un CLI en Python stdlib (`query_encyclopedia.py`) y un **mapa estelar interactivo autocontenido** (`star_map.html`).

## Inicio rápido

```bash
git clone https://github.com/ljndrzcx/ai-search-2026-encyclopedia.git
cd ai-search-2026-encyclopedia
```

### Abrir el mapa estelar (`star_map.html`)
`star_map.html` es un único archivo HTML autocontenido (~438 KB) con todos los datos incrustados y **sin dependencias externas**. Funciona **100% offline**:
- **Doble clic** sobre `star_map.html` desde tu explorador de archivos (o arrástralo a Chrome/Edge/Firefox/Safari).
- Desde terminal:
  - macOS: `open star_map.html`
  - Linux: `xdg-open star_map.html`
  - Windows (PowerShell): `start star_map.html`

Para regenerarlo si editas el CSV maestro:
```bash
python3 work/build_star_map.py
```

### Consultar la enciclopedia desde CLI o agentes
```bash
python3 query_encyclopedia.py summary
python3 query_encyclopedia.py query --free-only --deployment local --limit 10
python3 query_encyclopedia.py get qwen-4-open qwen-4-max-cloud --format md
python3 query_encyclopedia.py validate
```

## Estructura del repositorio

- `star_map.html` — Mapa estelar navegable (Canvas 2D, 12 constelaciones, filtros, búsqueda `/`, línea de tiempo 2026 con `Play`, panel de detalle y salto entre hermanos dual-regime).
- `ai_search_2026_encyclopedia.csv` — CSV maestro (**389** filas, 20 columnas en inglés, fuente única de verdad).
- `query_encyclopedia.py` — CLI en Python 3 stdlib con índice SQLite FTS5 autogestionado (`summary`, `facets`, `query`, `get`, `validate`).
- `AGENT_USAGE.md` — Guía concisa para agentes consumidores.
- `report.md` — Reporte de cobertura de 2026, podas aplicadas, fusiones, excepciones dual-regime y descartes.
- `tests/test_query_encyclopedia.py` — Suite de tests automatizados (`python3 -m unittest discover -s tests -v`).
- `work/` — Manifiesto, estado, descartes (`excluded.jsonl`), datos extraídos y scripts reproducibles del pipeline (`build_star_map.py`, `prune_practical.py`, etc.).
- `prompt_enciclopedia_ai_search_2026.md` — Especificación maestra original.
