#!/bin/bash
# Aula Privat Assistent - installation (Mac)
cd "$(dirname "$0")" || exit 1
if ! command -v uv >/dev/null 2>&1 && [ -x "$HOME/.local/bin/uv" ]; then
  export PATH="$HOME/.local/bin:$PATH"
fi
if ! command -v uv >/dev/null 2>&1; then
  echo "Programmet uv mangler. Installer det med denne kommando, og start igen:"
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
  read -r -p "Tryk Enter for at lukke. " _
  exit 1
fi
echo "Starter installationen. Første gang kan der gå et minut, før der sker noget ..."
uv run --quiet --frozen --no-dev aula-privat install --source "$(pwd)"
read -r -p "Tryk Enter for at lukke. " _
