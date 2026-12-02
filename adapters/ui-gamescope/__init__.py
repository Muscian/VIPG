"""The controller-operated VisionDeck panel for Steam Deck Gaming Mode."""

import argparse
import asyncio
import logging
import signal
import time
from contextlib import suppress

from aiohttp import ClientError, ClientSession, ClientTimeout, UnixConnector, WSMsgType
from visiondeck_core.models import FullscreenMagnifier, ScreenRegion
from visiondeck_daemon.cli import Client
from visiondeck_daemon.paths import socket_path

from .controls import DeckInput, GamepadGrab, MenuButtons, RearButtons, RegionControls, ZoomControls
from .gamescope import X_ERRORS, GamePointer, Gamescope
from .menu import REGION_INSTRUCTIONS, Menu, profile_toast

log = logging.getLogger("visiondeck-panel")
IPC_ERRORS = (OSError, ClientError, RuntimeError, ValueError, TimeoutError)


class ViewLink:
    endpoint: str

    def __init__(self, client: ClientSession) -> None:
        self.client = client
        self.socket = None

    async def send(self, data: dict) -> None:
        async with asyncio.timeout(0.75):
            if self.socket is None:
                self.socket = await self.client.ws_connect("http://localhost/v1/" + self.endpoint)
            await self.socket.send_json(data)
            reply = await self.socket.receive()
            if reply.type != WSMsgType.TEXT:
                raise RuntimeError("The VisionDeck service closed the view connection.")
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


class ZoomLink(ViewLink):
    endpoint = "magnifier"

    async def apply(self, key: str, view: FullscreenMagnifier) -> None:
        await self.send({"key": key, **view.model_dump()})


