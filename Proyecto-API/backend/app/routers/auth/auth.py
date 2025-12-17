# app/routers/auth/auth.py

from fastapi import APIRouter, Depends, Response, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select
from pydantic import BaseModel
import logging
import re

from app.core.database.database import get_session
from app.core.auth.factory import get_identity_provider
from app.models.schemas import (
    UserRegisterRequest,
    UserLoginRequest,
    AuthResponse,
    ErrorResponse
)
from app.models.user import User
from app.middleware import get_current_user, require_admin, limiter
from app.core.auth.base import UserInfo

# Importar excepciones seguras
from app.core.exceptions import (
    AuthenticationError,
    PermissionDeniedError,
    ResourceNotFoundError,
    ConflictError,
    InternalServerError,
    ValidationError
)

router = APIRouter()
logger = logging.getLogger(__name__)


# Schema para el refresh token request
class RefreshTokenRequest(BaseModel):
    """Request body para renovar token"""
    refresh_token: str


def validate_password(password: str) -> tuple[bool, str]:
    """
    Valida que la contraseña cumpla con los requisitos de complejidad.
    
    Returns:
        tuple: (es_valida, mensaje_error)
    """
    if len(password) < 12:
        return False, "La contraseña debe tener al menos 12 caracteres"
    
    if not re.search(r'[A-Z]', password):
        return False, "La contraseña debe contener al menos una letra mayuscula"
    
    if not re.search(r'[a-z]', password):
        return False, "La contraseña debe contener al menos una letra minuscula"
    
    if not re.search(r'[0-9]', password):
        return False, "La contraseña debe contener al menos un numero"
    
    if not re.search(r'[!@#$%^&*()_+\-=\[\]{};:\'"\\|,.<>\/?]', password):
        return False, "La contraseña debe contener al menos un caracter especial (!@#$%^&*)"
    
    return True, ""


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse, "description": "No autenticado"},
        403: {"model": ErrorResponse, "description": "Sin permisos"},
        409: {"model": ErrorResponse, "description": "Usuario ya existe"},
        400: {"model": ErrorResponse, "description": "Datos invalidos"},
        429: {"model": ErrorResponse, "description": "Demasiadas solicitudes"}
    },
    summary="Registrar nuevo usuario",
    description="Crea un nuevo usuario en el sistema. Solo administradores. Límite: 3 por hora."
)
@limiter.limit("3/hour")
async def register(
    request: Request,
    response: Response,
    user_data: UserRegisterRequest,
    db: Session = Depends(get_session),
    current_user: UserInfo = Depends(require_admin)
):
    """
    Registra un nuevo usuario.
    **Requiere rol: Administrador**
    **Rate limit: 3 registros por hora por IP**
    """
    try:
        provider = get_identity_provider()
        
        # Validar complejidad de contraseña
        is_valid, error_message = validate_password(user_data.password)
        if not is_valid:
            logger.warning(
                f"Admin {current_user.username} intento crear usuario con contraseña debil"
            )
            raise ValidationError(
                detail=error_message,
                internal_message=f"Weak password for {user_data.username}"
            )
        
        # Verificar si username ya existe
        existing_username = db.exec(
            select(User).where(User.username == user_data.username)
        ).first()
        
        if existing_username:
            logger.warning(
                f"Admin {current_user.username} intento registrar username duplicado: {user_data.username}"
            )
            raise ConflictError(
                detail=f"El nombre de usuario '{user_data.username}' ya esta en uso",
                internal_message=f"Duplicate username: {user_data.username}"
            )
        
        # Verificar si email ya existe
        existing_email = db.exec(
            select(User).where(User.email == user_data.email)
        ).first()
        
        if existing_email:
            logger.warning(
                f"Admin {current_user.username} intento registrar email duplicado: {user_data.email}"
            )
            raise ConflictError(
                detail=f"El email '{user_data.email}' ya esta registrado",
                internal_message=f"Duplicate email: {user_data.email}"
            )
        
        # Crear usuario en Keycloak
        try:
            keycloak_user = provider.create_user(
                username=user_data.username,
                email=user_data.email,
                password=user_data.password,
                first_name=user_data.first_name or "",
                last_name=user_data.last_name or ""
            )
        except Exception as keycloak_error:
            error_str = str(keycloak_error).lower()
            
            # Detectar errores especificos de Keycloak
            if 'password' in error_str or 'policy' in error_str:
                logger.warning(f"Keycloak rechazo contraseña para {user_data.username}")
                raise ValidationError(
                    detail="La contraseña no cumple con los requisitos de seguridad",
                    internal_message=f"Keycloak password policy: {keycloak_error}"
                )
            elif 'username' in error_str or 'exists' in error_str:
                raise ConflictError(
                    detail=f"El usuario '{user_data.username}' ya existe en el sistema",
                    internal_message=f"Keycloak user exists: {keycloak_error}"
                )
            else:
                raise InternalServerError(
                    detail="Error al crear usuario en el sistema de autenticacion",
                    internal_message=f"Keycloak error: {keycloak_error}"
                )
        
        # Asignar rol por defecto
        provider.assign_role(keycloak_user.user_id, "Visor")
        
        # Guardar en BD local
        db_user = User(
            keycloak_id=keycloak_user.user_id,
            username=user_data.username,
            email=user_data.email,
            first_name=user_data.first_name,
            last_name=user_data.last_name
        )
        
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        
        logger.info(f"Admin {current_user.username} registro nuevo usuario: {user_data.username}")
        
        return AuthResponse(
            id=db_user.id,
            username=db_user.username,
            email=db_user.email,
            token="USER_CREATED",
            token_type="bearer",
            expires_in=0
        )
        
    except (ConflictError, AuthenticationError, PermissionDeniedError, ValidationError):
        raise
    except Exception as e:
        logger.error(f"Error en registro: {type(e).__name__} - {str(e)}")
        raise InternalServerError(
            detail="No se pudo completar el registro",
            internal_message=str(e)
        )


