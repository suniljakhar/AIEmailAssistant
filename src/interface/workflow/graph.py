"""
LAYER 4 — Composition Root

D principle conclusion: concrete infrastructure classes are instantiated
HERE and NOWHERE ELSE in the codebase.

  ILLMProvider      ← LLMRouter(OpenAIProvider, LMStudioProvider)
  IProfileRepository← JsonProfileRepository

To add a new LLM provider:
  1. Create infrastructure/llm/new_provider.py implementing ILLMProvider
  2. Instantiate it in _build_router() below
  3. Done — zero changes to agents, orchestrator, tests, or UI

To add a new storage backend:
  1. Create infrastructure/persistence/new_repo.py implementing IProfileRepository
  2. Replace JsonProfileRepository in _build_repo() below
  3. Done — zero changes to use cases, tests, or UI

S: This file has one job — wire dependencies and expose run_pipeline().
"""
from __future__ import annotations
import uuid
from pathlib import Path

from langgraph.graph import StateGraph, END
from src.config import settings

# ── Infrastructure — imported HERE and ONLY here ──────────────────────
from src.infrastructure.llm.openai_provider      import OpenAIProvider
from src.infrastructure.llm.lmstudio_provider    import LMStudioProvider
from src.infrastructure.llm.llm_router           import LLMRouter
from src.infrastructure.persistence.json_profile_repository \
    import JsonProfileRepository

# ── Domain models (for node-level deserialisation) ─────────────────────
from src.domain.models.email_models import (
    ParsedInput, DetectedIntent, ToneProfile, EmailDraft, ReviewResult)

# ── Use cases ──────────────────────────────────────────────────────────
from src.use_cases.agents.input_parser_agent    import InputParserAgent
from src.use_cases.agents.intent_detector_agent import IntentDetectorAgent
from src.use_cases.agents.tone_stylist_agent    import ToneStylistAgent
from src.use_cases.agents.draft_writer_agent    import DraftWriterAgent
from src.use_cases.agents.personalizer_agent    import PersonalizerAgent
from src.use_cases.agents.reviewer_agent        import ReviewerAgent
from src.use_cases.agents.pipeline_orchestrator import PipelineOrchestrator

from src.interface.workflow.state import GraphState


# ══════════════════════════════════════════════════════
# WIRING — the D principle applied at the system boundary
# ══════════════════════════════════════════════════════

def _build_router() -> LLMRouter:
    """
    D: Concrete providers constructed here; passed as ILLMProvider to LLMRouter;
    LLMRouter itself satisfies ILLMProvider for all agents.
    O: Add a new provider → add its instantiation here. Zero other changes.
    """
    openai   = OpenAIProvider(
        api_key=settings.OPENAI_API_KEY,
        model=settings.OPENAI_MODEL,
        max_tokens=settings.MAX_TOKENS,
    )
    lmstudio = LMStudioProvider(
        base_url=settings.lms_base_url(),
        model=settings.LMS_MODEL,
        api_key=settings.LMS_API_KEY,
        max_tokens=settings.MAX_TOKENS,
        timeout=settings.LMS_TIMEOUT,
    )
    primary  = lmstudio if settings.DEFAULT_PROVIDER == "lmstudio" else openai
    fallback = openai   if settings.DEFAULT_PROVIDER == "lmstudio" else lmstudio
    return LLMRouter(
        primary=primary, fallback=fallback,
        active_provider=settings.DEFAULT_PROVIDER,
    )


def _build_repo() -> JsonProfileRepository:
    """
    D: JsonProfileRepository instantiated here only.
    O: Swap storage → replace class name here. Zero use-case changes.
    """
    return JsonProfileRepository(
        path=(settings.ROOT / "src" / "infrastructure"
              / "persistence" / "user_profiles.json")
    )


# ── Module-level singletons — created ONCE per process ────────────────
_router       = _build_router()
_repo         = _build_repo()
_tone_dir     = settings.ROOT / "data" / "tone_samples"

_orchestrator = PipelineOrchestrator(
    parser       = InputParserAgent(_router),
    detector     = IntentDetectorAgent(_router),
    stylist      = ToneStylistAgent(_router, _tone_dir),
    writer       = DraftWriterAgent(_router),
    personalizer = PersonalizerAgent(_router, _repo),
    reviewer     = ReviewerAgent(_router),
    repo         = _repo,
)
_stylist_ui = ToneStylistAgent(_router, _tone_dir)  # exposed for sidebar


# ── Fallback accumulator ───────────────────────────────────────────────

def _fb(state: GraphState) -> bool:
    """Accumulate fallback flag: True if any node in this run triggered it."""
    return state.get("fallback_used", False) or _router.fallback_triggered


# ── LangGraph nodes ────────────────────────────────────────────────────

def node_parse(state: GraphState) -> dict:
    r = _orchestrator._parser.run(state["raw_input"])
    return {"parsed_input": r.model_dump(), "fallback_used": _fb(state)}

def node_detect(state: GraphState) -> dict:
    r = _orchestrator._detector.run(ParsedInput(**state["parsed_input"]))
    return {"intent": r.model_dump(), "fallback_used": _fb(state)}

