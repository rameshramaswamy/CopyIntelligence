from pydantic_settings import BaseSettings
from functools import lru_cache
from pydantic import AnyHttpUrl, PostgresDsn, RedisDsn, validator

class Settings(BaseSettings):
    PROJECT_NAME: str = "Genie AI Enterprise"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Security (Auth0/OIDC)
    AUTH0_DOMAIN: str
    AUTH0_API_AUDIENCE: str
    SECRET_KEY: str  # Fallback for internal tokens

    # Database
    DATABASE_URL: str # SQLAlchemy 2.0 uses str, but we validate format
    REDIS_URL: str

    # LLM Providers (Loaded from env, accessed via LiteLLM)
    OPENAI_API_KEY: str | None = None
    ANTHROPIC_API_KEY: str | None = None
    
    # Observability (LangSmith/PromptLayer)
    LANGSMITH_API_KEY: str | None = None
    TRACING_ENABLED: bool = False

    QDRANT_URL: str = "http://qdrant:6333" # Internal Docker URL
    EMBEDDING_MODEL: str = "text-embedding-3-small" # OpenAI's efficient model
    COLLECTION_NAME: str = "brand_knowledge"

    ENABLE_LLM_CACHE: bool = True

    # Model Tiers
    MODEL_FAST: str = "gpt-4o-mini" # The "Intern" (Drafting)
    MODEL_SMART: str = "gpt-4o"      # The "Editor" (Judging/Complex Rewrites)
    
    # Optimization Flags
    ENABLE_TOURNAMENT: bool = True  # Generate 3 options for the first pass

    @validator("DATABASE_URL", pre=True)
    def assemble_db_connection(cls, v: str | None) -> str:
        if isinstance(v, str):
            return v
        raise ValueError("DATABASE_URL must be a string")

    class Config:
        env_file = ".env"
        case_sensitive = True

@lru_cache()
def get_settings():
    return Settings()