from typing import TypedDict, Optional


class GraphState(TypedDict):
    raw_input    : str
    tone         : str
    user_id      : str
    parsed_input : Optional[dict]
    intent       : Optional[dict]
    tone_profile : Optional[dict]
    draft        : Optional[dict]
    review       : Optional[dict]
    final_draft  : Optional[dict]
    retry_count  : int
    session_id   : str
    fallback_used: bool
    error        : Optional[str]
