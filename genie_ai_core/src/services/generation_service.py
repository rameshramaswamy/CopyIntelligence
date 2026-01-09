from sqlalchemy.ext.asyncio import AsyncSession
from src.llm.gateway import LLMGateway
from src.db.models import GenerationLog
from src.api.v1.schemas import GenerationRequest
import time
from fastapi.concurrency import run_in_threadpool
from src.services.context_service import ContextService
from src.workflow.graph import app
from src.db.models import GenerationLog


class GenerationService:
    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    async def generate_with_graph(self, user_id: str, request: GenerationRequest):
        """
        Executes the intelligent loop.
        """
        # Initial State
        inputs = {
            "user_id": user_id,
            "original_prompt": request.prompt,
            "revision_count": 0,
            "critique_history": [],
            "current_draft": "",
            "is_shippable": False,
            "final_score": 0,
            # Initialize empty structures
            "strategy": {}, 
            "context_docs": ""
        }

        # Run the Graph
        # Use ainvoke for async execution
        final_state = await app.ainvoke(inputs)
        
        # Log to DB
        log_entry = GenerationLog(
            user_id=user_id,
            provider="genie-graph",
            model=request.model,
            input_prompt={"user": request.prompt},
            output_text=final_state["current_draft"],
            tokens_used=0, # TODO: Aggregate tokens from all graph steps
            latency_ms=0, # TODO: Calculate duration
            # Store the score in metadata (requires DB schema update or storing in JSON field)
        )
        self.db.add(log_entry)
        await self.db.commit()

        return {
            "text": final_state["current_draft"],
            "score": final_state["final_score"],
            "iterations": final_state["revision_count"]
        }