# app/main.py


from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import logging
import traceback
import uuid
from datetime import datetime


# Importar routers
from app.routers.auth.auth import router as auth_router
from app.routers.users.users import router as users_router
from app.core.database.database import create_db_and_tables


# Importar sistema de seguridad
from app.core.exceptions import AppException
from app.core.responses import error_response, GENERIC_ERROR_MESSAGES
from app.core.security_headers import SecurityHeadersMiddleware
from app.core.config import ENVIRONMENT, ENABLE_HSTS, ALLOWED_ORIGINS


# Importar rate limiting
from slowapi.errors import RateLimitExceeded
from app.middleware.rate_limit import limiter, custom_rate_limit_handler


# Configurar logging seguro (solo stdout para Docker)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()  # Solo stdout, Docker lo captura
    ]
)
logger = logging.getLogger(__name__)


# Crear instancia de FastAPI
app = FastAPI(
    title="Kalimotxo API",
    description="API segura con autenticación Keycloak, Rate Limiting y Cabeceras de Seguridad",
    version="2.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    # Ocultar información sensible en producción
    openapi_url="/api/openapi.json" if ENVIRONMENT != "production" else None
)


# ===== RATE LIMITING =====
# Debe ir ANTES de otros middlewares para aplicarse primero
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, custom_rate_limit_handler)


# ===== MIDDLEWARE DE SEGURIDAD =====
# Añadir cabeceras de seguridad HTTP (CSP, HSTS, X-Frame-Options, etc.)
app.add_middleware(SecurityHeadersMiddleware, enable_hsts=ENABLE_HSTS)


# CORS configuración segura
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],  # Métodos específicos
    allow_headers=["Authorization", "Content-Type"],
    max_age=600  # Cache preflight 10 minutos
)


# ===== EXCEPTION HANDLERS GLOBALES =====


@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    """Handler para excepciones personalizadas de la aplicación"""
    request_id = str(uuid.uuid4())
    
    # Log interno con detalles completos (no se muestran al usuario)
    logger.error(
        f"AppException | Request ID: {request_id} | "
        f"Path: {request.url.path} | "
        f"Status: {exc.status_code} | "
        f"Internal: {exc.internal_message}"
    )
    
    # Respuesta genérica al cliente
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(
            code=f"ERR_{exc.status_code}",
            message=exc.detail,  # Mensaje genérico, no internal_message
            status_code=exc.status_code,
            request_id=request_id
        ),
        headers=exc.headers
    )



@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handler para HTTPException estándar"""
    request_id = str(uuid.uuid4())
    logger.warning(
        f"HTTPException | Request ID: {request_id} | "
        f"Path: {request.url.path} | "
        f"Status: {exc.status_code}"
    )
    
    # Usar mensaje genérico según el código de estado
    generic_message = GENERIC_ERROR_MESSAGES.get(
        exc.status_code,
        "Ha ocurrido un error en la solicitud"
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(
            code=f"HTTP_{exc.status_code}",
            message=generic_message,  # No exponer exc.detail
            status_code=exc.status_code,
            request_id=request_id
        )
    )



@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handler para errores de validación de Pydantic"""
    request_id = str(uuid.uuid4())
    logger.warning(
        f"ValidationError | Request ID: {request_id} | "
        f"Path: {request.url.path} | "
        f"Errors: {len(exc.errors())}"
    )
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=error_response(
            code="VALIDATION_ERROR",
            message="Los datos proporcionados no son válidos",  # Genérico
            status_code=422,
            request_id=request_id
        )
    )



@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handler para excepciones no capturadas (500)"""
    request_id = str(uuid.uuid4())
    
    # Log completo del error para debugging (nunca se muestra al cliente)
    logger.critical(
        f"UnhandledException | Request ID: {request_id} | "
        f"Path: {request.url.path} | "
        f"Error: {type(exc).__name__} | "
        f"Traceback: {traceback.format_exc()}"
    )
    
    # Respuesta completamente genérica
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response(
            code="INTERNAL_ERROR",
            message="Ha ocurrido un error interno. Intente más tarde",
            status_code=500,
            request_id=request_id
        )
    )



# ===== STARTUP =====


@app.on_event("startup")
def on_startup():
    logger.info("Iniciando Kalimotxo API...")
    logger.info(f"Entorno: {ENVIRONMENT}")
    logger.info(f"HSTS habilitado: {ENABLE_HSTS}")
    create_db_and_tables()
    logger.info("Base de datos inicializada")
    logger.info("Rate limiting activado: 200 req/hora por IP (global)")
    logger.info("Cabeceras de seguridad HTTP activadas (CSP, X-Frame-Options, HSTS, etc.)")



# ===== ROUTERS =====


app.include_router(auth_router, prefix="/auth", tags=["Authentication"])
app.include_router(users_router, prefix="/users", tags=["Users"])



# ===== HEALTH CHECK =====


@app.get("/health", include_in_schema=False)
def health_check():
    """Health check sin información sensible"""
    return {
        "status": "ok",
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }



# ===== ROOT =====


@app.get("/", include_in_schema=False)
def root():
    """Endpoint raíz sin información sensible"""
    return {
        "service": "Kalimotxo API",
        "status": "running",
        "environment": ENVIRONMENT
    }
