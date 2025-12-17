"""
Configuración centralizada de la base de datos
"""
from sqlmodel import Session, SQLModel, create_engine
from app.core.config import DATABASE_URL
import logging

logger = logging.getLogger(__name__)

# Configuración del engine con mejores prácticas para PostgreSQL
engine = create_engine(
    DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20
)

def create_db_and_tables():
    """
    Crea todas las tablas en la base de datos.
    Se ejecuta al iniciar la aplicación.
    """
    try:
        # Importar modelos para que SQLModel los registre
        from app.models.user import User
        # from app.models.vulnerability import Vulnerability
        
        # Crear tablas
        SQLModel.metadata.create_all(engine)
        logger.info("Tablas de base de datos creadas/verificadas correctamente")
    except Exception as e:
        logger.error(f"Error creando tablas: {e}")
        raise

def get_session():
    """
    Dependency para obtener sesión de base de datos en FastAPI.
    
    Uso:
        @app.get("/ejemplo")
        def ejemplo(db: Session = Depends(get_session)):
            ...
    """
    with Session(engine) as session:
        yield session
