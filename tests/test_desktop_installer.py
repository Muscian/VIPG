import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import zipfile

import pytest


INSTALLER = Path(__file__).resolve().parents[1] / "scripts/install-desktop.sh"
REPOSITORY = "https://github.com/Muscian/VIPG"
INSTALL = b"""#!/usr/bin/env bash
set -eu
data="$XDG_DATA_HOME/visiondeck"
mkdir -p "$data/venv/bin"
printf '#!/bin/sh\nexit 0\n' > "$data/venv/bin/visiondeck"
chmod +x "$data/venv/bin/visiondeck"
printf '%s\n' "$1" > "$data/revision"
cp "$(dirname "$0")/../docs/install-guide.html" "$data/install-guide.html"
"""


def executable(path: Path, content: str) -> None:
    path.write_text(content)
    path.chmod(0o755)


@pytest.fixture
def desktop(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    executable(bin_dir / "kdialog", """#!/usr/bin/env bash
printf '%s\n' "$*" >> "$VD_DIALOGS"
case " $* " in
    *' --yes-label Install '*|*' --yes-label Update '*) exit 0 ;;
    *' --yes-label Open guide '*) test "${VD_OPEN_GUIDE:-}" = yes ;;
    *' --yesno '*|*' --progressbar '*) exit 1 ;;
esac
""")
    executable(bin_dir / "curl", """#!/usr/bin/env bash
set -eu
while [[ $# -gt 0 ]]; do
    case "$1" in
        -o|--output) output=$2; shift ;;
        https://*) url=$1 ;;
    esac
    shift
done
printf '%s\n' "$url" >> "$VD_REQUESTS"
case "$url" in
    https://api.github.com/repos/Muscian/VIPG/releases/tags/*)
        cp "$VD_RELEASE" "$output"
        printf '%s' "${VD_RELEASE_STATUS:-200}"
        ;;
    https://github.com/Muscian/VIPG/releases/download/*.zip)
        cp "$VD_DECKY_ZIP" "$output"
        ;;
    https://github.com/Muscian/VIPG/releases/download/*)
        cp "$VD_RUNTIME" "$output"
        ;;
    *) exit 1 ;;
esac
""")
    executable(bin_dir / "xdg-user-dir", '#!/bin/sh\nprintf "%s\\n" "$HOME/Downloads"\n')
    executable(bin_dir / "sleep", "#!/bin/sh\nexit 0\n")
    executable(bin_dir / "xdg-open", '#!/bin/sh\nprintf "%s\\n" "$1" >> "$VD_OPENED"\n')
    env = dict(
        os.environ,
        HOME=str(tmp_path),
        PATH=f"{bin_dir}:{os.environ['PATH']}",
        XDG_DATA_HOME=str(tmp_path / "data"),
        VD_DIALOGS=str(tmp_path / "dialogs"),
        VD_REQUESTS=str(tmp_path / "requests"),
        VD_OPENED=str(tmp_path / "opened"),
        VD_RELEASE=str(tmp_path / "release.json"),
        VD_RUNTIME=str(tmp_path / "runtime.tar.gz"),
        VD_DECKY_ZIP=str(tmp_path / "decky.zip"),
    )

    def launch(channel="snapshot"):
        return subprocess.run(
            ["bash", INSTALLER, f"{REPOSITORY}/unused", "0" * 64, channel],
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )

    return env, launch


def release(env, build, *, channel="snapshot", digest=None, zip_digest=None):
    runtime = Path(env["VD_RUNTIME"])
    with tarfile.open(runtime, "w:gz") as archive:
        source = INSTALL + f"# Build {build}\n".encode()
        entry = tarfile.TarInfo("scripts/setup-steamos.sh")
        entry.size = len(source)
        archive.addfile(entry, io.BytesIO(source))
        guide = b"<html><body>Use VisionDeck in a game</body></html>"
        entry = tarfile.TarInfo("docs/install-guide.html")
        entry.size = len(guide)
        archive.addfile(entry, io.BytesIO(guide))
    sha = hashlib.sha256(runtime.read_bytes()).hexdigest()
    name = f"VisionDeck-SteamOS-{build}.tar.gz"
    url = f"{REPOSITORY}/releases/download/{channel}/{name}"
    plugin = Path(env["VD_DECKY_ZIP"])
    with zipfile.ZipFile(plugin, "w") as archive:
        archive.writestr("VisionDeck/runtime.sha256", sha + "\n")
    plugin_name = f"VisionDeck-Decky-{build}.zip"
    plugin_url = f"{REPOSITORY}/releases/download/{channel}/{plugin_name}"
    plugin_sha = hashlib.sha256(plugin.read_bytes()).hexdigest()
    Path(env["VD_RELEASE"]).write_text(json.dumps({
        "tag_name": channel,
        "draft": False,
        "prerelease": channel == "snapshot",
        "body": f"Release notes\n\nBuild: `{build}`\n",
        "assets": [
            {
                "name": "VisionDeck-SteamOS-bbbbbbbbbbbb.tar.gz",
                "state": "uploaded",
                "browser_download_url": f"{REPOSITORY}/unused-staged-build",
                "digest": f"sha256:{'b' * 64}",
            },
            {
                "name": name,
                "state": "uploaded",
                "browser_download_url": url,
                "digest": f"sha256:{digest or sha}",
            },
            {
                "name": plugin_name,
                "state": "uploaded",
                "browser_download_url": plugin_url,
                "digest": f"sha256:{zip_digest or plugin_sha}",
            },
        ],
    }))
    return sha, url


def test_installs_and_updates_from_the_active_snapshot(desktop, tmp_path):
    env, launch = desktop
    revision = Path(env["XDG_DATA_HOME"]) / "visiondeck/revision"
    first, first_url = release(env, "0123456789ab")
    assert launch().returncode == 0
    assert revision.read_text().strip() == first
    second, second_url = release(env, "0123456789ac")
    assert launch().returncode == 0
    assert revision.read_text().strip() == second
    assert launch().returncode == 0
    dialogs = (tmp_path / "dialogs").read_text()
    assert "--yes-label Install" in dialogs
    assert "--yes-label Update" in dialogs
    assert "already up to date on Snapshot" in dialogs
    requests = (tmp_path / "requests").read_text()
    assert requests.count(first_url) == requests.count(second_url) == 1
    zip_path = tmp_path / "Downloads/VisionDeck/VisionDeck-Decky.zip"
    assert zip_path.read_bytes() == Path(env["VD_DECKY_ZIP"]).read_bytes()
    assert requests.count("VisionDeck-Decky-0123456789ac.zip") == 1
    assert "unused-staged-build" not in requests


def test_failed_update_keeps_the_installed_revision(desktop, tmp_path):
    env, launch = desktop
    revision = Path(env["XDG_DATA_HOME"]) / "visiondeck/revision"
    first, _ = release(env, "0123456789ab")
    assert launch().returncode == 0
    release(env, "0123456789ac", digest="a" * 64)
    assert launch().returncode == 1
    assert revision.read_text().strip() == first
    assert "--error" in (tmp_path / "dialogs").read_text()


def test_update_checks_stable_without_falling_back_to_snapshot(desktop, tmp_path):
    env, launch = desktop
    release(env, "0123456789ab")
    assert launch().returncode == 0
    env["VD_RELEASE_STATUS"] = "404"
    assert launch("stable").returncode == 0
    assert "No Stable release is available yet" in (tmp_path / "dialogs").read_text()
    assert (tmp_path / "requests").read_text().endswith("/releases/tags/stable\n")

    env.pop("VD_RELEASE_STATUS")
    stable, stable_url = release(env, "0123456789ad", channel="stable")
    assert launch("stable").returncode == 0
    assert Path(env["XDG_DATA_HOME"], "visiondeck/revision").read_text().strip() == stable
    requests = (tmp_path / "requests").read_text().splitlines()
    assert requests[-2] == stable_url
    assert requests[-1].endswith("/stable/VisionDeck-Decky-0123456789ad.zip")


def test_opens_the_local_guide_after_installation_and_when_up_to_date(desktop):
    env, launch = desktop
    env["VD_OPEN_GUIDE"] = "yes"
    release(env, "0123456789ab")
    assert launch().returncode == 0
    assert launch().returncode == 0
    guide = Path(env["XDG_DATA_HOME"]) / "visiondeck/install-guide.html"
    assert "Use VisionDeck in a game" in guide.read_text()
    assert Path(env["VD_OPENED"]).read_text().splitlines() == [str(guide), str(guide)]


def test_failed_zip_verification_keeps_the_runtime_and_previous_zip(desktop, tmp_path):
    env, launch = desktop
    first, _ = release(env, "0123456789ab")
    assert launch().returncode == 0
    zip_path = tmp_path / "Downloads/VisionDeck/VisionDeck-Decky.zip"
    previous_zip = zip_path.read_bytes()
    release(env, "0123456789ac", zip_digest="a" * 64)
    assert launch().returncode == 1
    assert Path(env["XDG_DATA_HOME"], "visiondeck/revision").read_text().strip() == first
    assert zip_path.read_bytes() == previous_zip
    assert list(zip_path.parent.iterdir()) == [zip_path]


def test_redownloads_a_missing_zip_without_reinstalling_the_runtime(desktop, tmp_path):
    env, launch = desktop
    _, runtime_url = release(env, "0123456789ab")
    assert launch().returncode == 0
    zip_path = tmp_path / "Downloads/VisionDeck/VisionDeck-Decky.zip"
    zip_path.unlink()
    assert launch().returncode == 0
    assert zip_path.is_file()
    requests = (tmp_path / "requests").read_text()
    assert requests.count(runtime_url) == 1
    assert requests.count("VisionDeck-Decky-0123456789ab.zip") == 2
