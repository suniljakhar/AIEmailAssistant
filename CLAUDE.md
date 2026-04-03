# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install / sync dependencies
uv sync

# Run the Streamlit UI
PYTHONPATH=. uv run streamlit run src/interface/ui/app.py

# Run unit tests (no LLM or network required)
uv run pytest tests/ -v -k "not integration"

# Run a single test
uv run pytest tests/test_pipeline.py::test_orchestrator_retries_on_failed_review -v

# Run integration tests (requires OPENAI_API_KEY)
uv run pytest tests/ -v -m integration

# Architecture dependency-rule check
bash check_arch.sh

# Smoke-run the pipeline from CLI (requires a running provider)
uv run python src/interface/workflow/graph.py
```

## Architecture

Four strict layers with a one-way dependency rule:

```
domain/ → use_cases/ → interface/
domain/ → infrastructure/ → interface/
```

- **`src/domain/`** — Pure Pydantic models (`email_models.py`) and abstract interfaces (`ILLMProvider`, `IProfileRepository`). Zero imports from this project.
- **`src/use_cases/agents/`** — Seven single-responsibility agents plus `PipelineOrchestrator`. Each agent imports domain only. The orchestrator makes zero LLM calls; it only coordinates agents and manages the review-retry loop (max 2 retries).
- **`src/infrastructure/`** — Concrete adapters: `OpenAIProvider`, `LMStudioProvider`, `LLMRouter` (implements `ILLMProvider` with automatic fallback), `JsonProfileRepository`. Import domain only.
- **`src/interface/`** — `graph.py` is the **composition root**: the only file that instantiates concrete infrastructure classes. `state.py` defines `GraphState` TypedDict. `ui/app.py` is the Streamlit frontend.
- **`src/config/settings.py`** — Cross-cutting; imported only by infrastructure and interface layers (never by domain or use_cases).

### Composition root (`graph.py`)

Module-level singletons are built once per process: `_router`, `_repo`, `_orchestrator`, `_stylist_ui`. LangGraph nodes call individual agents directly on `_orchestrator._<agent>`. The LangGraph conditional edge after `review` loops back to `write` on failure (up to 2 retries), then ends.

### LLM routing

`LLMRouter` wraps a primary + fallback `ILLMProvider`. `DEFAULT_PROVIDER` in `.env` selects which is primary (`lmstudio` or `openai`). If the primary raises `LLMProviderError`, the router falls back automatically and sets `fallback_triggered = True`. The UI displays an amber warning when this flag is set.

LM Studio connects to `localhost:1234` locally, or `host.docker.internal:1234` inside Docker (controlled by `RUNNING_IN_DOCKER` env var).

### Adding a new LLM provider

1. Create `src/infrastructure/llm/your_provider.py` implementing `ILLMProvider`
2. Instantiate it in `graph.py → _build_router()`
3. No other files change.

### Adding a new storage backend

1. Create `src/infrastructure/persistence/your_repo.py` implementing `IProfileRepository`
2. Replace `JsonProfileRepository` in `graph.py → _build_repo()`
3. No other files change.

### Adding a new built-in tone

Drop a `.txt` file into `data/tone_samples/`. No code changes. Custom user tones go in `data/tone_samples/custom/` (created by `ToneStylistAgent.create_custom_tone()`).

## Testing conventions

Tests mock **interfaces** (`ILLMProvider`, `IProfileRepository`) via `create_autospec` — never concrete classes. The `conftest.py` fixtures cover all shared objects. The one exception is `tmp_repo`, which uses a real `JsonProfileRepository` on a `tmp_path` to test persistence logic without LLM or network.

The `check_arch.sh` script has known false positives: it flags intra-domain imports (`src.domain.models` imported inside `src.domain.interfaces`), the intentional `from src.config import settings` in `ToneStylistAgent`, and class *definitions* in their own infra files. These are not real violations.

## Environment setup

```bash
cp .env.example .env
# Set OPENAI_API_KEY and optionally configure LMS_PORT / LMS_MODEL
```

Profile data is persisted to `src/infrastructure/persistence/user_profiles.json` (auto-created on first run).
