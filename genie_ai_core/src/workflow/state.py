from typing import TypedDict, List, Dict, Any

class GraphState(TypedDict):
    # Inputs
    user_id: str
    original_prompt: str
    rubric_id: str
    
    # Internal State
    strategy: Dict[str, Any]
    context_docs: str
    current_draft: str
    critique_history: List[str]
    revision_count: int
    
    # Metrics & Outputs
    final_score: int
    is_shippable: bool
    total_tokens: int # <--- Cost Tracking
    step_logs: List[str] # <--- For UI Progress Bar
    draft_variations: List[str]