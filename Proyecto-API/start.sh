#!/bin/bash

# ===========================================
# Script para iniciar Backend + Frontend
# ===========================================

# Colores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Variables
BACKEND_PORT=8000
FRONTEND_PORT=8001
VENV_PATH=".venv"

# Función para mostrar mensajes
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[✓]${NC} $1"
}

log_error() {
    echo -e "${RED}[✗]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

# Función para limpiar procesos al salir
cleanup() {
    echo ""
    log_warning "Deteniendo servicios..."
    
    # Matar el proceso del backend
    if [ ! -z "$BACKEND_PID" ]; then
        kill $BACKEND_PID 2>/dev/null
        log_success "Backend detenido (PID: $BACKEND_PID)"
    fi
    
    # Matar el proceso del frontend
    if [ ! -z "$FRONTEND_PID" ]; then
        kill $FRONTEND_PID 2>/dev/null
        log_success "Frontend detenido (PID: $FRONTEND_PID)"
    fi
    
    log_success "Servicios detenidos correctamente"
    exit 0
}

# Capturar Ctrl+C para ejecutar cleanup
trap cleanup SIGINT SIGTERM

# Banner
echo -e "${BLUE}"
echo "╔═══════════════════════════════════════╗"
echo "║   Sistema de Monitoreo - Startup    ║"
echo "╚═══════════════════════════════════════╝"
echo -e "${NC}"

# 0. Limpiar puertos si están en uso
log_info "Verificando puertos..."

# Verificar puerto backend
if lsof -ti:$BACKEND_PORT > /dev/null 2>&1; then
    log_warning "Puerto $BACKEND_PORT en uso, liberando..."
    lsof -ti:$BACKEND_PORT | xargs kill -9 2>/dev/null
    sleep 1
    log_success "Puerto $BACKEND_PORT liberado"
fi

# Verificar puerto frontend
if lsof -ti:$FRONTEND_PORT > /dev/null 2>&1; then
    log_warning "Puerto $FRONTEND_PORT en uso, liberando..."
    lsof -ti:$FRONTEND_PORT | xargs kill -9 2>/dev/null
    sleep 1
    log_success "Puerto $FRONTEND_PORT liberado"
fi

# 1. Verificar que existe el entorno virtual
if [ ! -d "$VENV_PATH" ]; then
    log_error "No se encontró el entorno virtual en $VENV_PATH"
    log_info "Creando entorno virtual..."
    python3 -m venv $VENV_PATH
    source $VENV_PATH/bin/activate
    pip install -r requirements.txt
else
    log_success "Entorno virtual encontrado"
fi

# 2. Activar entorno virtual
log_info "Activando entorno virtual..."
source $VENV_PATH/bin/activate
log_success "Entorno virtual activado"

# 3. Verificar que existen las carpetas necesarias
if [ ! -d "app" ]; then
    log_error "No se encontró la carpeta 'app/' del backend"
    exit 1
fi

if [ ! -d "frontend" ]; then
    log_error "No se encontró la carpeta 'frontend/'"
    exit 1
fi

log_success "Estructura de carpetas verificada"

# 4. Iniciar Backend
log_info "Iniciando Backend en puerto $BACKEND_PORT..."
uvicorn app.main:app --reload --port $BACKEND_PORT --host 0.0.0.0 > backend.log 2>&1 &
BACKEND_PID=$!

# Esperar a que el backend esté listo
sleep 3

if ps -p $BACKEND_PID > /dev/null; then
    log_success "Backend iniciado correctamente (PID: $BACKEND_PID)"
    echo -e "         → http://localhost:$BACKEND_PORT"
    echo -e "         → Docs: http://localhost:$BACKEND_PORT/docs"
else
    log_error "Error al iniciar el backend"
    log_info "Revisa el archivo backend.log para más detalles"
    cat backend.log
    exit 1
fi

# 5. Iniciar Frontend
log_info "Iniciando Frontend en puerto $FRONTEND_PORT..."
cd frontend
python3 -m http.server $FRONTEND_PORT > ../frontend.log 2>&1 &
FRONTEND_PID=$!
cd ..

# Esperar a que el frontend esté listo
sleep 2

if ps -p $FRONTEND_PID > /dev/null; then
    log_success "Frontend iniciado correctamente (PID: $FRONTEND_PID)"
    echo -e "         → http://localhost:$FRONTEND_PORT"
else
    log_error "Error al iniciar el frontend"
    log_info "Revisa el archivo frontend.log para más detalles"
    kill $BACKEND_PID 2>/dev/null
    exit 1
fi

# 6. Resumen
echo ""
echo -e "${GREEN}╔═══════════════════════════════════════╗${NC}"
echo -e "${GREEN}║  ✓ Servicios iniciados correctamente  ║${NC}"
echo -e "${GREEN}╚═══════════════════════════════════════╝${NC}"
echo ""
echo -e "${BLUE}📊 URLs disponibles:${NC}"
echo -e "   • Frontend:  ${GREEN}http://localhost:$FRONTEND_PORT${NC}"
echo -e "   • Backend:   ${GREEN}http://localhost:$BACKEND_PORT${NC}"
echo -e "   • API Docs:  ${GREEN}http://localhost:$BACKEND_PORT/docs${NC}"
echo ""
echo -e "${YELLOW}📝 Logs:${NC}"
echo -e "   • Backend:  tail -f backend.log"
echo -e "   • Frontend: tail -f frontend.log"
echo ""
echo -e "${RED}⚠️  Presiona Ctrl+C para detener todos los servicios${NC}"
echo ""

# 7. Mantener el script corriendo
wait
