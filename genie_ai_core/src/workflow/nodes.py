import asyncio
from src.workflow.state import GraphState
from src.llm.gateway import LLMGateway
from src.evaluator.judge import JudgeAgent
from src.services.context_service import ContextService
from src.guardrails.pii import PIIGuard
from src.core.config import get_settings

# --- Initialization (Singleton Scope) ---
settings = get_settings()
llm = LLMGateway()
context_service = ContextService()
judge = JudgeAgent()
pii_guard = PIIGuard()

# --- Node Definitions ---

async def context_node(state: GraphState):
    """
    Step 1: Understand & Retrieve.
    - Sanitizes input.
    - Retrieves Brand Context, Strategy, and Gold Standard Reference in parallel.
    """
    # 1. PII Scrubbing
    clean_prompt = pii_guard.sanitize(state["original_prompt"])
    
    # 2. Parallel Retrieval (Brain Layer)
    # We fetch the Context/Strategy AND a "Gold Standard" post to calibrate the Judge
    ctx_task = context_service.assemble_context(state["user_id"], clean_prompt)
    gold_task = context_service.get_gold_standard(state["user_id"], clean_prompt)
    
    # Wait for both
    ctx, gold_standard = await asyncio.gather(ctx_task, gold_task)
    
    return {
        "strategy": ctx["strategy"].model_dump(),
        "context_docs": ctx["brand_context"],
        "gold_standard": gold_standard,
        "original_prompt": clean_prompt, # Update state with sanitized version
        "step_logs": ["Context, Strategy, and Gold Standard retrieved."]
    }


async def drafter_node(state: GraphState):
    """
    Step 2: Generate Drafts.
    - Iteration 0: Uses 'Tournament' pattern (3 parallel drafts) via Fast Model.
    - Iteration N: Uses 'Fixer' pattern (Single rewrite) via Smart Model.
    """
    
    # --- MODE A: TOURNAMENT (First Try) ---
    if state["revision_count"] == 0 and settings.ENABLE_TOURNAMENT:
        prompt_base = f"""
        ROLE: Enterprise Copywriter
        STRATEGY: {state['strategy']['tone']}
        GOAL: {state['strategy']['rationale']}
        CONTEXT: {state['context_docs']}
        TASK: {state['original_prompt']}
        """
        
        # Spawn 3 parallel requests using the CHEAP/FAST model
        tasks = [
            llm.generate(
                prompt=prompt_base + f"\n\nVARIATION OPTION {i+1}", 
                model=settings.MODEL_FAST
            )
            for i in range(3)
        ]
        
        results = await asyncio.gather(*tasks)
        
        # Aggregate Results
        draft_variations = [r["content"] for r in results]
        total_tokens = sum(r["usage"].get("total_tokens", 0) for r in results)
        
        return {
            "draft_variations": draft_variations,
            "current_draft": draft_variations[0], # Temporary default
            "revision_count": 1,
            "total_tokens": state.get("total_tokens", 0) + total_tokens,
            "step_logs": [f"Generated 3 tournament variations using {settings.MODEL_FAST}."]
        }

    # --- MODE B: REWRITE (Fixing Issues) ---
    else:
        last_critique = state["critique_history"][-1]
        
        # System Prompt Injection: Force the model to be a "Fixer"
        system_role = f"""
        You are a Senior Editor. 
        Your ONLY goal is to fix the specific issues flagged in the critique.
        Do not change parts of the text that were not flagged.
        MAINTAIN BRAND VOICE.
        
        CRITICAL CONSTRAINT TO FIX: {last_critique}
        """

        prompt = f"""
        ORIGINAL TASK: {state['original_prompt']}
        
        CURRENT DRAFT:
        {state['current_draft']}
        
        INSTRUCTION: Rewrite the draft to address the critique above.
        """

        # Use SMART model for reasoning-heavy fixes
        result = await llm.generate(
            prompt=prompt, 
            model=settings.MODEL_SMART,
            system_role=system_role
        )
        
        return {
            "current_draft": result["content"],
            "revision_count": state["revision_count"] + 1,
            "total_tokens": state.get("total_tokens", 0) + result["usage"].get("total_tokens", 0),
            "step_logs": [f"Rewritten draft using {settings.MODEL_SMART} to address critique."]
        }


async def judge_node(state: GraphState):
    """
    Step 3: Evaluate.
    - Uses Listwise Ranking if multiple drafts exist.
    - Uses Absolute Scoring to determine Shippability.
    """
    variations = state.get("draft_variations", [])
    rubric_id = state.get("rubric_id", "linkedin_viral")
    
    # --- PATH A: RANKING (Selecting the Winner) ---
    if variations:
        # Rank the 3 drafts against each other (One LLM call)
        ranking_result = await judge.rank_drafts(
            drafts=variations,
            original_prompt=state["original_prompt"],
            rubric_id=rubric_id
        )
        
        winner_idx = ranking_result.best_draft_index
        best_draft = variations[winner_idx]
        rank_log = f"Ranked {len(variations)} drafts. Winner: Option {winner_idx+1}."
    else:
        # No variations (Rewrite mode), so the current draft is the candidate
        best_draft = state["current_draft"]
        rank_log = "Evaluating rewritten draft."

    # --- PATH B: SCORING (Absolute Quality Check) ---
    # We must score the winner to see if it actually passes the bar
    score_card = await judge.evaluate(
        draft=best_draft,
        original_prompt=state["original_prompt"],
        rubric_id=rubric_id,
        context=state["context_docs"],
        gold_standard=state.get("gold_standard")
    )
    
    log_msg = f"{rank_log} Final Score: {score_card.score}/100."
    if not score_card.binary_pass:
        log_msg += " REJECTED. Triggering Rewrite."
    else:
        log_msg += " PASSED."

    return {
        "current_draft": best_draft,
        "draft_variations": [], # Clear variations so next loop treats it as single draft
        "final_score": score_card.score,
        "is_shippable": score_card.binary_pass,
        "critique_history": state["critique_history"] + [score_card.reasoning],
        "step_logs": [log_msg]
    }