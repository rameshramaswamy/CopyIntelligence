from langfuse import Langfuse
from src.core.config import get_settings
import os

settings = get_settings()

# Initialize Singleton
langfuse = Langfuse(
    public_key=settings.LANGFUSE_PUBLIC_KEY,
    secret_key=settings.LANGFUSE_SECRET_KEY,
    host=settings.LANGFUSE_HOST
)

def trace_execution(name: str, user_id: str, inputs: dict):
    """
    Starts a trace for a chain execution.
    """
    trace = langfuse.trace(
        name=name,
        user_id=user_id,
        input=inputs
    )
    return trace

def log_step(trace, step_name: str, inputs: dict, outputs: dict, metadata: dict = None):
    """
    Logs an individual step (e.g., "Judge Agent").
    """
    trace.span(
        name=step_name,
        input=inputs,
        output=outputs,
        metadata=metadata
    )

def finalize_trace(trace, output: dict):
    trace.update(output=output)