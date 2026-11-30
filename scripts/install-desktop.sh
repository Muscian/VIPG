# Embedded in the .desktop launcher by package-distribution.py.
set -euo pipefail
title=VisionDeck
command -v kdialog >/dev/null
if ! kdialog --title "$title" --yes-label "Instalar o actualizar" --no-label "Salir" \
    --yesno '<h2>Instalar VisionDeck</h2><p>Conectá la Steam Deck a internet. La descarga incluye las voces para leer la pantalla.</p>'; then
    exit 0
fi

data=${XDG_DATA_HOME:-$HOME/.local/share}/visiondeck
mkdir -p "$data"
scratch=$(mktemp -d)
umask 077
log=$(mktemp "$data/install-desktop.XXXXXXXX.log")
progress="Instalando VisionDeck. La descarga puede tardar unos minutos."
qdbus=$(command -v qdbus6 || command -v qdbus || true)
dialog_service=
dialog_path=
if [[ -n $qdbus ]] && reference=$(kdialog --title "$title" --progressbar "$progress" 0); then
    read -r dialog_service dialog_path <<< "$reference"
else
    kdialog --title "$title" --passivepopup "$progress" 15 || true
fi

close_progress() {
    if [[ -n $dialog_service && -n $dialog_path ]]; then
        "$qdbus" "$dialog_service" "$dialog_path" org.kde.kdialog.ProgressDialog.close || true
        dialog_service=
    fi
}
trap 'close_progress; rm -rf -- "$scratch"' EXIT
matches_revision() {
    printf '%s  %s\n' "$2" "$1" | sha256sum --check --status
}

fetch_runtime() {
    downloads=$(xdg-user-dir DOWNLOAD 2>/dev/null || printf '%s/Downloads' "$HOME")
    local_bundle="$downloads/VisionDeck-SteamOS.tar.gz"
    if [[ -f $local_bundle ]] && matches_revision "$local_bundle" "$2"; then
        cp -- "$local_bundle" "$scratch/runtime.tar.gz"
    else
        curl --fail --silent --show-error --location --retry 3 --connect-timeout 20 \
            --max-time 180 "$1" -o "$scratch/runtime.tar.gz"
    fi
}

if (
    fetch_runtime "$1" "$2" &&
    matches_revision "$scratch/runtime.tar.gz" "$2" &&
    tar -xzf "$scratch/runtime.tar.gz" -C "$scratch" &&
    bash "$scratch/scripts/setup-steamos.sh" "$2"
) >"$log" 2>&1; then
    close_progress
    rm -f -- "$log"
    cli=$data/venv/bin/visiondeck
    while kdialog --title "$title" --yes-label "Probar voz" --no-label "Terminar" \
        --yesno '<h2>VisionDeck quedó instalado</h2><p>Podés probar la voz ahora. En modo Juego, abrí VisionDeck desde Decky para usar el lector y los filtros.</p><p>Si te falta Decky o el complemento, consultá la guía.</p>'; do
        if ! "$cli" speak "VisionDeck está listo. Estás escuchando la voz de prueba."; then
            kdialog --title "$title" --error "No se pudo reproducir la prueba. Volvé a abrir el instalador para reparar el servicio."
            break
        fi
    done
    if kdialog --title "$title" --yes-label "Abrir guía" --no-label "Cerrar" \
        --yesno '<h2>Usar VisionDeck en un juego</h2><p>La guía explica cómo abrir el menú con el mando y activar los filtros en tu primer juego.</p>'; then
        xdg-open https://github.com/Muscian/VIPG/blob/main/docs/INSTALLATION_STEAM_DECK.md
    fi
else
    close_progress
    kdialog --title "$title" --error "La instalación quedó incompleta. Revisá la conexión y el espacio disponible, y volvé a abrir el instalador.\n\nRegistro: $log"
    exit 1
fi
