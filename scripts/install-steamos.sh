#!/usr/bin/env bash
set -euo pipefail
[[ $EUID != 0 && $(uname -m) == x86_64 ]] || { echo "Ejecuta como usuario de SteamOS x86_64." >&2; exit 1; }
repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
data=${XDG_DATA_HOME:-$HOME/.local/share}/visiondeck
config=${XDG_CONFIG_HOME:-$HOME/.config}
plugin=$HOME/homebrew/plugins/VisionDeck
mkdir -p "$data"
exec 9>"$data/install.lock"
flock -x 9
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
mkdir -p "$data"/{tools,native,voices} "$config"/{vkBasalt,systemd/user,visiondeck/profiles}
(cd "$repo" && sha256sum --quiet -c scripts/native.sha256)
uv=$data/tools/uv
if [[ ! -x $uv ]]; then
    curl --fail --location --retry 3 https://github.com/astral-sh/uv/releases/download/0.9.18/uv-x86_64-unknown-linux-gnu.tar.gz -o "$scratch/uv.tar.gz"
    echo "c2def3db178ade63933fa15ffc96e882c196ce53e06173dcee05b36c5f6f68f5  $scratch/uv.tar.gz" | sha256sum -c -
    tar -xzf "$scratch/uv.tar.gz" -C "$scratch" uv-x86_64-unknown-linux-gnu/uv
    install -m755 "$scratch/uv-x86_64-unknown-linux-gnu/uv" "$uv"
fi
export UV_PYTHON_INSTALL_DIR="$data/python" UV_CACHE_DIR="$data/cache"
if [[ ! -x $data/venv/bin/python ]]; then
    "$uv" venv --python 3.12 "$data/venv"
fi
"$uv" pip install --python "$data/venv/bin/python" "$repo[deck]"
py=$data/venv/bin/python
"$py" "$repo/scripts/download-models.py" "$data"
cp -R "$repo/shaders" "$data/"
cp -R "$repo/adapters/visual-vkbasalt/native/." "$data/native/"
install -m755 "$repo/adapters/capture-pipewire/native/libvisiondeck_capture.so" "$data/native/"
install -m755 "$repo/scripts/launch" "$data/launch"
install -m755 "$repo/scripts/emudeck.sh" "$data/emudeck"
install -m644 "$repo/LICENSE" "$data/LICENSE"
"$py" "$repo/scripts/configure.py"
if [[ ! -e $config/vkBasalt/vkBasalt.conf && ! -L $config/vkBasalt/vkBasalt.conf ]]; then
    ln -s visiondeck.conf "$config/vkBasalt/vkBasalt.conf"
fi
# Package the prebuilt frontend even when Decky requires its own ZIP installer.
ui=$repo/adapters/ui-decky
if command -v npm >/dev/null; then
    mkdir -p "$scratch/ui"
    cp -R "$ui"/{src,package.json,package-lock.json,plugin.json,rollup.config.js,tsconfig.json} "$scratch/ui/"
    (cd "$scratch/ui" && npm ci --no-audit --no-fund && npm run build)
    bundle=$scratch/ui/dist
else
    bundle=$ui/dist
fi
stage=$scratch/VisionDeck
mkdir -p "$stage/dist"
cp "$ui"/{main.py,package.json,plugin.json} "$stage/"
cp "$ui/DECKY-API-LICENSE" "$repo/LICENSE" "$stage/"
cp "$bundle"/index.js* "$stage/dist/"
touch "$stage/.visiondeck-managed"
(cd "$scratch" && "$py" -m zipfile -c "$data/VisionDeck.zip" VisionDeck)
if [[ -d $HOME/homebrew/plugins && -w $HOME/homebrew/plugins && ( ! -e $plugin || -f $plugin/.visiondeck-managed ) && ! -L $plugin ]]; then
    mkdir -p "$plugin"
    cp -R "$stage/." "$plugin/"
else
    echo "Decky: instala el ZIP $data/VisionDeck.zip desde sus ajustes de desarrollador cuando Decky esté disponible."
fi
systemctl --user daemon-reload
systemctl --user enable visiondeck-daemon.service
systemctl --user restart visiondeck-daemon.service
for attempt in {1..20}; do
    if "$data/venv/bin/visiondeck" health 2>"$scratch/health.err"; then break; fi
    if [[ $attempt == 20 ]]; then cat "$scratch/health.err" >&2; exit 1; fi
    sleep 0.25
done
echo "Opciones de lanzamiento de Steam: ENABLE_VKBASALT=1 \"$data/launch\" %command%"
echo "Configurar RetroArch: \"$data/emudeck\""
