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

from .controls import DeckInput, GamepadGrab, MenuButtons, RearButtons, ZoomControls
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


class PanelSpeech:
    def __init__(self, client: ClientSession) -> None:
        self.client = client
        self.socket = None
        self.task: asyncio.Task | None = None
        self.pending = ""

    def announce(self, text: str) -> None:
        self.pending = text
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._send())

    async def _send(self) -> None:
        while self.pending:
            text, self.pending = self.pending, ""
            try:
                async with asyncio.timeout(0.8):
                    if self.socket is None:
                        self.socket = await self.client.ws_connect("http://localhost/v1/panel/speech")
                    await self.socket.send_json({"text": text})
                    reply = await self.socket.receive()
                    if reply.type != WSMsgType.TEXT:
                        raise RuntimeError("The VisionDeck service closed the panel speech connection.")
                    result = reply.json()
                    if "error" in result:
                        log.warning("Panel speech unavailable: %s", result["error"])
            except IPC_ERRORS as exc:
                log.warning("Panel speech unavailable: %s", exc)
                await self._close_socket()

    async def _close_socket(self) -> None:
        socket, self.socket = self.socket, None
        if socket is not None:
            with suppress(*IPC_ERRORS):
                async with asyncio.timeout(0.25):
                    await socket.close()

    async def close(self) -> None:
        self.pending = ""
        if self.task is not None:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
            self.task = None
        await self._close_socket()


class PanelSession:
    def __init__(self, gamescope: Gamescope, link: ZoomLink, narration: PanelSpeech) -> None:
        self.gamescope, self.link, self.narration = gamescope, link, narration
        self.pointer = GamePointer()
        self.gamepads = GamepadGrab()
        self.deck = DeckInput()
        self.rear = RearButtons()
        self.buttons = MenuButtons()
        self.close_after_grips = False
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

    def announce(self, *, overview: bool = False) -> None:
        self.narration.announce(self.menu.narration(self.key, self.zoom.view.zoom, overview))

    async def show(self, message: str = "") -> None:
        self.menu = Menu()
        self.menu.zoom_available = self.gamescope.zoom_available(self.focus[1])
        self.menu.message = message
        self.buttons = MenuButtons()
        try:
            await self.refresh()
        except IPC_ERRORS as exc:
            self.menu.message = str(exc) or "VisionDeck service did not respond."
        self.gamepads.refresh()
        self.visible = True
        self.announce(overview=True)

    async def hide(self) -> None:
        self.visible = False
        self.drawn = None
        self.close_after_grips = False
        try:
            self.gamescope.hide()
        finally:
            self.gamepads.release()
            await self.narration.close()

    async def reset_zoom(self) -> None:
        self.pointer.release()
        self.zoom = ZoomControls()
        self.sent_view = self.zoom.view
        await self.link.close()

    async def deactivate(self) -> None:
        if self.read_task is not None:
            self.read_task.cancel()
            await asyncio.gather(self.read_task, return_exceptions=True)
            self.read_task = None
        try:
            await self.hide()
        finally:
            self.deck.close()
            self.rear = RearButtons()
            await self.reset_zoom()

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
            await self.show(str(exc) or "VisionDeck service did not respond.")

    async def publish(self, view: FullscreenMagnifier) -> None:
        await self.link.apply(self.zoom_key, view)
        self.sent_at, self.sent_view = time.monotonic(), view

    async def read_game(self, full: bool) -> None:
        try:
            # Let the compositor present the game without the panel before capture.
            await asyncio.sleep(0.15)
            await self.client.request("POST", "/v1/read", {"full": full})
        except IPC_ERRORS as exc:
            await self.show(str(exc) or "Screen reading failed.")

    async def select(self) -> None:
        action = tuple(self.menu.options())[self.menu.index]
        if action == "presets":
            self.menu.show_presets(True)
            return
        await self.refresh()
        if action in ("read", "read_full"):
            if self.read_task is None or self.read_task.done():
                await self.hide()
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
                await self.hide()
            else:
                await self.show()
        elif action == "close":
            await self.hide()
        elif self.visible:
            if action == "repeat":
                self.announce(overview=True)
                return
            self.menu.message = ""
            presets = self.menu.presets
            if action in ("decrease", "back"):
                if self.menu.presets:
                    self.menu.show_presets(False)
                else:
                    await self.hide()
            elif action in ("increase", "select"):
                await self.select()
            else:
                self.menu.move(-1 if action == "previous" else 1)
            if self.visible:
                self.announce(overview=presets != self.menu.presets)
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
        next_probe = next_draw = next_grab_scan = last_sample = 0.0
        warned = False
        try:
            self.gamescope.watch_focus()
            initial_focus = True
            while not stop.is_set():
                now = time.monotonic()
                if initial_focus or self.gamescope.focus_changed():
                    initial_focus = False
                    current = self.gamescope.focus()
                    if current[0] != self.focus[0]:
                        await self.deactivate()
                        self.key = f"steam-{current[0]}" if current[0] else "global"
                        next_probe = 0
                    elif current[1] != self.focus[1] and self.zoom.view.zoom > 1:
                        await self.reset_zoom()
                    self.focus = current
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
                    if self.visible:
                        if action == "panel":
                            self.close_after_grips = True
                            action = None
                        if self.close_after_grips and not sample.rear:
                            action = "close"
                        else:
                            action = self.buttons.update(sample, now) or action
                    if action:
                        try:
                            await self.action(action)
                        except IPC_ERRORS as exc:
                            self.menu.message = str(exc) or "VisionDeck service did not respond."
                            if self.visible:
                                self.announce()
                    self.zoom.swipe(None if self.visible else sample.touch)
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
                            await self.show(str(exc) or "VisionDeck service did not respond.")
                if self.visible and now >= next_grab_scan:
                    self.gamepads.refresh()
                    next_grab_scan = now + 0.5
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
                    await PanelSession(gamescope, ZoomLink(client), PanelSpeech(client)).run(stop)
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
