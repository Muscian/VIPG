import io
import json
import zipfile
from unittest.mock import AsyncMock, Mock

import pytest
from aiohttp import ClientSession, UnixConnector, web
from PIL import Image, ImageDraw
from scripts import deck_probe
from visiondeck_core import ProfileStore
from visiondeck_daemon.runtime import Runtime
from visiondeck_daemon.server import applications


@pytest.mark.parametrize("render_zoom", [True, False])
async def test_probe_checks_pixels_over_real_daemon_socket(tmp_path, monkeypatch, render_zoom):
    base = Image.new("RGB", (256, 160), "navy")
    ImageDraw.Draw(base).rectangle((64, 40, 192, 120), fill="orange")
    capture = AsyncMock()
    capture.backend = "pipewire"
    runtime = Runtime(ProfileStore(tmp_path / "profiles"), Mock(), capture, Mock(), AsyncMock(), Mock())
    await runtime.select("steam-123")
    runtime.visual_environment = Mock(backend="gamescope", detail="")

    async def grab(region):
        if render_zoom and runtime.fullscreen:
            return base.crop((64, 40, 192, 120)).resize(base.size)
        return base

    capture.capture.side_effect = grab
    monkeypatch.setattr(deck_probe, "data_dir", lambda: tmp_path)
    (tmp_path / "revision").write_text("test")
    api, _ = applications(runtime)
    server = web.AppRunner(api)
    await server.setup()
    path = str(tmp_path / "control.sock")
    evidence = io.BytesIO()
    try:
        await web.UnixSite(server, path).start()
        async with ClientSession(connector=UnixConnector(path=path)) as client:
            code = await deck_probe.verify(client, capture, "test", evidence)
    finally:
        await server.cleanup()
    assert (code == 0) == render_zoom
    assert runtime.fullscreen is None
    with zipfile.ZipFile(evidence) as archive:
        assert json.loads(archive.read("result.json"))["passed"] == render_zoom
        assert set(archive.namelist()) == {"before.png", "zoomed.png", "restored.png", "result.json"}
