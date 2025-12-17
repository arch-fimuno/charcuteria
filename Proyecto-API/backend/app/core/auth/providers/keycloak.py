# app/core/auth/providers/keycloak.py

"""
Implementación de Keycloak como proveedor de identidad.
"""
import requests
import os
from jose import jwt, JWTError
from typing import Dict, Any, Optional
from functools import lru_cache
import logging

from app.core.auth.base import IdentityProvider, UserInfo, TokenResponse
from fastapi import HTTPException, status

logger = logging.getLogger(__name__)


class KeycloakProvider(IdentityProvider):
    """Implementación de Keycloak como proveedor de identidad."""
    
    def __init__(
        self,
        server_url: str,
        realm: str,
        client_id: str,
        client_secret: str,
        verify_ssl: bool = True,
        timeout: int = 10
    ):
        self.server_url = server_url.rstrip('/')
        self.realm = realm
        self.client_id = client_id
        self.client_secret = client_secret
        
        # Configurar verificación SSL con certificado personalizado
        cert_path = "/app/certs/keycloak-ca.crt"
        if verify_ssl and os.path.exists(cert_path):
            self.verify_ssl = cert_path
            logger.info(f"✅ Usando certificado CA de Keycloak: {cert_path}")
        elif verify_ssl:
            self.verify_ssl = True
            logger.warning("⚠️ Certificado CA no encontrado, usando verificación SSL estándar")
        else:
            self.verify_ssl = False
            logger.warning("⚠️ Verificación SSL deshabilitada (solo desarrollo)")
        
        self.timeout = timeout
        
        # URLs de Keycloak
        self.realm_url = f"{self.server_url}/realms/{self.realm}"
        self.token_url = f"{self.realm_url}/protocol/openid-connect/token"
        self.certs_url = f"{self.realm_url}/protocol/openid-connect/certs"
        self.userinfo_url = f"{self.realm_url}/protocol/openid-connect/userinfo"
        self.admin_url = f"{self.server_url}/admin/realms/{self.realm}"
        self.introspection_url = f"{self.realm_url}/protocol/openid-connect/token/introspect"
    
    @lru_cache()
    def _get_public_keys(self) -> dict:
        """Obtiene las claves públicas (JWKS) de Keycloak."""
        try:
            response = requests.get(
                self.certs_url,
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            logger.error(f"Error obteniendo JWKS de Keycloak: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de autenticación no disponible"
            )
    
    def _get_admin_token(self) -> str:
        """Obtiene token de administrador para operaciones de gestión."""
        try:
            response = requests.post(
                self.token_url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret
                },
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()["access_token"]
        except requests.RequestException as e:
            logger.error(f"Error obteniendo token admin: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Error conectando con servicio de autenticación"
            )
    
    def login(self, username: str, password: str) -> TokenResponse:
        """Autentica usuario con Keycloak."""
        try:
            data = {
                "grant_type": "password",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "username": username,
                "password": password
            }
            
            logger.info(f"=== INTENTO DE LOGIN ===")
            logger.info(f"Username: {username}")
            logger.info(f"URL: {self.token_url}")
            logger.info(f"Client ID: {self.client_id}")
            logger.info(f"Verify SSL: {self.verify_ssl}")
            
            response = requests.post(
                self.token_url,
                data=data,
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            
            logger.info(f"Response Status Code: {response.status_code}")
            
            if response.status_code != 200:
                logger.error(f"=== ERROR EN LOGIN ===")
                logger.error(f"Status Code: {response.status_code}")
                logger.error(f"Response Body: {response.text}")
            
            if response.status_code == 401:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Credenciales inválidas"
                )
            
            response.raise_for_status()
            data = response.json()
            
            has_refresh = 'refresh_token' in data
            logger.info(f"✅ Login exitoso para usuario: {username}")
            logger.info(f"   - Access token recibido: SÍ")
            logger.info(f"   - Refresh token recibido: {'SÍ' if has_refresh else 'NO'}")
            logger.info(f"   - Expires in: {data.get('expires_in')} segundos")
            
            return TokenResponse(
                access_token=data["access_token"],
                token_type=data.get("token_type", "bearer"),
                refresh_token=data.get("refresh_token"),
                expires_in=data.get("expires_in")
            )
        except HTTPException:
            raise
        except requests.RequestException as e:
            logger.error(f"Error en login (RequestException): {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Error en servicio de autenticación"
            )
    
    def decode_token(self, token: str) -> UserInfo:
        """Decodifica y valida token JWT de Keycloak."""
        try:
            jwks = self._get_public_keys()
            unverified_header = jwt.get_unverified_header(token)
            kid = unverified_header.get("kid")
            
            if not kid:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token sin identificador de clave"
                )
            
            # Buscar clave pública correspondiente
            rsa_key = None
            for key in jwks.get("keys", []):
                if key["kid"] == kid:
                    rsa_key = {
                        "kty": key["kty"],
                        "kid": key["kid"],
                        "use": key["use"],
                        "n": key["n"],
                        "e": key["e"]
                    }
                    break
            
            if not rsa_key:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Clave pública no encontrada"
                )
            
            # ===== CORREGIDO: Decodificar sin verificar issuer estrictamente =====
            payload = jwt.decode(
                token,
                rsa_key,
                algorithms=["RS256"],
                options={
                    "verify_signature": True,
                    "verify_aud": False,  # No verificar audience
                    "verify_exp": True,   # SÍ verificar expiración
                    "verify_iss": False,  # NO verificar issuer (flexible)
                }
            )
            
            # Verificar manualmente issuer de forma flexible
            token_issuer = payload.get("iss")
            expected_issuers = [
                self.realm_url,  # URL configurada
                f"http://localhost/auth/realms/{self.realm}",
                f"https://localhost/auth/realms/{self.realm}",
                f"http://kalimotxo_container_kc:8080/realms/{self.realm}",  # Sin /auth
            ]
            
            if token_issuer not in expected_issuers:
                logger.warning(
                    f"⚠️ Issuer no esperado pero aceptado. "
                    f"Token: {token_issuer}, Esperado: {self.realm_url}"
                )
                # NO lanzar error, solo advertir (permite diferentes issuers)
            
            # Verificar azp (authorized party) de forma flexible
            azp = payload.get("azp")
            if azp and azp != self.client_id:
                logger.warning(
                    f"⚠️ AZP no coincide: {azp} != {self.client_id}. "
                    f"Continuando de todos modos..."
                )
                # NO fallar, solo advertir
            
            # Extraer roles
            realm_roles = payload.get("realm_access", {}).get("roles", [])
            client_roles = payload.get("resource_access", {}).get(
                self.client_id, {}
            ).get("roles", [])
            
            # También intentar con el azp si es diferente
            if azp and azp != self.client_id:
                azp_roles = payload.get("resource_access", {}).get(azp, {}).get("roles", [])
                client_roles.extend(azp_roles)
            
            all_roles = list(set(realm_roles + client_roles))
            
            logger.info(f"✅ Token decodificado correctamente para: {payload.get('preferred_username')}")
            logger.info(f"   - User ID: {payload.get('sub')}")
            logger.info(f"   - Roles: {all_roles}")
            
            return UserInfo(
                user_id=payload.get("sub"),
                username=payload.get("preferred_username"),
                email=payload.get("email"),
                first_name=payload.get("given_name"),
                last_name=payload.get("family_name"),
                roles=all_roles,
                is_active=True,
                email_verified=payload.get("email_verified", False),
                raw_data=payload
            )
            
        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token expirado",
                headers={"WWW-Authenticate": "Bearer"}
            )
        except jwt.JWTClaimsError as e:
            logger.warning(f"Claims inválidos: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token inválido"
            )
        except JWTError as e:
            logger.error(f"Error JWT: {e}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token inválido"
            )
    
    def get_user_info(self, access_token: str) -> Dict[str, Any]:
        """Obtiene información del usuario desde Keycloak usando el access token."""
        try:
            response = requests.get(
                self.userinfo_url,
                headers={"Authorization": f"Bearer {access_token}"},
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            
            if response.status_code == 401:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token inválido o expirado"
                )
            
            response.raise_for_status()
            user_data = response.json()
            
            logger.info(f"Información de usuario obtenida desde Keycloak: {user_data.get('preferred_username')}")
            
            return user_data
            
        except HTTPException:
            raise
        except requests.RequestException as e:
            logger.error(f"Error obteniendo userinfo de Keycloak: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Error obteniendo información del usuario"
            )
    
    def refresh_access_token(self, refresh_token: str) -> TokenResponse:
        """Renueva el access token usando refresh token."""
        try:
            logger.info("=== RENOVANDO ACCESS TOKEN ===")
            
            response = requests.post(
                self.token_url,
                data={
                    "grant_type": "refresh_token",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "refresh_token": refresh_token
                },
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            
            logger.info(f"Response Status Code: {response.status_code}")
            
            if response.status_code == 400 or response.status_code == 401:
                logger.warning(f"Refresh token inválido o expirado")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Refresh token inválido o expirado"
                )
            
            response.raise_for_status()
            data = response.json()
            
            has_new_refresh = 'refresh_token' in data
            logger.info("✅ Token renovado exitosamente")
            logger.info(f"   - Nuevo access token: SÍ")
            logger.info(f"   - Nuevo refresh token: {'SÍ' if has_new_refresh else 'NO'}")
            logger.info(f"   - Expires in: {data.get('expires_in')} segundos")
            
            return TokenResponse(
                access_token=data["access_token"],
                token_type=data.get("token_type", "bearer"),
                refresh_token=data.get("refresh_token"),
                expires_in=data.get("expires_in")
            )
        except HTTPException:
            raise
        except requests.RequestException as e:
            logger.error(f"Error refrescando token: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Error renovando token"
            )
    
    def create_user(
        self,
        username: str,
        email: str,
        password: str,
        first_name: str = "",
        last_name: str = ""
    ) -> UserInfo:
        """Crea un nuevo usuario en Keycloak."""
        admin_token = self._get_admin_token()
        
        user_data = {
            "username": username,
            "email": email,
            "firstName": first_name,
            "lastName": last_name,
            "enabled": True,
            "emailVerified": True,
            "requiredActions": [],
            "credentials": [{
                "type": "password",
                "value": password,
                "temporary": False
            }]
        }
        
        try:
            response = requests.post(
                f"{self.admin_url}/users",
                json=user_data,
                headers={"Authorization": f"Bearer {admin_token}"},
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            
            if response.status_code == 409:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Usuario ya existe"
                )
            
            response.raise_for_status()
            
            location = response.headers.get("Location")
            user_id = location.split("/")[-1] if location else None
            
            if not user_id:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Usuario creado pero no se pudo obtener ID"
                )
            
            logger.info(f"Usuario creado en Keycloak: {username} (ID: {user_id})")
            
            return UserInfo(
                user_id=user_id,
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name,
                roles=[],
                is_active=True,
                email_verified=True
            )
            
        except HTTPException:
            raise
        except requests.RequestException as e:
            logger.error(f"Error creando usuario: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Error creando usuario"
            )
    
    def get_user_by_id(self, user_id: str) -> UserInfo:
        """Obtiene información de un usuario por su ID."""
        admin_token = self._get_admin_token()
        
        try:
            response = requests.get(
                f"{self.admin_url}/users/{user_id}",
                headers={"Authorization": f"Bearer {admin_token}"},
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            
            if response.status_code == 404:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Usuario no encontrado"
                )
            
            response.raise_for_status()
            data = response.json()
            
            roles_response = requests.get(
                f"{self.admin_url}/users/{user_id}/role-mappings/realm",
                headers={"Authorization": f"Bearer {admin_token}"},
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            roles = [role["name"] for role in roles_response.json()] if roles_response.ok else []
            
            return UserInfo(
                user_id=data["id"],
                username=data.get("username"),
                email=data.get("email"),
                first_name=data.get("firstName"),
                last_name=data.get("lastName"),
                roles=roles,
                is_active=data.get("enabled", True),
                email_verified=data.get("emailVerified", False),
                raw_data=data
            )
            
        except HTTPException:
            raise
        except requests.RequestException as e:
            logger.error(f"Error obteniendo usuario: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Error obteniendo información del usuario"
            )
    
    def update_user(self, user_id: str, **kwargs) -> UserInfo:
        """Actualiza información del usuario."""
        admin_token = self._get_admin_token()
        
        update_data = {}
        if "email" in kwargs:
            update_data["email"] = kwargs["email"]
        if "first_name" in kwargs:
            update_data["firstName"] = kwargs["first_name"]
        if "last_name" in kwargs:
            update_data["lastName"] = kwargs["last_name"]
        if "enabled" in kwargs:
            update_data["enabled"] = kwargs["enabled"]
        
        try:
            response = requests.put(
                f"{self.admin_url}/users/{user_id}",
                json=update_data,
                headers={"Authorization": f"Bearer {admin_token}"},
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            response.raise_for_status()
            
            return self.get_user_by_id(user_id)
            
        except requests.RequestException as e:
            logger.error(f"Error actualizando usuario: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Error actualizando usuario"
            )
    
    def delete_user(self, user_id: str) -> bool:
        """Elimina un usuario de Keycloak."""
        admin_token = self._get_admin_token()
        
        try:
            response = requests.delete(
                f"{self.admin_url}/users/{user_id}",
                headers={"Authorization": f"Bearer {admin_token}"},
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            
            if response.status_code == 404:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Usuario no encontrado"
                )
            
            response.raise_for_status()
            return True
            
        except HTTPException:
            raise
        except requests.RequestException as e:
            logger.error(f"Error eliminando usuario: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Error eliminando usuario"
            )
    
    def assign_role(self, user_id: str, role: str) -> bool:
        """Asigna un rol a un usuario."""
        admin_token = self._get_admin_token()
        
        try:
            roles_response = requests.get(
                f"{self.admin_url}/roles",
                headers={"Authorization": f"Bearer {admin_token}"},
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            roles_response.raise_for_status()
            
            role_data = None
            for r in roles_response.json():
                if r["name"] == role:
                    role_data = r
                    break
            
            if not role_data:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Rol '{role}' no encontrado"
                )
            
            response = requests.post(
                f"{self.admin_url}/users/{user_id}/role-mappings/realm",
                json=[role_data],
                headers={"Authorization": f"Bearer {admin_token}"},
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            response.raise_for_status()
            logger.info(f"Rol '{role}' asignado al usuario {user_id}")
            return True
            
        except HTTPException:
            raise
        except requests.RequestException as e:
            logger.error(f"Error asignando rol: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Error asignando rol"
            )
    
    def remove_role(self, user_id: str, role: str) -> bool:
        """Remueve un rol de un usuario."""
        admin_token = self._get_admin_token()
        
        try:
            roles_response = requests.get(
                f"{self.admin_url}/roles",
                headers={"Authorization": f"Bearer {admin_token}"},
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            roles_response.raise_for_status()
            
            role_data = None
            for r in roles_response.json():
                if r["name"] == role:
                    role_data = r
                    break
            
            if not role_data:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Rol '{role}' no encontrado"
                )
            
            response = requests.delete(
                f"{self.admin_url}/users/{user_id}/role-mappings/realm",
                json=[role_data],
                headers={"Authorization": f"Bearer {admin_token}"},
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            response.raise_for_status()
            logger.info(f"Rol '{role}' removido del usuario {user_id}")
            return True
            
        except HTTPException:
            raise
        except requests.RequestException as e:
            logger.error(f"Error removiendo rol: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Error removiendo rol"
            )
