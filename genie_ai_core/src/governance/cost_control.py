import redis
from fastapi import HTTPException
from src.core.config import get_settings

settings = get_settings()

class CostController:
    def __init__(self):
        self.redis = redis.Redis.from_url(settings.REDIS_URL)
        # Limits (USD per month)
        self.TIER_LIMITS = {
            "free": 5.0,
            "pro": 50.0,
            "enterprise": 1000.0
        }
        # Cost per 1K tokens (approx blend)
        self.COST_PER_TOKEN = 0.00002 

    def check_budget(self, user_id: str, tier: str = "free"):
        """
        Raises 402 Payment Required if budget exceeded.
        """
        current_spend = float(self.redis.get(f"spend:{user_id}") or 0.0)
        limit = self.TIER_LIMITS.get(tier, 5.0)
        
        if current_spend >= limit:
            raise HTTPException(
                status_code=402, 
                detail=f"Monthly budget of ${limit} exceeded. Current: ${current_spend:.2f}"
            )

    def track_cost(self, user_id: str, tokens: int):
        """
        Updates spend after generation.
        """
        cost = tokens * self.COST_PER_TOKEN
        self.redis.incrbyfloat(f"spend:{user_id}", cost)