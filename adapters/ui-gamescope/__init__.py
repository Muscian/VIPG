"""The controller-operated VisionDeck panel for Steam Deck Gaming Mode."""

import argparse
import asyncio
import logging
import signal
import time
from contextlib import suppress

from aiohttp import ClientError, ClientSession, ClientTimeout, UnixConnector, WSMsgType
from visiondeck_core.models import FullscreenMagnifier
from visiondeck_daemon.cli import Client
from visiondeck_daemon.paths import socket_path

from .controls import DeckInput, RearButtons, ZoomControls
from .gamescope import X_ERRORS, GamePointer, Gamescope
from .menu import Menu

log = logging.getLogger("visiondeck-panel")
IPC_ERRORS = (OSError, ClientError, RuntimeError, ValueError, TimeoutError)


class ZoomLink:
    def __init__(self, client: ClientSession) -> None:
        self.client = client
        self.socket = None

    async def apply(self, key: str, view: FullscreenMagnifier) -> None:
        async with asyncio.timeout(0.75):
            if self.socket is None:
                self.socket = await self.client.ws_connect("http://localhost/v1/magnifier")
            await self.socket.send_json({"key": key, **view.model_dump()})
            reply = await self.socket.receive()
            if reply.type != WSMsgType.TEXT:
                raise RuntimeError("The VisionDeck service closed the zoom connection.")
            result = reply.json()
            if "error" in result:
                raise RuntimeError(result["error"])

    async def close(self) -> None:
        socket, self.socket = self.socket, None
        if socket is not None:
            try:
                async with asyncio.timeout(0.25):
                    await socket.close()
            except IPC_ERRORS:
                pass  # The service will also clear the lease on timeout/disconnect.


