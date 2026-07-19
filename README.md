<div align="center">
  <h1>Nanana / SoS</h1>
  <p><strong>Your machine. Your model. Your assistant.</strong></p>
  <p>OS-like infrastructure for locally-run personal AI.</p>

  ![Version](https://img.shields.io/badge/version-0.1.2-orange)
  ![Status](https://img.shields.io/badge/status-early%20dev-red)
  ![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20WSL%20%7C%20Git%20Bash-green)
  ![Python](https://img.shields.io/badge/python-3.10+-yellow)
  ![License](https://img.shields.io/badge/license-MIT-brightgreen)
</div>

---

> ⚠️ v0.1.2 — very early development. Expect rough edges.

---

## What is this

Built on a decade old PC because nothing else ran on it. No cloud, no expensive hardware, no team.

Nanana is a locally-run personal AI assistant built on SoS (School of Specialists) — an OS-like infrastructure for local AI. The brain is stateless. The infrastructure owns the memory, the routing, the fetch pipeline, and the context assembly. Swap in any Ollama model: if you have a 3B model, it runs on that. If you have a 27B model, it uses that instead. The system is model-agnostic by design.

---

## What it does

- Answers questions using live web data (Tavily + Wikidata + Wikipedia)
- Remembers what you talked about across sessions
- Routes fetches and recalls deterministically — the brain decides what to say, the infrastructure decides when to look things up
- Runs entirely local — no data leaves your machine except fetch queries
- Logs full context traces so you can see exactly what the brain received each turn

---

## Pipeline

```
Rule Check → Context Assembly → Brain Pass 1 → [Worker] → Brain Pass 2
```

| Component | Role |
|---|---|
| **Rule Check** | Deterministic checks run before any AI call |
| **Context Assembly** | Builds the context document: personality, topics, memory, prompt |
| **Brain Pass 1** | Main brain processes query, signals tool use if needed |
| **Worker** | internet\_worker (fetch) or librarian (recall) — deterministic execution |
| **Brain Pass 2** | Brain answers using tool result via native role:tool message |

---

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com) installed and running
- A [Tavily API key](https://tavily.com) (free tier available)

---

## Install

```bash
git clone https://github.com/nolaptoptrades/nanana
cd nanana
bash install.sh
```

The installer will:
- Install Python dependencies (`python-dotenv` — that's it)
- Pull `qwen2.5:0.5b` (tagger, fixed dependency)
- Optionally pull `qwen2.5:3b` (default main brain — or choose your own)
- Create `.env` with a placeholder for your Tavily API key
- Create starter personality files

---

## Configure

**Model** — `config/constants.py`:
```python
DEFAULT_MODEL = "qwen2.5:3b"  # any ollama model works
```
Pull your model first: `ollama pull <model>`

**Assistant identity** — `config/prompts.py` (marked `# CONFIGURE THIS`):
```python
"You are Nanana — a blunt, cheerful digital ghost who loves pudding."
# replace with your own assistant name and personality
```

**Personality detail** — `personality/nanana.md`:
Tone, voice, character. The brain reads this every turn.

**User profile** — `personality/user.md` (optional):
Describe yourself. The brain uses this as context, not behavioral instruction.

---

## Run

```bash
python3 nanana.py
```

---

## Project structure

```
nanana.py          — entry point
brains/            — brain modules (main_brain.py)
config/            — constants, prompts, paths
connectors/        — memory and personality connectors
core/              — orchestrator, tracer, query engine, registry
rules/             — deterministic rule checks (run before any AI call)
workers/           — internet, librarian, stenographer, curator
personality/       — your assistant identity and user profile (gitignored)
logs/              — traces, memory, session log (gitignored)
```

---

## Architecture

SoS treats the AI brain as a stateless process — like an OS process that runs, completes, and exits, retaining nothing. The infrastructure owns all state: memory tiers, routing, context assembly, logging. The brain receives a freshly assembled context document each turn and responds. This design makes failures attributable — when something goes wrong, pull the trace and see exactly what the brain received.

Two papers document the architecture and findings in full:

| Paper | DOI |
|---|---|
| v1 — architecture, specialist composition, methodology | [10.5281/zenodo.21190620](https://doi.org/10.5281/zenodo.21190620) |
| v2 — OS-like infrastructure, context engineering (A1–A7), native tool calling | [10.5281/zenodo.21409634](https://doi.org/10.5281/zenodo.21409634) |

---

## Known rough edges

- First interaction after idle: ~20s (Ollama cold start — model loading from disk)
- Subsequent interactions: sub-10s
- Personality in fetch responses (pass 2) still being tuned
- Android/Termux not yet validated
- Terminal only — no GUI yet

If something breaks, check the trace first:

```bash
python3 nanana.py --debug
```

The trace shows every step, every context block, every token count. If the brain gave a wrong answer, the trace will tell you whether the problem was the brain or the pipeline.

---

## Links

- 🐦 X: [@nolaptoptrades](https://x.com/nolaptoptrades)
- 🧵 Threads: [@nolaptoptrades](https://threads.net/@nolaptoptrades)
- 🌐 Website: [nolaptoptrades.com](https://nolaptoptrades.com)
- 📄 Paper v1: [doi.org/10.5281/zenodo.21190620](https://doi.org/10.5281/zenodo.21190620)
- 📄 Paper v2: [doi.org/10.5281/zenodo.21409634](https://doi.org/10.5281/zenodo.21409634)

---

<div align="center">
  <sub>Built on a decade old PC. No laptop required.</sub>
</div>
