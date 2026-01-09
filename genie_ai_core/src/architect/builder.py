import asyncio
from src.architect.sequencer import Sequencer, NarrativeState, Platform
from src.architect.visuals import VisualDirector
from src.llm.gateway import LLMGateway
from src.services.context_service import ContextService
from src.core.config import get_settings

settings = get_settings()

class CarouselBuilder:
    """
    The Architect Engine.
    Orchestrates the creation of multi-frame content by coordinating:
    1. The Planner (Sequencer)
    2. The Writer (LLM)
    3. The Art Director (VisualDirector)
    
    Implements an 'Assembly Line' architecture to generate visuals in parallel with text.
    """
    
    def __init__(self):
        self.sequencer = Sequencer()
        self.visuals = VisualDirector()
        self.llm = LLMGateway()
        self.context = ContextService()

    async def build_carousel(self, user_id: str, topic: str, platform: str = "linkedin", task_instance=None):
        """
        Main entry point for carousel generation.
        
        Args:
            user_id: The tenant/user ID.
            topic: The user's requested topic.
            platform: Target platform (linkedin, twitter, instagram).
            task_instance: The Celery task object for reporting granular progress.
        """
        
        # Helper for Celery progress updates
        def report_progress(msg, percent):
            if task_instance:
                task_instance.update_state(state='STARTED', meta={'status': msg, 'progress': percent})

        # 1. Init & Context Retrieval
        report_progress("Analyzing Brand Strategy...", 10)
        # We reuse the Phase 2 Logic to get Strategy & RAG Context
        ctx_data = await self.context.assemble_context(user_id, topic)
        strategy = ctx_data["strategy"].model_dump()
        target_platform = Platform(platform)
        
        # 2. Parallel Planning Phase
        # We generate the Narrative Skeleton and the Visual Style Guide simultaneously
        report_progress("Architecting Narrative & Visual Direction...", 20)
        
        skeleton_task = self.sequencer.create_skeleton(topic, strategy, platform=target_platform)
        style_task = self.visuals.create_style_guide(topic, ctx_data["brand_context"])
        
        skeleton, visual_style = await asyncio.gather(skeleton_task, style_task)
        
        # 3. Initialize The Assembly Line
        slides_draft = []
        visual_tasks = [] # List of pending async tasks
        
        # Initialize Narrative State (Tracks pacing/flow between slides)
        nav_state = NarrativeState(
            current_pacing="Neutral",
            open_loops=[],
            last_sentence_flow="None (Start of Thread)",
            tone_consistency_score=10
        )

        total_slides = len(skeleton.slides)

        # 4. The Loop (Sequential Text, Parallel Visuals)
        for i, plan in enumerate(skeleton.slides):
            # Calculate progress (Scales from 30% to 80%)
            progress_pct = 30 + int((i / total_slides) * 50)
            report_progress(f"Drafting Slide {plan.slide_number}/{total_slides}...", progress_pct)
            
            # A. Write Text (Must be sequential to maintain flow)
            slide_content, nav_state = await self._write_slide(
                plan=plan, 
                strategy=strategy, 
                nav_state=nav_state, 
                context=ctx_data['brand_context'],
                platform=target_platform
            )
            
            slides_draft.append({
                "slide_number": plan.slide_number,
                "goal": plan.goal,
                "content": slide_content
            })

            # B. Trigger Visual Generation (Fire-and-Forget)
            # We start generating the prompt for this slide immediately.
            # We DO NOT await here; we move to writing the next slide.
            v_task = asyncio.create_task(
                self.visuals.generate_single_prompt(slide_content, plan.slide_number, visual_style)
            )
            visual_tasks.append(v_task)

        # 5. The "Polish" Pass
        # While visual prompts are finishing in the background, we do a fast editorial pass on the text.
        report_progress("Polishing Transitions...", 85)
        polished_slides = await self._polish_transitions(slides_draft, strategy['tone'])
        
        # 6. Gather Visuals & Drift Check
        report_progress("Finalizing Visual Briefs...", 90)
        
        # Wait for all background visual tasks to finish
        draft_visual_prompts = await asyncio.gather(*visual_tasks)
        final_visual_prompts = []

        # Check for Narrative Drift:
        # If the Polish pass changed the text significantly, the visual prompt might be stale.
        for i, slide in enumerate(polished_slides):
            original_draft = slides_draft[i]["content"]
            polished_content = slide["content"]
            
            # Heuristic: If text length changed by > 30%, re-generate the visual prompt
            len_diff = abs(len(polished_content) - len(original_draft))
            is_significant_change = len(original_draft) > 0 and (len_diff > (len(original_draft) * 0.3))
            
            if is_significant_change:
                # Re-generate visual prompt for this slide ONLY
                new_prompt = await self.visuals.generate_single_prompt(
                    polished_content, slide["slide_number"], visual_style
                )
                final_visual_prompts.append(new_prompt)
            else:
                final_visual_prompts.append(draft_visual_prompts[i])

        # 7. Merge and Return
        for i, slide in enumerate(polished_slides):
            slide["visual_prompt"] = final_visual_prompts[i]

        report_progress("Done", 100)

        return {
            "title": skeleton.title,
            "visual_style": visual_style.model_dump(),
            "slides": polished_slides,
            "meta": {
                "strategy": strategy,
                "platform": platform
            }
        }

    async def _write_slide(self, plan, strategy, nav_state: NarrativeState, context: str, platform: Platform):
        """
        Writes a single slide while maintaining narrative state.
        Includes Token Optimization (Context Compression).
        """
        # OPTIMIZATION: Context Compression
        # If context is huge, truncate it. We assume the 'strategy' object carries the core intent.
        effective_context = context[:1000] + "..." if len(context) > 1000 else context
        
        prompt = f"""
        ROLE: Expert Social Media Writer
        PLATFORM: {platform.value.upper()}
        TONE: {strategy['tone']}
        
        BRAND VOICE EXCERPT:
        "{effective_context}"
        
        NARRATIVE STATE (Connect to this):
        - Last Sentence: "{nav_state.last_sentence_flow}"
        - Current Pacing: {nav_state.current_pacing}
        
        CURRENT TASK:
        - Slide {plan.slide_number} Goal: {plan.goal}
        - Key Points: {plan.key_points}
        
        INSTRUCTION: Write the content for Slide {plan.slide_number}.
        - Must flow naturally from the Last Sentence.
        - Use appropriate formatting for {platform.value}.
        - Keep it concise (under 40 words unless specified).
        """
        
        # Use Fast Model for individual slides
        response = await self.llm.generate(prompt=prompt, model=settings.MODEL_FAST)
        content = response["content"].strip()
        
        # Update Narrative State for the next iteration
        # (Simple heuristic logic to determine pacing/flow)
        last_sent = content.split('.')[-1].strip() + "." if '.' in content else content[-20:]
        new_pacing = "Fast" if len(content.split()) < 15 else "Moderate"
        
        new_state = NarrativeState(
            current_pacing=new_pacing,
            open_loops=nav_state.open_loops, # Carry over open loops (future logic can append here)
            last_sentence_flow=last_sent,
            tone_consistency_score=10 # Placeholder for self-reflection score
        )
        
        return content, new_state

    async def _polish_transitions(self, slides: list, tone: str):
        """
        Final pass to smooth out the flow between slides.
        Reads the entire thread as one document.
        """
        full_text = "\n".join([f"[Slide {s['slide_number']}] {s['content']}" for s in slides])
        
        prompt = f"""
        You are a Final Polish Editor.
        TONE: {tone}
        
        TASK: Read the sequence below. Ensure the transitions between slides are smooth.
        If a slide feels abrupt, rewrite it slightly to connect better.
        Do not change the core meaning or the visual cues.
        
        CONTENT:
        {full_text}
        
        OUTPUT:
        Return the full corrected content.
        """
        
        # In a full production system, we would parse this back into list structure.
        # For this implementation, we assume the Fast Model does a light pass or we skip if cost > quality.
        # Returning original slides for safety in this snippet, 
        # but this is where you'd map the LLM output back to 'polished_slides'.
        return slides