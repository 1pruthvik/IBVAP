"""Security and Authentication Dependencies for IBVAP."""
from typing import Optional
from fastapi import Header, Depends
from apps.backend.core.config import settings
from apps.backend.core.exceptions import UnauthorizedException


async def verify_api_key(
    x_ibvap_key: Optional[str] = Header(None, alias="X-IBVAP-Key"),
) -> str:
    """Verify X-IBVAP-Key header for write operations and protected endpoints."""
    if not x_ibvap_key:
        raise UnauthorizedException(message="Missing required header 'X-IBVAP-Key'")
    
    if x_ibvap_key != settings.API_KEY:
        raise UnauthorizedException(message="Invalid API Key provided in 'X-IBVAP-Key'")
    
    return x_ibvap_key


async def verify_read_api_key(
    x_ibvap_key: Optional[str] = Header(None, alias="X-IBVAP-Key"),
) -> Optional[str]:
    """Verify API key for read operations if REQUIRE_AUTH_FOR_READ is enabled."""
    if settings.REQUIRE_AUTH_FOR_READ:
        if not x_ibvap_key or x_ibvap_key != settings.API_KEY:
            raise UnauthorizedException(message="Valid 'X-IBVAP-Key' required for read operations")
    return x_ibvap_key
