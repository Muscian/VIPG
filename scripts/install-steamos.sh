#!/usr/bin/env bash
set -euo pipefail
repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
data=${XDG_DATA_HOME:-$HOME/.local/share}/visiondeck
plugin=$HOME/homebrew/plugins/VisionDeck
bash "$repo/scripts/setup-steamos.sh"
py=$data/venv/bin/python
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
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
cp "$ui"/{main.py,visiondeck_setup.py,package.json,plugin.json} "$stage/"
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
echo "Opciones de lanzamiento de Steam: ENABLE_VKBASALT=1 \"$data/launch\" %command%"
echo "Configurar RetroArch: \"$data/emudeck\""
