# app/core/exceptions.py

from fastapi import HTTPException, status
from typing import Optional, Dict, Any


class AppException(HTTPException):
    """Excepción base de la aplicación"""
    
    def __init__(
        self,
        status_code: int,
        detail: str,
        internal_message: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None
    ):
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.internal_message = internal_message or detail


class AuthenticationError(AppException):
    """Error de autenticación (401)"""
    
    def __init__(self, detail: str = "No autorizado", internal_message: Optional[str] = None):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            internal_message=internal_message,
            headers={"WWW-Authenticate": "Bearer"}
        )


class PermissionDeniedError(AppException):
    """Error de permisos (403)"""
    
    def __init__(self, detail: str = "Acceso denegado", internal_message: Optional[str] = None):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
            internal_message=internal_message
        )


class ResourceNotFoundError(AppException):
    """Recurso no encontrado (404)"""
    
    def __init__(self, detail: str = "Recurso no encontrado", internal_message: Optional[str] = None):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail,
            internal_message=internal_message
        )


class ConflictError(AppException):
    """Conflicto con recurso existente (409)"""
    
    def __init__(self, detail: str = "El recurso ya existe", internal_message: Optional[str] = None):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
            internal_message=internal_message
        )


class ValidationError(AppException):
    """Error de validación (422)"""
    
    def __init__(self, detail: str = "Datos inválidos", internal_message: Optional[str] = None):
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail,
            internal_message=internal_message
        )


class RateLimitError(AppException):
    """Límite de peticiones excedido (429)"""
    
    def __init__(self, detail: str = "Demasiadas peticiones. Intente más tarde", internal_message: Optional[str] = None):
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            internal_message=internal_message,
            headers={"Retry-After": "60"}
        )


class InternalServerError(AppException):
    """Error interno del servidor (500)"""
    
    def __init__(self, detail: str = "Error interno del servidor", internal_message: Optional[str] = None):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=detail,
            internal_message=internal_message
        )


class ServiceUnavailableError(AppException):
    """Servicio no disponible (503)"""
    
    def __init__(self, detail: str = "Servicio temporalmente no disponible", internal_message: Optional[str] = None):
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=detail,
            internal_message=internal_message,
            headers={"Retry-After": "120"}
        )
