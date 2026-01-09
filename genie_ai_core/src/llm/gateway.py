import litellm
from litellm import Router
from litellm.caching import Cache
from src.core.config import get_settings
from src.utils.logger import logger
from typing import AsyncGenerator

settings = get_settings()

# 1. Initialize Caching (Redis)
if settings.ENABLE_LLM_CACHE:
    litellm.cache = Cache(
        type="redis", 
        host=settings.REDIS_URL.split(":")[1].replace("//", ""), 
        port=6379
    )

class LLMGateway:
    def __init__(self):
        # 2. Define Model List with Fallbacks
        self.model_list = [
            {
                "model_name": "gpt-4o", # The alias we use in code
                "litellm_params": {
                    "model": "openai/gpt-4o", 
                    "api_key": settings.OPENAI_API_KEY
                }
            },
            {
                "model_name": "gpt-4o", # FALLBACK: Same alias, different provider
                "litellm_params": {
                    "model": "anthropic/claude-3-opus-20240229", 
                    "api_key": settings.ANTHROPIC_API_KEY
                }
            }
        ]
        
        # 3. Initialize Router
        self.router = Router(
            model_list=self.model_list,
            fallbacks=[{"gpt-4o": ["anthropic/claude-3-opus-20240229"]}],
            context_window_fallback_dict={"gpt-4o": "gpt-4-turbo"},
            set_verbose=False
        )

    async def generate(self, prompt: str, model: str = "gpt-4o", system_role: str = "You are a helpful assistant."):
        try:
            logger.info(f"Routing LLM request. Target: {model}")
            
            # Router handles Retries, Fallbacks, and Logging automatically
            response = await self.router.acompletion(
                model=model,
                messages=[
                    {"role": "system", "content": system_role},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                caching=settings.ENABLE_LLM_CACHE # Logic: If exact prompt exists in Redis, return instantly
            )
            
            content = response.choices[0].message.content
            usage = response.usage._asdict() if hasattr(response, 'usage') else {}
            
            # Log if it was a cache hit
            is_cached = getattr(response, "cache_hit", False)
            if is_cached:
                logger.info("LLM Cache Hit - $0 Cost")

            return {
                "content": content,
                "usage": usage,
                "model_used": response.model,
                "cached": is_cached
            }

        except Exception as e:
            logger.error(f"LLM Router Failed: {str(e)}")
            raise e
        
    async def stream(self, prompt: str, model: str = "gpt-4o", system_role: str = "You are a helpful assistant.") -> AsyncGenerator[str, None]:
        """
        Yields chunks of text as they arrive.
        """
        try:
            logger.info(f"Starting LLM Stream. Target: {model}")
            
            response = await self.router.acompletion(
                model=model,
                messages=[
                    {"role": "system", "content": system_role},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                stream=True, # <--- Enable Streaming in LiteLLM
                caching=settings.ENABLE_LLM_CACHE
            )
            
            async for chunk in response:
                content = chunk.choices[0].delta.content
                if content:
                    yield content

        except Exception as e:
            logger.error(f"LLM Stream Failed: {str(e)}")
            raise e