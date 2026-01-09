import json
import numpy as np
import redis
from src.llm.gateway import LLMGateway
from src.core.config import get_settings
from src.utils.logger import logger

settings = get_settings()

class SemanticCache:
    def __init__(self):
        self.redis = redis.Redis.from_url(settings.REDIS_URL)
        self.llm = LLMGateway() # To generate embeddings for cache keys
        self.threshold = 0.95 # Similarity score (0-1) to consider a "Hit"

    async def get(self, prompt: str, model: str):
        """
        1. Embed the prompt.
        2. Vector Search in Redis (RediSearch) or simple linear scan for small caches.
        Note: For enterprise scale, we'd use Qdrant here, but for prompt-caching, 
        Redis Vector Similarity is extremely fast.
        """
        # Feature Toggle
        if not settings.ENABLE_LLM_CACHE:
            return None

        # 1. Get Embedding
        # Note: We need a lightweight embedding here. Reusing Phase 2 logic or LiteLLM.
        # For simplicity, assuming a helper exists or calling LLM Gateway.
        # In prod: Use a tiny local model (FastEmbed) to avoid API latency for caching.
        embedding = await self._get_embedding(prompt)
        
        # 2. Search Cache (Simplified logic: retrieve recent keys and compare)
        # In a real Redis Stack setup, use FT.SEARCH
        # Here we demonstrate the logic flow:
        cached_entry = self._find_similar(embedding)
        
        if cached_entry:
            logger.info(f"Semantic Cache HIT. Saved {cached_entry['cost']} tokens.")
            return cached_entry['response']
        
        return None

    async def set(self, prompt: str, response: str, metadata: dict):
        if not settings.ENABLE_LLM_CACHE:
            return

        embedding = await self._get_embedding(prompt)
        
        # Store payload
        cache_data = {
            "prompt": prompt,
            "response": response,
            "embedding": embedding, # Store as list
            "metadata": metadata
        }
        
        # Expiry: 24 hours
        key = f"cache:{hash(prompt)}"
        self.redis.setex(key, 86400, json.dumps(cache_data))

    async def _get_embedding(self, text):
        # Mocking for Phase 5 structure - replace with actual embedding call
        return [0.1, 0.2, 0.3] 

    def _find_similar(self, target_embedding):
        # Placeholder for vector similarity search logic
        # Implementation would calculate Cosine Similarity against stored keys
        return None