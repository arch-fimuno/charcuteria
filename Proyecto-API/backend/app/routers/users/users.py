# app/routers/users/users.py

from fastapi import APIRouter, Depends, status, Query, Request, Response
from sqlmodel import Session, select, func
import logging

from app.core.database.database import get_session
from app.core.auth.factory import get_identity_provider
from app.models.schemas import (
    UserResponse,
    UserListResponse,
    UserUpdateRequest,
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
    ValidationError,
    InternalServerError
)

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get(
    "",
    response_model=UserListResponse,
    responses={
        401: {"model": ErrorResponse, "description": "No autenticado"},
        403: {"model": ErrorResponse, "description": "Sin permisos"},
        429: {"model": ErrorResponse, "description": "Demasiadas solicitudes"}
    },
    summary="Listar usuarios",
    description="Obtiene lista paginada de usuarios. Solo administradores. Límite: 20 por minuto."
)
@limiter.limit("20/minute")
async def list_users(
    request: Request,
    response: Response,
    page: int = Query(1, ge=1, description="Número de página"),
    page_size: int = Query(10, ge=1, le=100, description="Elementos por página"),
    db: Session = Depends(get_session),
    current_user: UserInfo = Depends(require_admin)
):
    """
    Lista todos los usuarios con paginación.
    **Requiere rol: Administrador**
    **Rate limit: 20 consultas por minuto por IP**
    """
    try:
        # Calcular offset
        offset = (page - 1) * page_size
        
        # Contar total
        total = db.exec(select(func.count(User.id))).one()
        
        # Obtener usuarios paginados
        users = db.exec(
            select(User)
            .offset(offset)
            .limit(page_size)
            .order_by(User.created_at.desc())
        ).all()
        
        # Convertir a respuesta
        user_responses = []
        provider = get_identity_provider()
        
        for user in users:
            try:
                keycloak_user = provider.get_user_by_id(user.keycloak_id)
                roles = keycloak_user.roles
            except:
                roles = []
            
            user_responses.append(UserResponse(
                id=user.id,
                username=user.username,
                email=user.email,
                first_name=user.first_name,
                last_name=user.last_name,
                roles=roles,
                is_active=user.is_active,
                email_verified=False,
                created_at=user.created_at
            ))
        
        logger.info(f"Admin {current_user.username} listó usuarios (página {page})")
        
        return UserListResponse(
            total=total,
            page=page,
            page_size=page_size,
            users=user_responses
        )
        
    except Exception as e:
        logger.error(f"Error listando usuarios: {type(e).__name__}")
        raise InternalServerError(
            detail="Error al obtener lista de usuarios",
            internal_message=str(e)
        )


@router.get(
    "/me",
    response_model=UserResponse,
    responses={
        401: {"model": ErrorResponse, "description": "No autenticado"},
        429: {"model": ErrorResponse, "description": "Demasiadas solicitudes"}
    },
    summary="Obtener información del usuario actual",
    description="Obtiene información del usuario autenticado. Límite: 30 por minuto."
)
@limiter.limit("30/minute")
async def get_current_user_info(
    request: Request,
    response: Response,
    current_user: UserInfo = Depends(get_current_user),
    db: Session = Depends(get_session)
):
    """
    Obtiene información del usuario autenticado actual.
    **Rate limit: 30 consultas por minuto por IP**
    """
    try:
        user = db.exec(
            select(User).where(User.keycloak_id == current_user.user_id)
        ).first()
        
        if not user:
            logger.warning(f"Usuario autenticado no en BD: {current_user.username}")
            raise ResourceNotFoundError(
                detail="Usuario no encontrado",
                internal_message=f"User {current_user.username} not in local DB"
            )
        
        return UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            roles=current_user.roles,
            is_active=user.is_active,
            email_verified=False,
            created_at=user.created_at
        )
        
    except ResourceNotFoundError:
        raise
    except Exception as e:
        logger.error(f"Error obteniendo usuario actual: {type(e).__name__}")
        raise InternalServerError(
            detail="Error al obtener información del usuario",
            internal_message=str(e)
        )


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    responses={
        401: {"model": ErrorResponse, "description": "No autenticado"},
        403: {"model": ErrorResponse, "description": "Sin permisos"},
        404: {"model": ErrorResponse, "description": "Usuario no encontrado"},
        429: {"model": ErrorResponse, "description": "Demasiadas solicitudes"}
    },
    summary="Obtener detalle de usuario",
    description="Obtiene información detallada de un usuario. Límite: 30 por minuto."
)
@limiter.limit("30/minute")
async def get_user(
    request: Request,
    response: Response,
    user_id: str,
    db: Session = Depends(get_session),
    current_user: UserInfo = Depends(get_current_user)
):
    """
    Obtiene detalles de un usuario específico.
    **Requiere: Administrador o ser el propio usuario**
    **Rate limit: 30 consultas por minuto por IP**
    """
    try:
        user = db.get(User, user_id)
        
        if not user:
            raise ResourceNotFoundError(
                detail="Usuario no encontrado",
                internal_message=f"User ID {user_id} not found"
            )
        
        # Verificar permisos
        is_admin = "Administrador" in current_user.roles
        is_owner = user.keycloak_id == current_user.user_id
        
        if not is_admin and not is_owner:
            logger.warning(
                f"Usuario {current_user.username} intentó acceder a usuario {user_id}"
            )
            raise PermissionDeniedError(
                detail="No tiene permisos para ver este usuario",
                internal_message=f"{current_user.username} tried to access {user_id}"
            )
        
        # Obtener roles de Keycloak
        provider = get_identity_provider()
        try:
            keycloak_user = provider.get_user_by_id(user.keycloak_id)
            roles = keycloak_user.roles
            email_verified = keycloak_user.email_verified
        except:
            roles = []
            email_verified = False
        
        logger.info(f"Usuario {current_user.username} consultó detalles de {user_id}")
        
        return UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            roles=roles,
            is_active=user.is_active,
            email_verified=email_verified,
            created_at=user.created_at
        )
        
    except (ResourceNotFoundError, PermissionDeniedError):
        raise
    except Exception as e:
        logger.error(f"Error obteniendo usuario {user_id}: {type(e).__name__}")
        raise InternalServerError(
            detail="Error al obtener información del usuario",
            internal_message=str(e)
        )


