from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from src.api.v1.endpoints import router as api_router
from src.core.config import get_settings
from src.api.middleware import EnterpriseMiddleware
from src.utils.logger import setup_logging
from fastapi.middleware.gzip import GZipMiddleware
from contextlib import asynccontextmanager
import redis.asyncio as redis
from fastapi_limiter import FastAPILimiter

settings = get_settings()
setup_logging()

@asynccontextmanager
async def lifespan(app: FastAPI):
    redis_connection = redis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
    await FastAPILimiter.init(redis_connection)
    yield
    await redis_connection.close()

app = FastAPI(
    title=settings.PROJECT_NAME,
    lifespan=lifespan,
    version=settings.VERSION,
    docs_url="/docs" if settings.ENV != "production" else None, # Hide docs in prod
)

# 1. Security Headers (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Tighten this in real prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. Observability Middleware
app.add_middleware(EnterpriseMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# 3. Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal Server Error", "request_id": request.headers.get("X-Request-ID")},
    )

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Application shutting down...")
    # Close Redis
    # (FastAPI-Limiter handles this in lifespan, but good to be explicit if using other redis clients)
    logger.info("Cleanup complete.")

app.include_router(api_router, prefix=settings.API_V1_STR)

@app.get("/health")
async def health_check():
    return {"status": "ok", "version": settings.VERSION}