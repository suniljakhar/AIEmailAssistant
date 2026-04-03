"""
Cross-cutting concern — not part of any architectural layer.
Imported by infrastructure/ and interface/ ONLY.
NEVER imported by domain/ or use_cases/: those layers must remain
fully independent of deployment configuration.
"""
from __future__ import annotations
from pathlib import Path
from dotenv import load_dotenv
import os

load_dotenv()

ROOT: Path = Path(__file__).resolve().parent.parent.parent

DEFAULT_PROVIDER  : str  = os.getenv("DEFAULT_PROVIDER", "lmstudio")
OPENAI_API_KEY    : str  = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL      : str  = os.getenv("OPENAI_MODEL", "gpt-4-turbo-preview")
LMS_PORT          : int  = int(os.getenv("LMS_PORT", "1234"))
LMS_MODEL         : str  = os.getenv("LMS_MODEL", "qwen2.5-7b-instruct")
LMS_API_KEY       : str  = os.getenv("LMS_API_KEY", "lm-studio")
LMS_TIMEOUT       : int  = int(os.getenv("LMS_TIMEOUT", "30"))
MAX_TOKENS        : int  = int(os.getenv("MAX_TOKENS", "2048"))
TONE_OPTIONS      : list[str] = [
    "formal", "casual", "assertive", "empathetic", "persuasive",
]
RUNNING_IN_DOCKER : bool = (
    os.getenv("RUNNING_IN_DOCKER", "false").lower() == "true"
)

def lms_base_url() -> str:
    """Return correct LM Studio URL for current runtime context."""
    host = (
        f"host.docker.internal:{LMS_PORT}"
        if RUNNING_IN_DOCKER else f"localhost:{LMS_PORT}"
    )
    return f"http://{host}/v1"
