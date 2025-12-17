from dotenv import load_dotenv
import os
from typing import List

# Cargar variables de entorno según el entorno
ENV_FILE = os.getenv("ENV_FILE", ".env.production")  # Default a producción en Docker
if os.path.exists(ENV_FILE):
    load_dotenv(ENV_FILE, override=True)
else:
    load_dotenv()  # Fallback a .env

# Cargar .env.local si existe (para desarrollo local)
if os.path.exists('.env.local'):
    load_dotenv('.env.local', override=True)


# ===== VALIDAR VARIABLES CRÍTICAS =====

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable not set")

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY environment variable not set")


# ===== CONFIGURACIÓN DE KEYCLOAK =====

KEYCLOAK_SERVER_URL = os.getenv("KEYCLOAK_SERVER_URL")
KEYCLOAK_REALM = os.getenv("KEYCLOAK_REALM")
KEYCLOAK_CLIENT_ID = os.getenv("KEYCLOAK_CLIENT_ID")
KEYCLOAK_CLIENT_SECRET = os.getenv("KEYCLOAK_CLIENT_SECRET")

# Validar Keycloak
if not all([KEYCLOAK_SERVER_URL, KEYCLOAK_REALM, KEYCLOAK_CLIENT_ID]):
    raise RuntimeError("Keycloak configuration variables not set")


# ===== CONFIGURACIÓN DE SEGURIDAD =====

# Entorno de ejecución (development, staging, production)
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

# HSTS: solo habilitar en producción (requiere HTTPS)
ENABLE_HSTS = os.getenv("ENABLE_HSTS", "false").lower() == "true"

# CORS: orígenes permitidos (separados por comas)
ALLOWED_ORIGINS_STR = os.getenv(
    "ALLOWED_ORIGINS",
    "https://localhost,http://localhost,http://localhost:8000"  # ← CORREGIDO
)

# Convertir a lista y limpiar espacios
ALLOWED_ORIGINS: List[str] = [
    origin.strip() 
    for origin in ALLOWED_ORIGINS_STR.split(",") 
    if origin.strip()  # Filtrar vacíos
]

# Si está vacío, usar default seguro
if not ALLOWED_ORIGINS:
    ALLOWED_ORIGINS = ["https://localhost"]

# Rate Limiting
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"

# Logging level
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()


# ===== MOSTRAR CONFIGURACIÓN AL INICIAR (para debugging) =====
if __name__ != "__main__":  # Solo cuando se importa, no cuando se ejecuta directamente
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"🔧 Configuración cargada:")
    logger.info(f"   - Entorno: {ENVIRONMENT}")
    logger.info(f"   - HSTS habilitado: {ENABLE_HSTS}")
    logger.info(f"   - CORS orígenes: {ALLOWED_ORIGINS}")
    logger.info(f"   - Rate limiting: {RATE_LIMIT_ENABLED}")
    logger.info(f"   - Keycloak URL: {KEYCLOAK_SERVER_URL}")
    logger.info(f"   - Keycloak Realm: {KEYCLOAK_REALM}")
