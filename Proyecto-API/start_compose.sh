#!/bin/bash

docker compose down && clear && docker compose build && docker compose up -d

# Utiles comandos para ver logs:
# docker logs kalimotxo_api -f
# docker logs kalimotxo_frontend -f

