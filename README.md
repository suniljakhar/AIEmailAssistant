# AI-Powered Email Assistant

A production-ready, multi-agent email drafting assistant built with LangGraph, SOLID principles, and Full Clean Architecture. Supports dual LLM providers (OpenAI GPT-4 + LM Studio/Qwen2.5) with automatic fallback.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│  LAYER 1 — DOMAIN  (innermost · zero project imports)               │
│  src/domain/                                                        │
│  ├── models/email_models.py      Pure Pydantic value objects        │
│  └── interfaces/                 Ports  ← I principle               │
│      ├── i_llm_provider.py       ILLMProvider · LLMProviderError    │
│      └── i_profile_repository.py IProfileRepository                 │
├─────────────────────────────────────────────────────────────────────┤
│  LAYER 2 — USE CASES  (imports domain only)                         │
│  src/use_cases/agents/                                              │
│  ├── base_agent.py               BaseAgent ABC                      │
│  ├── input_parser_agent.py       S: parses only                     │
│  ├── intent_detector_agent.py    S: classifies only                 │
│  ├── tone_stylist_agent.py       S: tone + custom tone (O)          │
│  ├── draft_writer_agent.py       S: writes only                     │
│  ├── personalizer_agent.py       S: personalises only   D: repo DI  │
│  ├── reviewer_agent.py           S: reviews only                    │
│  └── pipeline_orchestrator.py   S: coordinates only    D: all DI   │
├─────────────────────────────────────────────────────────────────────┤
│  LAYER 3 — INFRASTRUCTURE  (adapters · imports domain only)         │
│  src/infrastructure/                                                │
│  ├── llm/                                                           │
│  │   ├── openai_provider.py      implements ILLMProvider  O: closed │
│  │   ├── lmstudio_provider.py    implements ILLMProvider  O: closed │
│  │   └── llm_router.py           implements ILLMProvider  fallback  │
│  └── persistence/                                                   │
│      └── json_profile_repository.py  implements IProfileRepository  │
├─────────────────────────────────────────────────────────────────────┤
│  LAYER 4 — INTERFACE  (outermost · wires everything)                │
│  src/interface/                                                     │
│  ├── workflow/state.py           GraphState TypedDict               │
│  ├── workflow/graph.py           ← COMPOSITION ROOT (D endpoint)    │
│  └── ui/app.py                   Streamlit (2 tabs)                 │
├─────────────────────────────────────────────────────────────────────┤
│  CROSS-CUTTING  (no layer · imported by infra + interface only)     │
│  src/config/settings.py                                             │
└─────────────────────────────────────────────────────────────────────┘

DEPENDENCY RULE:
  domain/      imports NOTHING from this project
  use_cases/   imports domain/ ONLY
  infra/        imports domain/ ONLY
  interface/   imports use_cases/ + infrastructure/ + config/
```

---

## SOLID Principles Applied

**S — Single Responsibility**
Each class has one reason to change. `InputParserAgent` only parses. `ReviewerAgent` only scores. `PipelineOrchestrator` only coordinates — it makes zero LLM calls and does no file I/O. `JsonProfileRepository` only reads/writes JSON.

**O — Open/Closed**
Adding a new LLM provider requires three steps:
1. Create `src/infrastructure/llm/your_provider.py` implementing `ILLMProvider`
2. Instantiate it in `graph.py _build_router()`
3. Done — zero changes to any agent, test, or UI file

Adding a new storage backend follows the same pattern. Adding a new built-in tone is just a new `.txt` file in `data/tone_samples/`.

**I — Interface Segregation**
`ILLMProvider` has exactly 2 methods: `complete()` and `complete_json()`. `IProfileRepository` is split into CRUD methods and analytics methods. `BaseAgent` exposes only `run()` and `schema_hint()`. No caller is forced to depend on methods it doesn't use.

**D — Dependency Inversion**
Agents receive `ILLMProvider` — never `ChatOpenAI`. `PersonalizerAgent` and `PipelineOrchestrator` receive `IProfileRepository` — never `JsonProfileRepository`. `graph.py` is the only place concrete classes appear (composition root pattern).

---

## Why uv?

uv resolves and installs packages roughly 10-100x faster than pip. The `uv.lock` file guarantees reproducible environments across machines. The Docker image copies a single `uv` binary, keeping the image lean and eliminating the need for pip inside the container.

---

## Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- (Optional) [LM Studio](https://lmstudio.ai/) with Qwen2.5 loaded on port 1234
- (Optional) Docker Desktop for macOS

---

## Quick Start — Local

```bash
cd email_assistant
cp .env.example .env
# Edit .env: set OPENAI_API_KEY and/or configure LM Studio
uv sync
PYTHONPATH=. uv run streamlit run src/interface/ui/app.py
# Open http://localhost:8501
```

---

## Quick Start — Docker Desktop (macOS)

```bash
# Ensure Docker Desktop is running
docker-compose up --build
# Open http://localhost:8501

# LM Studio: install, load Qwen2.5-7B-Instruct, enable server on port 1234
# Container reaches it via host.docker.internal:1234
```

---

## Switching Providers

Edit `.env` and restart — no code changes required:

```bash
DEFAULT_PROVIDER=lmstudio   # Use LM Studio / Qwen2.5 (default)
DEFAULT_PROVIDER=openai     # Use OpenAI GPT-4
```

If `DEFAULT_PROVIDER=lmstudio` but LM Studio is offline, the pipeline automatically falls back to OpenAI after 3 retries and shows an amber warning banner.

---

## How to Add a New LLM Provider

1. Create `src/infrastructure/llm/your_provider.py`:
   ```python
   from src.domain.interfaces.i_llm_provider import ILLMProvider, LLMProviderError
   class YourProvider(ILLMProvider):
       def complete(self, system: str, user: str) -> str: ...
       def complete_json(self, system: str, user: str, schema_hint: str) -> dict: ...
   ```
2. Wire in `src/interface/workflow/graph.py → _build_router()`
3. Add key to `.env.example`

**Files changed: 2. Files unchanged: everything else.**

---

## How to Add a New Storage Backend

1. Create `src/infrastructure/persistence/your_repo.py` implementing `IProfileRepository`
2. Swap the class in `graph.py _build_repo()`

**Files changed: 2. Files unchanged: all use cases, agents, tests, UI.**

---

## Running Tests

```bash
uv run pytest tests/ -v -k "not integration"   # 8 unit tests — no LLM required
uv run pytest tests/ -v -m integration          # requires OPENAI_API_KEY
bash check_arch.sh                               # architecture violation check
```

---

## Project Structure

```
email_assistant/
├── pyproject.toml
├── uv.lock
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── check_arch.sh
├── src/
│   ├── config/settings.py          cross-cutting config
│   ├── domain/                     LAYER 1
│   │   ├── models/email_models.py
│   │   └── interfaces/
│   ├── use_cases/agents/           LAYER 2
│   │   ├── base_agent.py
│   │   ├── input_parser_agent.py
│   │   ├── intent_detector_agent.py
│   │   ├── tone_stylist_agent.py
│   │   ├── draft_writer_agent.py
│   │   ├── personalizer_agent.py
│   │   ├── reviewer_agent.py
│   │   └── pipeline_orchestrator.py
│   ├── infrastructure/             LAYER 3
│   │   ├── llm/{openai,lmstudio,router}_provider.py
│   │   └── persistence/json_profile_repository.py
│   └── interface/                  LAYER 4
│       ├── workflow/{state,graph}.py
│       └── ui/app.py
├── data/tone_samples/{formal,casual,assertive,empathetic,persuasive}.txt
└── tests/{conftest,test_pipeline}.py
```
