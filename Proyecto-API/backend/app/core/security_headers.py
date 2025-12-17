# app/core/security_headers.py

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
import logging

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware para agregar headers de seguridad HTTP recomendados por OWASP.
    
    Protege contra:
    - XSS (Cross-Site Scripting)
    - Clickjacking
    - MIME sniffing
    - Ataques man-in-the-middle
    - Información sensible del servidor
    """
    
    def __init__(self, app, enable_hsts: bool = True, csp_mode: str = "default"):
        """
        Args:
            app: Aplicación FastAPI
            enable_hsts: Habilitar HSTS (desactivar en desarrollo HTTP)
            csp_mode: Modo de CSP ('strict', 'default', 'relaxed')
        """
        super().__init__(app)
        self.enable_hsts = enable_hsts
        self.csp_mode = csp_mode
        
        # Configurar CSP según el modo
        self.csp_policies = {
            "strict": (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self'; "
                "img-src 'self' data: https:; "
                "font-src 'self'; "
                "connect-src 'self'; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self'"
            ),
            "default": (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: https:; "
                "font-src 'self' data:; "
                "connect-src 'self'; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self'"
            ),
            "relaxed": (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval' https:; "
                "style-src 'self' 'unsafe-inline' https:; "
                "img-src * data: blob:; "
                "font-src 'self' data: https:; "
                "connect-src *; "
                "frame-ancestors 'self'; "
                "base-uri 'self'; "
                "form-action 'self'"
            ),
            # CSP especial para Swagger UI (necesita inline scripts/styles)
            "swagger": (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "img-src 'self' data: https:; "
                "font-src 'self' data:; "
                "connect-src 'self'"
            )
        }
    
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        
        # ==============================================
        # CABECERAS DE SEGURIDAD OBLIGATORIAS
        # ==============================================
        
        # Prevenir MIME-type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        
        # Protección contra Clickjacking
        response.headers["X-Frame-Options"] = "DENY"
        
        # Protección XSS heredada (para navegadores antiguos)
        response.headers["X-XSS-Protection"] = "1; mode=block"
        
        # HTTP Strict Transport Security (HSTS)
        if self.enable_hsts:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains; preload"
            )
        
        # ==============================================
        # Content Security Policy (CSP) - ADAPTADO
        # ==============================================
        
        # Detectar si es ruta de Swagger UI
        path = request.url.path
        is_swagger_route = any(
            path.startswith(prefix) 
            for prefix in ["/api/docs", "/api/redoc", "/api/openapi.json", "/docs", "/redoc", "/openapi.json"]
        )
        
        if is_swagger_route:
            # CSP permisivo para Swagger UI
            csp = self.csp_policies["swagger"]
        else:
            # CSP según configuración para el resto de la API
            csp = self.csp_policies.get(self.csp_mode, self.csp_policies["default"])
        
        response.headers["Content-Security-Policy"] = csp
        
        # ==============================================
        # OTRAS CABECERAS DE SEGURIDAD
        # ==============================================
        
        # Política de referencia
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        # Permissions Policy
        response.headers["Permissions-Policy"] = (
            "geolocation=(), "
            "microphone=(), "
            "camera=(), "
            "payment=(), "
            "usb=(), "
            "magnetometer=(), "
            "gyroscope=(), "
            "accelerometer=(), "
            "ambient-light-sensor=(), "
            "autoplay=(), "
            "encrypted-media=(), "
            "fullscreen=(self), "
            "picture-in-picture=()"
        )
        
        # Cross-Origin Policies (aislamiento adicional)
        response.headers["Cross-Origin-Embedder-Policy"] = "require-corp"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        
        # ==============================================
        # OCULTAR INFORMACIÓN DEL SERVIDOR
        # ==============================================
        
        # Eliminar header "Server" para no exponer tecnología
        try:
            del response.headers["Server"]
        except KeyError:
            pass
        
        # Eliminar otros headers que pueden revelar tecnología
        headers_to_remove = [
            "X-Powered-By",
            "X-AspNet-Version",
            "X-AspNetMvc-Version",
            "X-Runtime"
        ]
        
        for header in headers_to_remove:
            try:
                del response.headers[header]
            except KeyError:
                pass
        
        return response


class SecurityHeadersMiddlewareFactory:
    """
    Factory para crear middleware de security headers con configuración específica.
    """
    
    @staticmethod
    def for_development():
        """
        Configuración para desarrollo (HTTP local).
        - HSTS deshabilitado
        - CSP relajado
        """
        logger.info(" Security Headers: Modo DESARROLLO (HSTS deshabilitado)")
        return lambda app: SecurityHeadersMiddleware(
            app,
            enable_hsts=False,  # No forzar HTTPS en desarrollo
            csp_mode="relaxed"
        )
    
    @staticmethod
    def for_staging():
        """
        Configuración para staging.
        - HSTS habilitado
        - CSP default (permite inline scripts)
        """
        logger.info("Security Headers: Modo STAGING")
        return lambda app: SecurityHeadersMiddleware(
            app,
            enable_hsts=True,
            csp_mode="default"
        )
    
    @staticmethod
    def for_production():
        """
        Configuración para producción.
        - HSTS habilitado con preload
        - CSP estricto
        """
        logger.info("Security Headers: Modo PRODUCCIÓN (máxima seguridad)")
        return lambda app: SecurityHeadersMiddleware(
            app,
            enable_hsts=True,
            csp_mode="strict"
        )
    
    @staticmethod
    def custom(enable_hsts: bool = True, csp_mode: str = "default"):
        """
        Configuración personalizada.
        
        Args:
            enable_hsts: Habilitar HSTS
            csp_mode: 'strict', 'default' o 'relaxed'
        """
        logger.info(f" Security Headers: Modo CUSTOM (HSTS={enable_hsts}, CSP={csp_mode})")
        return lambda app: SecurityHeadersMiddleware(
            app,
            enable_hsts=enable_hsts,
            csp_mode=csp_mode
        )
