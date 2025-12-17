#!/bin/bash

docker compose down -v && clear && docker compose build && docker compose up -d

# QUE HACER EN PRIMERA INSTANCIA:
# 1. Acceder a Keycloak en https://localhost:8443 y crear el user adminstrador
# 2. Acceder a Keycloak en https://localhost:8443 y generar el secret del cliente kalimotxo-api
# 2. Modificar los ficheros .env.production en backend

# Utiles comandos para ver logs:
# docker logs kalimotxo_api -f
# docker logs kalimotxo_frontend -f

