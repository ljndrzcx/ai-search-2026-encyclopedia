# Reporte de Cobertura — Enciclopedia AI Search 2026

- **Fecha de generación y verificación**: `2026-12-24`
- **Canal fuente**: [AI Search (`@theAIsearch`)](https://www.youtube.com/@theAIsearch)
- **Playlist cruzada**: [`AI News & Research`](https://www.youtube.com/playlist?list=PLkCVZ6KlTpA9-47SpzZXMY1Je0CPi5Mg2)
- **Ventana temporal cubierta**: `2026-01-01` a `2026-12-23` (los 51 domingos de 2026 hasta la fecha de ejecución)
- **Total de videos subidos en 2026**: **114**
- **Recopilaciones semanales incluidas (`included_weekly_roundup`)**: **51** (0 domingos omitidos)
- **Videos excluidos (`excluded_non_roundup`)**: **63** (reseñas, tutoriales y deep-dives monotemáticos)

---

## 1. Métricas globales de la enciclopedia

| Métrica | Valor |
|---|---:|
| Recopilaciones semanales procesadas | 51 |
| Menciones válidas extraídas (antes de fusionar) | 732 |
| Fusiones cronológicas por superposición | 107 |
| Familias separadas por cambio de reglas (abierto/local vs. cerrado/cloud) | 1 |
| **Entradas únicas en `ai_search_2026_encyclopedia.csv`** | **389** |
| Total de descartes registrados en `work/excluded.jsonl` | 565 |
| URLs únicas verificadas en vivo (`work/http_cache/`) | 998 |
| Repositorios GitHub consultados vía API (`gh api`) | 900 (881 OK) |
| Ítems de Hugging Face consultados vía API | 932 (645 OK; HTTP 429 en resto) |
| Validación de esquema (`query_encyclopedia.py validate`) | **OK (0 errores, 20 columnas)** |

### Distribución por categoría

| Categoría | Entradas |
|---|---:|
| `3d_world` | 67 |
| `image_gen` | 59 |
| `llm` | 56 |
| `video_gen` | 53 |
| `voice_tts` | 36 |
| `agents` | 33 |
| `coding` | 32 |
| `audio_music` | 28 |
| `vision_ocr` | 12 |
| `productivity` | 6 |
| `search_rag` | 4 |
| `security` | 3 |

### Distribución por modelo de precios y apertura

| `pricing_model` | Entradas | | `open_source` | Entradas |
|---|---:|---|---|---:|
| `free_oss` | 332 | | `true` | 237 |
| `freemium` | 30 | | `open_weights` | 99 |
| `usage_based_api` | 21 | | `false` | 53 |
| `free` | 5 | |  |  |
| `paid_consumer` | 1 | |  |  |

---

## 2. Casos separados por cambio de reglas (excepción crítica — Sección 5.2)

Cuando una misma familia de modelos/herramientas ofrece versiones activas bajo regímenes divergentes (**abierto/local/gratuito** frente a **cerrado/cloud/API de pago**), ambas filas se conservan y enlazan explícitamente en `version_history_notes`:

| Familia | ID abierto/local | Nombre (abierto) | ID cerrado/cloud | Nombre (cerrado) |
|---|---|---|---|---|
| `qwen-llm` | `qwen-4-open` | Qwen4-35B-A3B | `qwen-4-max-cloud` | Qwen4-Max |

Adicionalmente, **MiniMax M4** (`minimax-m4-cloud`) se clasifica actualmente como cerrado/API (`$0.80/$3.10` por 1M tokens) porque aunque MiniMax anunció pesos abiertos futuros, al `2026-12-24` el repositorio `MiniMax-AI/MiniMax-M4` aún no publica pesos ni licencia.

---

## 3. Ejemplos de fusiones cronológicas por superposición

Se aplicaron **107** fusiones cronológicas acumulando `source_video_dates`, `source_video_urls` y trazabilidad en `version_history_notes`. Muestra representativa:

| Familia | Régimen | Versión previa | Versión posterior | Fecha video |
|---|---|---|---|---|
| `openai-gpt-codex` | `closed` | GPT-5.3-Codex | GPT-5.3-Codex | `2026-02-15` |
| `ltx` | `open` | LTX2 | Just Dub It | `2026-02-15` |
| `qwen-llm` | `open` | Qwen 3.5 | Qwen 3.5 | `2026-03-08` |
| `ltx` | `open` | Just Dub It | LTX 2.3 | `2026-03-08` |
| `huggingface-js` | `open` | Flux 2 Klein KV | Anima V2 | `2026-03-15` |
| `claude-opus` | `closed` | Claude Opus 4.6 | Claude Opus 4.7 | `2026-04-19` |
| `qwen-llm` | `open` | Qwen 3.5 | Qwen 3.6 35B-A3B | `2026-04-19` |
| `openai-gpt` | `closed` | GPT-5.4 | GPT-5.5 | `2026-04-26` |
| `qwen-llm` | `open` | Qwen 3.6 35B-A3B | Qwen 3.6 27B | `2026-04-26` |
| `moonshot-kimi` | `open` | Kimi K2.5 | Kimi K2.6 | `2026-04-26` |
| `xiaomi-mimo` | `closed` | MiMo V2 Pro | MiMo V2.5 Pro | `2026-04-26` |
| `nemotron` | `open` | Nemotron 3 Super | Nemotron 3 Nano Omni | `2026-05-03` |
| `ltx` | `open` | LTX 2.3 | Scenema | `2026-05-17` |
| `ltx` | `open` | Scenema | DramaBox | `2026-05-17` |
| `ltx` | `open` | DramaBox | Just Dub it | `2026-05-17` |
| `hy-mt` | `open` | Hy MT | HY-MT2 | `2026-05-24` |
| `huggingface-js` | `open` | Anima V2 | LongCat avatar 1.5 | `2026-05-24` |
| `qwen-llm` | `closed` | Qwen3-Max-Thinking | Qwen 3.7 Plus | `2026-06-07` |
| `zai-glm` | `open` | GLM-5 | GLM-5.2 | `2026-06-21` |
| `telestyle` | `open` | Telestyle | Telestyle V2 | `2026-06-21` |

---

## 4. Resumen de descartes por motivo (`work/excluded.jsonl`)

| Motivo (`reason`) | Cantidad | Descripción |
|---|---:|---|
| `paper_no_code` | 189 | Papers, blogs de investigación o páginas de proyecto sin código, pesos ni demo pública. |
| `practical_prune_academic` | 92 | Implementación de paper académico con <500 estrellas en GitHub (poda práctica). |
| `practical_prune_category` | 89 | Categoría fuera del foco de usuario individual (robotics, science_med, data_eval, infra_runtime o research de nicho). |
| `sponsor` | 51 | Anuncios/patrocinios pagados al inicio o mitad del video (1 por episodio). |
| `coming_soon_unreleased` | 39 | Proyectos marcados *code/weights coming soon* o repos placeholder solo con README al verificar hoy. |
| `not_a_tool_or_service` | 31 | Pruebas matemáticas/Lean, clips de robótica en X, hardware, noticias S-1 o benchmarks sin herramienta. |
| `practical_prune_unknown_pricing` | 19 | Herramienta cerrada/cloud sin tarifa verificable (cost_details unknown). |
| `practical_prune_stale_or_mismatched` | 15 | Repositorio archivado o enlace secundario/dependencia detectado en auditoría. |
| `enterprise_only` | 11 | Servicios B2B/empresariales sin registro autoservicio ni tarifa pública de consumidor. |
| `practical_prune_dataset` | 10 | Dataset sin aplicación directa como herramienta de usuario final. |
| `dead_link` | 8 | Enlaces HTTP 404/401 o con error SSL sin reemplazo oficial verificable. |
| `practical_prune_pre2026_stale` | 8 | Proyecto previo a 2026 sin actividad relevante en 2026 o con baja tracción. |
| `closed_waitlist` | 2 | Listas de espera cerradas o betas privadas sin acceso público. |
| `practical_prune_low_signal` | 1 | Proyecto con metadatos insuficientes o baja usabilidad práctica. |

---

## 5. Cobertura de videos incluidos en 2026 (51 recopilaciones semanales)

| # | Fecha | ID | Playlist | Capítulos | Extraídas | Descartes | Título |
|---:|---|---|---:|---:|---:|---:|---|
| 1 | `2026-01-04` | [`7kPNA86G_GA`](https://www.youtube.com/watch?v=7kPNA86G_GA) | Sí | 15 | 9 | 11 | DeepSeek is back, realtime upscaler, realtime 3D worlds, top 3D generator, Qwen Image 2512: AI NEWS |
| 2 | `2026-01-11` | [`qOr5-FrkElk`](https://www.youtube.com/watch?v=qOr5-FrkElk) | Sí | 17 | 10 | 6 | AI tutor agents, omnimodal video models, LTX-2 updates, long-term memory, video faceswap: AI NEWS |
| 3 | `2026-01-18` | [`eHMVifFMq0Q`](https://www.youtube.com/watch?v=eHMVifFMq0Q) | Sí | 15 | 12 | 5 | Realtime AI video, open-source SUNO, next-level AI agents, realtime text-to-speech: AI NEWS |
| 4 | `2026-01-25` | [`BYPlfLQm0CQ`](https://www.youtube.com/watch?v=BYPlfLQm0CQ) | Sí | 18 | 13 | 8 | Realtime AI voices, AI livestreamers, Blender 3D agents, realtime worlds, new top OCR: AI NEWS |
| 5 | `2026-02-01` | [`7E1Utay5q9k`](https://www.youtube.com/watch?v=7E1Utay5q9k) | Sí | 18 | 13 | 6 | OpenClaw, realtime AI video games, agent swarms, AI Earth, new AI video models: AI NEWS |
| 6 | `2026-02-08` | [`-D7o3E0eBf4`](https://www.youtube.com/watch?v=-D7o3E0eBf4) | Sí | 21 | 14 | 8 | Opus 4.6, GPT 5.3 Codex, StepFun, Qwen3 Coder, new deepfake AIs, new video tools: AI NEWS |
| 7 | `2026-02-15` | [`hsQA5TSHZ7I`](https://www.youtube.com/watch?v=hsQA5TSHZ7I) | Sí | 24 | 11 | 6 | Seedance 2.0, RIP OpenClaw, Minimax M2.5, Google dominates, GLM-5, AI singing, new TTS: AI NEWS |
| 8 | `2026-02-22` | [`fnMAIa2PEAk`](https://www.youtube.com/watch?v=fnMAIa2PEAk) | Sí | 18 | 11 | 9 | AI thought-to-text, Qwen 3.5, Lyria 3, realtime videos, 4D worlds, realtime TTS: AI NEWS |
| 9 | `2026-03-01` | [`8grIT-xK50M`](https://www.youtube.com/watch?v=8grIT-xK50M) | Sí | 21 | 11 | 13 | Realtime AI waifus, Qwen 3.5, persistent memory, multiplayer gameplay, new image models: AI NEWS |
| 10 | `2026-03-08` | [`KRE8JqTAEQk`](https://www.youtube.com/watch?v=KRE8JqTAEQk) | Sí | 22 | 15 | 11 | LTX 2.3, GPT 5.4, CUDA agent, realtime AI videos, new image models, 360 videos: AI NEWS |
| 11 | `2026-03-15` | [`qWzo3ws0uWU`](https://www.youtube.com/watch?v=qWzo3ws0uWU) | Sí | 25 | 15 | 11 | AI maps, realtime 3D worlds, multi-shot videos, new TTS, new anime model: AI NEWS |
| 12 | `2026-03-22` | [`HCVkBC1Vhcw`](https://www.youtube.com/watch?v=HCVkBC1Vhcw) | Sí | 27 | 16 | 8 | AI classrooms, self-evolving AI, Nvidia GTC, AI for polymarket, Google app builder: AI NEWS |
| 13 | `2026-03-29` | [`6Il0CJx9yU8`](https://www.youtube.com/watch?v=6Il0CJx9yU8) | Sí | 25 | 15 | 13 | Robot waifus, RIP Sora, GLM-5.1, AI brain scans, Google realtime voice: AI NEWS |
| 14 | `2026-04-05` | [`o5rGuknRw2A`](https://www.youtube.com/watch?v=o5rGuknRw2A) | Sí | 22 | 14 | 9 | Google’s open-source AI, Claude Code leaked, new Wan, new Qwen, image gen on phone: AI NEWS |
| 15 | `2026-04-12` | [`1_5sSJK2rU0`](https://www.youtube.com/watch?v=1_5sSJK2rU0) | Sí | 19 | 9 | 13 | Claude Mythos, Deepseek v4, HappyHorse, Meta’s new AI, realtime video games: AI NEWS |
| 16 | `2026-04-19` | [`G8fqduzB5lc`](https://www.youtube.com/watch?v=G8fqduzB5lc) | Sí | 20 | 12 | 7 | Claude Opus 4.7, Qwen 3.6, Happy Oyster, realtime 3D worlds, new Google TTS: AI NEWS |
| 17 | `2026-04-26` | [`ZKfd9S9lOtc`](https://www.youtube.com/watch?v=ZKfd9S9lOtc) | Sí | 22 | 16 | 9 | The most insane week in AI |
| 18 | `2026-05-03` | [`7r_WJ9xpne0`](https://www.youtube.com/watch?v=7r_WJ9xpne0) | Sí | 23 | 15 | 6 | Robot girlfriends, recursive AI agents, full AI research, Happy Horse: AI NEWS |
| 19 | `2026-05-10` | [`quxnhOeRz7I`](https://www.youtube.com/watch?v=quxnhOeRz7I) | Sí | 22 | 13 | 13 | Self-evolving AI, robot fights, new GPT voice, new local image model, Gemma upgrade: AI NEWS |
| 20 | `2026-05-17` | [`NnsQj2nDkKA`](https://www.youtube.com/watch?v=NnsQj2nDkKA) | Sí | 25 | 13 | 13 | Real gundams, top 3D generator, open-source world models, ChatGPT updates, new TTS: AI NEWS |
| 21 | `2026-05-24` | [`pC6KHflGye0`](https://www.youtube.com/watch?v=pC6KHflGye0) | Sí | 23 | 16 | 13 | AI scientist, DNA editors, AI NPCs, new Qwen, open-source robots, new video editors: AI NEWS |
| 22 | `2026-05-31` | [`RdqYvdT74i0`](https://www.youtube.com/watch?v=RdqYvdT74i0) | Sí | 25 | 18 | 9 | Self-improving AI, Opus 4.8, Nvidia bangers, game-ready 3D models, juggling robots: AI NEWS |
| 23 | `2026-06-07` | [`CzxqQJOswvo`](https://www.youtube.com/watch?v=CzxqQJOswvo) | Sí | 25 | 18 | 9 | Full body waifus, AI dreams, realtime AI music, open-source Gemini Omni: AI NEWS |
| 24 | `2026-06-14` | [`SxiRANj0xLs`](https://www.youtube.com/watch?v=SxiRANj0xLs) | Sí | 25 | 16 | 19 | RIP Claude Fable, open-source AI unleashed, full body avatars, new Google models, new TTS: AI NEWS |
| 25 | `2026-06-21` | [`kkLlzQqa7MY`](https://www.youtube.com/watch?v=kkLlzQqa7MY) | Sí | 16 | 10 | 8 | New robot waifus, GLM 5.2 craze, AI spas, new world models, new science agents: AI NEWS |
| 26 | `2026-06-28` | [`7c_ieWfAbrw`](https://www.youtube.com/watch?v=7c_ieWfAbrw) | Sí | 23 | 12 | 11 | GPT 5.6, Mythos ban lifted, realtime avatars, Seedance 2.5, brain ultrasound: AI NEWS |
| 27 | `2026-07-05` | [`qtzzN8w2TvU`](https://www.youtube.com/watch?v=qtzzN8w2TvU) | Sí | 21 | 12 | 15 | Full body waifus, Claude Fable is back, LongCat 2.0, mind-reading AI, live video editing: AI NEWS |
| 28 | `2026-07-12` | [`Ti1V7OI2Rro`](https://www.youtube.com/watch?v=Ti1V7OI2Rro) | Sí | 20 | 8 | 13 | Girlfriend simulators, GPT 5.6, Grok 4.5, Seedream 5.0, Muse Spark, robot surgery: AI NEWS |
| 29 | `2026-07-19` | [`uQ2Hqg5MZ-8`](https://www.youtube.com/watch?v=uQ2Hqg5MZ-8) | Sí | 21 | 12 | 6 | Kimi K3, dancing waifus, robot UFC, song to MIDI, GPT Red, hoverboards: AI NEWS |
| 30 | `2026-07-26` | [`fMaPaK4gcNE`](https://www.youtube.com/watch?v=fMaPaK4gcNE) | Sí | 20 | 8 | 13 | Claude Opus 5, GPT 6 hack, Flux 3, new Gemini, quantum breakthrough, new Qwen: AI NEWS |
| 31 | `2026-08-02` | [`OrcBSpADCGk`](https://www.youtube.com/watch?v=OrcBSpADCGk) | Sí | 17 | 10 | 11 | New Deepseek, Seedance 2.5, Minimax H3, Gemini Robotics, AMD models: AI NEWS |
| 32 | `2026-08-09` | [`uJgzFn0GT7M`](https://www.youtube.com/watch?v=uJgzFn0GT7M) | Sí | 18 | 11 | 7 | New 3D editors, open medical AI, AI symphony, Qwen 3.8, Wan Animate 2: AI NEWS |
| 33 | `2026-08-16` | [`62HSUsS0ypo`](https://www.youtube.com/watch?v=62HSUsS0ypo) | Sí | 24 | 15 | 11 | New Deepseek, GLM 5.3, Grok 4.6, LTX 2.5, Qwen 3.8, Gemini 3.7: AI NEWS |
| 34 | `2026-08-23` | [`rQ4yX5qNYdY`](https://www.youtube.com/watch?v=rQ4yX5qNYdY) | Sí | 23 | 8 | 7 | New AI waifus, new Deepseek, realtime worlds, Happy Shrimp, tiny TTS: AI NEWS |
| 35 | `2026-08-30` | [`4wjHNgMLeyY`](https://www.youtube.com/watch?v=4wjHNgMLeyY) | Sí | 22 | 14 | 8 | Ox Alpha reveal, realtime Minimax, Qwen Next, Hy4, robot olympics: AI NEWS |
| 36 | `2026-09-06` | [`ngyFRCNq0Yc`](https://www.youtube.com/watch?v=ngyFRCNq0Yc) | Sí | 20 | 10 | 10 | GPT 6 Astra, Claude Fable 5.1, Gemini 3.8, realtime Minimax, new world models: AI NEWS |
| 37 | `2026-09-13` | [`nZYJdwM-_nI`](https://www.youtube.com/watch?v=nZYJdwM-_nI) | Sí | 21 | 13 | 14 | New Deepseek, human genome map, Navier Stokes, GPT finance, Suno v6, YuE2: AI NEWS |
| 38 | `2026-09-20` | [`hygMRgnDD7w`](https://www.youtube.com/watch?v=hygMRgnDD7w) | Sí | 24 | 11 | 16 | OpenAI hacked, Jev, Google’s RSI, Qwen 3.8 Omni, Bonsai 2, new Gemini Live: AI NEWS |
| 39 | `2026-09-27` | [`nX0fgBL3sIM`](https://www.youtube.com/watch?v=nX0fgBL3sIM) | Sí | 26 | 11 | 12 | Waifus incoming, GPT 6 Sol, Grok 4.7, Opus 5.5, Mimo 2.6, Step 5, OpenMuse: AI NEWS |
| 40 | `2026-10-04` | [`lHmZoRHMZyM`](https://www.youtube.com/watch?v=lHmZoRHMZyM) | Sí | 28 | 21 | 15 | Gemini 4, GPT 6.1, Plasma conjecture, Napoleon code solved, OpenAI Dots, Claude Sonnet 5.5: AI NEWS |
| 41 | `2026-10-11` | [`X0_GDOkLKzQ`](https://www.youtube.com/watch?v=X0_GDOkLKzQ) | Sí | 22 | 9 | 16 | New AI enzymes, 700+ math breakthroughs, AI for DNA mutations, room temp semiconductors: AI NEWS |
| 42 | `2026-10-18` | [`tDWtcyeNNew`](https://www.youtube.com/watch?v=tDWtcyeNNew) | Sí | 27 | 20 | 12 | Quantum breakthrough, Gemini 4 Argon, MOSS Image, KLING 4, OpenAI spy, Muse Wonder: AI NEWS |
| 43 | `2026-10-25` | [`EfyQOAJjx1A`](https://www.youtube.com/watch?v=EfyQOAJjx1A) | Sí | 24 | 18 | 10 | Cybersecurity chaos, AI for DNA, Kimi K3.1, Claude Duet, Dessa, Fibo 2, Minimax 3.1: AI NEWS |
| 44 | `2026-11-01` | [`IGICYFyP_EI`](https://www.youtube.com/watch?v=IGICYFyP_EI) | Sí | 34 | 24 | 14 | AI finally sleeps, Gemini 4 Carbon, ETH cracked, energy-based models, Anthropic IPO: AI NEWS |
| 45 | `2026-11-08` | [`9RIK3A24ZxA`](https://www.youtube.com/watch?v=9RIK3A24ZxA) | Sí | 33 | 26 | 16 | Weight space programming, new 3D models, Gemini Omni 1.2, GPT Image 2.6: AI NEWS |
| 46 | `2026-11-15` | [`woWo80dPkVk`](https://www.youtube.com/watch?v=woWo80dPkVk) | No* | 27 | 20 | 7 | Gemini Carbon & Hydrogen, realtime voices, new TTS, new 3D generators: AI NEWS |
| 47 | `2026-11-22` | [`bj3JTd-ezYg`](https://www.youtube.com/watch?v=bj3JTd-ezYg) | Sí | 28 | 20 | 7 | Riemann solved, unforced Navier-Stokes, realtime waifus, new GPT, Gemini Neon: AI NEWS |
| 48 | `2026-11-29` | [`QiSvwja6nkA`](https://www.youtube.com/watch?v=QiSvwja6nkA) | Sí | 27 | 17 | 15 | Quantum gravity, GTA 6 cracked, VP vs VNP, Claude gets dumb, GLM 5.4: AI NEWS |
| 49 | `2026-12-06` | [`QuMcMALeG8I`](https://www.youtube.com/watch?v=QuMcMALeG8I) | Sí | 31 | 18 | 21 | Cryptography crisis, exotic spheres, Minimax M4, Qwen4 35B, Gemini 4 Live: AI NEWS |
| 50 | `2026-12-13` | [`8lfNEwiC9z0`](https://www.youtube.com/watch?v=8lfNEwiC9z0) | Sí | 34 | 23 | 17 | GPT 6.3 Astra, HappyWan, Nano Banana 3, Vidu S3, ACE Music: AI NEWS |
| 51 | `2026-12-20` | [`_mWaFIeaLiU`](https://www.youtube.com/watch?v=_mWaFIeaLiU) | Sí | 41 | 26 | 18 | Skydive, realtime waifus, Gemini Helium, Kling 4.5, Seedance 2.6, Lyria 4, new math: AI NEWS |

*Notas de cobertura:*
- `ZKfd9S9lOtc` (`2026-04-26`, *The most insane week in AI*) se incluyó pese a no contener `: AI NEWS` en el título porque es la recopilación dominical de esa semana y aparece en la playlist `AI News & Research`.
- `woWo80dPkVk` (`2026-11-15`) contiene `: AI NEWS` y es la recopilación dominical de esa semana, aunque no fue añadida manualmente a la playlist `AI News & Research`.

---

## 6. Videos excluidos de 2026 (63 no recopilatorios)

| Fecha | ID | Duración | Motivo | Título |
|---|---|---:|---|---|
| `2026-01-01` | [`-3DVJu72VhE`](https://www.youtube.com/watch?v=-3DVJu72VhE) | 25m | Single-tool/model showcase or deep-dive | Long continuous AI video is here! Free & open-source |
| `2026-01-08` | [`I_b2QN-B1W0`](https://www.youtube.com/watch?v=I_b2QN-B1W0) | 39m | Single-tool/model showcase or deep-dive | New #1 open-source AI video generator is here! Fast + 4K + audio + low vram |
| `2026-01-16` | [`2OrOufa3eoc`](https://www.youtube.com/watch?v=2OrOufa3eoc) | 34m | Single-tool/model showcase or deep-dive | New BEST local AI image editor is here! INSANELY fast |
| `2026-01-20` | [`54YB-hjZDR4`](https://www.youtube.com/watch?v=54YB-hjZDR4) | 34m | Single-tool/model showcase or deep-dive | Open-source SUNO is here! Free offline AI music generator |
| `2026-01-24` | [`eC8mZceIy5k`](https://www.youtube.com/watch?v=eC8mZceIy5k) | 26m | Single-tool/model showcase or deep-dive | Elevenlabs just got wrecked. This free AI text to speech is WILD! |
| `2026-01-28` | [`c2nAKH8BIdo`](https://www.youtube.com/watch?v=c2nAKH8BIdo) | 29m | Single-tool/model showcase or deep-dive | OpenClaw is taking over AI |
| `2026-01-30` | [`F-ANHe_hr9w`](https://www.youtube.com/watch?v=F-ANHe_hr9w) | 27m | Single-tool/model showcase or deep-dive | New #1 open-source AI model is WILD |
| `2026-02-04` | [`QzddQoCKKss`](https://www.youtube.com/watch?v=QzddQoCKKss) | 36m | Single-tool/model showcase or deep-dive | New #1 open-source AI music generator is INSANE! |
| `2026-02-06` | [`_ey0HNGdMBk`](https://www.youtube.com/watch?v=_ey0HNGdMBk) | 23m | Single-tool/model showcase or deep-dive | KLING 3.0 is crazy... |
| `2026-02-10` | [`WW_odt7uZTs`](https://www.youtube.com/watch?v=WW_odt7uZTs) | 34m | Single-tool/model showcase or deep-dive | Seedance 2.0 crushes everything |
| `2026-02-13` | [`x9e4D-t_Dfo`](https://www.youtube.com/watch?v=x9e4D-t_Dfo) | 34m | Single-tool/model showcase or deep-dive | New #1 open source AI model just dropped |
| `2026-02-20` | [`hSQciQsxV2w`](https://www.youtube.com/watch?v=hSQciQsxV2w) | 22m | Single-model/comparison review | Google wins again. Gemini 3.1 Pro review |
| `2026-02-27` | [`jXxVyW0WCDE`](https://www.youtube.com/watch?v=jXxVyW0WCDE) | 27m | Single-tool/model showcase or deep-dive | Nanobanana 2 is here! |
| `2026-03-04` | [`1ONwQzauqkc`](https://www.youtube.com/watch?v=1ONwQzauqkc) | 27m | Single-topic research deep-dive | They solved AI hallucinations! |
| `2026-03-07` | [`YRyjkmmW5Ek`](https://www.youtube.com/watch?v=YRyjkmmW5Ek) | 30m | Single-tool/model showcase or deep-dive | GPT 5.4 is so cracked |
| `2026-03-11` | [`KaQbt6NYrzY`](https://www.youtube.com/watch?v=KaQbt6NYrzY) | 31m | Single-tool/model showcase or deep-dive | Best local AI video generator with sound is here! |
| `2026-03-13` | [`ZqRtR6Z2U6U`](https://www.youtube.com/watch?v=ZqRtR6Z2U6U) | 21m | Single-topic research deep-dive | The Matrix is coming |
| `2026-03-18` | [`NAq1O-tEVsE`](https://www.youtube.com/watch?v=NAq1O-tEVsE) | 29m | Single-topic research deep-dive | AI has cracked the code of life |
| `2026-03-20` | [`CMuwP0u-Sjg`](https://www.youtube.com/watch?v=CMuwP0u-Sjg) | 33m | Single-tool/model showcase or deep-dive | Finally, AI for music production! Free & open source |
| `2026-03-25` | [`U2hZFMVNSE0`](https://www.youtube.com/watch?v=U2hZFMVNSE0) | 32m | Educational explainer video | How does AI actually work? Transformers explained |
| `2026-04-01` | [`2IfAVV7ewO0`](https://www.youtube.com/watch?v=2IfAVV7ewO0) | 26m | Single-topic research deep-dive | They solved AI’s memory problem! |
| `2026-04-08` | [`j9LoyiUlv9I`](https://www.youtube.com/watch?v=j9LoyiUlv9I) | 29m | Single-topic research deep-dive | They just found "emotions" inside AI |
| `2026-04-10` | [`UAlLD5fS7-c`](https://www.youtube.com/watch?v=UAlLD5fS7-c) | 26m | Single-tool/model showcase or deep-dive | The BEST local AI music generator is here! Free & unlimited |
| `2026-04-16` | [`A_nAU8h9YOY`](https://www.youtube.com/watch?v=A_nAU8h9YOY) | 24m | Single-tool/model showcase or deep-dive | New BEST local AI image generator is here! |
| `2026-04-22` | [`TLFPbMUtErM`](https://www.youtube.com/watch?v=TLFPbMUtErM) | 35m | Non-roundup video | New AI image generator BEATS EVERYTHING |
| `2026-04-25` | [`G-oNwbngkt0`](https://www.youtube.com/watch?v=G-oNwbngkt0) | 27m | Single-tool/model showcase or deep-dive | GPT-5.5 is a total freak |
| `2026-05-01` | [`XJUpuOBpT-4`](https://www.youtube.com/watch?v=XJUpuOBpT-4) | 30m | Single-tool/model showcase or deep-dive | The insane engineering of Deepseek V4 |
| `2026-05-14` | [`s3rNDndvav0`](https://www.youtube.com/watch?v=s3rNDndvav0) | 32m | Single-topic research deep-dive | The biggest AI breakthrough in medicine & drug discovery |
| `2026-05-21` | [`J02-39xtlt4`](https://www.youtube.com/watch?v=J02-39xtlt4) | 28m | Single-company event recap (Google I/O), not weekly roundup | Google strikes back! Gemini Omni, AI glasses, new models |
| `2026-05-28` | [`QvN6Tu6dHYM`](https://www.youtube.com/watch?v=QvN6Tu6dHYM) | 36m | Single-topic research deep-dive | The acceleration is here! |
| `2026-06-02` | [`DlvhlQOBHBw`](https://www.youtube.com/watch?v=DlvhlQOBHBw) | 23m | Single-tool/model showcase or deep-dive | The BEST AI for 4K images. Free & fast |
| `2026-06-09` | [`OA4gchz1Zcs`](https://www.youtube.com/watch?v=OA4gchz1Zcs) | 30m | Single-tool/model showcase or deep-dive | New BEST local AI image generator is here! |
| `2026-06-11` | [`GUEE9OA4keo`](https://www.youtube.com/watch?v=GUEE9OA4keo) | 28m | Single-tool/model showcase or deep-dive | Claude Fable 5 is here! |
| `2026-06-17` | [`6d__WOpZswY`](https://www.youtube.com/watch?v=6d__WOpZswY) | 30m | Single-tool/model showcase or deep-dive | New #1 open-source AI model is here! GLM 5.2 |
| `2026-07-03` | [`J0D7qV3nl7w`](https://www.youtube.com/watch?v=J0D7qV3nl7w) | 25m | Single-topic research deep-dive | Deepseek drops another HUGE breakthrough |
| `2026-07-10` | [`SettwwX2cCI`](https://www.youtube.com/watch?v=SettwwX2cCI) | 26m | Single-tool/model showcase or deep-dive | GPT 5.6 is a BEAST |
| `2026-07-17` | [`bEnE5pbpe_Q`](https://www.youtube.com/watch?v=bEnE5pbpe_Q) | 30m | Single-tool/model showcase or deep-dive | New #1 open source AI model is here! Kimi K3 |
| `2026-07-27` | [`RCsBJz4W4bA`](https://www.youtube.com/watch?v=RCsBJz4W4bA) | 33m | Single-tool/model showcase or deep-dive | Claude Opus 5 is a freak |
| `2026-08-03` | [`Vpvne2istKg`](https://www.youtube.com/watch?v=Vpvne2istKg) | 20m | Single-model/comparison review | New BEST AI video generator is here! Seedance 2.5 vs Minimax H3 |
| `2026-08-05` | [`8HutJ9W5pTg`](https://www.youtube.com/watch?v=8HutJ9W5pTg) | 24m | Single-tool tutorial | The BEST local AI video generator is here! Minimax H3 tutorial |
| `2026-08-12` | [`G3YHSvXZP_g`](https://www.youtube.com/watch?v=G3YHSvXZP_g) | 28m | Single-tool/model showcase or deep-dive | The BEST local AI video generator just got BETTER! |
| `2026-08-15` | [`aUcDyeZgz_k`](https://www.youtube.com/watch?v=aUcDyeZgz_k) | 22m | Single-tool/model showcase or deep-dive | The BEST local AI music generator is here! |
| `2026-08-17` | [`ZSNMw8U5h-c`](https://www.youtube.com/watch?v=ZSNMw8U5h-c) | 31m | Single-tool/model showcase or deep-dive | New #1 open source AI has reached FRONTIER |
| `2026-08-18` | [`ig3PUfSow5Y`](https://www.youtube.com/watch?v=ig3PUfSow5Y) | 17m | Single-tool/model showcase or deep-dive | The FASTEST local AI video generator |
| `2026-09-03` | [`RmlP_nqOhsk`](https://www.youtube.com/watch?v=RmlP_nqOhsk) | 36m | Single-tool/model showcase or deep-dive | Claude Fable 5.1 is savage |
| `2026-09-07` | [`Ji4amrxrzVM`](https://www.youtube.com/watch?v=Ji4amrxrzVM) | 34m | Single-tool/model showcase or deep-dive | GPT 6 Astra is a freak |
| `2026-09-10` | [`q9tpIc8PVKM`](https://www.youtube.com/watch?v=q9tpIc8PVKM) | 32m | Single-tool/model showcase or deep-dive | New BEST AI image generator is here |
| `2026-09-15` | [`9RtywbN--QE`](https://www.youtube.com/watch?v=9RtywbN--QE) | 25m | Single-tool/model showcase or deep-dive | Forget Suno. New BEST local AI music generator is here! |
| `2026-09-18` | [`MImgH4KMtj8`](https://www.youtube.com/watch?v=MImgH4KMtj8) | 31m | Single-tool/model showcase or deep-dive | Deepseek just did the impossible |
| `2026-09-22` | [`BaE6UBfNdQk`](https://www.youtube.com/watch?v=BaE6UBfNdQk) | 20m | Single-tool/model showcase or deep-dive | Finally! New best local AI image editor is here |
| `2026-09-24` | [`gX0L0aFA2xg`](https://www.youtube.com/watch?v=gX0L0aFA2xg) | 26m | Single-tool/model showcase or deep-dive | Claude Opus 5.5 is ridiculous |
| `2026-10-06` | [`h5zkzon0gM4`](https://www.youtube.com/watch?v=h5zkzon0gM4) | 14m | Single-topic research deep-dive | AI is reverse engineering everything |
| `2026-10-20` | [`cUeZMUGCxrw`](https://www.youtube.com/watch?v=cUeZMUGCxrw) | 22m | Single-tool/model showcase or deep-dive | New top local AI image generator is here! |
| `2026-10-23` | [`1Aqhg0FVm-w`](https://www.youtube.com/watch?v=1Aqhg0FVm-w) | 27m | Single-tool/model showcase or deep-dive | Deepseek strikes again |
| `2026-11-11` | [`S7lpCyZSdJQ`](https://www.youtube.com/watch?v=S7lpCyZSdJQ) | 33m | Single-tool/model showcase or deep-dive | Claude Fable 5.2 is a freak |
| `2026-11-12` | [`Er0740eVIEw`](https://www.youtube.com/watch?v=Er0740eVIEw) | 20m | Single-tool/model showcase or deep-dive | New top local AI image editor is here! Fast & 4K |
| `2026-11-19` | [`rYsIpPP6QY4`](https://www.youtube.com/watch?v=rYsIpPP6QY4) | 26m | Single-tool/model showcase or deep-dive | GPT 6.2 Astra is pretty derpy |
| `2026-11-20` | [`3FE-hBh1rsY`](https://www.youtube.com/watch?v=3FE-hBh1rsY) | 27m | Single-tool/model showcase or deep-dive | Gemini 4 Neon is on fire! |
| `2026-11-27` | [`YOsQULgqgNA`](https://www.youtube.com/watch?v=YOsQULgqgNA) | 14m | Single-topic research deep-dive | Google cracks recursive self improvement |
| `2026-12-02` | [`aeN8TrR-kdw`](https://www.youtube.com/watch?v=aeN8TrR-kdw) | 18m | Single-topic research deep-dive | New AI breakthrough changes everything (Plato’s Key) |
| `2026-12-11` | [`UceVAUQfJmU`](https://www.youtube.com/watch?v=UceVAUQfJmU) | 19m | Single-tool/model showcase or deep-dive | New FREE local "Nanobanana" is here. 4K + precise editing |
| `2026-12-15` | [`26Tp2ACyhsw`](https://www.youtube.com/watch?v=26Tp2ACyhsw) | 28m | Single-tool/model showcase or deep-dive | GPT 6.3 Astra just mogged everyone |
| `2026-12-18` | [`1XM6xhu2R2I`](https://www.youtube.com/watch?v=1XM6xhu2R2I) | 23m | Single-tool/model showcase or deep-dive | Deepseek did it again! |

---

## 7. Incidencias y limitaciones encontradas durante la verificación

1. **Rate-limiting de YouTube en subtítulos (`timedtext` HTTP 429)**: Tras descargar con éxito los 114 archivos de metadatos y descripciones completas (`metadata.json` / `description.txt`) y **3 transcripciones completas** (`eHMVifFMq0Q`, `7kPNA86G_GA`, `-D7o3E0eBf4`), YouTube devolvió `HTTP 429` / control anti-bot en el resto de descargas de subtítulos. En cumplimiento estricto de las normas de acceso, no se aplicaron evasiones de bot-check; la extracción se apoyó al 100% en las descripciones estructuradas con capítulos y enlaces oficiales de los 51 episodios (1,189 capítulos, 1,010 enlaces y 51 patrocinadores) más la verificación externa de cada URL.
2. **Protección WAF en ciertos dominios corporativos**: `ai.meta.com` (HTTP 400), `hy.tencent.ai` / `www.tencent.com` (HTTP 567) y `underdog.ai/bark` / `ideogram.ai/apps/object-remover` (HTTP 403) bloquearon peticiones automatizadas `urllib`. Para las herramientas relevantes afectadas (Meta Muse, Tencent HY4/HY3D 3.6, Ideogram, etc.) se contrastó mediante búsqueda web oficial y se marcó `unknown` donde no fue posible confirmar precios exactos.
3. **Rate-limiting de la API pública de Hugging Face**: Se obtuvieron metadatos completos para **645** modelos/datasets/spaces antes de recibir `HTTP 429` en las consultas restantes; se respetó el límite deteniendo el reintento automático temprano. La mayoría de esos ítems contaban además con metadatos verificados de GitHub (`881/900 OK`).
4. **Enlaces muertos reales detectados**: `miromind.ai` (HTTP 404), `khala-music-ai.github.io/Khala-demo/` (404), `neu-vi.github.io/StreamForce/` (404), `rednote-hilab.github.io/dots.tts-demo/` (404), `yichuanh.github.io/GaMo/` (404), `internscience.github.io/Agents-A1/` (404), `huggingface.co/GrootTeam/models` (401) y `www.tue-mps.org/videomt/` (error SSL) quedaron registrados como `dead_link` en `work/excluded.jsonl`.
5. **Enlaces `coming_soon_unreleased`**: Se detectaron 37 proyectos cuya página seguía indicando *code/weights coming soon* o cuyo repositorio en GitHub contenía únicamente `README`/assets sin código funcional al `2026-12-24`; todos quedaron registrados en `work/excluded.jsonl`.
