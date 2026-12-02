import argparse
import asyncio
import base64
import fcntl
import io
import logging
import os
import signal
from typing import Annotated, Awaitable, Callable, Literal

from aiohttp import WSMsgType, web
from PIL import Image
from pydantic import Field
from visiondeck_core import ProfileStore, ScreenRegion
from visiondeck_core.models import FullscreenMagnifier, Model, ProfileName, SavedProfileId

from .paths import config_dir, data_dir, socket_path
from .runtime import ContextChanged, Runtime

RUNTIME = web.AppKey("runtime", Runtime)


class Select(Model):
    key: str


class Patch(Select):
    patch: dict
    revision: Annotated[int, Field(ge=0)] | None = None


class Preset(Select):
    name: str


class SaveProfile(Select):
    name: ProfileName | None = None


class SavedProfile(Select):
    id: SavedProfileId


class CarouselMember(SavedProfile):
    included: bool


class Cycle(Select):
    direction: Literal[-1, 1]


class RegionPreview(Select):
    revision: Annotated[int, Field(ge=0)]
    region: ScreenRegion


class Read(Model):
    full: bool = False


class Speak(Model):
    text: str = Field(min_length=1, max_length=4000)


class Magnify(FullscreenMagnifier, Select):
    pass


@web.middleware
async def errors(
    req: web.Request, handler: Callable[[web.Request], Awaitable[web.StreamResponse]]
) -> web.StreamResponse:
    try:
        return await handler(req)
    except ContextChanged as exc:
        return web.json_response({"error": str(exc)}, status=409)
    except (ValueError, TypeError, Image.DecompressionBombError) as exc:
        return web.json_response({"error": str(exc)}, status=400)
    except web.HTTPException as exc:
        return web.json_response({"error": exc.reason}, status=exc.status)
    except Exception as exc:
        rt = req.app.get(RUNTIME)
        if rt is not None:
            rt.last_error = str(exc)
        logging.getLogger("visiondeck").warning(
            "Operation failed: %s", type(exc).__name__
        )
        return web.json_response({"error": str(exc)}, status=503)


