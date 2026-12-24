# AI Search 2026 Encyclopedia

Repositorio destinado a construir y alojar la enciclopedia en CSV de los repositorios, modelos, servicios y herramientas de IA gratuitos o disponibles para consumidores cubiertos en los videos de recopilación semanal de 2026 del canal de YouTube **AI Search** (`@theAIsearch`), junto con el CLI en Python (`query_encyclopedia.py`) para que otros agentes consulten la información de forma progresiva y con bajo consumo de contexto.

## Instrucciones para el agente ejecutor

Lee y sigue íntegramente el prompt maestro en [`prompt_enciclopedia_ai_search_2026.md`](./prompt_enciclopedia_ai_search_2026.md).

## Entregables esperados

- `ai_search_2026_encyclopedia.csv` — CSV maestro (20 columnas en inglés, fuente única de verdad).
- `query_encyclopedia.py` — CLI en Python stdlib con índice SQLite FTS5 autogestionado (`summary`, `facets`, `query`, `get`, `validate`).
- `AGENT_USAGE.md` — guía concisa (<80 líneas) para agentes consumidores.
- `report.md` — reporte de cobertura de videos 2026, fusiones, casos separados y descartes.
- `tests/test_query_encyclopedia.py` — suite de tests automatizados.