@router.post(
    "/login",
    response_model=AuthResponse,
    responses={
        401: {"model": ErrorResponse, "description": "Credenciales invalidas"},
        400: {"model": ErrorResponse, "description": "Datos invalidos"},
        429: {"model": ErrorResponse, "description": "Demasiadas solicitudes"}
    },
    summary="Inicio de sesion (JSON)",
    description="Autentica usuario con JSON y retorna token JWT. Límite: 5 por minuto."
)
@limiter.limit("5/minute")
async def login(
    request: Request,
    response: Response,
    credentials: UserLoginRequest,
    db: Session = Depends(get_session)
):
    """
    Inicia sesion con username y password (formato JSON).
    Retorna access token y refresh token.
    **Rate limit: 5 intentos por minuto por IP (protección contra fuerza bruta)**
    """
    try:
        provider = get_identity_provider()
        
        # Autenticar con Keycloak
        try:
            token_response = provider.login(
                username=credentials.username,
                password=credentials.password
            )
        except Exception as auth_error:
            logger.warning(
                f"Intento de login fallido: {credentials.username} - {type(auth_error).__name__}"
            )
            raise AuthenticationError(
                detail="Credenciales invalidas",
                internal_message=f"Auth failed for {credentials.username}"
            )
        
        # Buscar usuario en BD local
        user = db.exec(
            select(User).where(User.username == credentials.username)
        ).first()
        
        # Sincronizar usuario si no existe en BD local
        if not user:
            try:
                user_info = provider.decode_token(token_response.access_token)
                
                user = User(
                    keycloak_id=user_info.user_id,
                    username=credentials.username,
                    email=user_info.email or '',
                    first_name=user_info.first_name or '',
                    last_name=user_info.last_name or '',
                    is_active=True
                )
                
                db.add(user)
                db.commit()
                db.refresh(user)
                logger.info(f"Usuario sincronizado automaticamente: {credentials.username}")
                
            except Exception as sync_error:
                logger.error(f"Error al sincronizar usuario: {sync_error}")
                raise InternalServerError(
                    detail="Error al procesar el inicio de sesion",
                    internal_message=f"Sync error: {sync_error}"
                )
        
        # Verificar si el usuario esta activo
        if not user.is_active:
            logger.warning(f"Intento de login de usuario inactivo: {credentials.username}")
            raise PermissionDeniedError(
                detail="Cuenta inactiva",
                internal_message=f"Inactive user: {credentials.username}"
            )
        
        logger.info(f"Login exitoso: {credentials.username}")
        
        return AuthResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            token=token_response.access_token,
            token_type=token_response.token_type,
            expires_in=token_response.expires_in,
            refresh_token=token_response.refresh_token
        )
        
    except (AuthenticationError, PermissionDeniedError, InternalServerError):
        raise
    except Exception as e:
        logger.error(f"Error inesperado en login: {type(e).__name__}")
        raise InternalServerError(
            detail="Error al procesar el inicio de sesion",
            internal_message=str(e)
        )