class PanelSession:
    def __init__(self, gamescope: Gamescope, link: ZoomLink) -> None:
        self.gamescope, self.link = gamescope, link
        self.pointer = GamePointer()
        self.deck = DeckInput()
        self.rear = RearButtons()
        self.zoom = ZoomControls()
        self.client = Client()
        self.menu = Menu()
        self.visible = False
        self.focus = (0, None)
        self.key = "global"
        self.zoom_key = ""
        self.sent_view = FullscreenMagnifier()
        self.sent_at = 0.0
        self.drawn = None
        self.read_task: asyncio.Task | None = None

    async def refresh(self) -> dict:
        async with asyncio.timeout(1):
            state = await self.client.request("GET", "/v1/state")
        if state["auto"] and state["key"] != f"steam-{self.focus[0]}":
            raise RuntimeError("Waiting for the active game profile. Try again in a moment.")
        self.key = state["key"]
        self.menu.profile = state["profile"]
        return state

    def hide(self) -> None:
        self.visible = False
        self.drawn = None
        self.gamescope.hide()

    async def reset_zoom(self) -> None:
        self.pointer.release()
        self.zoom = ZoomControls()
        self.sent_view = self.zoom.view
        await self.link.close()

    async def deactivate(self) -> None:
        await self.reset_zoom()
        self.deck.close()
        self.rear = RearButtons()
        self.hide()
        self.menu = Menu()
        if self.read_task is not None:
            self.read_task.cancel()
            await asyncio.gather(self.read_task, return_exceptions=True)
            self.read_task = None

    async def change_zoom(self, direction: int) -> None:
        previous = self.zoom.view
        view = self.zoom.step(direction)
        if previous == view:
            return
        if view.zoom == 1:
            try:
                await self.publish(view)
            finally:
                await self.reset_zoom()
            return
        try:
            if previous.zoom == 1:
                if not self.gamescope.zoom_available(self.focus[1]):
                    return
                await self.refresh()
                if not self.menu.profile["visual"]["enabled"]:
                    return
                self.pointer.grab(self.focus[1])
                self.zoom_key = self.key
            await self.publish(view)
            self.zoom.view = view
        except (*IPC_ERRORS, *X_ERRORS) as exc:
            await self.reset_zoom()
            self.visible = True
            self.menu.message = str(exc) or "VisionDeck service did not respond."

    async def publish(self, view: FullscreenMagnifier) -> None:
        await self.link.apply(self.zoom_key, view)
        self.sent_at, self.sent_view = time.monotonic(), view

    async def read_game(self, full: bool) -> None:
        try:
            # Let the compositor present the game without the panel before capture.
            await asyncio.sleep(0.15)
            await self.client.request("POST", "/v1/read", {"full": full})
        except IPC_ERRORS as exc:
            self.visible = True
            self.menu.message = str(exc) or "Screen reading failed."

    async def select(self) -> None:
        action = tuple(self.menu.options())[self.menu.index]
        if action == "presets":
            self.menu.show_presets(True)
            return
        await self.refresh()
        if action in ("read", "read_full"):
            if self.read_task is None or self.read_task.done():
                self.hide()
                self.read_task = asyncio.create_task(self.read_game(action == "read_full"))
            return
        data = {"key": self.key}
        async with asyncio.timeout(1):
            if self.menu.presets:
                state = await self.client.request("POST", "/v1/preset", {**data, "name": action})
                self.menu.show_presets(False)
            else:
                field = "enabled" if action == "visual" else "continuous"
                value = not self.menu.profile[action][field]
                state = await self.client.request("PATCH", "/v1/profile", {
                    **data, "patch": {action: {field: value}},
                })
                if action == "visual" and not value:
                    await self.reset_zoom()
        self.menu.profile = state["profile"]

    async def action(self, action: str) -> None:
        if action == "panel":
            if self.visible:
                self.hide()
                return
            self.menu = Menu()
            self.visible = True
            self.menu.zoom_available = self.gamescope.zoom_available(self.focus[1])
            await self.refresh()
        elif self.visible:
            self.menu.message = ""
            if action == "decrease":
                if self.menu.presets:
                    self.menu.show_presets(False)
                else:
                    self.hide()
            elif action == "increase":
                await self.select()
            else:
                self.menu.move(-1 if action == "previous" else 1)
        elif action in ("increase", "decrease"):
            await self.change_zoom(1 if action == "increase" else -1)

    def draw(self) -> None:
        if not self.visible:
            return
        size = self.gamescope.size()
        view = (size, self.key, self.zoom.view.zoom, self.menu.presets, self.menu.zoom_available,
                self.menu.index, self.menu.message, tuple(self.menu.options().values()))
        if view != self.drawn:
            self.gamescope.show(self.menu.render(size, self.key, self.zoom.view.zoom), size)
            self.drawn = view

    async def run(self, stop: asyncio.Event) -> None:
        next_probe = next_draw = last_sample = 0.0
        warned = False
        try:
            self.gamescope.watch_focus()
            initial_focus = True
            while not stop.is_set():
                now = time.monotonic()
                if initial_focus or self.gamescope.focus_changed():
                    initial_focus = False
                    current = self.gamescope.focus()
                    if current != self.focus:
                        await self.deactivate()
                        self.focus = current
                        self.key = f"steam-{current[0]}" if current[0] else "global"
                        next_probe = 0
                if not self.focus[0]:
                    await asyncio.sleep(0.1)
                    continue
                if not self.deck.handles and now >= next_probe:
                    self.deck.open()
                    last_sample, next_probe = now, now + 2
                    if not self.deck.handles and not warned:
                        log.warning("Cannot read the built-in Steam Deck controller.")
                        warned = True
                for sample in self.deck.samples():
                    last_sample = now
                    action = self.rear.update(sample.rear, now)
                    if action:
                        try:
                            await self.action(action)
                        except IPC_ERRORS as exc:
                            self.menu.message = str(exc) or "VisionDeck service did not respond."
                    self.zoom.swipe(sample.touch)
                if not self.deck.handles or now - last_sample > 1:
                    if self.visible or self.zoom.view.zoom > 1 or self.deck.handles:
                        await self.deactivate()
                    if now >= next_probe and not warned:
                        log.warning("The built-in Steam Deck controller stopped sending reports.")
                        warned = True
                if self.zoom.view.zoom > 1:
                    delay = 0.05 if self.sent_view != self.zoom.view else 0.5
                    if now - self.sent_at >= delay:
                        try:
                            await self.publish(self.zoom.view)
                        except IPC_ERRORS as exc:
                            await self.reset_zoom()
                            self.visible = True
                            self.menu.message = str(exc) or "VisionDeck service did not respond."
                if self.visible and (self.drawn is None or now >= next_draw):
                    self.draw()
                    next_draw = now + 0.1
                await asyncio.sleep(0.016 if self.deck.handles else 0.1)
        finally:
            await self.deactivate()


async def monitor(stop: asyncio.Event) -> None:
    async with ClientSession(connector=UnixConnector(path=str(socket_path())),
                             timeout=ClientTimeout(total=1)) as client:
        while not stop.is_set():
            gamescope = Gamescope.connect()
            if gamescope is not None:
                log.info("Connected to Steam Gaming Mode.")
                try:
                    await PanelSession(gamescope, ZoomLink(client)).run(stop)
                except (OSError, RuntimeError, *X_ERRORS) as exc:
                    log.info("Gaming Mode connection ended: %s", exc)
                finally:
                    with suppress(OSError, *X_ERRORS):
                        gamescope.close()
            with suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), 1)


async def run() -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    await monitor(stop)


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
