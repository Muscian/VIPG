#!/usr/bin/env bash
set -euo pipefail
[[ $EUID != 0 ]] || { echo "Run this script as your SteamOS user." >&2; exit 1; }
data=${XDG_DATA_HOME:-$HOME/.local/share}/visiondeck
config=${XDG_CONFIG_HOME:-$HOME/.config}
plugin=$HOME/homebrew/plugins/VisionDeck
if [[ -d $data ]]; then
    exec 9>"$data/install.lock"
    flock -x 9
fi
service=visiondeck-daemon.service
panel=visiondeck-panel.service
if [[ -f $config/systemd/user/$service || -f $config/systemd/user/$panel ]]; then
    if [[ -f $config/systemd/user/$panel ]]; then
        systemctl --user stop "$panel"
    fi
    if [[ -f $config/systemd/user/$service ]]; then
        systemctl --user disable --now "$service"
    fi
    rm -f -- "$config/systemd/user/$service" "$config/systemd/user/$panel"
    systemctl --user daemon-reload
fi
if [[ -L $config/vkBasalt/vkBasalt.conf && $(readlink "$config/vkBasalt/vkBasalt.conf") == visiondeck.conf ]]; then
    rm "$config/vkBasalt/vkBasalt.conf"
fi
rm -f "$config/vkBasalt"/visiondeck.{conf,bin} "$config/visiondeck/retroarch.cfg"
rm -f "${data%/visiondeck}/vulkan/implicit_layer.d"/visiondeck-{i686,x86_64}.json
compositor_shaders=$HOME/.local/share/gamescope/reshade/Shaders/VisionDeck
if [[ -d $compositor_shaders && ! -L $compositor_shaders ]]; then
    rm -f -- "$compositor_shaders"/{VisionDeckGame.fx,VisionDeck.fxh,VisionDeck_Regional.fxh,VisionDeck_SmartContrastAndEdges.fx,VisionDeck_DynamicZones.fx,VisionDeck_MagnifierPiP.fx}
    rmdir --ignore-fail-on-non-empty "$compositor_shaders"
fi
if [[ -d $plugin && -f $plugin/.visiondeck-managed && ! -L $plugin && -w $HOME/homebrew/plugins ]]; then
    rm -rf -- "$plugin"
elif [[ -d $plugin ]]; then
    echo "Remove the VisionDeck plugin from Decky settings."
fi
if [[ -d $data && ! -L $data ]]; then
    rm -rf -- "$data"/{tools,native,voices,ocr,venv,python,cache,shaders,environments}
    rm -f -- "$data"/{VisionDeck.zip,launch,emudeck,LICENSE,revision,runtime-owner,venv.next,install-guide.html}
    rmdir --ignore-fail-on-non-empty "$data"
fi
echo "VisionDeck was removed. Your profiles are still in $config/visiondeck/profiles."
