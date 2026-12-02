import os
from pathlib import Path
import subprocess
import sys

import pytest


REPO = Path(__file__).resolve().parents[1]


def executable(path: Path, source: str) -> None:
    path.write_text(source)
    path.chmod(0o755)


@pytest.mark.skipif(os.geteuid() == 0, reason="The SteamOS installer requires a regular user")
def test_setup_installs_updates_and_removes_the_automatic_panel(tmp_path):
    data = tmp_path / "data/visiondeck"
    config = tmp_path / "config"
    services = config / "systemd/user"
    compositor_shaders = tmp_path / ".local/share/gamescope/reshade/Shaders"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (data / "tools").mkdir(parents=True)
    profile = config / "visiondeck/profiles/steam-42.json"
    profile.parent.mkdir(parents=True)
    contents = '{"schema_version":1,"visual":{"enabled":true}}'
    profile.write_text(contents)
    executable(data / "tools/uv", '''#!/usr/bin/env bash
set -eu
if [[ $1 == venv ]]; then
    mkdir -p "$4/bin"
    cat >"$4/bin/python" <<'PYTHON'
#!/usr/bin/env bash
[[ ${1##*/} != download-models.py ]] || exit 0
exec "$VD_SETUP_PYTHON" "$@"
PYTHON
    for command in visiondeck visiondeck-daemon visiondeck-panel; do
        printf '#!/bin/sh\nexit 0\n' >"$4/bin/$command"
    done
    chmod +x "$4/bin/"*
fi
''')
    executable(bin_dir / "systemctl", '''#!/usr/bin/env bash
set -eu
panel="$XDG_CONFIG_HOME/systemd/user/visiondeck-panel.service"
active="$HOME/panel-active"
printf '%s\n' "$*" >>"$HOME/systemctl.log"
case $2 in
    enable|restart)
        if [[ -f $panel ]] && grep -qx 'Wants=visiondeck-panel.service' "${panel%/*}/visiondeck-daemon.service" &&
           [[ -z ${VD_SETUP_PREVIOUS:-} || $(readlink "$XDG_DATA_HOME/visiondeck/venv") == "$VD_SETUP_PREVIOUS" ]]; then
            touch "$active"
        else
            rm -f -- "$active"
        fi
        ;;
    is-active) [[ $4 == visiondeck-panel.service && -f $active ]] ;;
    stop|disable) rm -f -- "$active" ;;
    daemon-reload) ;;
    *) exit 2 ;;
esac
''')
    executable(bin_dir / "sleep", "#!/bin/sh\nexit 0\n")
    env = dict(os.environ, HOME=str(tmp_path), PATH=f"{bin_dir}:{os.environ['PATH']}",
               XDG_DATA_HOME=str(data.parent), XDG_CONFIG_HOME=str(config),
               VD_SETUP_PYTHON=sys.executable)

    def install(revision):
        return subprocess.run(["bash", REPO / "scripts/setup-steamos.sh", revision],
                              env=env, capture_output=True, text=True)

    for revision in ("first", "second"):
        result = install(revision)
        assert result.returncode == 0, result.stderr
        assert (data / "revision").read_text().strip() == revision
        assert (tmp_path / "panel-active").exists()
        unit = (services / "visiondeck-panel.service").read_text()
        assert f'ExecStart="{data}/venv/bin/visiondeck-panel"' in unit
        assert "PartOf=visiondeck-daemon.service" in unit
        assert f'ExecStopPost="{data}/venv/bin/visiondeck-daemon" --clear-compositor' in (
            services / "visiondeck-daemon.service"
        ).read_text()
        assert (compositor_shaders / "VisionDeck/VisionDeckGame.fx").read_bytes() == (
            REPO / "shaders/VisionDeckGame.fx"
        ).read_bytes()
        assert profile.read_text() == contents

    previous = os.readlink(data / "venv")
    env["VD_SETUP_PREVIOUS"] = previous
    result = install("broken")
    assert result.returncode != 0
    assert os.readlink(data / "venv") == previous
    assert (data / "revision").read_text().strip() == "second"
    assert (tmp_path / "panel-active").exists()

    unrelated = compositor_shaders / "Unrelated.fx"
    unrelated.write_text("keep")
    result = subprocess.run(["bash", REPO / "scripts/uninstall-steamos.sh"],
                            env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert not (tmp_path / "panel-active").exists()
    assert not (services / "visiondeck-panel.service").exists()
    assert not (compositor_shaders / "VisionDeck").exists()
    assert unrelated.read_text() == "keep"
    assert profile.read_text() == contents
