from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from src.core.config import get_settings
from src.db.session import AsyncSessionLocal

settings = get_settings()
security = HTTPBearer()

async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

async def get_current_user(token: HTTPAuthorizationCredentials = Depends(security)):
    """
    Validates Auth0 JWT Token.
    """
    try:
        payload = jwt.decode(
            token.credentials,
            settings.SECRET_KEY, # In real Auth0, you fetch JWKS public key here
            algorithms=["HS256" if settings.SECRET_KEY else "RS256"],
            audience=settings.AUTH0_API_AUDIENCE,
            issuer=f"https://{settings.AUTH0_DOMAIN}/"
        )
        return payload
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate credentials: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )