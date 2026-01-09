from src.llm.gateway import LLMGateway
from src.core.config import get_settings
from pydantic import BaseModel, Field
import instructor
from openai import AsyncOpenAI

from typing import List, Optional

settings = get_settings()

class VisualAsset(BaseModel):
    name: str = Field(..., description="e.g., 'The Hero', 'The Gadget'")
    description: str = Field(..., description="Detailed physical description to repeat in every prompt")

class VisualStyle(BaseModel):
    art_direction: str = Field(..., description="e.g., 'Minimalist Line Art', 'Cyberpunk 3D Render'")
    color_palette: str = Field(..., description="e.g., 'Neon Blue and Black'")
    midjourney_parameters: str = Field(..., description="e.g., '--ar 4:5 --v 6.0 --style raw'")
    negative_prompt: str = Field(..., description="What to avoid visually")
    recurring_assets: List[VisualAsset] = Field(default=[], description="Objects/Characters that must appear in every slide")

class VisualDirector:
    def __init__(self):
        self.llm = LLMGateway()
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.client = instructor.patch(client, mode=instructor.Mode.TOOLS)

    async def create_style_guide(self, topic: str, brand_context: str) -> VisualStyle:
        """
        Now also defines Recurring Assets to ensure continuity.
        """
        system_prompt = f"""
        You are an Art Director.
        BRAND CONTEXT: {brand_context[:500]}
        
        TASK:
        1. Define the Visual Style.
        2. Define 1 Main Subject (Asset) that acts as the visual anchor for the carousel.
           (e.g., "A glowing blue geometric cube", "A minimal stick figure with a red tie").
        """
        
        return await self.client.chat.completions.create(
            model=settings.MODEL_SMART,
            response_model=VisualStyle,
            messages=[{"role": "system", "content": system_prompt}]
        )

    async def generate_single_prompt(self, slide_content: str, slide_number: int, style: VisualStyle) -> str:
        """
        OPTIMIZATION: Generates prompt for a single slide.
        Called asynchronously inside the Builder loop.
        """
        # Construct the Asset String
        asset_instruction = ""
        if style.recurring_assets:
            asset_instruction = "MANDATORY RECURRING SUBJECTS:\n" + "\n".join(
                [f"- {a.name}: {a.description}" for a in style.recurring_assets]
            )

        prompt = f"""
        You are a Prompt Engineer.
        STYLE: {style.art_direction}
        COLORS: {style.color_palette}
        
        {asset_instruction}
        
        TASK: Write a prompt for: "{slide_content}"
        CONSTRAINT: You MUST include the Recurring Subjects in the scene.
        """
        
        result = await self.llm.generate(
            prompt=prompt,
            model=settings.MODEL_FAST # Use fast model for visual prompts, it's sufficient
        )
        return result["content"].strip()