@router.post(
    "/refresh",
    response_model=AuthResponse,
    responses={
        401: {"model": ErrorResponse, "description": "Refresh token invalido"},
        400: {"model": ErrorResponse, "description": "Datos invalidos"},
        429: {"model": ErrorResponse, "description": "Demasiadas solicitudes"}
    },
    summary="Renovar token de acceso",
    description="Obtiene un nuevo access token usando el refresh token. Límite: 10 por minuto."
)
@limiter.limit("10/minute")
async def refresh_token(
    request: Request,
    response: Response,
    refresh_request: RefreshTokenRequest,
    db: Session = Depends(get_session)
):
    """
    Renueva el access token usando un refresh token valido.
    **Rate limit: 10 renovaciones por minuto por IP**
    
    **Body:**
    ```
    {
        "refresh_token": "eyJhbGci..."
    }
    ```
    
    **Retorna:**
    - Nuevo access token
    - Nuevo refresh token (token rotation)
    """
    try:
        provider = get_identity_provider()
        
        # Renovar token con Keycloak
        try:
            new_token_response = provider.refresh_access_token(refresh_request.refresh_token)
        except Exception as refresh_error:
            logger.warning(f"Intento de refresh con token invalido: {type(refresh_error).__name__}")
            raise AuthenticationError(
                detail="Refresh token invalido o expirado",
                internal_message=f"Refresh failed: {refresh_error}"
            )
        
        # Decodificar el nuevo token para obtener info del usuario
        try:
            user_info = provider.decode_token(new_token_response.access_token)
        except Exception as decode_error:
            logger.error(f"Error al decodificar nuevo token: {decode_error}")
            raise InternalServerError(
                detail="Error al procesar el token",
                internal_message=f"Token decode error: {decode_error}"
            )
        
        # Buscar usuario en BD
        user = db.exec(
            select(User).where(User.keycloak_id == user_info.user_id)
        ).first()
        
        if not user:
            logger.error(f"Usuario del token no existe en BD: {user_info.user_id}")
            raise ResourceNotFoundError(
                detail="Usuario no encontrado",
                internal_message=f"User {user_info.user_id} not in DB"
            )
        
        # Verificar que el usuario siga activo
        if not user.is_active:
            logger.warning(f"Token refresh para usuario inactivo: {user.username}")
            raise PermissionDeniedError(
                detail="Cuenta inactiva",
                internal_message=f"Inactive user: {user.username}"
            )
        
        logger.info(f"Token renovado exitosamente para: {user.username}")
        
        return AuthResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            token=new_token_response.access_token,
            token_type=new_token_response.token_type,
            expires_in=new_token_response.expires_in,
            refresh_token=new_token_response.refresh_token 
        )
        
    except (AuthenticationError, PermissionDeniedError, ResourceNotFoundError, InternalServerError):
        raise
    except Exception as e:
        logger.error(f"Error inesperado en refresh: {type(e).__name__}")
        raise InternalServerError(
            detail="Error al renovar token",
            internal_message=str(e)
        )


@router.post(
    "/login/form",
    response_model=AuthResponse,
    responses={
        401: {"model": ErrorResponse, "description": "Credenciales invalidas"},
        429: {"model": ErrorResponse, "description": "Demasiadas solicitudes"}
    },
    summary="Inicio de sesion (Form)",
    description="Login compatible con OAuth2 form (para Swagger UI). Límite: 5 por minuto."
)
@limiter.limit("5/minute")
async def login_form(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_session)
):
    """
    Login con formulario OAuth2 (compatible con Swagger UI).
    **Rate limit: 5 intentos por minuto por IP**
    """
    credentials = UserLoginRequest(
        username=form_data.username,
        password=form_data.password
    )
    return await login(request, response, credentials, db)


@router.get(
    "/me",
    response_model=AuthResponse,
    responses={
        401: {"model": ErrorResponse, "description": "No autenticado"},
        429: {"model": ErrorResponse, "description": "Demasiadas solicitudes"}
    },
    summary="Perfil del usuario actual",
    description="Obtiene informacion del usuario autenticado. Límite: 30 por minuto."
)
@limiter.limit("30/minute")
async def get_me(
    request: Request,
    response: Response,
    current_user: UserInfo = Depends(get_current_user),
    db: Session = Depends(get_session)
):
    """
    Retorna informacion del usuario autenticado actual.
    **Rate limit: 30 consultas por minuto por IP**
    """
    try:
        user = db.exec(
            select(User).where(User.username == current_user.username)
        ).first()
        
        if not user:
            logger.warning(f"Usuario autenticado pero no en BD: {current_user.username}")
            raise ResourceNotFoundError(
                detail="Usuario no encontrado",
                internal_message=f"Authenticated user {current_user.username} not in DB"
            )
        
        return AuthResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            token="",
            token_type="bearer",
            expires_in=0
        )
        
    except ResourceNotFoundError:
        raise
    except Exception as e:
        logger.error(f"Error obteniendo perfil: {e}")
        raise InternalServerError(
            detail="Error al obtener perfil",
            internal_message=str(e)
        )


@router.get(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        401: {"model": ErrorResponse, "description": "No autenticado"},
        429: {"model": ErrorResponse, "description": "Demasiadas solicitudes"}
    },
    summary="Cerrar sesion",
    description="Cierra la sesion del usuario actual. Límite: 10 por minuto."
)
@limiter.limit("10/minute")
async def logout(
    request: Request,
    response: Response,
    current_user: UserInfo = Depends(get_current_user)
):
    """
    Cierra sesion del usuario.
    **Rate limit: 10 cierres de sesión por minuto por IP**
    """
    logger.info(f"Logout: {current_user.username}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
