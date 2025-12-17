// frontend/static/login.js

const API_BASE_URL = '/api';  // A través de nginx (sin protocolo ni dominio)

document.addEventListener('DOMContentLoaded', function() {
    const container = document.querySelector('.container');
    container.style.opacity = '0';
    container.style.transform = 'translateY(20px)';
    
    setTimeout(() => {
        container.style.transition = 'all 0.5s ease';
        container.style.opacity = '1';
        container.style.transform = 'translateY(0)';
    }, 100);

    const loginForm = document.getElementById('loginForm');
    const messageDiv = document.getElementById('message');
    const forgotPasswordLink = document.getElementById('forgotPassword');

    loginForm.addEventListener('submit', async function(e) {
        e.preventDefault();

        const formData = {
            username: document.getElementById('username').value.trim(),
            password: document.getElementById('password').value
        };

        // Validaciones básicas
        if (!formData.username || !formData.password) {
            showMessage('Por favor, completa todos los campos', 'error');
            return;
        }

        // Mostrar estado de carga
        const submitButton = loginForm.querySelector('button[type="submit"]');
        const originalText = submitButton.innerHTML;
        submitButton.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Iniciando sesión...';
        submitButton.disabled = true;

        try {
            const response = await fetch(`${API_BASE_URL}/auth/login`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                credentials: 'include',  // Importante para CORS con cookies
                body: JSON.stringify(formData)
            });

            const data = await response.json();
            console.log('Respuesta del servidor:', data);

            if (!response.ok) {
                // Extraer mensaje de error del formato estandarizado del backend
                let errorMessage = 'Error en el inicio de sesión';
                
                if (data.error && data.error.message) {
                    // Formato nuevo con excepciones personalizadas
                    errorMessage = data.error.message;
                } else if (data.detail) {
                    // Formato antiguo de FastAPI
                    errorMessage = data.detail;
                } else if (response.status === 401) {
                    // Si no hay mensaje específico, usar genérico para 401
                    errorMessage = 'Usuario o contraseña incorrectos';
                } else if (response.status === 403) {
                    errorMessage = 'Cuenta inactiva o sin permisos';
                } else if (response.status === 500) {
                    errorMessage = 'Error del servidor. Intente más tarde';
                }
                
                throw new Error(errorMessage);
            }

            // Login exitoso
            showMessage('¡Inicio de sesión exitoso!', 'success');

            // Guardar token (con verificación detallada)
            let tokenToSave = null;
            
            if (data.token) {
                tokenToSave = data.token;
                console.log('Token recibido (campo "token"):', tokenToSave.substring(0, 30) + '...');
            } else if (data.access_token) {
                tokenToSave = data.access_token;
                console.log('Token recibido (campo "access_token"):', tokenToSave.substring(0, 30) + '...');
            } else {
                console.error('No se recibió token en la respuesta:', data);
                throw new Error('No se recibió token de autenticación');
            }

            // GUARDAR ACCESS TOKEN
            localStorage.setItem('access_token', tokenToSave);
            sessionStorage.setItem('access_token', tokenToSave);
            console.log('Token guardado en localStorage');

            // GUARDAR REFRESH TOKEN
            if (data.refresh_token) {
                localStorage.setItem('refresh_token', data.refresh_token);
                sessionStorage.setItem('refresh_token', data.refresh_token);
                console.log('Refresh token guardado');
                console.log('   - Longitud:', data.refresh_token.length);
            } else {
                console.warn('ADVERTENCIA: No se recibió refresh_token del backend');
            }

            // Verificar que se guardaron correctamente
            const verifyToken = localStorage.getItem('access_token');
            const verifyRefresh = localStorage.getItem('refresh_token');
            
            if (verifyToken) {
                console.log('Verificación: Access token existe en localStorage');
            } else {
                console.error('ERROR CRÍTICO: Access token NO se guardó en localStorage');
                throw new Error('Error al guardar token. Intente de nuevo.');
            }
            
            if (verifyRefresh) {
                console.log('Verificación: Refresh token existe en localStorage');
            } else {
                console.warn('ADVERTENCIA: Refresh token NO se guardó (no disponible para auto-refresh)');
            }
            
            // Guardar información del usuario
            const userInfo = {
                id: data.id,
                username: data.username,
                email: data.email
            };
            localStorage.setItem('user', JSON.stringify(userInfo));
            console.log('Usuario guardado:', userInfo);

            // Redirigir al dashboard
            setTimeout(() => {
                console.log('Redirigiendo al dashboard...');
                redirectToDashboard();
            }, 1000);

        } catch (error) {
            console.error('Error de login:', error);
            showMessage(error.message, 'error');
        } finally {
            submitButton.innerHTML = originalText;
            submitButton.disabled = false;
        }
    });

    // Manejar "Olvidé mi contraseña"
    if (forgotPasswordLink) {
        forgotPasswordLink.addEventListener('click', function(e) {
            e.preventDefault();
            showMessage('Función de recuperación de contraseña no implementada aún.', 'error');
        });
    }
    
    // Verificar si ya hay sesión activa al cargar la página
    const token = localStorage.getItem('access_token');
    if (token) {
        console.log('Token existente detectado. Usuario ya tiene sesión.');
        // Opcional: redirigir automáticamente si ya hay sesión
        // redirectToDashboard();
    } else {
        console.log('No hay sesión activa.');
    }
});

function showMessage(text, type) {
    const messageDiv = document.getElementById('message');
    messageDiv.textContent = text;
    messageDiv.className = `message ${type}`;
    messageDiv.classList.remove('hidden');
    
    setTimeout(() => {
        messageDiv.classList.add('hidden');
    }, type === 'success' ? 3000 : 5000);
}

function redirectToRegister() {
    document.querySelector('.container').style.opacity = '0';
    document.querySelector('.container').style.transform = 'translateY(-20px)';
    setTimeout(() => {
        window.location.href = 'register.html';
    }, 300);
}

function redirectToDashboard() {
    // Última verificación antes de redirigir
    const finalToken = localStorage.getItem('access_token');
    if (!finalToken) {
        console.error('ADVERTENCIA: Intentando redirigir sin token');
        showMessage('Error de sesión. Por favor, intente de nuevo.', 'error');
        return;
    }
    
    document.querySelector('.container').style.opacity = '0';
    document.querySelector('.container').style.transform = 'translateY(-20px)';
    setTimeout(() => {
        window.location.href = 'dashboard.html';
    }, 300);
}