def applications(rt: Runtime) -> tuple[web.Application, web.Application]:
    api = web.Application(middlewares=[errors], client_max_size=65536)
    retro = web.Application(middlewares=[errors], client_max_size=16 * 1024 * 1024)
    api[RUNTIME] = retro[RUNTIME] = rt
    peers: set[web.WebSocketResponse] = set()

    async def close_peers(app: web.Application) -> None:
        await asyncio.gather(*(ws.close(code=1001) for ws in tuple(peers)))

    api.on_shutdown.append(close_peers)

    async def command(req: web.Request) -> web.Response:
        name = req.match_info["name"]
        data = await req.json()
        if name == "context" and req.method == "PUT":
            result = await rt.select(Select.model_validate(data).key)
        elif name == "profile" and req.method == "PATCH":
            patch = Patch.model_validate(data)
            result = await rt.patch(patch.key, patch.patch, patch.revision)
        elif name == "preset" and req.method == "POST":
            preset = Preset.model_validate(data)
            result = await rt.preset(preset.key, preset.name)
        elif name == "save-profile":
            save = SaveProfile.model_validate(data)
            result = await rt.save_profile(save.key, save.name)
        elif name == "load-profile":
            load = SavedProfile.model_validate(data)
            result = await rt.load_profile(load.key, load.id)
        elif name == "carousel":
            entry = CarouselMember.model_validate(data)
            result = await rt.edit_carousel(entry.key, entry.id, entry.included)
        elif name == "cycle-profile":
            cycle = Cycle.model_validate(data)
            result = await rt.cycle(cycle.key, cycle.direction)
        elif name == "read" and req.method == "POST":
            result = await rt.read(full=Read.model_validate(data).full)
        elif name == "speak" and req.method == "POST":
            await rt.speak(Speak.model_validate(data).text)
            result = {"status": "queued"}
        elif name == "cancel" and req.method == "POST":
            Model.model_validate(data)
            await rt.cancel()
            result = {"status": "cancelled"}
        else:
            raise web.HTTPNotFound()
        return web.json_response(result)

    async def state(req: web.Request) -> web.Response:
        return web.json_response(rt.state())

    async def health(req: web.Request) -> web.Response:
        return web.json_response(rt.health())

    async def events(req: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=30)
        await ws.prepare(req)
        peers.add(ws)
        queue = rt.bus.subscribe()

        async def send() -> None:
            await ws.send_json({"type": "state", **rt.state()})
            while True:
                await ws.send_json(await queue.get())

        writer = asyncio.create_task(send())
        try:
            async for msg in ws:
                if msg.type == WSMsgType.ERROR:
                    break
        finally:
            writer.cancel()
            await asyncio.gather(writer, return_exceptions=True)
            rt.bus.unsubscribe(queue)
            peers.discard(ws)
        return ws

    async def magnifier(req: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(max_msg_size=4096)
        await ws.prepare(req)
        peers.add(ws)
        try:
            while True:
                # Recover the normal view when a client or its graphical session stalls.
                msg = await ws.receive(timeout=3)
                if msg.type != WSMsgType.TEXT:
                    break
                try:
                    data = Magnify.model_validate_json(msg.data)
                    await rt.magnify(ws, data.key, FullscreenMagnifier(
                        zoom=data.zoom, x=data.x, y=data.y,
                    ))
                except (ContextChanged, ValueError, OSError) as exc:
                    await ws.send_json({"error": str(exc)})
                    break
                await ws.send_json({"zoom": data.zoom})
        except (TimeoutError, ConnectionError):
            pass
        finally:
            peers.discard(ws)
            try:
                await rt.release_magnifier(ws)
            except OSError as exc:
                rt.last_error = str(exc)
            await ws.close()
        return ws

    async def region_preview(req: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(max_msg_size=4096)
        await ws.prepare(req)
        peers.add(ws)
        try:
            while (msg := await ws.receive(timeout=3)).type == WSMsgType.TEXT:
                try:
                    preview = RegionPreview.model_validate_json(msg.data)
                    await rt.select_region(ws, preview.key, preview.revision, preview.region)
                except (ContextChanged, ValueError, OSError) as exc:
                    await ws.send_json({"error": str(exc)})
                    break
                await ws.send_json({"preview": True})
        except (TimeoutError, ConnectionError):
            pass
        finally:
            peers.discard(ws)
            try:
                await rt.release_selection(ws)
            except OSError as exc:
                rt.last_error = str(exc)
            await ws.close()
        return ws

    async def panel_speech(req: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(max_msg_size=16384)
        await ws.prepare(req)
        peers.add(ws)
        try:
            await rt.open_panel(ws)
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    break
                try:
                    text = Speak.model_validate_json(msg.data).text
                    await rt.narrate_panel(ws, text)
                except (ValueError, RuntimeError, OSError) as exc:
                    await ws.send_json({"error": str(exc)})
                else:
                    await ws.send_json({"status": "queued"})
        except ConnectionError:
            pass
        except (ValueError, RuntimeError, OSError) as exc:
            if not ws.closed:
                await ws.send_json({"error": str(exc)})
        finally:
            await rt.close_panel(ws)
            peers.discard(ws)
            await ws.close()
        return ws

    async def retroarch(req: web.Request) -> web.Response:
        if req.headers.get("Origin"):
            raise web.HTTPForbidden()
        data = await req.json()
        if not isinstance(data, dict) or not isinstance(data.get("image"), str):
            raise ValueError("Expected a Base64-encoded image field")
        raw = base64.b64decode(data["image"], validate=True)
        try:
            with Image.open(io.BytesIO(raw), formats=["BMP", "PNG"]) as img:
                if img.width * img.height > 16_777_216:
                    raise ValueError("Image is too large")
                frame = img.convert("RGB")
        except OSError as exc:
            raise ValueError("Invalid PNG or BMP image") from exc
        result = await rt.read(full=True, supplied=frame)
        return web.json_response({"text": result["text"]})

    api.router.add_get("/v1/state", state)
    api.router.add_get("/v1/health", health)
    api.router.add_get("/v1/events", events)
    api.router.add_get("/v1/magnifier", magnifier)
    api.router.add_get("/v1/region-preview", region_preview)
    api.router.add_get("/v1/panel/speech", panel_speech)
    for method, pattern in [
        ("POST", "preset|save-profile|load-profile|carousel|cycle-profile|read|speak|cancel"),
        ("PATCH", "profile"),
        ("PUT", "context"),
    ]:
        api.router.add_route(method, "/v1/{name:" + pattern + "}", command)
    retro.router.add_post("/retroarch", retroarch)
    return api, retro


def compose() -> Runtime:
    from vd_capture import Capture
    from vd_compositor import Compositor, VisualRouter
    from vd_context import SteamContext
    from vd_ocr import RapidOCRAdapter
    from vd_tts import Speech
    from vd_visual import VkBasalt

    data, cfg = data_dir(), config_dir()
    router = VisualRouter(VkBasalt(cfg / "vkBasalt", data / "shaders"), Compositor(socket_path().parent.parent))
    return Runtime(
        ProfileStore(cfg / "visiondeck/profiles"),
        router,
        Capture(data / "native/libvisiondeck_capture.so"),
        RapidOCRAdapter(data / "ocr/latin.onnx"),
        Speech(data / "voices"),
        SteamContext(),
        visual_environment=router,
    )


async def serve() -> None:
    path = socket_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (path.parent / "daemon.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path.unlink(missing_ok=True)
        rt = compose()
        api, retro = applications(rt)
        runners = [web.AppRunner(app, access_log=None) for app in (api, retro)]
        try:
            for runner in runners:
                await runner.setup()
            await web.UnixSite(runners[0], str(path)).start()
            path.chmod(0o600)
            await web.TCPSite(runners[1], "127.0.0.1", 17865).start()
            rt.start()
            done = asyncio.Event()
            for sig in (signal.SIGTERM, signal.SIGINT):
                asyncio.get_running_loop().add_signal_handler(sig, done.set)
            await done.wait()
        finally:
            for runner in reversed(runners):
                await runner.cleanup()
            await rt.close()
            path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="VisionDeck accessibility daemon")
    parser.add_argument("--clear-compositor", action="store_true")
    if parser.parse_args().clear_compositor:
        from vd_compositor import GRAPHICS_ERRORS, clear_stale_effect

        try:
            clear_stale_effect()
        except GRAPHICS_ERRORS as exc:
            logging.getLogger("visiondeck").warning("Could not clear the Gamescope effect: %s", exc)
        return
    os.umask(0o077)
    asyncio.run(serve())
