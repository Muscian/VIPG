# Embedded in the .desktop launcher by package-distribution.py.
set -euo pipefail
title=VisionDeck
command -v kdialog >/dev/null
if ! kdialog --title "$title" --yes-label "Install or update" --no-label "Exit" \
    --yesno '<h2>Install VisionDeck</h2><p>Connect your Steam Deck to the internet so VisionDeck can download its speech models.</p>'; then
    exit 0
fi

data=${XDG_DATA_HOME:-$HOME/.local/share}/visiondeck
mkdir -p "$data"
scratch=$(mktemp -d)
umask 077
log=$(mktemp "$data/install-desktop.XXXXXXXX.log")
progress="Installing VisionDeck. Downloads can take a few minutes."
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
    while kdialog --title "$title" --yes-label "Test voice" --no-label "Done" \
        --yesno '<h2>VisionDeck is installed</h2><p>You can test the voice now. In Gaming Mode, open VisionDeck from Decky to use the screen reader and visual filters.</p><p>The guide explains how to install Decky and the VisionDeck plugin.</p>'; do
        if ! "$cli" speak "VisionDeck is ready. This is the test voice."; then
            kdialog --title "$title" --error "The voice test failed. Reopen the installer to repair the service."
            break
        fi
    done
    if kdialog --title "$title" --yes-label "Open guide" --no-label "Close" \
        --yesno '<h2>Use VisionDeck in a game</h2><p>The guide shows how to open the panel with your controller and enable filters in your first game.</p>'; then
        xdg-open https://github.com/Muscian/VIPG/blob/main/docs/INSTALLATION_STEAM_DECK.md
    fi
else
    close_progress
    kdialog --title "$title" --error "Setup could not finish. Check your internet connection and available disk space, then reopen the installer.\n\nLog: $log"
    exit 1
fi
