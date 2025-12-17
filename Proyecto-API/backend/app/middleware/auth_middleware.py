from fastapi import Security, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import List

from app.core.auth.base import UserInfo
from app.core.auth.factory import get_identity_provider

security = HTTPBearer(
    scheme_name="Bearer Token",
    description="Token JWT del proveedor de identidad"
)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Security(security)
) -> UserInfo:
    """
    Dependency que valida el token y retorna información del usuario.
    Usa el proveedor configurado (Keycloak, Auth0, etc.)
    """
    token = credentials.credentials
    
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token no proporcionado"
        )
    
    provider = get_identity_provider()
    user_info = provider.decode_token(token)
    
    return user_info


class RoleChecker:
    """
    Dependency para verificar que el usuario tenga uno de los roles requeridos.
    Ejemplo: Depends(RoleChecker(["Administrador", "Moderador"]))
    """
    def __init__(self, required_roles: List[str]):
        self.required_roles = required_roles
    
    def __call__(self, user: UserInfo = Depends(get_current_user)) -> UserInfo:
        if not any(role in user.roles for role in self.required_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Se requiere uno de los siguientes roles: {', '.join(self.required_roles)}"
            )
        return user


# Helpers para roles específicos según tu realm-export.json
def require_admin(user: UserInfo = Depends(get_current_user)) -> UserInfo:
    """Requiere rol de Administrador"""
    return RoleChecker(["Administrador"])(user)


def require_moderator(user: UserInfo = Depends(get_current_user)) -> UserInfo:
    """Requiere rol de Moderador o Administrador"""
    return RoleChecker(["Administrador", "Moderador"])(user)


def require_viewer(user: UserInfo = Depends(get_current_user)) -> UserInfo:
    """Requiere rol de Visor, Moderador o Administrador"""
    return RoleChecker(["Administrador", "Moderador", "Visor"])(user)
