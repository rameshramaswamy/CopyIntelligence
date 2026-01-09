import time
import uuid
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from src.utils.logger import logger

class EnterpriseMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        
        start_time = time.time()
        
        # Log Request
        await logger.info("http_request_started", 
                          method=request.method, 
                          path=request.url.path, 
                          client_ip=request.client.host)

        try:
            response = await call_next(request)
            process_time = (time.time() - start_time) * 1000
            
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time"] = str(process_time)
            
            await logger.info("http_request_completed", 
                              status_code=response.status_code, 
                              duration_ms=process_time)
            return response
            
        except Exception as e:
            await logger.error("http_request_failed", error=str(e))
            raise e