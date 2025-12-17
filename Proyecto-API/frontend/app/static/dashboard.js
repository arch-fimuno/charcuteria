// frontend/static/dashboard.js - Dashboard con RBAC, Keycloak y Token Refresh

const API_BASE_URL = '/api';

// Variables globales
let currentUserRole = null;
let currentUsersPage = 1;
let totalUsersPages = 1;
const pageSize = 10;

// Datos simulados HMI
let sensorReadings = [];
let updateInterval = null;

// Flag para evitar múltiples refreshes simultáneos
let isRefreshing = false;
let refreshSubscribers = [];

// ===== MANEJO DE REFRESH TOKEN =====

function subscribeTokenRefresh(callback) {
    refreshSubscribers.push(callback);
}

function onTokenRefreshed(token) {
    refreshSubscribers.forEach(callback => callback(token));
    refreshSubscribers = [];
}

async function refreshAccessToken() {
    if (isRefreshing) {
        // Si ya hay un refresh en curso, esperar a que termine
        return new Promise((resolve) => {
            subscribeTokenRefresh((token) => {
                resolve(token);
            });
        });
    }

    isRefreshing = true;
    const refreshToken = localStorage.getItem('refresh_token');

    if (!refreshToken) {
        console.error('No hay refresh token disponible');
        localStorage.clear();
        sessionStorage.clear();
        window.location.replace('/login.html');
        return null;
    }

    try {
        console.log('Renovando access token...');
        
        const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ refresh_token: refreshToken })
        });

        if (!response.ok) {
            throw new Error('Refresh token inválido o expirado');
        }

        const data = await response.json();
        
        // Guardar nuevos tokens
        localStorage.setItem('access_token', data.token);
        localStorage.setItem('refresh_token', data.refresh_token);
        
        console.log('✅ Token renovado exitosamente');
        
        isRefreshing = false;
        onTokenRefreshed(data.token);
        
        return data.token;
        
    } catch (error) {
        console.error('Error al renovar token:', error);
        isRefreshing = false;
        localStorage.clear();
        sessionStorage.clear();
        window.location.replace('/login.html');
        return null;
    }
}

// Función mejorada de fetch con auto-refresh
async function fetchWithAuth(url, options = {}) {
    let token = localStorage.getItem('access_token');
    
    // Primera petición
    if (!options.headers) {
        options.headers = {};
    }
    options.headers['Authorization'] = `Bearer ${token}`;
    options.credentials = 'include';
    
    let response = await fetch(url, options);
    
    // Si es 401, intentar refresh
    if (response.status === 401) {
        console.log('Token expirado, intentando renovar...');
        
        const newToken = await refreshAccessToken();
        
        if (newToken) {
            // Reintentar con nuevo token
            options.headers['Authorization'] = `Bearer ${newToken}`;
            response = await fetch(url, options);
        }
    }
    
    return response;
}

// ===== VERIFICACION INMEDIATA DE AUTENTICACION ===== 
(function() {
    let token = localStorage.getItem('access_token');
    
    if (!token) {
        console.log('Token no encontrado en localStorage, intentando sessionStorage...');
        token = sessionStorage.getItem('access_token');
        
        if (token) {
            console.log('Token recuperado de sessionStorage, copiando a localStorage');
            localStorage.setItem('access_token', token);
            
            // Copiar también refresh token si existe
            const refreshToken = sessionStorage.getItem('refresh_token');
            if (refreshToken) {
                localStorage.setItem('refresh_token', refreshToken);
            }
        } else {
            console.error('No hay token disponible en ningun storage');
            window.location.replace('/login.html');
            return;
        }
    }
    
    console.log('Token verificado:', token.substring(0, 30) + '...');
})();

// ===== INICIALIZACION ===== 
document.addEventListener('DOMContentLoaded', async function() {
    let token = localStorage.getItem('access_token');
    
    if (!token) {
        token = sessionStorage.getItem('access_token');
        if (token) {
            localStorage.setItem('access_token', token);
            const refreshToken = sessionStorage.getItem('refresh_token');
            if (refreshToken) {
                localStorage.setItem('refresh_token', refreshToken);
            }
        } else {
            window.location.replace('/login.html');
            return;
        }
    }

    try {
        await loadCurrentUserInfo();
        
        document.getElementById('loading-screen').style.display = 'none';
        document.getElementById('dashboard-content').style.display = 'block';
        document.body.style.overflow = 'auto';
        
        setupRBACPermissions();
        initializeHMI();
        setupNavigation();
        setupCreateUserForm();
        setupCreateVulnForm();
        setupJsonFileInput();
        
        document.getElementById('logoutBtn').addEventListener('click', logout);
        
    } catch (error) {
        console.error('Error de autenticacion:', error);
        localStorage.clear();
        sessionStorage.clear();
        window.location.replace('/login.html');
    }
});