class RegionLink(ViewLink):
    endpoint = "region-preview"

    async def apply(self, key: str, revision: int, region: ScreenRegion) -> None:
        await self.send({"key": key, "revision": revision, "region": region.model_dump()})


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
        self.region_link = RegionLink(link.client)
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
        self.region: RegionControls | None = None
        self.sent_region: ScreenRegion | None = None
        self.region_sent_at = 0.0
        self.toast_until = 0.0
        self.filters_available = False

    async def refresh(self) -> dict:
        async with asyncio.timeout(1):
            state = await self.client.request("GET", "/v1/state")
        if state["auto"] and state["key"] != f"steam-{self.focus[0]}":
            raise RuntimeError("Waiting for the active game profile. Try again in a moment.")
        self.key = state["key"]
        self.menu.update(state)
        backend = state.get("visual_backend")
        self.menu.visual_status = ""
        if backend is None:
            self.menu.zoom_available = self.gamescope.zoom_available(self.focus[1])
            self.filters_available = self.menu.zoom_available or self.gamescope.filters_available()
        else:
            self.filters_available = backend in ("vkbasalt", "gamescope")
            self.menu.zoom_available = self.filters_available and self.focus[1] is not None
            if not self.filters_available:
                self.menu.visual_status = state.get("visual_error") or "Waiting for a visual renderer"
            elif not self.menu.zoom_available:
                self.menu.visual_status = "Full-screen zoom needs the game's Xwayland pointer"
        return state

    def announce(self, *, overview: bool = False) -> None:
        self.narration.announce(self.menu.narration(self.key, self.zoom.view.zoom, overview))

    async def show(self, message: str = "") -> None:
        self.menu = Menu()
        self.filters_available = False
        self.toast_until = 0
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
        self.toast_until = 0
        self.close_after_grips = False
        try:
            await self.close_region()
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
                await self.refresh()
                if not self.menu.zoom_available:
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

    async def edit(self, name: str, **data) -> dict:
        method = "PATCH" if name == "profile" else "POST"
        async with asyncio.timeout(1):
            state = await self.client.request(method, "/v1/" + name, {"key": self.key, **data})
        self.menu.update(state)
        return state

    async def patch_visual(self, patch: dict, revision: int) -> None:
        enabled = self.menu.profile["visual"]["enabled"]
        await self.edit("profile", patch={"visual": patch}, revision=revision)
        if enabled and not self.menu.profile["visual"]["enabled"] and self.zoom.view.zoom > 1:
            await self.reset_zoom()

    async def save_filter(self, *, remove: bool = False) -> None:
        menu = self.menu
        entries = list(menu.default_visual.get("filters", []))
        patch: dict = {"filters": entries}
        if menu.draft_index is None:
            if not entries and menu.draft.enabled:
                patch["enabled"] = True
            entries.append(menu.draft.model_dump())
        elif menu.draft_index >= len(entries):
            raise RuntimeError("Visual settings changed. Reopen the filter editor.")
        elif remove:
            entries.pop(menu.draft_index)
        else:
            entries[menu.draft_index] = menu.draft.model_dump()
        await self.patch_visual(patch, menu.draft_revision)
        menu.finish_filter()

    async def close_region(self) -> None:
        if self.region is not None:
            self.region = self.sent_region = None
            await self.region_link.close()
        self.drawn = None

    async def publish_region(self) -> None:
        region = self.region.region
        await self.region_link.apply(self.key, self.menu.draft_revision, region)
        self.sent_region, self.region_sent_at = region, time.monotonic()

    async def begin_region(self) -> None:
        await self.refresh()
        if not self.filters_available:
            raise RuntimeError(self.menu.visual_status or "The game has no renderer for rectangle selection.")
        self.region = RegionControls(self.menu.draft.region)
        self.zoom.touch = None
        try:
            await self.publish_region()
        except IPC_ERRORS:
            await self.close_region()
            raise
        self.gamescope.hide()
        self.narration.announce(REGION_INSTRUCTIONS)

    async def select(self) -> None:
        menu = self.menu
        action = tuple(menu.options())[menu.index]
        if menu.page == "home":
            if action in ("profiles", "filters"):
                await self.refresh()
                menu.push(action)
            elif action in ("read", "read_full"):
                if self.read_task is None or self.read_task.done():
                    await self.hide()
                    self.read_task = asyncio.create_task(self.read_game(action == "read_full"))
            elif action == "visual":
                await self.patch_visual({"enabled": not menu.default_visual.get("enabled", False)}, menu.revision)
            else:
                value = not menu.profile.get("reader", {}).get("continuous", False)
                await self.edit("profile", patch={"reader": {"continuous": value}})
        elif menu.page == "filters":
            if action == "add":
                menu.push("types")
            elif action == "pip":
                value = not menu.default_visual.get("magnifier", {}).get("enabled", False)
                await self.patch_visual({"magnifier": {"enabled": value}}, menu.revision)
            else:
                index = int(action)
                menu.open_filter(menu.default_visual["filters"][index]["kind"], index)
        elif menu.page == "types":
            menu.open_filter(action)
        elif menu.page == "edit":
            if action == "enabled":
                menu.draft.enabled = not menu.draft.enabled
            elif action == "parameters":
                menu.push(action)
            elif action == "full":
                menu.draft.region = ScreenRegion()
            elif action == "rectangle":
                await self.begin_region()
            else:
                await self.save_filter(remove=action == "remove")
        elif menu.page == "parameters":
            value = getattr(menu.draft, action)
            if isinstance(value, bool):
                setattr(menu.draft, action, not value)
            else:
                menu.parameter, menu.original_value = action, value
                menu.push("parameter")
        elif menu.page == "parameter":
            menu.back()
        elif menu.page == "profiles":
            if action == "save":
                state = await self.edit("save-profile")
                menu.saved_id = state["saved_id"]
                menu.message = "Visual profile saved"
            else:
                menu.saved_id = action
            menu.push("saved")
        elif action == "member":
            await self.edit("carousel", id=menu.saved_id, included=menu.saved_id not in menu.carousel)
        else:
            enabled = menu.profile["visual"]["enabled"]
            await self.edit("load-profile", id=menu.saved_id)
            if enabled and not menu.profile["visual"]["enabled"] and self.zoom.view.zoom > 1:
                await self.reset_zoom()
            menu.message = "Loaded as the game default"

    async def action(self, action: str) -> None:
        if self.region is not None:
            if action in ("increase", "select"):
                self.menu.draft.region = self.region.region
                try:
                    await self.save_filter()
                finally:
                    await self.close_region()
                self.announce(overview=True)
            elif action in ("decrease", "back"):
                await self.close_region()
                self.announce(overview=True)
            elif action in ("panel", "close"):
                await self.hide()
            elif action == "repeat":
                self.narration.announce(REGION_INSTRUCTIONS)
            return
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
            page = self.menu.page
            if action in ("decrease", "back"):
                if self.menu.parents:
                    if self.menu.page == "parameter":
                        setattr(self.menu.draft, self.menu.parameter, self.menu.original_value)
                    self.menu.back()
                else:
                    await self.hide()
            elif action in ("increase", "select"):
                await self.select()
            else:
                self.menu.move(-1 if action == "previous" else 1)
            if self.visible and self.region is None:
                self.announce(overview=page != self.menu.page)
        elif action in ("increase", "decrease"):
            await self.change_zoom(1 if action == "increase" else -1)
        elif action in ("previous", "next"):
            previous = self.menu.active_saved
            state = await self.edit("cycle-profile", direction=-1 if action == "previous" else 1)
            if self.menu.active_saved != previous or state.get("carousel"):
                self.toast_until = time.monotonic() + 1.25

    def draw(self) -> None:
        if self.region is not None:
            return
        size = self.gamescope.size()
        active = self.menu.library.get(self.menu.active_saved, "Game default")
        if not self.visible:
            if time.monotonic() < self.toast_until:
                if self.drawn != (size, active):
                    self.gamescope.show(profile_toast(size, active), size, bottom=True)
                    self.drawn = (size, active)
            elif self.toast_until:
                self.toast_until = 0
                self.drawn = None
                self.gamescope.hide()
            return
        view = (size, self.key, active, self.zoom.view.zoom, self.menu.page, self.menu.subtitle(),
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
                latest = None
                elapsed = now - last_sample
                for sample in self.deck.samples():
                    last_sample = now
                    latest = sample
                    action = self.rear.update(sample.rear, now)
                    if self.visible:
                        if action == "panel":
                            self.close_after_grips = True
                            action = None
                        if self.close_after_grips and not sample.rear:
                            action = "close"
                        else:
                            action = self.buttons.update(sample, now, use_stick=self.region is None) or action
                    if action:
                        try:
                            await self.action(action)
                        except IPC_ERRORS as exc:
                            self.menu.message = str(exc) or "VisionDeck service did not respond."
                            if self.visible:
                                self.announce()
                    self.zoom.swipe(None if self.visible else sample.touch)
                if self.region is not None and latest is not None:
                    self.region.move(latest, elapsed)
                    delay = 0.05 if self.sent_region != self.region.region else 0.5
                    if now - self.region_sent_at >= delay:
                        try:
                            await self.publish_region()
                        except IPC_ERRORS as exc:
                            await self.close_region()
                            self.menu.message = str(exc) or "Region selection ended."
                            self.announce()
                if not self.deck.handles or now - last_sample > 1:
                    if self.visible or self.toast_until or self.zoom.view.zoom > 1 or self.deck.handles:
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
                            message = str(exc) or "VisionDeck service did not respond."
                            if self.visible:
                                await self.close_region()
                                self.menu.message = message
                                self.announce()
                            else:
                                await self.show(message)
                if self.visible and now >= next_grab_scan:
                    self.gamepads.refresh()
                    next_grab_scan = now + 0.5
                if (self.visible or self.toast_until) and (self.drawn is None or now >= next_draw):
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
