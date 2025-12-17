// frontend/static/script.js

const API_BASE_URL = '/api';

function redirectToLogin() {
    // Simulación de transición suave en redirección
    document.querySelector('.container').style.opacity = '0';
    document.querySelector('.container').style.transform = 'translateY(-20px)';
    
    setTimeout(() => {
        window.location.href = 'login.html';  // ACTUALIZADO: ruta relativa
    }, 300);
}

function redirectToRegister() {
    // Simulación de transición suave en redirección
    document.querySelector('.container').style.opacity = '0';
    document.querySelector('.container').style.transform = 'translateY(-20px)';
    
    setTimeout(() => {
        window.location.href = 'register.html';  // ACTUALIZADO: ruta relativa
    }, 300);
}

// Efecto de carga suave
document.addEventListener('DOMContentLoaded', function() {
    const container = document.querySelector('.container');
    if (container) {
        container.style.opacity = '0';
        container.style.transform = 'translateY(20px)';
        
        setTimeout(() => {
            container.style.transition = 'all 0.5s ease';
            container.style.opacity = '1';
            container.style.transform = 'translateY(0)';
        }, 100);
    }
});

// ===== FUNCIONES PARA HACER PETICIONES AUTENTICADAS =====

// Función para hacer peticiones autenticadas al backend
async function fetchWithAuth(url, options = {}) {
    const token = localStorage.getItem('access_token');
    
    const headers = {
        'Content-Type': 'application/json',
        ...options.headers
    };
    
    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }
    
    const response = await fetch(`${API_BASE_URL}${url}`, {
        ...options,
        headers: headers,
        credentials: 'include'  // Importante para CORS con cookies
    });
    
    // Si no está autenticado, redirigir al login
    if (response.status === 401) {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user');
        window.location.href = 'login.html';
    }
    
    return response;
}

// Función para verificar autenticación
async function checkAuth() {
    try {
        const response = await fetchWithAuth('/users/me');
        if (!response.ok) {
            window.location.href = 'login.html';
            return null;
        }
        return await response.json();
    } catch (error) {
        console.error('Error verificando autenticación:', error);
        window.location.href = 'login.html';
        return null;
    }
}

// Función para cerrar sesión
function logout() {
    if (confirm('¿Seguro que deseas cerrar sesión?')) {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user');
        window.location.href = 'login.html';
    }
}

// Exportar funciones globalmente para usar en otros archivos
window.API_BASE_URL = API_BASE_URL;
window.fetchWithAuth = fetchWithAuth;
window.checkAuth = checkAuth;
window.logout = logout;
