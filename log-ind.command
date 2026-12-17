#!/bin/bash
# Aula Privat Assistent - log ind (Mac)
PY="$HOME/Library/Application Support/AulaPrivatAssistent/.venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "Aula Privat Assistent er ikke installeret endnu. Start med installer.command."
  read -r -p "Tryk Enter for at lukke. " _
  exit 1
fi
"$PY" -m aula_privat login
read -r -p "Tryk Enter for at lukke. " _