@router.put(
    "/{user_id}",
    response_model=UserResponse,
    responses={
        401: {"model": ErrorResponse, "description": "No autenticado"},
        403: {"model": ErrorResponse, "description": "Sin permisos"},
        404: {"model": ErrorResponse, "description": "Usuario no encontrado"},
        429: {"model": ErrorResponse, "description": "Demasiadas solicitudes"}
    },
    summary="Actualizar privilegios de usuario",
    description="Actualiza roles y estado de un usuario. Límite: 10 por minuto."
)
@limiter.limit("10/minute")
async def update_user(
    request: Request,
    response: Response,
    user_id: str,
    update_data: UserUpdateRequest,
    db: Session = Depends(get_session),
    current_user: UserInfo = Depends(require_admin)
):
    """
    Actualiza privilegios de un usuario.
    **Requiere rol: Administrador**
    **Rate limit: 10 actualizaciones por minuto por IP**
    """
    try:
        user = db.get(User, user_id)
        
        if not user:
            raise ResourceNotFoundError(
                detail="Usuario no encontrado",
                internal_message=f"User ID {user_id} not found"
            )
        
        provider = get_identity_provider()
        
        # Actualizar roles en Keycloak
        if update_data.roles is not None:
            current_keycloak_user = provider.get_user_by_id(user.keycloak_id)
            current_roles = set(current_keycloak_user.roles)
            new_roles = set(update_data.roles)
            
            # Remover roles antiguos
            for role in current_roles - new_roles:
                if role not in ["offline_access", "uma_authorization", "default-roles-kalimotxo"]:
                    try:
                        provider.remove_role(user.keycloak_id, role)
                    except:
                        logger.warning(f"No se pudo remover rol {role}")
            
            # Agregar nuevos roles
            for role in new_roles - current_roles:
                try:
                    provider.assign_role(user.keycloak_id, role)
                except:
                    logger.warning(f"No se pudo asignar rol {role}")
        
        # Actualizar estado
        if update_data.is_active is not None:
            provider.update_user(user.keycloak_id, enabled=update_data.is_active)
            user.is_active = update_data.is_active
        
        # Actualizar BD local
        from datetime import datetime
        user.updated_at = datetime.utcnow()
        db.add(user)
        db.commit()
        db.refresh(user)
        
        # Obtener datos actualizados
        updated_keycloak_user = provider.get_user_by_id(user.keycloak_id)
        
        logger.info(
            f"Admin {current_user.username} actualizó usuario {user_id}"
        )
        
        return UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            roles=updated_keycloak_user.roles,
            is_active=user.is_active,
            email_verified=updated_keycloak_user.email_verified,
            created_at=user.created_at
        )
        
    except (ResourceNotFoundError, PermissionDeniedError):
        raise
    except Exception as e:
        logger.error(f"Error actualizando usuario {user_id}: {type(e).__name__}")
        raise InternalServerError(
            detail="Error al actualizar usuario",
            internal_message=str(e)
        )


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        401: {"model": ErrorResponse, "description": "No autenticado"},
        403: {"model": ErrorResponse, "description": "Sin permisos"},
        404: {"model": ErrorResponse, "description": "Usuario no encontrado"},
        429: {"model": ErrorResponse, "description": "Demasiadas solicitudes"}
    },
    summary="Eliminar usuario",
    description="Elimina un usuario del sistema. Límite: 5 por minuto."
)
@limiter.limit("5/minute")
async def delete_user(
    request: Request,
    response: Response,
    user_id: str,
    db: Session = Depends(get_session),
    current_user: UserInfo = Depends(require_admin)
):
    """
    Elimina un usuario permanentemente.
    **Requiere rol: Administrador**
    **Rate limit: 5 eliminaciones por minuto por IP (operación crítica)**
    """
    try:
        user = db.get(User, user_id)
        
        if not user:
            raise ResourceNotFoundError(
                detail="Usuario no encontrado",
                internal_message=f"User ID {user_id} not found"
            )
        
        # Prevenir auto-eliminación
        if user.keycloak_id == current_user.user_id:
            raise ValidationError(
                detail="No puede eliminar su propio usuario",
                internal_message=f"User {current_user.username} tried to delete themselves"
            )
        
        provider = get_identity_provider()
        
        # Eliminar de Keycloak
        provider.delete_user(user.keycloak_id)
        
        # Eliminar de BD local
        db.delete(user)
        db.commit()
        
        logger.info(f"Admin {current_user.username} eliminó usuario {user_id} ({user.username})")
        
        return None
        
    except (ResourceNotFoundError, PermissionDeniedError, ValidationError):
        raise
    except Exception as e:
        logger.error(f"Error eliminando usuario {user_id}: {type(e).__name__}")
        raise InternalServerError(
            detail="Error al eliminar usuario",
            internal_message=str(e)
        )
