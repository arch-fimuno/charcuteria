# app/models/schemas.py

from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List
from datetime import datetime
from enum import Enum
import re

# ============== AUTH SCHEMAS ==============

class UserRegisterRequest(BaseModel):
    """Schema para registro de usuario con validaciones estrictas"""
    username: str = Field(..., min_length=3, max_length=50, description="Nombre de usuario unico")
    email: EmailStr = Field(..., description="Email del usuario")
    password: str = Field(..., min_length=12, max_length=128, description="Contraseña segura")
    first_name: Optional[str] = Field(None, max_length=100, description="Nombre del usuario")
    last_name: Optional[str] = Field(None, max_length=100, description="Apellido del usuario")
    
    @field_validator('username')
    @classmethod
    def validate_username(cls, v):
        """Validar formato de username"""
        if not v or not v.strip():
            raise ValueError('El username no puede estar vacio')
        
        v = v.strip()
        
        # Solo alfanumericos, guiones y guiones bajos
        if not re.match(r'^[a-zA-Z0-9_-]{3,50}$', v):
            raise ValueError('El username solo puede contener letras, numeros, guiones y guiones bajos')
        
        return v
    
    @field_validator('password')
    @classmethod
    def validate_password(cls, v):
        """Validar complejidad de contraseña segun OWASP"""
        if not v:
            raise ValueError('La contraseña no puede estar vacia')
        
        if len(v) < 12:
            raise ValueError('La contraseña debe tener al menos 12 caracteres')
        
        if not any(c.isupper() for c in v):
            raise ValueError('La contraseña debe contener al menos una letra mayuscula')
        
        if not any(c.islower() for c in v):
            raise ValueError('La contraseña debe contener al menos una letra minuscula')
        
        if not any(c.isdigit() for c in v):
            raise ValueError('La contraseña debe contener al menos un numero')
        
        if not any(c in '!@#$%^&*()_+-=[]{}|;:,.<>?/' for c in v):
            raise ValueError('La contraseña debe contener al menos un caracter especial')
        
        return v
    
    @field_validator('first_name', 'last_name')
    @classmethod
    def validate_name(cls, v):
        """Validar nombres y apellidos"""
        if v is None:
            return v
        
        v = v.strip()
        
        if not v:
            return None
        
        # Solo letras, espacios y acentos
        if not re.match(r'^[a-zA-ZáéíóúÁÉÍÓÚñÑ\s]{1,100}$', v):
            raise ValueError('El nombre solo puede contener letras y espacios')
        
        return v


class UserLoginRequest(BaseModel):
    """Schema para login con validaciones basicas"""
    username: str = Field(..., min_length=3, max_length=50, description="Nombre de usuario")
    password: str = Field(..., min_length=1, max_length=128, description="Contraseña")
    
    @field_validator('username')
    @classmethod
    def validate_username(cls, v):
        """Validar que el username no este vacio"""
        if not v or not v.strip():
            raise ValueError('El username no puede estar vacio')
        return v.strip()
    
    @field_validator('password')
    @classmethod
    def validate_password(cls, v):
        """Validar que la contraseña no este vacia"""
        if not v:
            raise ValueError('La contraseña no puede estar vacia')
        return v


class UserResponse(BaseModel):
    """Respuesta de usuario (sin datos sensibles)"""
    id: str
    username: str
    email: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    roles: List[str] = []
    is_active: bool = True
    email_verified: bool = False
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class AuthResponse(BaseModel):
    """Respuesta de autenticacion con token"""
    id: str
    username: str
    email: str
    token: str
    token_type: str = "bearer"
    expires_in: Optional[int] = None
    refresh_token: Optional[str] = None  # ← AÑADIDO


# ============== USER MANAGEMENT SCHEMAS ==============

class UserListResponse(BaseModel):
    """Respuesta paginada de usuarios"""
    total: int
    page: int
    page_size: int
    users: List[UserResponse]


