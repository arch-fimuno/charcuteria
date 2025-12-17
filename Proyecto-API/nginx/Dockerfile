FROM nginx:alpine

# Copiar configuración
COPY nginx.conf /etc/nginx/nginx.conf

# Copiar certificados
COPY certs/nginx.crt /etc/nginx/certs/nginx.crt
COPY certs/nginx.key /etc/nginx/certs/nginx.key

# Exponer puertos
EXPOSE 80 443

# Iniciar nginx (validará la configuración automáticamente)
CMD ["nginx", "-g", "daemon off;"]
