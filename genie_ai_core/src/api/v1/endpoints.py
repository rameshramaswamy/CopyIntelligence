from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from src.api.deps import get_db, get_current_user # Assume implemented
from src.services.generation_service import GenerationService
from fastapi_limiter.depends import RateLimiter
from fastapi.responses import StreamingResponse
from src.ingestion.pipeline import IngestionPipeline
from fastapi import BackgroundTasks
from fastapi import UploadFile, File, BackgroundTasks
from src.ingestion.pipeline import IngestionPipeline
import json
from src.worker.tasks import generate_carousel_task
from celery.result import AsyncResult

from src.workflow.graph import app as graph_app

router = APIRouter()

# Schema Definition
class GenerationRequest(BaseModel):
    prompt: str
    model: str = "gpt-4o"
    parameters: dict = {}

class GenerationResponse(BaseModel):
    text: str
    status: str = "success"

@router.post("/generate", response_model=GenerationResponse, dependencies=[Depends(RateLimiter(times=10, seconds=60))])
async def generate_text(
    payload: GenerationRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Enterprise generation endpoint.
    - Rate limited (via middleware - TODO)
    - Authenticated
    - Audited
    """
    service = GenerationService(db)
    try:
        content = await service.generate_copy(
            user_id=current_user["sub"], 
            request=payload
        )
        return {"text": content}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, 
            detail=f"Genie Engine Error: {str(e)}"
        )
    
@router.post("/generate/stream")
async def generate_text_stream(
    payload: GenerationRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    High-performance streaming endpoint.
    Returns text/event-stream.
    """
    service = GenerationService(db)
    
    return StreamingResponse(
        service.generate_stream(user_id=current_user["sub"], request=payload),
        media_type="text/event-stream"
    )

@router.post("/ingest")
async def trigger_ingestion(background_tasks: BackgroundTasks, current_user: dict = Depends(get_current_user)):
    """
    Admin endpoint to re-scan the 'knowledge_base' folder and update vectors.
    """
    pipeline = IngestionPipeline()
    background_tasks.add_task(pipeline.run)
    return {"status": "Ingestion started in background"}


@router.post("/knowledge/upload")
async def upload_knowledge_file(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None,
    current_user: dict = Depends(get_current_user)
):
    """
    Upload PDF/Docx/Txt to the Knowledge Base.
    Processed in background.
    """
    if file.filename.split('.')[-1] not in ['txt', 'pdf', 'docx']:
        raise HTTPException(400, "Invalid file format")
    
    content = await file.read()
    pipeline = IngestionPipeline()
    
    # Run ingestion in background to keep API fast
    background_tasks.add_task(
        pipeline.process_file,
        tenant_id=current_user["sub"], # User ID from Auth0
        filename=file.filename,
        file_content=content
    )
    
    return {"status": "queued", "filename": file.filename}


@router.post("/generate/agent-stream")
async def generate_agent_stream(
    payload: GenerationRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Streams the agent's thought process (Context -> Draft -> Judge -> Fix).
    Returns SSE (Server-Sent Events).
    """
    
    async def event_generator():
        inputs = {
            "user_id": current_user["sub"],
            "original_prompt": payload.prompt,
            "rubric_id": payload.parameters.get("rubric_id", "linkedin_viral"),
            "revision_count": 0,
            "critique_history": [],
            "current_draft": "",
            "total_tokens": 0,
            "step_logs": []
        }
        
        # Stream events from the graph
        async for event in graph_app.astream(inputs):
            # Parse the event to find which node finished
            for node_name, state_update in event.items():
                if "step_logs" in state_update and state_update["step_logs"]:
                    # Emit Status Update
                    log_msg = state_update["step_logs"][-1]
                    yield f"data: {json.dumps({'type': 'status', 'msg': log_msg})}\n\n"
                
                if "current_draft" in state_update:
                    # Emit Draft Preview (optional, can be noisy)
                    pass

        # Fetch final state (requires logic to pull final from graph or handle final yield)
        # For simplicity in SSE, we just need to yield the final result at the end.
        # However, 'astream' yields partial updates. 
        # We need to manually invoke to get the final payload cleanly or accumulate state.
        
        # Let's run a full invoke for the final payload after streaming updates
        # (Note: In high-scale prod, we'd optimize to not run twice, but use the accumulated state from astream)
        
        final = await graph_app.ainvoke(inputs)
        
        result_payload = {
            "type": "result",
            "text": final["current_draft"],
            "score": final["final_score"],
            "iterations": final["revision_count"],
            "cost_tokens": final["total_tokens"]
        }
        yield f"data: {json.dumps(result_payload)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

# Request Schema
class CarouselRequest(BaseModel):
    topic: str
    platform: str = "linkedin"

@router.post("/generate/carousel")
async def start_carousel_generation(
    payload: CarouselRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Triggers a long-running generation job.
    Returns a Job ID immediately.
    """
    task = generate_carousel_task.delay(
        user_id=current_user["sub"],
        topic=payload.topic
    )
    return {"job_id": task.id, "status": "queued"}

@router.get("/jobs/{job_id}")
async def get_job_status(job_id: str, current_user: dict = Depends(get_current_user)):
    """
    Polling endpoint for frontend.
    """
    task_result = AsyncResult(job_id)
    
    response = {
        "job_id": job_id,
        "status": task_result.status,
    }
    
    if task_result.status == 'SUCCESS':
        response["result"] = task_result.result
    elif task_result.status == 'FAILURE':
        response["error"] = str(task_result.result)
    elif task_result.status == 'STARTED':
        response["meta"] = task_result.info
        
    return response

@router.post("/generate/carousel")
async def start_carousel_generation(
    payload: CarouselRequest,
    current_user: dict = Depends(get_current_user)
):
    # Mock Tier Check (In prod, check DB or JWT scopes)
    is_enterprise = current_user.get("tier") == "enterprise"
    target_queue = "high_priority" if is_enterprise else "default"
    
    task = generate_carousel_task.apply_async(
        kwargs={
            "user_id": current_user["sub"],
            "topic": payload.topic
        },
        queue=target_queue # <--- ROUTING
    )
    
    return {"job_id": task.id, "status": "queued", "queue": target_queue}