import importlib.util
import os
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "adapters/ui-decky/main.py"
BUNDLED = "a" * 64
INSTALLED = "b" * 64


@pytest.mark.parametrize(
    "owner,installed,available,current",
    [
        ("desktop", INSTALLED, False, True),
        (None, INSTALLED, False, True),
        ("decky", INSTALLED, True, False),
        ("desktop", BUNDLED, True, True),
        ("decky", BUNDLED, True, True),
        (None, None, True, False),
    ],
)
async def test_decky_setup_respects_the_runtime_owner(
    monkeypatch, tmp_path, owner, installed, available, current,
):
    spec = importlib.util.spec_from_file_location("visiondeck_decky_test", PANEL)
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    monkeypatch.setattr(bridge, "available_revision", lambda: BUNDLED)
    monkeypatch.setattr(bridge, "user_environment", lambda: {
        "HOME": str(tmp_path),
        "XDG_DATA_HOME": str(tmp_path),
    })
    data = tmp_path / "visiondeck"
    data.mkdir()
    if installed is not None:
        (data / "revision").write_text(installed + "\n")
    if owner is not None:
        (data / "runtime-owner").write_text(owner + "\n")

    status = await bridge.Plugin().setup_status()
    assert status["available"] is available
    assert status["current"] is current


@pytest.mark.skipif(os.geteuid() == 0, reason="SteamOS setup runs as a regular user")
def test_decky_setup_rejects_a_stale_bundle_for_a_desktop_install(tmp_path):
    data = tmp_path / "visiondeck"
    data.mkdir()
    (data / "revision").write_text(INSTALLED + "\n")
    (data / "runtime-owner").write_text("desktop\n")
    result = subprocess.run(
        ["bash", ROOT / "scripts/setup-steamos.sh", BUNDLED, "--decky"],
        env=dict(os.environ, XDG_DATA_HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path / "config")),
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == 1
    assert "Use the desktop installer" in result.stderr
    assert (data / "revision").read_text().strip() == INSTALLED
