#!/bin/sh
# Aula Privat Assistent - installation med én linje (Mac)
#
# Åbn Terminal, og indsæt:
#   curl -LsSf https://raw.githubusercontent.com/vintermsi/aula-privat-assistent/main/install.sh | sh
#
# Scriptet:
#   1. installerer programmet "uv" fra astral.sh, hvis du ikke har det
#      (uv henter Python og de rigtige pakker)
#   2. henter Aula Privat Assistent fra GitHub til en midlertidig mappe
#   3. starter installationen, som åbner en guide i din browser
#   4. sletter den midlertidige mappe igen

set -eu

REPO="${AULA_PRIVAT_REPO:-vintermsi/aula-privat-assistent}"
BRANCH="${AULA_PRIVAT_BRANCH:-main}"
ARCHIVE="${AULA_PRIVAT_ARCHIVE:-https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz}"

find_uv() {
    if command -v uv >/dev/null 2>&1; then command -v uv; return; fi
    for candidate in "$HOME/.local/bin/uv" "$HOME/.cargo/bin/uv"; do
        if [ -x "$candidate" ]; then echo "$candidate"; return; fi
    done
}

echo ""
echo "  Aula Privat Assistent"
echo "  Gør klar til installationen ..."
echo ""

UV="$(find_uv || true)"
if [ -z "$UV" ]; then
    echo "  Installerer hjælpeprogrammet uv (fra astral.sh) ..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    UV="$(find_uv || true)"
    if [ -z "$UV" ]; then
        echo ""
        echo "  Det lykkedes ikke at installere uv. Luk Terminal, åbn den igen, og prøv igen."
        exit 1
    fi
    echo "  [OK] uv er installeret"
fi

# En meget gammel uv kan ikke læse pakkelisten. Prøv at opdatere den.
uv_too_old() {
    minor="$("$UV" --version 2>/dev/null | sed -n 's/^uv 0\.\([0-9]*\)\..*/\1/p')"
    [ -n "$minor" ] && [ "$minor" -lt 9 ]
}
if uv_too_old; then
    echo "  Opdaterer uv ..."
    "$UV" self update >/dev/null 2>&1 || true
    if uv_too_old; then
        echo "  Din version af uv er for gammel. Skriv dette, og prøv så igen:"
        echo "    uv self update"
        exit 1
    fi
fi

TMP="$(mktemp -d)"
trap 'cd /; rm -rf "$TMP"' EXIT INT TERM

echo "  Henter Aula Privat Assistent ..."
curl -LsSf "$ARCHIVE" | tar -xz -C "$TMP"
SRC="$(find "$TMP" -mindepth 1 -maxdepth 1 -type d | head -n 1)"
if [ -z "$SRC" ]; then
    echo "  Den hentede fil var tom. Prøv igen."
    exit 1
fi
echo "  [OK] Hentet"
echo "  Starter installationen. Første gang kan der gå et minut, før der sker noget ..."

# Når scriptet køres med "curl ... | sh", er tastaturet ikke koblet til, så det
# kobles til igen her, så installationen kan stille spørgsmål.
# shellcheck disable=SC2086
if (exec </dev/tty) 2>/dev/null; then
    "$UV" run --quiet --directory "$SRC" --frozen --no-dev aula-privat install --source "$SRC" ${AULA_PRIVAT_INSTALL_ARGS:-} </dev/tty
else
    "$UV" run --quiet --directory "$SRC" --frozen --no-dev aula-privat install --source "$SRC" ${AULA_PRIVAT_INSTALL_ARGS:-}
fi
