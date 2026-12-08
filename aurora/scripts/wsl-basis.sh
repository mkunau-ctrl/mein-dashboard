#!/bin/bash
# Phase 1a: Nutzer, systemd (als root in WSL ausfuehren)
set -e
id aurora >/dev/null 2>&1 || { useradd -m -s /bin/bash -G sudo aurora; echo "aurora ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/aurora; chmod 440 /etc/sudoers.d/aurora; echo "Nutzer aurora angelegt"; }
printf "[boot]\nsystemd=true\n[user]\ndefault=aurora\n" > /etc/wsl.conf
cat /etc/wsl.conf
lsb_release -d
