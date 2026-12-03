#!/bin/bash
# Spiegelt das Projekt nach ~/aurora (WSL) und startet den Stack. Nur lokal, nur 127.0.0.1.
set -e
mkdir -p ~/aurora
rsync -a --delete --exclude .venv --exclude .git --exclude __pycache__ --exclude logs --exclude backups --exclude '.admin-passwort.txt' /mnt/c/Users/PC/Projekte/aurora/ ~/aurora/
chmod 600 ~/aurora/.env
cd ~/aurora/infrastructure/docker
sudo docker compose --env-file ../../.env up -d --build 2>&1 | tail -15
sleep 25
sudo docker compose --env-file ../../.env ps
