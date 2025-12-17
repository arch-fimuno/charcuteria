# app/middleware/rate_limit.py

"""
Middleware de Rate Limiting para prevenir abuso y ataques de fuerza bruta.
Implementa límites por IP en endpoints críticos.
"""

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request, Response
import logging

logger = logging.getLogger(__name__)


def get_client_ip(request: Request) -> str:
    """
    Obtiene la IP del cliente considerando proxies reversos.
    Prioriza X-Forwarded-For si existe (nginx, cloudflare, etc.)
    """
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        # X-Forwarded-For puede contener múltiples IPs, usar la primera
        ip = forwarded.split(",")[0].strip()
        logger.debug(f"IP obtenida de X-Forwarded-For: {ip}")
        return ip
    
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        logger.debug(f"IP obtenida de X-Real-IP: {real_ip}")
        return real_ip
    
    # Fallback a la IP directa
    client_ip = get_remote_address(request)
    logger.debug(f"IP obtenida directamente: {client_ip}")
    return client_ip


# Inicializar limiter con configuración personalizada
limiter = Limiter(
    key_func=get_client_ip,
    default_limits=["200 per hour"],  # Límite global: 200 requests/hora por IP
    storage_uri="memory://",  # Para producción usar Redis: "redis://localhost:6379"
    headers_enabled=True  # Añade headers X-RateLimit-* en respuestas
)


def custom_rate_limit_handler(request: Request, exc: RateLimitExceeded) -> Response:
    """
    Handler personalizado para errores de rate limit.
    Retorna respuesta 429 con información útil sin exponer datos internos.
    """
    client_ip = get_client_ip(request)
    
    logger.warning(
        f"Rate limit excedido | IP: {client_ip} | "
        f"Path: {request.url.path} | Method: {request.method}"
    )
    
    from fastapi.responses import JSONResponse
    
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "RATE_LIMIT_EXCEEDED",
                "message": "Demasiadas solicitudes. Por favor, intente más tarde.",
                "status_code": 429
            }
        },
        headers={
            "Retry-After": "60",  # Sugerir reintentar en 60 segundos
            "X-RateLimit-Reset": str(exc.reset_at) if hasattr(exc, 'reset_at') else "60"
        }
    )


# Exportar para uso en routers
__all__ = ["limiter", "custom_rate_limit_handler"]
