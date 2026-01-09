import instructor
from openai import AsyncOpenAI
from pydantic import BaseModel, Field
from enum import Enum
from src.core.config import get_settings
from src.utils.logger import logger

settings = get_settings()

class AwarenessLevel(str, Enum):
    UNAWARE = "Unaware"
    PROBLEM_AWARE = "Problem Aware"
    SOLUTION_AWARE = "Solution Aware"
    PRODUCT_AWARE = "Product Aware"

class StrategyDecision(BaseModel):
    awareness: AwarenessLevel = Field(..., description="The user's awareness stage based on Schwartz's model")
    tone: str = Field(..., description="Adjectives describing the voice (e.g., 'Authoritative', 'Playful')")
    rationale: str = Field(..., description="Brief reason for this strategy selection")

class StrategyRouter:
    def __init__(self):
        # Patch OpenAI client with Instructor for structured output
        # (LiteLLM also supports this, but native instructor is more robust for complex schemas)
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.client = instructor.patch(client, mode=instructor.Mode.TOOLS)

    async def determine_strategy(self, user_prompt: str) -> StrategyDecision:
        try:
            return await self.client.chat.completions.create(
                model="gpt-4o",
                response_model=StrategyDecision,
                messages=[
                    {"role": "system", "content": "You are a Chief Marketing Officer. Analyze the intent."},
                    {"role": "user", "content": f"Request: {user_prompt}"}
                ],
                max_retries=2,
            )
        except Exception as e:
            logger.error(f"Strategy Extraction Failed: {e}")
            # Fallback
            return StrategyDecision(
                awareness=AwarenessLevel.SOLUTION_AWARE,
                tone="Professional",
                rationale="Fallback due to error"
            )