// ===== OBTENER INFO DEL USUARIO CON ROLES ===== 
async function loadCurrentUserInfo() {
    try {
        const response = await fetchWithAuth(`${API_BASE_URL}/users/me`, {
            method: 'GET',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        console.log('/users/me status:', response.status);
        
        if (response.status === 401 || response.status === 403) {
            console.error('Token invalido o expirado');
            throw new Error('No autorizado');
        }
        
        if (!response.ok) {
            const errorData = await response.json();
            console.error('Error al obtener usuario:', errorData);
            throw new Error('Error al obtener informacion del usuario');
        }
        
        const userData = await response.json();
        console.log('Datos del usuario:', userData);
        
        localStorage.setItem('user', JSON.stringify(userData));
        
        document.getElementById('username').textContent = userData.username;
        
        currentUserRole = determineMainRole(userData.roles);
        
        const roleBadge = document.getElementById('userRole');
        roleBadge.textContent = currentUserRole;
        roleBadge.className = `role-badge role-${currentUserRole.toLowerCase()}`;
        
        console.log('Usuario cargado:', userData.username, '| Rol:', currentUserRole);
        
    } catch (error) {
        console.error('Error en loadCurrentUserInfo():', error);
        throw error;
    }
}

function determineMainRole(roles) {
    if (roles.includes('Administrador')) return 'Administrador';
    if (roles.includes('Moderador')) return 'Moderador';
    if (roles.includes('Visor')) return 'Visor';
    return 'Visor';
}

function logout() {
    if (confirm('Seguro que deseas cerrar sesion?')) {
        if (updateInterval) {
            clearInterval(updateInterval);
        }
        localStorage.clear();
        sessionStorage.clear();
        window.location.href = '/login.html';
    }
}

// ===== RBAC - CONFIGURAR PERMISOS ===== 
function setupRBACPermissions() {
    console.log('Configurando permisos para rol:', currentUserRole);
    
    const menuUsers = document.getElementById('menuUsers');
    const menuVulnerabilities = document.getElementById('menuVulnerabilities');
    
    switch(currentUserRole) {
        case 'Administrador':
            menuUsers.style.display = 'flex';
            menuVulnerabilities.style.display = 'flex';
            break;
        case 'Moderador':
            menuUsers.style.display = 'none';
            menuVulnerabilities.style.display = 'flex';
            break;
        case 'Visor':
            menuUsers.style.display = 'none';
            menuVulnerabilities.style.display = 'none';
            break;
        default:
            menuUsers.style.display = 'none';
            menuVulnerabilities.style.display = 'none';
    }
}

// ===== NAVEGACION ENTRE SECCIONES ===== 
function setupNavigation() {
    const menuItems = document.querySelectorAll('.menu-item');
    
    menuItems.forEach(item => {
        item.addEventListener('click', function() {
            const sectionName = this.getAttribute('data-section');
            
            menuItems.forEach(mi => mi.classList.remove('active'));
            this.classList.add('active');
            showSection(sectionName);
        });
    });
}

function showSection(sectionName) {
    document.querySelectorAll('.content-section').forEach(section => {
        section.classList.remove('active');
    });
    
    const targetSection = document.getElementById(`section-${sectionName}`);
    if (targetSection) {
        targetSection.classList.add('active');
        
        switch(sectionName) {
            case 'users':
                if (currentUserRole === 'Administrador') {
                    loadUsers(1);
                }
                break;
            case 'vulnerabilities':
                if (currentUserRole === 'Administrador' || currentUserRole === 'Moderador') {
                    loadVulnerabilities();
                }
                break;
        }
    }
}

// ===== HMI - SIMULACION ===== 
function initializeHMI() {
    for (let i = 0; i < 10; i++) {
        sensorReadings.unshift(generateSensorReading());
    }
    
    updateHMIDisplay();
    updateReadingsTable();
    
    updateInterval = setInterval(() => {
        sensorReadings.unshift(generateSensorReading());
        if (sensorReadings.length > 50) {
            sensorReadings.pop();
        }
        updateHMIDisplay();
        updateReadingsTable();
    }, 5000);
}

function generateSensorReading() {
    const temp = (18 + Math.random() * 10).toFixed(1);
    const humidity = (40 + Math.random() * 30).toFixed(1);
    return {
        timestamp: new Date(),
        temperature: parseFloat(temp),
        humidity: parseFloat(humidity)
    };
}

function updateHMIDisplay() {
    if (sensorReadings.length === 0) return;
    
    const latest = sensorReadings[0];
    
    const tempValue = document.getElementById('temperatureValue');
    const tempStatus = document.getElementById('temperatureStatus');
    tempValue.textContent = latest.temperature.toFixed(1);
    
    if (latest.temperature < 20) {
        tempStatus.innerHTML = '<i class="fas fa-circle"></i> Bajo';
        tempStatus.className = 'metric-status';
    } else if (latest.temperature > 26) {
        tempStatus.innerHTML = '<i class="fas fa-circle"></i> Alto';
        tempStatus.className = 'metric-status warning';
    } else {
        tempStatus.innerHTML = '<i class="fas fa-circle"></i> Normal';
        tempStatus.className = 'metric-status online';
    }
    
    const humidityValue = document.getElementById('humidityValue');
    const humidityStatus = document.getElementById('humidityStatus');
    humidityValue.textContent = latest.humidity.toFixed(1);
    
    if (latest.humidity < 45) {
        humidityStatus.innerHTML = '<i class="fas fa-circle"></i> Bajo';
        humidityStatus.className = 'metric-status';
    } else if (latest.humidity > 65) {
        humidityStatus.innerHTML = '<i class="fas fa-circle"></i> Alto';
        humidityStatus.className = 'metric-status warning';
    } else {
        humidityStatus.innerHTML = '<i class="fas fa-circle"></i> Normal';
        humidityStatus.className = 'metric-status online';
    }
    
    const lastUpdate = document.getElementById('lastUpdate');
    lastUpdate.textContent = latest.timestamp.toLocaleTimeString('es-ES');
}

function updateReadingsTable() {
    const tbody = document.getElementById('readingsTableBody');
    tbody.innerHTML = '';
    
    const recentReadings = sensorReadings.slice(0, 10);
    
    recentReadings.forEach(reading => {
        const tr = document.createElement('tr');
        
        const tempStatus = reading.temperature < 20 || reading.temperature > 26 ? 'Alerta' : 'Normal';
        const humidityStatus = reading.humidity < 45 || reading.humidity > 65 ? 'Alerta' : 'Normal';
        const overallStatus = tempStatus === 'Alerta' || humidityStatus === 'Alerta' ? 
            '<span style="color: #ed8936;">Alerta</span>' : 
            '<span style="color: #48bb78;">Normal</span>';
        
        tr.innerHTML = `
            <td>${reading.timestamp.toLocaleTimeString('es-ES')}</td>
            <td>${reading.temperature.toFixed(1)}</td>
            <td>${reading.humidity.toFixed(1)}</td>
            <td>${overallStatus}</td>
        `;
        
        tbody.appendChild(tr);
    });
}

// ===== GESTION DE USUARIOS ===== 
async function loadUsers(page) {
    try {
        document.getElementById('usersLoading').style.display = 'block';
        document.getElementById('usersTable').style.display = 'none';
        
        const url = `${API_BASE_URL}/users?page=${page}&page_size=${pageSize}`;
        console.log('Peticion GET:', url);
        
        const response = await fetchWithAuth(url, {
            method: 'GET',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        console.log('Respuesta status:', response.status);
        
        if (response.status === 403) {
            console.error('Error 403: Sin permisos de administrador');
            showMessage('No tienes permisos de administrador.', 'error');
            return;
        }
        
        if (!response.ok) {
            const errorData = await response.json();
            console.error('Error en la respuesta:', errorData);
            throw new Error(errorData.detail || 'Error al cargar usuarios');
        }
        
        const data = await response.json();
        console.log('Usuarios cargados:', data);
        
        currentUsersPage = data.page;
        totalUsersPages = Math.ceil(data.total / data.page_size);
        
        renderUsersTable(data.users);
        updateUsersPagination();
        
        document.getElementById('usersLoading').style.display = 'none';
        document.getElementById('usersTable').style.display = 'table';
        document.getElementById('usersPagination').style.display = 'flex';
        
    } catch (error) {
        console.error('Error en loadUsers():', error);
        showMessage('Error al cargar usuarios: ' + error.message, 'error');
        document.getElementById('usersLoading').style.display = 'none';
    }
}

function renderUsersTable(users) {
    const tbody = document.getElementById('usersBody');
    tbody.innerHTML = '';
    
    if (users.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" style="text-align:center; padding: 40px;">No hay usuarios</td></tr>';
        return;
    }
    
    users.forEach(user => {
        const tr = document.createElement('tr');
        
        const relevantRoles = user.roles.filter(r => 
            !r.includes('default') && 
            !r.includes('offline') && 
            !r.includes('uma')
        );
        
        const rolesBadges = relevantRoles
            .map(role => {
                let badgeClass = 'badge-visor';
                if (role === 'Administrador') badgeClass = 'badge-admin';
                if (role === 'Moderador') badgeClass = 'badge-moderator';
                return `<span class="badge ${badgeClass}">${role}</span>`;
            })
            .join(' ');
        
        const currentRole = relevantRoles.includes('Administrador') ? 'Administrador' :
                           relevantRoles.includes('Moderador') ? 'Moderador' :
                           relevantRoles.includes('Visor') ? 'Visor' : 'Sin rol';
        
        const fullName = `${user.first_name || ''} ${user.last_name || ''}`.trim() || '-';
        const statusIcon = user.is_active ? 'Si' : 'No';
        const statusText = user.is_active ? 'Activo' : 'Inactivo';
        
        tr.innerHTML = `
            <td><strong>${user.username}</strong></td>
            <td>${user.email}</td>
            <td>${fullName}</td>
            <td>${rolesBadges || '<span class="badge badge-visor">Sin roles</span>'}</td>
            <td>${statusIcon} ${statusText}</td>
            <td>${new Date(user.created_at).toLocaleDateString('es-ES')}</td>
            <td>
                <button class="action-btn btn-edit" 
                        onclick="editUser('${user.id}', '${user.username}', '${currentRole}')">
                    <i class="fas fa-edit"></i> Editar
                </button>
                <button class="action-btn btn-delete" 
                        onclick="deleteUser('${user.id}', '${user.username}')">
                    <i class="fas fa-trash"></i> Eliminar
                </button>
            </td>
        `;
        
        tbody.appendChild(tr);
    });
}

function updateUsersPagination() {
    document.getElementById('usersPageInfo').textContent = `Pagina ${currentUsersPage} de ${totalUsersPages}`;
    document.getElementById('usersPrevBtn').disabled = currentUsersPage === 1;
    document.getElementById('usersNextBtn').disabled = currentUsersPage === totalUsersPages;
}

function changeUsersPagination(delta) {
    const newPage = currentUsersPage + delta;
    if (newPage >= 1 && newPage <= totalUsersPages) {
        loadUsers(newPage);
    }
}

async function editUser(userId, username, currentRole) {
    const newRole = prompt(`Cambiar rol de ${username}:\nRol actual: ${currentRole}\n\n1. Administrador\n2. Moderador\n3. Visor\n\nIngresa el numero:`);
    
    if (newRole === null) {
        return;
    }
    
    if (!newRole.trim()) {
        showMessage('Debes ingresar un numero', 'error');
        return;
    }
    
    const roleMap = { '1': 'Administrador', '2': 'Moderador', '3': 'Visor' };
    const role = roleMap[newRole.trim()];
    
    if (!role) {
        showMessage(`Opcion invalida: "${newRole}". Solo puedes ingresar 1, 2 o 3`, 'error');
        return;
    }
    
    if (role === currentRole) {
        showMessage(`El usuario ${username} ya tiene el rol ${currentRole}`, 'error');
        return;
    }
    
    try {
        const response = await fetchWithAuth(`${API_BASE_URL}/users/${userId}`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ roles: [role], is_active: true })
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Error al actualizar usuario');
        }
        
        showMessage(`Rol de ${username} actualizado de ${currentRole} a ${role}`, 'success');
        loadUsers(currentUsersPage);
        
    } catch (error) {
        console.error('Error:', error);
        showMessage(`Error: ${error.message}`, 'error');
    }
}

async function deleteUser(userId, username) {
    if (!confirm(`Estas seguro de eliminar al usuario ${username}?\n\nEsta accion no se puede deshacer.`)) {
        return;
    }
    
    try {
        const response = await fetchWithAuth(`${API_BASE_URL}/users/${userId}`, {
            method: 'DELETE'
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Error al eliminar usuario');
        }
        
        showMessage(`Usuario ${username} eliminado correctamente`, 'success');
        
        if (currentUsersPage > 1 && document.getElementById('usersBody').children.length === 1) {
            loadUsers(currentUsersPage - 1);
        } else {
            loadUsers(currentUsersPage);
        }
        
    } catch (error) {
        console.error('Error:', error);
        showMessage(`Error: ${error.message}`, 'error');
    }
}

function showCreateUserModal() {
    document.getElementById('createUserModal').style.display = 'flex';
}

function closeCreateUserModal() {
    document.getElementById('createUserModal').style.display = 'none';
    document.getElementById('createUserForm').reset();
}

function setupCreateUserForm() {
    const createForm = document.getElementById('createUserForm');
    
    if (createForm) {
        createForm.addEventListener('submit', async function(e) {
            e.preventDefault();
            
            const password = document.getElementById('newPassword').value;
            const passwordConfirm = document.getElementById('newPasswordConfirm').value;
            
            if (password !== passwordConfirm) {
                showMessage('Las contrasenas no coinciden', 'error');
                return;
            }
            
            if (password.length < 12) {
                showMessage('La contrasena debe tener al menos 12 caracteres', 'error');
                return;
            }
            
            const hasUppercase = /[A-Z]/.test(password);
            const hasLowercase = /[a-z]/.test(password);
            const hasNumber = /[0-9]/.test(password);
            const hasSpecialChar = /[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>\/?]/.test(password);
            
            if (!hasUppercase) {
                showMessage('La contrasena debe contener al menos una letra mayuscula', 'error');
                return;
            }
            
            if (!hasLowercase) {
                showMessage('La contrasena debe contener al menos una letra minuscula', 'error');
                return;
            }
            
            if (!hasNumber) {
                showMessage('La contrasena debe contener al menos un numero', 'error');
                return;
            }
            
            if (!hasSpecialChar) {
                showMessage('La contrasena debe contener al menos un caracter especial (!@#$%^&*)', 'error');
                return;
            }
            
            const userData = {
                username: document.getElementById('newUsername').value.trim(),
                email: document.getElementById('newEmail').value.trim(),
                first_name: document.getElementById('newFirstName').value.trim(),
                last_name: document.getElementById('newLastName').value.trim(),
                password: password
            };
            
            try {
                const response = await fetchWithAuth(`${API_BASE_URL}/auth/register`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(userData)
                });
                
                if (!response.ok) {
                    const error = await response.json();
                    
                    let errorMessage = 'Error al crear usuario';
                    
                    if (error.detail) {
                        errorMessage = error.detail;
                    } else if (error.error && error.error.message) {
                        errorMessage = error.error.message;
                    }
                    
                    throw new Error(errorMessage);
                }
                
                const data = await response.json();
                showMessage(`Usuario ${data.username} creado correctamente`, 'success');
                closeCreateUserModal();
                loadUsers(currentUsersPage);
                
            } catch (error) {
                console.error('Error:', error);
                showMessage(error.message, 'error');
            }
        });
    }
}

// ===== GESTION DE VULNERABILIDADES ===== 
async function loadVulnerabilities() {
    try {
        document.getElementById('vulnLoading').style.display = 'block';
        document.getElementById('vulnTable').style.display = 'none';
        
        const res = await fetchWithAuth(`${API_BASE_URL}/stats`);
        
        if (!res.ok) {
            throw new Error('Error al cargar vulnerabilidades');
        }
        
        const data = await res.json();
        renderVulnTable(data.vulnerabilities || []);
        
        document.getElementById('vulnLoading').style.display = 'none';
        document.getElementById('vulnTable').style.display = 'table';
        
    } catch (e) {
        console.error(e);
        showMessage(`Error al cargar vulnerabilidades: ${e.message}`, 'error');
        document.getElementById('vulnLoading').style.display = 'none';
    }
}

function renderVulnTable(vulns) {
    const tbody = document.getElementById('vulnBody');
    tbody.innerHTML = '';
    
    if (!vulns.length) {
        tbody.innerHTML = '<tr><td colspan="9" style="text-align:center; padding:20px;">No hay vulnerabilidades registradas</td></tr>';
        return;
    }
    
    vulns.forEach(v => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${v.vuln_id}</td>
            <td>${v.title}</td>
            <td>${v.device_ip}<br><small>${v.device_subnet}</small></td>
            <td>${v.device_mac}</td>
            <td>${v.cvss_score.toFixed(1)}</td>
            <td>${v.severity}</td>
            <td>${v.vuln_type}</td>
            <td>${new Date(v.detected_at).toLocaleString('es-ES')}</td>
            <td>
                <button class="action-btn btn-delete" onclick="deleteVuln('${v.vuln_id}')">
                    <i class="fas fa-trash"></i>
                </button>
            </td>
        `;
        tbody.appendChild(tr);
    });
}

async function deleteVuln(vulnId) {
    if (!confirm(`Eliminar vulnerabilidad ${vulnId}?`)) return;
    
    try {
        const res = await fetchWithAuth(`${API_BASE_URL}/stats/vulnerabilidades/${vulnId}`, {
            method: 'DELETE'
        });
        
        if (res.ok) {
            showMessage('Vulnerabilidad eliminada', 'success');
            loadVulnerabilities();
        } else {
            throw new Error('Error al eliminar');
        }
    } catch (e) {
        showMessage(`Error: ${e.message}`, 'error');
    }
}

function showCreateVulnModal() {
    document.getElementById('createVulnModal').style.display = 'flex';
    
    const now = new Date();
    const dateTimeLocal = now.toISOString().slice(0, 16);
    document.getElementById('vulnDetectedAt').value = dateTimeLocal;
}

function closeCreateVulnModal() {
    document.getElementById('createVulnModal').style.display = 'none';
    document.getElementById('createVulnForm').reset();
}

function setupCreateVulnForm() {
    const form = document.getElementById('createVulnForm');
    
    if (!form) return;
    
    form.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        const payload = {
            vuln_id: document.getElementById('vulnId').value.trim(),
            title: document.getElementById('vulnTitle').value.trim(),
            device_ip: document.getElementById('vulnIp').value.trim(),
            device_subnet: document.getElementById('vulnSubnet').value.trim(),
            device_mac: document.getElementById('vulnMac').value.trim(),
            cvss_score: parseFloat(document.getElementById('vulnCvss').value),
            severity: document.getElementById('vulnSeverity').value,
            cve_id: document.getElementById('vulnCve').value.trim() || null,
            vuln_type: document.getElementById('vulnType').value.trim(),
            detected_at: new Date(document.getElementById('vulnDetectedAt').value).toISOString()
        };
        
        try {
            const res = await fetchWithAuth(`${API_BASE_URL}/stats/vulnerabilidades`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(payload)
            });
            
            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || 'Error al crear vulnerabilidad');
            }
            
            const data = await res.json();
            showMessage(`Vulnerabilidad ${data.vuln_id} creada correctamente`, 'success');
            closeCreateVulnModal();
            loadVulnerabilities();
            
        } catch (e) {
            console.error('Error:', e);
            showMessage(`Error: ${e.message}`, 'error');
        }
    });
}

// ===== IMPORTAR JSON DE VULNERABILIDADES ===== 

function showImportVulnModal() {
    document.getElementById('importVulnModal').style.display = 'flex';
    clearJsonFile();
}

function closeImportVulnModal() {
    document.getElementById('importVulnModal').style.display = 'none';
    clearJsonFile();
}

function clearJsonFile() {
    document.getElementById('jsonFileInput').value = '';
    document.getElementById('jsonPreview').value = '';
    document.getElementById('jsonValidationResult').style.display = 'none';
    document.getElementById('btnImportJson').style.display = 'none';
    document.getElementById('btnValidateJson').style.display = 'inline-flex';
}

function setupJsonFileInput() {
    const fileInput = document.getElementById('jsonFileInput');
    if (fileInput) {
        fileInput.addEventListener('change', function(e) {
            const file = e.target.files[0];
            if (file) {
                const reader = new FileReader();
                reader.onload = function(event) {
                    document.getElementById('jsonPreview').value = event.target.result;
                    document.getElementById('jsonValidationResult').style.display = 'none';
                    document.getElementById('btnImportJson').style.display = 'none';
                    document.getElementById('btnValidateJson').style.display = 'inline-flex';
                };
                reader.readAsText(file);
            }
        });
    }
}

function validateJsonFile() {
    const jsonContent = document.getElementById('jsonPreview').value.trim();
    const resultDiv = document.getElementById('jsonValidationResult');
    
    if (!jsonContent) {
        resultDiv.innerHTML = `
            <div class="validation-error">
                <i class="fas fa-exclamation-circle"></i>
                <strong>Error:</strong> No se ha seleccionado ningun archivo o el archivo esta vacio
            </div>
        `;
        resultDiv.style.display = 'block';
        return;
    }
    
    let jsonData;
    
    try {
        jsonData = JSON.parse(jsonContent);
    } catch (e) {
        resultDiv.innerHTML = `
            <div class="validation-error">
                <i class="fas fa-times-circle"></i>
                <strong>Error de sintaxis JSON:</strong> ${e.message}
            </div>
        `;
        resultDiv.style.display = 'block';
        return;
    }
    
    if (!Array.isArray(jsonData)) {
        resultDiv.innerHTML = `
            <div class="validation-error">
                <i class="fas fa-times-circle"></i>
                <strong>Error:</strong> El JSON debe ser un array de vulnerabilidades
            </div>
        `;
        resultDiv.style.display = 'block';
        return;
    }
    
    if (jsonData.length === 0) {
        resultDiv.innerHTML = `
            <div class="validation-warning">
                <i class="fas fa-exclamation-triangle"></i>
                <strong>Advertencia:</strong> El array esta vacio, no hay vulnerabilidades para importar
            </div>
        `;
        resultDiv.style.display = 'block';
        return;
    }
    
    if (jsonData.length > 100) {
        resultDiv.innerHTML = `
            <div class="validation-error">
                <i class="fas fa-times-circle"></i>
                <strong>Error:</strong> El archivo contiene ${jsonData.length} vulnerabilidades. Maximo permitido: 100
            </div>
        `;
        resultDiv.style.display = 'block';
        return;
    }
    
    const errors = [];
    const warnings = [];
    
    jsonData.forEach((vuln, index) => {
        const pos = index + 1;
        
        if (!vuln.vuln_id) errors.push(`Vulnerabilidad ${pos}: Falta campo 'vuln_id'`);
        if (!vuln.title) errors.push(`Vulnerabilidad ${pos}: Falta campo 'title'`);
        if (!vuln.device_ip) errors.push(`Vulnerabilidad ${pos}: Falta campo 'device_ip'`);
        if (!vuln.device_subnet) errors.push(`Vulnerabilidad ${pos}: Falta campo 'device_subnet'`);
        if (!vuln.device_mac) errors.push(`Vulnerabilidad ${pos}: Falta campo 'device_mac'`);
        if (vuln.cvss_score === undefined) errors.push(`Vulnerabilidad ${pos}: Falta campo 'cvss_score'`);
        if (!vuln.severity) errors.push(`Vulnerabilidad ${pos}: Falta campo 'severity'`);
        if (!vuln.vuln_type) errors.push(`Vulnerabilidad ${pos}: Falta campo 'vuln_type'`);
        if (!vuln.detected_at) errors.push(`Vulnerabilidad ${pos}: Falta campo 'detected_at'`);
        
        if (vuln.vuln_id && vuln.vuln_id.length < 3) {
            errors.push(`Vulnerabilidad ${pos}: 'vuln_id' debe tener al menos 3 caracteres`);
        }
        
        if (vuln.title && vuln.title.length < 5) {
            errors.push(`Vulnerabilidad ${pos}: 'title' debe tener al menos 5 caracteres`);
        }
        
        if (vuln.device_ip) {
            const ipv4Pattern = /^((25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$/;
            if (!ipv4Pattern.test(vuln.device_ip)) {
                errors.push(`Vulnerabilidad ${pos}: 'device_ip' no es una IP valida (${vuln.device_ip})`);
            }
        }
        
        if (vuln.device_subnet) {
            const cidrPattern = /^((25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\/(3[0-2]|[12]?[0-9])$/;
            if (!cidrPattern.test(vuln.device_subnet)) {
                errors.push(`Vulnerabilidad ${pos}: 'device_subnet' no es un CIDR valido (${vuln.device_subnet})`);
            }
        }
        
        if (vuln.device_mac) {
            const macPattern = /^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$/;
            if (!macPattern.test(vuln.device_mac)) {
                errors.push(`Vulnerabilidad ${pos}: 'device_mac' no es valida (${vuln.device_mac})`);
            }
        }
        
        if (vuln.cvss_score !== undefined) {
            if (typeof vuln.cvss_score !== 'number' || vuln.cvss_score < 0 || vuln.cvss_score > 10) {
                errors.push(`Vulnerabilidad ${pos}: 'cvss_score' debe estar entre 0.0 y 10.0 (${vuln.cvss_score})`);
            }
        }
        
        if (vuln.severity) {
            const validSeverities = ['Critical', 'High', 'Medium', 'Low', 'Info'];
            if (!validSeverities.includes(vuln.severity)) {
                errors.push(`Vulnerabilidad ${pos}: 'severity' invalida (${vuln.severity}). Valores: Critical, High, Medium, Low, Info`);
            }
        }
        
        if (vuln.cve_id) {
            const cvePattern = /^CVE-\d{4}-\d{4,}$/;
            if (!cvePattern.test(vuln.cve_id)) {
                warnings.push(`Vulnerabilidad ${pos}: 'cve_id' no tiene formato valido (${vuln.cve_id})`);
            }
        }
        
        if (vuln.detected_at) {
            const date = new Date(vuln.detected_at);
            if (isNaN(date.getTime())) {
                errors.push(`Vulnerabilidad ${pos}: 'detected_at' no es una fecha valida (${vuln.detected_at})`);
            } else if (date > new Date()) {
                errors.push(`Vulnerabilidad ${pos}: 'detected_at' no puede ser una fecha futura`);
            }
        }
    });
    
    if (errors.length > 0) {
        let errorHtml = `
            <div class="validation-error">
                <div style="font-weight: 600; margin-bottom: 10px;">
                    <i class="fas fa-times-circle"></i>
                    Se encontraron ${errors.length} error(es) de validacion:
                </div>
        `;
        
        errors.slice(0, 10).forEach(error => {
            errorHtml += `<div class="validation-item"><i class="fas fa-exclamation-circle"></i> ${error}</div>`;
        });
        
        if (errors.length > 10) {
            errorHtml += `<div class="validation-item"><i class="fas fa-ellipsis-h"></i> Y ${errors.length - 10} error(es) mas...</div>`;
        }
        
        errorHtml += '</div>';
        resultDiv.innerHTML = errorHtml;
        resultDiv.style.display = 'block';
        return;
    }
    
    let successHtml = `
        <div class="validation-success">
            <div style="font-weight: 600; margin-bottom: 10px;">
                <i class="fas fa-check-circle"></i>
                Validacion exitosa: ${jsonData.length} vulnerabilidad(es) lista(s) para importar
            </div>
    `;
    
    if (warnings.length > 0) {
        successHtml += `<div style="margin-top: 10px; padding-top: 10px; border-top: 1px solid #9ae6b4;">`;
        successHtml += `<div style="color: #744210;"><i class="fas fa-exclamation-triangle"></i> ${warnings.length} advertencia(s):</div>`;
        warnings.slice(0, 5).forEach(warning => {
            successHtml += `<div class="validation-item" style="background: #fefcbf;">${warning}</div>`;
        });
        successHtml += `</div>`;
    }
    
    successHtml += '</div>';
    resultDiv.innerHTML = successHtml;
    resultDiv.style.display = 'block';
    
    document.getElementById('btnValidateJson').style.display = 'none';
    document.getElementById('btnImportJson').style.display = 'inline-flex';
    document.getElementById('btnImportJson').disabled = false;
}

function importJsonFile() {
    showMessage('Funcionalidad de importacion pendiente de implementacion en el backend', 'warning');
}

// ===== UTILIDADES ===== 
function showMessage(text, type) {
    const messageDiv = document.getElementById('message');
    
    let displayText = text;
    if (typeof text === 'object' && text.error && text.error.message) {
        displayText = text.error.message;
    }
    
    messageDiv.textContent = displayText;
    messageDiv.className = `message ${type}`;
    messageDiv.classList.remove('hidden');
    
    setTimeout(() => {
        messageDiv.classList.add('hidden');
    }, 5000);
}
