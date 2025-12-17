FROM python:3.12-slim

# Crear usuario no-root
RUN useradd -m -u 1000 appuser

# Establecer directorio de trabajo
WORKDIR /home/appuser/app

# Instalar dependencias del sistema
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

# Copiar requirements e instalar dependencias de Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código de la aplicación
COPY --chown=appuser:appuser app ./app

# Cambiar a usuario no-root
USER appuser

# Exponer puerto
EXPOSE 8001

# Ejecutar aplicación
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
