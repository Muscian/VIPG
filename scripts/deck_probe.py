"""Read a live VisionDeck session over its user socket. Invoked by deck-test."""
import asyncio
import io
import json
import sys
import zipfile

from aiohttp import ClientSession, ClientTimeout, UnixConnector
from PIL import Image, ImageChops, ImageStat
from vd_capture import Capture
from visiondeck_core import ScreenRegion
from visiondeck_daemon.paths import data_dir, socket_path


def zoom_metrics(before, zoomed, restored):
    if before.size != zoomed.size or before.size != restored.size:
        raise ValueError("Capture resolution changed during the test")
    size = (128, 80)
    w, h = before.size
    expected = before.crop((w // 4, h // 4, 3 * w // 4, 3 * h // 4))

    def distance(a, b):
        delta = ImageChops.difference(a.resize(size), b.resize(size))
        return sum(ImageStat.Stat(delta).mean) / 3

    return {
        "scene_contrast": distance(before, expected),
        "zoom_error": distance(zoomed, expected),
        "restore_error": distance(restored, before),
    }


async def frame(capture):
    image = await capture.capture(ScreenRegion())
    if capture.backend != "pipewire":
        raise RuntimeError(f"Gamescope capture required: {capture.pipewire_error}")
    return image


def png(image):
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


async def verify(client, capture, revision, output):
    report = {"expected_revision": revision, "passed": False}
    with zipfile.ZipFile(output, "w") as evidence:
        try:
            report["installed_revision"] = (data_dir() / "revision").read_text().strip()
            if report["installed_revision"] != revision:
                raise ValueError("Deploy this commit before verification")
            state = await get(client, "state")
            key = state["key"]
            report.update(key=key, visual_backend=state["visual_backend"])
            if not key.startswith("steam-") or state["visual_backend"] not in {"gamescope", "vkbasalt"}:
                raise ValueError("Focus a game with an active VisionDeck renderer")
            before = await frame(capture)
            evidence.writestr("before.png", png(before))
            async with client.ws_connect("http://localhost/v1/magnifier") as ws:
                async def zoom(level):
                    await ws.send_json({"key": key, "zoom": level, "x": 0.5, "y": 0.5})
                    reply = await ws.receive_json(timeout=5)
                    if reply.get("zoom") != level:
                        raise ValueError(f"Magnifier rejected command: {reply}")

                await zoom(2)
                await asyncio.sleep(0.4)
                zoomed = await frame(capture)
                await zoom(1)
            evidence.writestr("zoomed.png", png(zoomed))
            await asyncio.sleep(0.4)
            restored = await frame(capture)
            evidence.writestr("restored.png", png(restored))
            final = await get(client, "state")
            if any(final[k] != state[k] for k in ("key", "visual_revision", "visual_backend")):
                raise ValueError("Game, profile or renderer changed during capture")
            if (data_dir() / "revision").read_text().strip() != revision:
                raise ValueError("Installed revision changed during capture")
            scores = zoom_metrics(before, zoomed, restored)
            report.update(scores)
            # RGB intensity units (0..255). Require a distinctive, stationary scene.
            if (scores["scene_contrast"] < 8 or
                    scores["zoom_error"] > scores["scene_contrast"] * 0.45 or
                    scores["restore_error"] > 4):
                raise ValueError("Frames do not show centered 2x zoom and restoration on a static scene")
            report["passed"] = True
        except Exception as exc:
            report["error"] = str(exc) or type(exc).__name__
        evidence.writestr("result.json", json.dumps(report, indent=2))
    print(json.dumps(report), file=sys.stderr)
    return 0 if report["passed"] else 1


async def get(client, route):
    async with client.get("http://localhost/v1/" + route) as response:
        return await response.json()


async def main(action, revision):
    capture = Capture(data_dir() / "native/libvisiondeck_capture.so")
    async with ClientSession(connector=UnixConnector(path=str(socket_path())),
                             timeout=ClientTimeout(total=10), raise_for_status=True) as client:
        try:
            if action == "status":
                print(json.dumps({key: await get(client, key) for key in ("state", "health")}, indent=2))
            elif action == "events":
                async with client.ws_connect("http://localhost/v1/events") as ws:
                    async for msg in ws:
                        print(json.dumps(msg.json()), flush=True)
            elif action == "frame":
                sys.stdout.buffer.write(png(await frame(capture)))
            elif action == "verify-zoom":
                return await verify(client, capture, revision, sys.stdout.buffer)
            else:
                raise ValueError(action)
        finally:
            await capture.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(*sys.argv[1:])))
