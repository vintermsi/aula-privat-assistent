#!/bin/bash
# Aula Privat Assistent - frakobl (Mac)
PY="$HOME/Library/Application Support/AulaPrivatAssistent/.venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "Aula Privat Assistent ser ikke ud til at være installeret."
  read -r -p "Tryk Enter for at lukke. " _
  exit 1
fi
"$PY" -m aula_privat uninstall
read -r -p "Tryk Enter for at lukke. " _
