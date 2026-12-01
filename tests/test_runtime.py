import asyncio
import base64
import io
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from aiohttp.test_utils import TestClient, TestServer
from PIL import Image
from visiondeck_core import ProfileStore
from visiondeck_core.models import FullscreenMagnifier
from visiondeck_daemon.runtime import Runtime
from visiondeck_daemon.server import applications


@pytest.fixture
def rt(tmp_path: Path) -> Runtime:
    capture = AsyncMock()
    capture.capture.return_value = Image.new("RGB", (80, 30), "white")
    ocr = Mock()
    ocr.recognize.return_value = "Continue"
    context = Mock()
    context.current.return_value = "steam-22"
    context.hotkey.return_value = False
    return Runtime(ProfileStore(tmp_path), Mock(), capture, ocr, AsyncMock(), context)


async def test_continuous_skips_ocr_manual_repeats(rt: Runtime) -> None:
    assert (await rt.read(False))["status"] == "queued"
    assert (await rt.read(False))["status"] == "unchanged"
    assert rt.ocr.recognize.call_count == 1
    assert (await rt.read(True))["text"] == "Continue"
    assert rt.speech.speak.await_count == 2


async def test_context_switch_discards_inflight_ocr(rt: Runtime) -> None:
    entered, release = asyncio.Event(), asyncio.Event()

    async def slow_capture(region: object) -> Image.Image:
        entered.set()
        await release.wait()
        return Image.new("RGB", (8, 8))

    rt.capture.capture.side_effect = slow_capture
    old = asyncio.create_task(rt.read())
    await entered.wait()
    await rt.select("exe-other")
    release.set()
    assert (await old)["status"] == "superseded"
    rt.speech.speak.assert_not_awaited()


async def test_ipc_and_ws(rt: Runtime) -> None:
    api, _ = applications(rt)
    async with TestClient(TestServer(api)) as c:
        ws = await c.ws_connect("/v1/events")
        assert (await ws.receive_json())["key"] == "global"
        res = await c.put("/v1/context", json={"key": "auto"})
        assert (await res.json())["key"] == "steam-22"
        assert (await ws.receive_json())["type"] == "state"
        res = await c.patch("/v1/profile", json={"key": "global", "patch": {}})
        assert res.status == 409
        res = await c.patch(
            "/v1/profile",
            json={"key": "steam-22", "patch": {"reader": {"interval_ms": 5}}},
        )
        assert res.status == 400
        res = await c.post("/v1/preset", json={"key": "steam-22", "name": "magnifier"})
        assert (await res.json())["profile"]["visual"]["magnifier"]["enabled"]
        res = await c.post("/v1/read", json={"full": True})
        assert (await res.json())["text"] == "Continue"
        assert rt.capture.capture.await_args.args[0].width == 1
        rt.capture.capture.side_effect = RuntimeError("No graphical session")
        assert (await c.post("/v1/read", json={})).status == 503
        assert (await c.post("/v1/speak", json={"text": "Hola"})).status == 200
        assert (await c.post("/v1/cancel", json={})).status == 200
        await ws.close()


async def test_retroarch_local_image_only(rt: Runtime) -> None:
    _, app = applications(rt)
    buf = io.BytesIO()
    Image.new("RGB", (12, 12)).save(buf, format="PNG")
    data = {"image": base64.b64encode(buf.getvalue()).decode()}
    async with TestClient(TestServer(app)) as c:
        assert (await c.get("/v1/state")).status == 404
        assert (await c.post("/retroarch", json={"image": "??"})).status == 400
        assert (
            await c.post(
                "/retroarch", json=data, headers={"Origin": "http://example.test"}
            )
        ).status == 403
        assert (await (await c.post("/retroarch", json=data)).json()) == {
            "text": "Continue"
        }
        rt.capture.capture.assert_not_awaited()


async def test_fullscreen_magnifier_is_temporary_and_owns_its_connection(rt: Runtime) -> None:
    await rt.select("auto")
    await rt.patch(rt.key, {"visual": {"enabled": True, "magnifier": {"enabled": True}}})
    api, _ = applications(rt)
    saved = rt.profiles.get(rt.key)
    async with TestClient(TestServer(api)) as c:
        ws = await c.ws_connect("/v1/magnifier")
        await ws.send_json({"key": rt.key, "zoom": 2, "x": 0.6, "y": 0.4})
        assert await ws.receive_json() == {"zoom": 2}
        rt.visual.apply.assert_called_with(saved.visual, fullscreen=FullscreenMagnifier(
            zoom=2, x=0.6, y=0.4,
        ))
        other = await c.ws_connect("/v1/magnifier")
        await other.send_json({"key": rt.key, "zoom": 3})
        assert "another panel" in (await other.receive_json())["error"]
        await other.close()
        assert rt.fullscreen.zoom == 2
        assert rt.profiles.get(rt.key) == saved
        await ws.send_json({"key": rt.key, "zoom": 1})
        assert await ws.receive_json() == {"zoom": 1}
        assert rt.fullscreen is None
        rt.visual.apply.assert_called_with(saved.visual)
        await ws.send_json({"key": rt.key, "zoom": 2})
        assert await ws.receive_json() == {"zoom": 2}
        await ws.close()
        async with asyncio.timeout(1):
            while rt.fullscreen is not None:
                await asyncio.sleep(0)
        rt.visual.apply.assert_called_with(saved.visual)


async def test_fullscreen_zoom_clears_on_profile_changes(rt: Runtime) -> None:
    await rt.select("auto")
    await rt.patch(rt.key, {"visual": {"enabled": True}})
    token = object()
    view = FullscreenMagnifier(zoom=2)
    await rt.magnify(token, rt.key, view)
    await rt.patch(rt.key, {"visual": {"contrast": 1.4}})
    rt.visual.apply.assert_called_with(rt.profile.visual, fullscreen=view)
    await rt.patch(rt.key, {"visual": {"enabled": False}})
    assert rt.fullscreen is None
    rt.visual.apply.assert_called_with(rt.profile.visual)
    await rt.patch(rt.key, {"visual": {"enabled": True}})
    await rt.magnify(token, rt.key, view)
    await rt.select("steam-100")
    assert rt.fullscreen is None
    rt.visual.apply.assert_called_with(rt.profile.visual)


async def test_panel_narration_uses_english_and_restores_game_reading_on_close(rt: Runtime) -> None:
    await rt.patch(rt.key, {"reader": {"language": "es", "continuous": True, "rate": 1.2}})
    api, _ = applications(rt)
    async with TestClient(TestServer(api)) as client:
        ws = await client.ws_connect("/v1/panel/speech")
        await ws.send_json({"text": "VisionDeck. Read full screen. 4 of 5."})
        assert await ws.receive_json() == {"status": "queued"}
        text, voice, manual = rt.speech.speak.await_args.args
        assert (text, voice.language, voice.rate, manual) == ("VisionDeck. Read full screen. 4 of 5.", "en", 1.2, True)
        assert rt.profile.reader.language == "es"
        assert await rt.read(manual=False) == {"text": "", "status": "panel_open"}
        rt.capture.capture.assert_not_awaited()
        await ws.close()
        async with asyncio.timeout(1):
            while rt.panel_owner is not None:
                await asyncio.sleep(0)
        assert (await rt.read(manual=False))["status"] == "queued"
        assert rt.speech.speak.await_args.args[1].language == "es"


async def test_idle_monitor_never_captures(rt: Runtime) -> None:
    rt.start()
    await asyncio.sleep(0.03)
    await rt.close()
    rt.capture.capture.assert_not_awaited()
