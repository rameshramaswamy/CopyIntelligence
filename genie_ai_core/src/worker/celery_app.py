from celery import Celery
from kombu import Queue, Exchange
from src.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "genie_tasks",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["src.worker.tasks"]
)

# Enterprise Configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=600, # 10 minutes max for long carousels
    worker_prefetch_multiplier=1, # Prevent one worker from hogging tasks
    
    # Priority Queue Definition
    task_queues=(
        Queue('high_priority', Exchange('high_priority'), routing_key='high_priority'),
        Queue('default', Exchange('default'), routing_key='default'),
    ),
    task_default_queue='default',
    task_default_exchange='default',
    task_default_routing_key='default',
)