"""Set up the per-user service from the runtime shipped with the plugin."""

import hashlib
import os
import pwd
import subprocess
import tempfile
from functools import cache
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent
PAYLOAD = PLUGIN / "runtime.tar.gz"


@cache
def user_environment() -> dict[str, str]:
    uid = os.getuid()
    if uid == 0:
        raise RuntimeError("Run VisionDeck with your SteamOS user account.")
    home = pwd.getpwuid(uid).pw_dir
    runtime = f"/run/user/{uid}"
    env = {
        "HOME": home,
        "PATH": "/usr/bin:/bin",
        "XDG_RUNTIME_DIR": runtime,
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path={runtime}/bus",
    }
    session = subprocess.run(
        ["/usr/bin/systemctl", "--user", "show-environment"],
        env=env,
        capture_output=True,
        text=True,
        timeout=5,
    )
    for line in session.stdout.splitlines():
        key, _, value = line.partition("=")
        if key in ("XDG_DATA_HOME", "XDG_CONFIG_HOME") and Path(value).is_absolute():
            env[key] = value
    return env


def data_directory(env: dict[str, str]) -> Path:
    return Path(env.get("XDG_DATA_HOME", Path(env["HOME"]) / ".local/share")) / "visiondeck"


def available_revision() -> str:
    return (PLUGIN / "runtime.sha256").read_text().strip() if PAYLOAD.is_file() else ""


def install() -> None:
    revision = available_revision()
    if not revision:
        raise RuntimeError("The plugin package is missing the VisionDeck installer.")
    env = user_environment()
    data = data_directory(env)
    data.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        # Keep a copy in case Decky changes the plugin directory during setup.
        archive = Path(scratch) / PAYLOAD.name
        archive.write_bytes(PAYLOAD.read_bytes())
        with archive.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != revision:
                raise RuntimeError("The VisionDeck package failed its integrity check.")
        subprocess.run(["/usr/bin/tar", "-xzf", archive, "-C", scratch], env=env, check=True)
        with tempfile.NamedTemporaryFile(
            prefix="install-decky.", suffix=".log", dir=data, delete=False
        ) as log:
            result = subprocess.run(
                [
                    "/usr/bin/bash",
                    Path(scratch) / "scripts/setup-steamos.sh",
                    revision,
                    "--decky",
                ],
                env=env, stdout=log, stderr=subprocess.STDOUT,
            )
        if result.returncode:
            raise RuntimeError(f"Check your internet connection and available disk space. Log: {log.name}")
        Path(log.name).unlink()
