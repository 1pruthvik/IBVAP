"""Centralized Exception Definitions and Handlers for IBVAP."""
from typing import Any, Optional
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException


class IBVAPException(Exception):
    """Base exception for IBVAP backend."""
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: Optional[Any] = None,
    ):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details
        super().__init__(message)


class NotFoundException(IBVAPException):
    def __init__(self, message: str, code: str = "RESOURCE_NOT_FOUND", details: Optional[Any] = None):
        super().__init__(code=code, message=message, status_code=status.HTTP_404_NOT_FOUND, details=details)


class DuplicateResourceException(IBVAPException):
    def __init__(self, message: str, code: str = "DUPLICATE_RESOURCE", details: Optional[Any] = None):
        super().__init__(code=code, message=message, status_code=status.HTTP_409_CONFLICT, details=details)


class UnauthorizedException(IBVAPException):
    def __init__(self, message: str = "Invalid or missing API key", code: str = "UNAUTHORIZED"):
        super().__init__(code=code, message=message, status_code=status.HTTP_401_UNAUTHORIZED)


class ForbiddenException(IBVAPException):
    def __init__(self, message: str = "Access forbidden", code: str = "FORBIDDEN"):
        super().__init__(code=code, message=message, status_code=status.HTTP_403_FORBIDDEN)


class StorageException(IBVAPException):
    def __init__(self, message: str, code: str = "STORAGE_ERROR", details: Optional[Any] = None):
        super().__init__(code=code, message=message, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, details=details)


class ServiceUnavailableException(IBVAPException):
    def __init__(self, message: str, code: str = "SERVICE_UNAVAILABLE", details: Optional[Any] = None):
        super().__init__(code=code, message=message, status_code=status.HTTP_503_SERVICE_UNAVAILABLE, details=details)


def format_error_response(code: str, message: str, request_id: Optional[str] = None, details: Optional[Any] = None) -> dict:
    return {
        "error": {
            "code": code,
            "message": message,
            "request_id": request_id or "req-unknown",
            "details": details,
        }
    }


async def ibvap_exception_handler(request: Request, exc: IBVAPException):
    request_id = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=exc.status_code,
        content=format_error_response(exc.code, exc.message, request_id, exc.details),
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    request_id = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=format_error_response(
            code="VALIDATION_ERROR",
            message="Request validation failed. Check field formats and constraints.",
            request_id=request_id,
            details=exc.errors(),
        ),
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    request_id = getattr(request.state, "request_id", None)
    code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "UNPROCESSABLE_ENTITY",
        429: "TOO_MANY_REQUESTS",
        500: "INTERNAL_SERVER_ERROR",
        503: "SERVICE_UNAVAILABLE",
    }
    return JSONResponse(
        status_code=exc.status_code,
        content=format_error_response(
            code=code_map.get(exc.status_code, "HTTP_ERROR"),
            message=str(exc.detail),
            request_id=request_id,
        ),
    )


async def unhandled_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=format_error_response(
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal server error occurred.",
            request_id=request_id,
        ),
    )