def node_style(state: GraphState) -> dict:
    r = _orchestrator._stylist.run(
        state["tone"],
        DetectedIntent(**state["intent"]),
        ParsedInput(**state["parsed_input"]),
    )
    return {"tone_profile": r.model_dump(), "fallback_used": _fb(state)}

def node_write(state: GraphState) -> dict:
    parsed = ParsedInput(**state["parsed_input"])
    intent = DetectedIntent(**state["intent"])
    tone   = ToneProfile(**state["tone_profile"])
    if state.get("review") and state["retry_count"] > 0:
        prev   = EmailDraft(**state["draft"])
        review = ReviewResult(**{**state["review"], "revised_draft": None})
        issues = "\n".join(review.issues + review.suggestions)
        draft  = _orchestrator._writer.regenerate(prev, issues, parsed, tone)
    else:
        draft = _orchestrator._writer.run(parsed, intent, tone)
    return {"draft": draft.model_dump(), "fallback_used": _fb(state)}

def node_personalise(state: GraphState) -> dict:
    r = _orchestrator._personalizer.run(
        EmailDraft(**state["draft"]),
        ParsedInput(**state["parsed_input"]),
        state["user_id"],
    )
    return {"draft": r.model_dump(), "fallback_used": _fb(state)}

def node_review(state: GraphState) -> dict:
    result = _orchestrator._reviewer.run(
        EmailDraft(**state["draft"]),
        DetectedIntent(**state["intent"]),
        ToneProfile(**state["tone_profile"]),
        ParsedInput(**state["parsed_input"]),
    )
    final       = (result.revised_draft or EmailDraft(**state["draft"])).model_dump()
    review_dict = result.model_dump()
    review_dict["revised_draft"] = None   # prevent nested serialisation
    new_retry   = state["retry_count"] + (0 if result.passed else 1)
    return {
        "review"      : review_dict,
        "final_draft" : final,
        "retry_count" : new_retry,
        "fallback_used": _fb(state),
    }

def route_after_review(state: GraphState) -> str:
    review = ReviewResult(**{**state["review"], "revised_draft": None})
    if review.passed:             return "end"
    if state["retry_count"] < 2:  return "write"
    return "end"   # accept best-available draft after MAX_RETRIES


# ── Graph assembly ─────────────────────────────────────────────────────

def _build_graph():
    g = StateGraph(GraphState)
    for name, fn in [
        ("parse",       node_parse),
        ("detect",      node_detect),
        ("style",       node_style),
        ("write",       node_write),
        ("personalise", node_personalise),
        ("review",      node_review),
    ]:
        g.add_node(name, fn)
    g.set_entry_point("parse")
    g.add_edge("parse",       "detect")
    g.add_edge("detect",      "style")
    g.add_edge("style",       "write")
    g.add_edge("write",       "personalise")
    g.add_edge("personalise", "review")
    g.add_conditional_edges(
        "review", route_after_review, {"write": "write", "end": END}
    )
    return g.compile()

_graph = _build_graph()


# ── Public API ─────────────────────────────────────────────────────────

def get_router()    -> LLMRouter:             return _router
def get_repo()      -> JsonProfileRepository: return _repo
def get_stylist_ui()-> ToneStylistAgent:      return _stylist_ui


def run_pipeline(raw_input: str,
                 tone     : str,
                 user_id  : str = "default") -> dict:
    initial: GraphState = {
        "raw_input"   : raw_input, "tone": tone, "user_id": user_id,
        "parsed_input": None, "intent": None, "tone_profile": None,
        "draft": None, "review": None, "final_draft": None,
        "retry_count" : 0, "session_id": str(uuid.uuid4()),
        "fallback_used": False, "error": None,
    }
    result = _graph.invoke(initial)
    return {
        "final_email"  : result["final_draft"]["full_email"],
        "subject_line" : result["final_draft"]["subject_line"],
        "word_count"   : result["final_draft"]["word_count"],
        "review_score" : result["review"]["overall_score"],
        "review_issues": result["review"]["issues"],
        "review_tips"  : result["review"]["suggestions"],
        "session_id"   : result["session_id"],
        "retry_count"  : result["retry_count"],
        "provider_used": _router.active_provider,
        "fallback_used": result["fallback_used"],
    }


if __name__ == "__main__":
    import json as _j
    print(f"Active provider : {settings.DEFAULT_PROVIDER}")
    print(f"LM Studio up    : {_router.is_lmstudio_available()}")
    out = run_pipeline(
        "Follow-up to Sarah Chen, Head of Product at Acme Corp, "
        "about Tuesday's product demo. Be concise.",
        tone="formal",
    )
    print(_j.dumps(
        {k: v for k, v in out.items() if k != "final_email"}, indent=2))
    print("\n--- Email preview (first 300 chars) ---")
    print(out["final_email"][:300], "…")
    if out["fallback_used"]:
        print("\n⚠️  LM Studio was unreachable — used OpenAI as fallback.")
