from typing import Dict, List
from pydantic import BaseModel, Field


class FeedbackItem(BaseModel):
    issue_type: str = Field(..., description="e.g., 'Tone', 'Hook', 'Slop'")
    offending_text: str = Field(..., description="The exact text snippet that failed")
    fix_instruction: str = Field(..., description="How to fix this specific snippet")

class ScoreCard(BaseModel):
    score: int
    reasoning: str
    detailed_feedback: List[FeedbackItem] = [] # New Surgical Feedback
    binary_pass: bool
    
class RubricConfig(BaseModel):
    name: str
    criteria: str
    min_score: int = 85

class RubricRegistry:
    """
    Enterprise Registry. In production, this would load from the Postgres DB.
    """
    _registry = {
        "linkedin_viral": RubricConfig(
            name="LinkedIn Viral",
            criteria="""
            1. HOOK (30pts): First line must be <15 words and create curiosity.
            2. FORMAT (20pts): One sentence per line. No paragraphs > 3 lines.
            3. TONE (20pts): Professional but conversational. No academic jargon.
            4. VALUE (30pts): Clear takeaway/actionable advice.
            """,
            min_score=85
        ),
        "corporate_blog": RubricConfig(
            name="Corporate Blog",
            criteria="""
            1. SEO (20pts): Primary keywords included naturally.
            2. STRUCTURE (30pts): Clear H2s and H3s.
            3. DEPTH (30pts): Evidence-based claims.
            4. VOICE (20pts): Authoritative and reassuring.
            """,
            min_score=90 # Stricter standard
        )
    }

    @classmethod
    def get(cls, key: str) -> RubricConfig:
        return cls._registry.get(key, cls._registry["linkedin_viral"])