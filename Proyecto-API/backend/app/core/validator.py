# app/core/validators.py

import re
from typing import Optional
from pydantic import field_validator, Field
from fastapi import HTTPException, status


class ValidationPatterns:
    """Patrones de validacion centralizados"""
    
    # Username: solo alfanumericos, guiones y guiones bajos, 3-30 caracteres
    USERNAME = r'^[a-zA-Z0-9_-]{3,30}$'
    
    # Email: formato RFC 5322 simplificado
    EMAIL = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    
    # Password: minimo 12 caracteres, mayusculas, minusculas, numeros y especiales
    PASSWORD_MIN_LENGTH = 12
    PASSWORD_UPPERCASE = r'[A-Z]'
    PASSWORD_LOWERCASE = r'[a-z]'
    PASSWORD_DIGIT = r'[0-9]'
    PASSWORD_SPECIAL = r'[!@#$%^&*()_+\-=\[\]{};:\'"\\|,.<>\/?]'
    
    # Nombre y apellido: letras, espacios y acentos, 1-50 caracteres
    NAME = r'^[a-zA-ZáéíóúÁÉÍÓÚñÑ\s]{1,50}$'
    
    # IPv4
    IPV4 = r'^((25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$'
    
    # MAC Address
    MAC = r'^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$'
    
    # CVE ID
    CVE = r'^CVE-\d{4}-\d{4,}$'
    
    # CIDR notation
    CIDR = r'^((25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)/(3[0-2]|[12]?[0-9])$'


class ValidationMessages:
    """Mensajes de error estandarizados"""
    
    USERNAME_INVALID = "El username debe tener entre 3 y 30 caracteres alfanumericos, guiones o guiones bajos"
    EMAIL_INVALID = "El formato del email no es valido"
    PASSWORD_LENGTH = f"La contraseña debe tener al menos {ValidationPatterns.PASSWORD_MIN_LENGTH} caracteres"
    PASSWORD_COMPLEXITY = "La contraseña debe contener mayusculas, minusculas, numeros y caracteres especiales"
    NAME_INVALID = "El nombre solo puede contener letras y espacios (maximo 50 caracteres)"
    IPV4_INVALID = "La direccion IP no es valida"
    MAC_INVALID = "La direccion MAC no es valida"
    CVE_INVALID = "El formato del CVE no es valido (ejemplo: CVE-2024-1234)"
    CIDR_INVALID = "El formato CIDR no es valido (ejemplo: 192.168.1.0/24)"
    CVSS_RANGE = "El CVSS debe estar entre 0.0 y 10.0"
    SEVERITY_INVALID = "La severidad debe ser: Critical, High, Medium, Low o Info"


def validate_username(value: str) -> str:
    """Valida formato de username"""
    if not value or not value.strip():
        raise ValueError("El username no puede estar vacio")
    
    value = value.strip()
    
    if not re.match(ValidationPatterns.USERNAME, value):
        raise ValueError(ValidationMessages.USERNAME_INVALID)
    
    return value


def validate_email(value: str) -> str:
    """Valida formato de email"""
    if not value or not value.strip():
        raise ValueError("El email no puede estar vacio")
    
    value = value.strip().lower()
    
    if not re.match(ValidationPatterns.EMAIL, value):
        raise ValueError(ValidationMessages.EMAIL_INVALID)
    
    if len(value) > 255:
        raise ValueError("El email no puede exceder 255 caracteres")
    
    return value


def validate_password(value: str) -> str:
    """Valida complejidad de contraseña"""
    if not value:
        raise ValueError("La contraseña no puede estar vacia")
    
    if len(value) < ValidationPatterns.PASSWORD_MIN_LENGTH:
        raise ValueError(ValidationMessages.PASSWORD_LENGTH)
    
    if not re.search(ValidationPatterns.PASSWORD_UPPERCASE, value):
        raise ValueError("La contraseña debe contener al menos una letra mayuscula")
    
    if not re.search(ValidationPatterns.PASSWORD_LOWERCASE, value):
        raise ValueError("La contraseña debe contener al menos una letra minuscula")
    
    if not re.search(ValidationPatterns.PASSWORD_DIGIT, value):
        raise ValueError("La contraseña debe contener al menos un numero")
    
    if not re.search(ValidationPatterns.PASSWORD_SPECIAL, value):
        raise ValueError("La contraseña debe contener al menos un caracter especial (!@#$%^&*)")
    
    return value


def validate_name(value: Optional[str]) -> Optional[str]:
    """Valida nombre o apellido"""
    if not value:
        return None
    
    value = value.strip()
    
    if not re.match(ValidationPatterns.NAME, value):
        raise ValueError(ValidationMessages.NAME_INVALID)
    
    return value


def validate_ipv4(value: str) -> str:
    """Valida direccion IPv4"""
    if not value or not value.strip():
        raise ValueError("La IP no puede estar vacia")
    
    value = value.strip()
    
    if not re.match(ValidationPatterns.IPV4, value):
        raise ValueError(ValidationMessages.IPV4_INVALID)
    
    return value


def validate_mac(value: str) -> str:
    """Valida direccion MAC"""
    if not value or not value.strip():
        raise ValueError("La MAC no puede estar vacia")
    
    value = value.strip().upper()
    
    if not re.match(ValidationPatterns.MAC, value):
        raise ValueError(ValidationMessages.MAC_INVALID)
    
    # Normalizar formato a AA:BB:CC:DD:EE:FF
    value = value.replace('-', ':')
    
    return value


def validate_cve(value: Optional[str]) -> Optional[str]:
    """Valida formato CVE ID"""
    if not value:
        return None
    
    value = value.strip().upper()
    
    if not re.match(ValidationPatterns.CVE, value):
        raise ValueError(ValidationMessages.CVE_INVALID)
    
    return value


def validate_cidr(value: str) -> str:
    """Valida formato CIDR"""
    if not value or not value.strip():
        raise ValueError("El CIDR no puede estar vacio")
    
    value = value.strip()
    
    if not re.match(ValidationPatterns.CIDR, value):
        raise ValueError(ValidationMessages.CIDR_INVALID)
    
    return value


def validate_cvss(value: float) -> float:
    """Valida rango CVSS"""
    if value < 0.0 or value > 10.0:
        raise ValueError(ValidationMessages.CVSS_RANGE)
    
    return round(value, 1)


def validate_severity(value: str) -> str:
    """Valida severidad"""
    valid_severities = {'Critical', 'High', 'Medium', 'Low', 'Info'}
    
    if not value or not value.strip():
        raise ValueError("La severidad no puede estar vacia")
    
    value = value.strip().capitalize()
    
    if value not in valid_severities:
        raise ValueError(ValidationMessages.SEVERITY_INVALID)
    
    return value
