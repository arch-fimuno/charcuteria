# app/core/responses.py

from typing import Optional, Dict, Any
from pydantic import BaseModel


class StandardResponse(BaseModel):
    """Respuesta estandarizada para la API"""
    success: bool
    message: str
    data: Optional[Any] = None


class ErrorDetail(BaseModel):
    """Detalle de error sin información sensible"""
    code: str
    message: str
    timestamp: str
    request_id: Optional[str] = None


def success_response(message: str, data: Any = None) -> Dict[str, Any]:
    """Genera respuesta exitosa estandarizada"""
    return {
        "success": True,
        "message": message,
        "data": data
    }


def error_response(
    code: str,
    message: str,
    status_code: int,
    request_id: Optional[str] = None
) -> Dict[str, Any]:
    """Genera respuesta de error estandarizada"""
    from datetime import datetime
    
    return {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "request_id": request_id
        }
    }


# Mensajes genéricos por código de estado
GENERIC_ERROR_MESSAGES = {
    400: "La solicitud contiene datos inválidos",
    401: "Se requiere autenticación",
    403: "No tiene permisos para realizar esta acción",
    404: "El recurso solicitado no existe",
    409: "El recurso ya existe",
    422: "Los datos proporcionados no son válidos",
    429: "Ha excedido el límite de peticiones. Intente más tarde",
    500: "Ha ocurrido un error interno. Intente más tarde",
    503: "El servicio no está disponible temporalmente"
}