class UserUpdateRequest(BaseModel):
    """Schema para actualizar usuario (solo admin)"""
    roles: Optional[List[str]] = Field(None, min_length=1, max_length=3, description="Roles del usuario")
    is_active: Optional[bool] = Field(None, description="Estado del usuario")
    
    @field_validator('roles')
    @classmethod
    def validate_roles(cls, v):
        """Validar roles permitidos"""
        if v is None:
            return v
        
        allowed_roles = {"Administrador", "Moderador", "Visor"}
        
        for role in v:
            if role not in allowed_roles:
                raise ValueError(f'Rol invalido: {role}. Roles permitidos: {", ".join(allowed_roles)}')
        
        # No permitir roles duplicados
        if len(v) != len(set(v)):
            raise ValueError('No se permiten roles duplicados')
        
        return v


# ============== VULNERABILITY SCHEMAS ==============

class SeverityLevel(str, Enum):
    """Niveles de severidad segun CVSS v3.1"""
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    INFO = "Info"


class VulnerabilityStatus(str, Enum):
    """Estados de vulnerabilidad"""
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    WONT_FIX = "wont_fix"


class VulnerabilityCreateRequest(BaseModel):
    """Schema para crear vulnerabilidad con validaciones completas"""
    vuln_id: str = Field(..., min_length=3, max_length=100, description="Identificador unico de vulnerabilidad")
    title: str = Field(..., min_length=5, max_length=200, description="Titulo de la vulnerabilidad")
    device_ip: str = Field(..., description="Direccion IP del dispositivo afectado")
    device_subnet: str = Field(..., description="Subred en notacion CIDR")
    device_mac: str = Field(..., description="Direccion MAC del dispositivo")
    cvss_score: float = Field(..., ge=0.0, le=10.0, description="Puntuacion CVSS (0.0-10.0)")
    severity: str = Field(..., description="Severidad: Critical, High, Medium, Low, Info")
    cve_id: Optional[str] = Field(None, max_length=50, description="CVE ID si aplica")
    vuln_type: str = Field(..., min_length=3, max_length=100, description="Tipo de vulnerabilidad")
    detected_at: datetime = Field(..., description="Fecha y hora de deteccion")
    
    @field_validator('vuln_id')
    @classmethod
    def validate_vuln_id(cls, v):
        """Validar ID de vulnerabilidad"""
        if not v or not v.strip():
            raise ValueError('El ID de vulnerabilidad no puede estar vacio')
        
        v = v.strip()
        
        if len(v) < 3:
            raise ValueError('El ID de vulnerabilidad debe tener al menos 3 caracteres')
        
        # Permitir formato VULN-YYYY-NNN o cualquier alfanumerico con guiones
        if not re.match(r'^[A-Z0-9_-]+$', v, re.IGNORECASE):
            raise ValueError('El ID de vulnerabilidad solo puede contener letras, numeros, guiones y guiones bajos')
        
        return v
    
    @field_validator('title')
    @classmethod
    def validate_title(cls, v):
        """Validar titulo"""
        if not v or not v.strip():
            raise ValueError('El titulo no puede estar vacio')
        
        v = v.strip()
        
        if len(v) < 5:
            raise ValueError('El titulo debe tener al menos 5 caracteres')
        
        return v
    
    @field_validator('device_ip')
    @classmethod
    def validate_device_ip(cls, v):
        """Validar direccion IPv4"""
        if not v or not v.strip():
            raise ValueError('La IP no puede estar vacia')
        
        v = v.strip()
        
        # Validar formato IPv4
        ipv4_pattern = r'^((25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$'
        
        if not re.match(ipv4_pattern, v):
            raise ValueError('La direccion IP no es valida (formato: XXX.XXX.XXX.XXX)')
        
        return v
    
    @field_validator('device_subnet')
    @classmethod
    def validate_device_subnet(cls, v):
        """Validar subred en formato CIDR"""
        if not v or not v.strip():
            raise ValueError('La subred no puede estar vacia')
        
        v = v.strip()
        
        # Validar formato CIDR (ej: 192.168.1.0/24)
        cidr_pattern = r'^((25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)/(3[0-2]|[12]?[0-9])$'
        
        if not re.match(cidr_pattern, v):
            raise ValueError('La subred debe estar en formato CIDR (ejemplo: 192.168.1.0/24)')
        
        return v
    
    @field_validator('device_mac')
    @classmethod
    def validate_device_mac(cls, v):
        """Validar direccion MAC"""
        if not v or not v.strip():
            raise ValueError('La direccion MAC no puede estar vacia')
        
        v = v.strip().upper()
        
        # Validar formato MAC (AA:BB:CC:DD:EE:FF o AA-BB-CC-DD-EE-FF)
        mac_pattern = r'^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$'
        
        if not re.match(mac_pattern, v):
            raise ValueError('La direccion MAC no es valida (formato: AA:BB:CC:DD:EE:FF)')
        
        # Normalizar a formato con dos puntos
        v = v.replace('-', ':')
        
        return v
    
    @field_validator('cvss_score')
    @classmethod
    def validate_cvss_score(cls, v):
        """Validar puntuacion CVSS"""
        if v < 0.0 or v > 10.0:
            raise ValueError('El CVSS debe estar entre 0.0 y 10.0')
        
        # Redondear a 1 decimal
        return round(v, 1)
    
    @field_validator('severity')
    @classmethod
    def validate_severity(cls, v):
        """Validar severidad"""
        if not v or not v.strip():
            raise ValueError('La severidad no puede estar vacia')
        
        v = v.strip().capitalize()
        
        valid_severities = {'Critical', 'High', 'Medium', 'Low', 'Info'}
        
        if v not in valid_severities:
            raise ValueError(f'Severidad invalida. Valores permitidos: {", ".join(valid_severities)}')
        
        return v
    
    @field_validator('cve_id')
    @classmethod
    def validate_cve_id(cls, v):
        """Validar formato CVE ID"""
        if v is None or not v.strip():
            return None
        
        v = v.strip().upper()
        
        # Validar formato CVE-YYYY-NNNNN
        cve_pattern = r'^CVE-\d{4}-\d{4,}$'
        
        if not re.match(cve_pattern, v):
            raise ValueError('El CVE ID debe tener el formato CVE-YYYY-NNNN (ejemplo: CVE-2024-1234)')
        
        return v
    
    @field_validator('vuln_type')
    @classmethod
    def validate_vuln_type(cls, v):
        """Validar tipo de vulnerabilidad"""
        if not v or not v.strip():
            raise ValueError('El tipo de vulnerabilidad no puede estar vacio')
        
        v = v.strip()
        
        if len(v) < 3:
            raise ValueError('El tipo de vulnerabilidad debe tener al menos 3 caracteres')
        
        return v
    
    @field_validator('detected_at')
    @classmethod
    def validate_detected_at(cls, v):
        """Validar que la fecha no sea futura"""
        if v > datetime.now():
            raise ValueError('La fecha de deteccion no puede ser futura')
        
        return v


class VulnerabilityResponse(BaseModel):
    """Respuesta de vulnerabilidad"""
    id: int
    vuln_id: str
    title: str
    device_ip: str
    device_subnet: str
    device_mac: str
    cvss_score: float
    severity: str
    cve_id: Optional[str] = None
    vuln_type: str
    detected_at: datetime
    created_at: datetime
    created_by: Optional[str] = None
    
    class Config:
        from_attributes = True


class VulnerabilityListResponse(BaseModel):
    """Respuesta paginada de vulnerabilidades"""
    total: int
    vulnerabilities: List[VulnerabilityResponse]


# ============== ERROR SCHEMAS ==============

class ErrorResponse(BaseModel):
    """Schema estandarizado de error"""
    error: dict
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Los datos proporcionados no son validos"
                }
            }
        }
