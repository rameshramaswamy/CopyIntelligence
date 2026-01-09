from pydantic import BaseModel, Field
from typing import List
import instructor
from src.llm.gateway import LLMGateway
from src.core.config import get_settings
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

settings = get_settings()

class NarrativeState(BaseModel):
    """
    Optimized context object passed between slides.
    Replaces raw text dump to save tokens and maintain focus.
    """
    current_pacing: str = Field(..., description="e.g., 'Fast/Urgent' or 'Slow/Reflective'")
    open_loops: list[str] = Field(default=[], description="Unanswered questions to address later")
    last_sentence_flow: str = Field(..., description="The exact last sentence to ensure connection")
    tone_consistency_score: int = Field(default=10, description="Internal check 1-10")

class SlidePlan(BaseModel):
    slide_number: int
    goal: str = Field(..., description="The purpose of this slide (e.g., 'Agitate Pain')")
    key_points: List[str] = Field(..., description="Bullet points to cover")

class CarouselSkeleton(BaseModel):
    title: str
    slides: List[SlidePlan]
    pacing_notes: str

class Platform(str, Enum):
    LINKEDIN = "linkedin"
    TWITTER = "twitter"
    INSTAGRAM = "instagram"

class PlatformRules(BaseModel):
    max_tokens_per_slide: int
    hook_frequency: str # "Every Slide", "First/Last", "None"
    structure_template: str


class Sequencer:
    def __init__(self):
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.client = instructor.patch(client, mode=instructor.Mode.TOOLS)

    def _get_platform_rules(self, platform: Platform) -> PlatformRules:
        """
        Defines constraints for different output formats.
        """
        if platform == Platform.LINKEDIN:
            return PlatformRules(
                max_tokens_per_slide=40, # Short text, big font
                hook_frequency="Every Slide",
                structure_template="Headline -> Core Point -> Swipe Trigger"
            )
        elif platform == Platform.TWITTER:
            return PlatformRules(
                max_tokens_per_slide=280, # Tweet limit
                hook_frequency="None",
                structure_template="Hook -> Value -> Numbering (X/Y)"
            )
        else: # Default
            return PlatformRules(
                max_tokens_per_slide=50,
                hook_frequency="First/Last",
                structure_template="Standard"
            )

    async def create_skeleton(self, topic: str, strategy: dict, platform: Platform = Platform.LINKEDIN) -> CarouselSkeleton:
        """
        Now accepts Platform argument to adjust the plan.
        """
        rules = self._get_platform_rules(platform)
        
        system_prompt = f"""
        You are a Social Media Architect. Plan a {platform.value} narrative.
        
        PLATFORM RULES:
        - Structure: {rules.structure_template}
        - Swipe Hooks: {rules.hook_frequency}
        
        STRATEGY TONE: {strategy.get('tone', 'Professional')}
        """
        
        return await self.client.chat.completions.create(
            model=settings.MODEL_SMART,
            response_model=CarouselSkeleton,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"TOPIC: {topic}"}
            ]
        )