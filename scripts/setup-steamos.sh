#!/usr/bin/env bash
set -euo pipefail
[[ $EUID != 0 && $(uname -m) == x86_64 ]] || {
    echo "Run this installer as a user on x86_64 SteamOS." >&2
    exit 1
}
repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
data=${XDG_DATA_HOME:-$HOME/.local/share}/visiondeck
config=${XDG_CONFIG_HOME:-$HOME/.config}
mkdir -p "$data"
exec 9>"$data/install.lock"
flock -x 9
umask 077
revision=${1:-}
owner=desktop
if [[ ${2:-} == --decky ]]; then
    owner=decky
    if [[ -f $data/revision || -x $data/venv/bin/visiondeck ]]; then
        if [[ ! -f $data/runtime-owner || $(cat "$data/runtime-owner") != decky ]]; then
            if [[ ! -f $data/revision || $(cat "$data/revision") != "$revision" ]]; then
                echo "Use the desktop installer to update the installed VisionDeck runtime." >&2
                exit 1
            fi
            owner=desktop
        fi
    fi
fi
service=visiondeck-daemon.service
panel=visiondeck-panel.service
if [[ -n $revision && -f $data/revision && $(cat "$data/revision") == "$revision" ]]; then
    if systemctl --user is-active --quiet "$panel" && timeout 5 "$data/venv/bin/visiondeck" health; then
        exit 0
    fi
fi
scratch=$(mktemp -d "$data/install.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
mkdir -p "$data"/{tools,native,voices} "$config"/{vkBasalt,systemd/user,visiondeck/profiles}
(cd "$repo" && sha256sum --quiet -c scripts/native.sha256)
uv=$data/tools/uv
if [[ ! -x $uv ]]; then
    curl --fail --location --retry 3 --connect-timeout 20 --max-time 180 https://github.com/astral-sh/uv/releases/download/0.9.18/uv-x86_64-unknown-linux-gnu.tar.gz -o "$scratch/uv.tar.gz"
    echo "c2def3db178ade63933fa15ffc96e882c196ce53e06173dcee05b36c5f6f68f5  $scratch/uv.tar.gz" | sha256sum -c -
    tar -xzf "$scratch/uv.tar.gz" -C "$scratch" uv-x86_64-unknown-linux-gnu/uv
    install -m755 "$scratch/uv-x86_64-unknown-linux-gnu/uv" "$uv"
fi
export UV_PYTHON_INSTALL_DIR="$data/python" UV_CACHE_DIR="$data/cache"
echo "Setting up the VisionDeck panel, service, and speech models…"
mkdir -p "$data/environments"
environment=$(mktemp -d "$data/environments/install.XXXXXXXX")
cleanup() {
    rm -rf -- "$scratch"
    if [[ $(readlink "$data/venv" || true) != "$environment" ]]; then
        rm -rf -- "$environment"
    fi
}
trap cleanup EXIT
"$uv" venv --python 3.12 "$environment"
"$uv" pip install --python "$environment/bin/python" "$repo[deck]"
py=$environment/bin/python
"$py" "$repo/scripts/download-models.py" "$data"
cp -R "$repo/shaders" "$data/"
cp -R "$repo/adapters/visual-vkbasalt/native/." "$data/native/"
install -m755 "$repo/adapters/capture-pipewire/native/libvisiondeck_capture.so" "$data/native/"
install -m755 "$repo/scripts/launch" "$data/launch"
install -m755 "$repo/scripts/emudeck.sh" "$data/emudeck"
install -m644 "$repo/LICENSE" "$data/LICENSE"
if [[ -f $repo/docs/install-guide.html ]]; then
    install -m644 "$repo/docs/install-guide.html" "$scratch/install-guide.html"
fi
for unit in "$service" "$panel"; do
    if [[ -e $config/systemd/user/$unit || -L $config/systemd/user/$unit ]]; then
        cp -a -- "$config/systemd/user/$unit" "$scratch/$unit"
    fi
done
"$py" "$repo/scripts/configure.py"
if [[ ! -e $config/vkBasalt/vkBasalt.conf && ! -L $config/vkBasalt/vkBasalt.conf ]]; then
    ln -s visiondeck.conf "$config/vkBasalt/vkBasalt.conf"
fi
# Keep the old interpreter usable until the new service answers.
previous=$(readlink "$data/venv" || true)
if [[ -d $data/venv && ! -L $data/venv ]]; then
    legacy=$(mktemp -d "$data/environments/legacy.XXXXXXXX")
    previous="$legacy/venv"
    mv -- "$data/venv" "$previous"
fi
ln -s "$environment" "$scratch/venv"
# Place the replacement on the same filesystem for atomic activation.
mv -Tf "$scratch/venv" "$data/venv.next"
mv -Tf "$data/venv.next" "$data/venv"
if systemctl --user daemon-reload && systemctl --user enable --now "$service" &&
   systemctl --user restart "$service"; then
    for attempt in {1..15}; do
        if timeout 2 "$data/venv/bin/visiondeck" health 2>"$scratch/health.err" &&
           systemctl --user is-active --quiet "$panel"; then
            if [[ -f $scratch/install-guide.html ]]; then
                mv -Tf "$scratch/install-guide.html" "$data/install-guide.html"
            fi
            printf '%s\n' "$revision" > "$scratch/revision"
            printf '%s\n' "$owner" > "$scratch/runtime-owner"
            mv -Tf "$scratch/runtime-owner" "$data/runtime-owner"
            mv -Tf "$scratch/revision" "$data/revision"
            if [[ $previous == "$data/environments/"* ]]; then
                rm -rf -- "$previous"
            fi
            exit 0
        fi
        sleep 0.4
    done
    cat "$scratch/health.err" >&2
fi
systemctl --user stop "$panel" || true
if [[ -z $previous ]]; then
    systemctl --user disable --now "$service" || true
fi
for unit in "$service" "$panel"; do
    if [[ -e $scratch/$unit || -L $scratch/$unit ]]; then
        mv -Tf "$scratch/$unit" "$config/systemd/user/$unit"
    else
        rm -f -- "$config/systemd/user/$unit"
    fi
done
systemctl --user daemon-reload || true
if [[ -n $previous ]]; then
    ln -s "$previous" "$data/venv.next"
    mv -Tf "$data/venv.next" "$data/venv"
    systemctl --user restart "$service" || true
else
    rm -f -- "$data/venv"
fi
echo "The VisionDeck service or Gaming Mode panel could not start." >&2
exit 1
