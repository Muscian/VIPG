#!/usr/bin/env bash
set -euo pipefail
data=${XDG_DATA_HOME:-$HOME/.local/share}/visiondeck
config=${XDG_CONFIG_HOME:-$HOME/.config}/visiondeck
mkdir -p "$config"
"$data/venv/bin/python" - "$data" "$config" <<'PY'
from pathlib import Path
import sys
from vd_retroarch import settings
from visiondeck_core.state import atomic_write
data, config = map(Path, sys.argv[1:])
out = config / "retroarch.cfg"
atomic_write(out, settings(data / "shaders/retroarch/visiondeck.slangp").encode())
print(f'Created an additional configuration file at {out}')
print(f'RetroArch nativo: retroarch --appendconfig "{out}"')
print(f'RetroArch Flatpak: flatpak run --filesystem="{config}:ro" --filesystem="{data}/shaders:ro" org.libretro.RetroArch --appendconfig "{out}"')
PY
