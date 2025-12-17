# app/core/auth/factory.py

"""
Factory para crear el proveedor de identidad según configuración.
Permite cambiar de proveedor sin modificar el código de negocio.
"""
import os
from functools import lru_cache
from app.core.auth.base import IdentityProvider
from app.core.auth.providers.keycloak import KeycloakProvider


@lru_cache()  
def get_identity_provider() -> IdentityProvider:
    """
    Factory que retorna el proveedor de identidad configurado.
    Cambia fácilmente entre Keycloak, Auth0, Cognito, etc.
    """
    provider_type = os.getenv("IDENTITY_PROVIDER", "keycloak").lower()
    
    if provider_type == "keycloak":
        # Comunicación interna HTTP - Nginx maneja HTTPS
        return KeycloakProvider(
            server_url=os.getenv("KEYCLOAK_SERVER_URL", "http://kalimotxo_container_kc:8080"),
            realm=os.getenv("KEYCLOAK_REALM", "kalimotxo"),
            client_id=os.getenv("KEYCLOAK_CLIENT_ID", "kalimotxo-api"),
            client_secret=os.getenv("KEYCLOAK_CLIENT_SECRET", ""),
            verify_ssl=False,  # HTTP interno no requiere SSL
            timeout=10
        )
    else:
        raise ValueError(f"Unknown identity provider: {provider_type}")
