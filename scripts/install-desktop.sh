# Embedded in the .desktop launcher by package-distribution.py.
set -euo pipefail
title=VisionDeck
repository=Muscian/VIPG
kind=${3:-versioned}
channel=stable
label=Stable
if [[ $kind == snapshot ]]; then
    channel=snapshot
    label=Snapshot
fi

command -v kdialog >/dev/null
data=${XDG_DATA_HOME:-$HOME/.local/share}/visiondeck
cli=$data/venv/bin/visiondeck
action=Install
message="Connect your Steam Deck to the internet so VisionDeck can download its speech models."
if [[ -x $cli ]]; then
    action=Update
    message="Check GitHub for the latest $label build. Your game profiles will be kept."
elif [[ $kind != versioned ]]; then
    message="Install the latest $label build. Keep your Steam Deck connected to the internet during setup."
fi
if ! kdialog --title "$title" --yes-label "$action" --no-label "Exit" \
    --yesno "<h2>$action VisionDeck</h2><p>$message</p>"; then
    exit 0
fi

umask 077
mkdir -p "$data"
exec 8>"$data/desktop-install.lock"
if ! flock -n 8; then
    kdialog --title "$title" --msgbox "VisionDeck is already setting up in another window."
    exit 0
fi

scratch=$(mktemp -d)
downloads=$(xdg-user-dir DOWNLOAD 2>/dev/null || printf '%s/Downloads' "$HOME")
zip_folder="$downloads/VisionDeck"
zip_path="$zip_folder/VisionDeck-Decky.zip"
zip_pending=
zip_ready=
log=$(mktemp "$data/install-desktop.XXXXXXXX.log")
qdbus=$(command -v qdbus6 || command -v qdbus || true)
dialog_service=
dialog_path=
progress="Preparing VisionDeck. Downloads can take a few minutes."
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
cleanup() {
    close_progress
    rm -rf -- "$scratch"
    if [[ -n $zip_pending ]]; then
        rm -f -- "$zip_pending"
    fi
}
trap cleanup EXIT

download() {
    curl --fail --silent --show-error --location --retry 2 --connect-timeout 20 --max-time 180 "$@"
}

matches_revision() {
    printf '%s  %s\n' "$2" "$1" | sha256sum --check --status
}

# Select both files from the same active GitHub build.
latest_assets() {
    if ! command -v jq >/dev/null; then
        echo "jq is required to read GitHub release metadata." >&2
        return 1
    fi
    local status
    status=$(curl --silent --show-error --location --connect-timeout 20 --max-time 30 \
        --header "Cache-Control: no-cache" --output "$scratch/release.json" --write-out '%{http_code}' \
        "https://api.github.com/repos/$repository/releases/tags/$channel") || return 1
    case $status in
        404) return 4 ;;
        200) ;;
        *) echo "GitHub returned HTTP $status for the $label channel." >&2; return 1 ;;
    esac

    jq -er --arg channel "$channel" --arg base "https://github.com/$repository/releases/download/$channel" '
        def asset($name):
            [.assets[]
                | select(.name == $name and .state == "uploaded")
                | select(.browser_download_url == ($base + "/" + $name))
                | select(.digest | type == "string" and test("^sha256:[0-9a-f]{64}$"))
            ] | select(length == 1) | .[0];
        select(.draft == false and .tag_name == $channel and .prerelease == ($channel == "snapshot"))
        | (.body | match("(?m)^Build: \u0060(?<id>[0-9a-f]{12})\u0060$").captures[0].string) as $build
        | asset("VisionDeck-SteamOS-" + $build + ".tar.gz") as $runtime
        | asset("VisionDeck-Decky-" + $build + ".zip") as $zip
        | [$runtime.browser_download_url, ($runtime.digest | sub("^sha256:"; "")),
           $zip.browser_download_url, ($zip.digest | sub("^sha256:"; ""))] | @tsv
    ' "$scratch/release.json"
}

installed_revision() {
    [[ -f $data/revision && $(cat "$data/revision") == "$1" ]] &&
        timeout 5 "$cli" health &&
        { [[ ! -x $data/venv/bin/visiondeck-panel ]] ||
            systemctl --user is-active --quiet visiondeck-panel.service; }
}

apply_runtime() {
    local revision=$1
    matches_revision "$scratch/runtime.tar.gz" "$revision" &&
        tar -xzf "$scratch/runtime.tar.gz" -C "$scratch" &&
        bash "$scratch/scripts/setup-steamos.sh" "$revision"
}

