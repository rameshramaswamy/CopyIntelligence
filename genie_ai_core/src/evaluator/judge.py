import instructor
from openai import AsyncOpenAI
from src.core.config import get_settings
from src.evaluator.rubrics import ScoreCard, RubricRegistry
from src.guardrails.slop_list import check_slop
from src.utils.logger import logger
from typing import List
from pydantic import BaseModel
settings = get_settings()


class RankedDraft(BaseModel):
    rank: int # 1 = Best
    draft_index: int
    reasoning: str

class RankingOutput(BaseModel):
    rankings: List[RankedDraft]
    best_draft_index: int


class JudgeAgent:
    def __init__(self):
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.client = instructor.patch(client, mode=instructor.Mode.TOOLS)

    async def rank_drafts(self, drafts: List[str], original_prompt: str, rubric_id: str) -> RankingOutput:
        """
        OPTIMIZATION: Compare 3 drafts at once.
        LLMs are 20-30% more accurate when ranking vs scoring.
        """
        rubric = RubricRegistry.get(rubric_id)
        
        # Format drafts for the prompt
        draft_text = "\n\n".join([f"--- DRAFT {i} ---\n{d}" for i, d in enumerate(drafts)])
        
        system_prompt = f"""
        You are a Lead Editor. You have {len(drafts)} drafts.
        
        RUBRIC ({rubric.name}):
        {rubric.criteria}
        
        TASK:
        Rank them from Best (1) to Worst.
        Select the absolute best option to ship.
        """
        
        try:
            result = await self.client.chat.completions.create(
                model="gpt-4o",
                response_model=RankingOutput,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"USER REQUEST: {original_prompt}\n\nCANDIDATES:\n{draft_text}"}
                ]
            )
            return result
        except Exception as e:
            logger.error(f"Ranking failed: {e}")
            # Fallback: Default to index 0
            return RankingOutput(rankings=[], best_draft_index=0)

    async def evaluate(self, draft: str, original_prompt: str, rubric_id: str, context: str, gold_standard: str = None) -> ScoreCard:
        # 1. Load Config
        rubric_config = RubricRegistry.get(rubric_id)
        
        # 2. Slop Check
        slop_words = check_slop(draft)
        slop_penalty = len(slop_words) * 10 # Strict penalty

        reference_block = ""
        if gold_standard:
            reference_block = f"""
            GOLD STANDARD REFERENCE (Calibrate your scoring against this):
            "{gold_standard[:500]}..."
            (If the draft is equal/better than this, score > 90. If worse, score < 80.)
            """

        # 3. LLM Evaluation
        system_prompt = f"""
        You are a Quality Assurance Editor. 
        {reference_block}
        BRAND CONTEXT (Verify against this):
        {context[:2000]}...
        
        RUBRIC ({rubric_config.name}):
        {rubric_config.criteria}
        
        PASSING SCORE: {rubric_config.min_score}
        
        BANNED WORDS: {slop_words}

        INSTRUCTIONS:
        - Score the content.
        - If you deduct points, you MUST quote the exact text in 'offending_text'.
        - Provide specific fix instructions (e.g., 'Change "delve" to "explore"').
        """
        
        try:
            card = await self.client.chat.completions.create(
                model="gpt-4o",
                response_model=ScoreCard,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"USER REQUEST: {original_prompt}\n\nDRAFT TO JUDGE:\n{draft}"}
                ]
            )
            
            # Apply Penalties
            if slop_words:
                card.score = max(0, card.score - slop_penalty)
                card.critique.append(f"Detected banned words: {slop_words}")
                card.binary_pass = False # Auto fail on slop
            elif card.score < rubric_config.min_score:
                card.binary_pass = False
            else:
                card.binary_pass = True

            return card

        except Exception as e:
            logger.error(f"Judge Logic Failed: {e}")
            return ScoreCard(score=0, reasoning="System Error", critique=["Retry"], binary_pass=False)