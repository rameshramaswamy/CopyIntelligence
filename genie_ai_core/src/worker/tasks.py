import asyncio
from celery import shared_task
from src.architect.builder import CarouselBuilder

@shared_task(bind=True, name="generate_carousel_task")
def generate_carousel_task(self, user_id: str, topic: str):
    """
    Background job.
    'bind=True' allows access to 'self.update_state'.
    """
    try:
        async def run_async():
            builder = CarouselBuilder()
            # Pass 'self' to allow the builder to update Celery state
            result = await builder.build_carousel(user_id, topic, task_instance=self)
            return result

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(run_async())
        loop.close()
        
        return result

    except Exception as e:
        self.update_state(state='FAILURE', meta={'error': str(e)})
        raise e