stage_zip() {
    local url=$1 digest=$2
    if [[ -f $zip_path ]] && matches_revision "$zip_path" "$digest"; then
        if [[ -n $zip_pending ]]; then
            rm -f -- "$zip_pending" || return 1
            zip_pending=
        fi
        return 0
    fi
    if [[ -d $zip_path ]]; then
        echo "The Decky ZIP path is a folder: $zip_path" >&2
        return 1
    fi
    if [[ -z $zip_pending ]]; then
        mkdir -p "$zip_folder" || return 1
        zip_pending=$(mktemp "$zip_folder/.VisionDeck-Decky.XXXXXXXX") || return 1
    fi
    download "$url" -o "$zip_pending" && matches_revision "$zip_pending" "$digest"
}

stage_runtime() {
    local url=$1 revision=$2 local_bundle="$downloads/VisionDeck-SteamOS.tar.gz"
    if [[ $action == Install && -f $local_bundle ]] && matches_revision "$local_bundle" "$revision"; then
        cp -- "$local_bundle" "$scratch/runtime.tar.gz"
    else
        download "$url" -o "$scratch/runtime.tar.gz" && matches_revision "$scratch/runtime.tar.gz" "$revision"
    fi
}

install_latest() {
    local assets url revision zip_url zip_digest attempt status
    local status_if_success
    for attempt in 1 2 3; do
        if assets=$(latest_assets); then
            read -r url revision zip_url zip_digest <<< "$assets"
            status_if_success=3
            if ! installed_revision "$revision"; then
                status_if_success=0
                if ! stage_runtime "$url" "$revision"; then
                    echo "Could not download or verify the $label runtime." >&2
                    sleep "$attempt"
                    continue
                fi
            fi
            if stage_zip "$zip_url" "$zip_digest"; then
                if [[ $status_if_success == 0 ]]; then
                    apply_runtime "$revision" || return 1
                fi
                if [[ -n $zip_pending ]]; then
                    mv -Tf "$zip_pending" "$zip_path" || return 1
                    zip_pending=
                fi
                zip_ready=1
                return "$status_if_success"
            fi
            echo "Could not download or verify the $label Decky ZIP." >&2
        else
            status=$?
            if [[ $status == 4 ]]; then
                return 4
            fi
        fi
        sleep "$attempt"
    done
    return 1
}

install() {
    if [[ $action == Install && $kind == versioned ]]; then
        stage_runtime "$1" "$2" && apply_runtime "$2"
    else
        install_latest
    fi
}

offer_guide() {
    local prompt="<h2>$1</h2><p>Open the guide for Gaming Mode controls and troubleshooting.</p>"
    if [[ -n $zip_ready ]]; then
        prompt+="<p>The optional Decky ZIP is ready in <strong>Downloads → VisionDeck</strong>. To install or update the Decky integration, choose this ZIP in Decky’s developer settings.</p>"
        local choice=0
        kdialog --title "$title" --yes-label "Open guide" --no-label "Open ZIP folder" \
            --cancel-label "Close" --yesnocancel "$prompt" || choice=$?
        case $choice in
            0) ;;
            1) xdg-open "$zip_folder"; return ;;
            *) return 0 ;;
        esac
    elif ! kdialog --title "$title" --yes-label "Open guide" --no-label "Close" --yesno "$prompt"; then
        return 0
    fi

    local guide="$data/install-guide.html"
    if [[ -r $guide ]]; then
        xdg-open "$guide"
    else
        xdg-open https://github.com/Muscian/VIPG/blob/main/docs/INSTALLATION_STEAM_DECK.md
    fi
}

if install "$1" "$2" >"$log" 2>&1; then
    flock -u 8
    close_progress
    rm -f -- "$log"
    result="VisionDeck is installed"
    if [[ $action == Update ]]; then
        result="VisionDeck was updated"
    fi
    next_step="Open the guide to use this build in Gaming Mode."
    if [[ -x $data/venv/bin/visiondeck-panel ]]; then
        next_step="Return to Gaming Mode and start a game. Hold L4 + L5 + R4 + R5 to open VisionDeck."
    fi
    while kdialog --title "$title" --yes-label "Test voice" --no-label "Done" \
        --yesno "<h2>$result</h2><p>$next_step</p>"; do
        if ! "$cli" speak "VisionDeck is ready. This is the test voice."; then
            kdialog --title "$title" --error "The voice test failed. Reopen the installer to repair the service."
            break
        fi
    done
    offer_guide "Use VisionDeck in a game"
else
    status=$?
    flock -u 8
    close_progress
    case $status in
        3)
            rm -f -- "$log"
            offer_guide "VisionDeck is already up to date on $label."
            ;;
        4)
            rm -f -- "$log"
            kdialog --title "$title" --msgbox "No $label release is available yet. You can try a published build from GitHub Releases."
            ;;
        *)
            kdialog --title "$title" --error "Setup could not finish. Check your internet connection and available disk space, then retry."$'\n\n'"Log: $log"
            exit 1
            ;;
    esac
fi
