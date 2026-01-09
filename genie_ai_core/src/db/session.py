from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from src.core.config import get_settings

settings = get_settings()

# Production Pool Settings
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_size=20,         # Minimum connections to keep open
    max_overflow=10,      # Burst connections
    pool_timeout=30,      # Wait 30s before failing
    pool_pre_ping=True,   # Check connection health before using
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine, 
    class_=AsyncSession, 
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)