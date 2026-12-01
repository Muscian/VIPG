import asyncio
import time
from typing import Any

from PIL import Image
from visiondeck_core import (
    EventBus,
    ProfileStore,
    ScreenRegion,
    VisualFilterConfig,
    valid_key,
)
from visiondeck_core.models import PRESETS, FullscreenMagnifier
from visiondeck_core.reader import Deduplicator, normalize
from visiondeck_ports import (
    IGameContextAdapter,
    IOCREngineAdapter,
    IScreenCaptureAdapter,
    ITTSEngineAdapter,
    IVisualPipelineAdapter,
)


class ContextChanged(Exception):
    """A UI edited a profile after the focused game changed."""


class Runtime:
    def __init__(
        self,
        profiles: ProfileStore,
        visual: IVisualPipelineAdapter,
        capture: IScreenCaptureAdapter,
        ocr: IOCREngineAdapter,
        speech: ITTSEngineAdapter,
        context: IGameContextAdapter,
    ) -> None:
        self.profiles, self.visual, self.capture, self.ocr = (
            profiles,
            visual,
            capture,
            ocr,
        )
        self.speech, self.context = speech, context
        self.key = "global"
        self.auto = True
        self.profile = profiles.get(self.key)
        self.fullscreen: FullscreenMagnifier | None = None
        self.magnifier_owner: object | None = None
        self.panel_owner: object | None = None
        self.visual.apply(self.profile.visual)
        self.bus = EventBus()
        self.guard = asyncio.Lock()
        self.read_lock = asyncio.Lock()
        self.generation = 0
        self.dedup = Deduplicator()
        self.last_error = ""
        self.stop = asyncio.Event()
        self.wakeup = asyncio.Event()
        self.tasks: list[asyncio.Task] = []

    def state(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "auto": self.auto,
            "profile": self.profile.model_dump(),
            "presets": list(PRESETS),
        }

    def health(self) -> dict[str, Any]:
        return {
            "capture": getattr(self.capture, "backend", "custom"),
            "pipewire_error": getattr(self.capture, "pipewire_error", ""),
            "ocr": type(self.ocr).__name__,
            "tts": getattr(self.speech, "backend", "custom"),
            "tts_error": getattr(self.speech, "error", ""),
            "input": getattr(self.context, "status", "custom"),
            "visual": type(self.visual).__name__,
            "last_error": self.last_error,
        }

    async def _invalidate(self) -> None:
        self.generation += 1
        self.dedup = Deduplicator()
        self.wakeup.set()
        await self.speech.cancel()

    async def select(self, key: str, *, detected: bool = False) -> dict:
        async with self.guard:
            if detected and not self.auto:
                return self.state()
            auto = detected or key == "auto"
            target = self.context.current() if key == "auto" else valid_key(key)
            if (target, auto) != (self.key, self.auto):
                profile = self.profiles.get(target)
                self.visual.apply(profile.visual)
                self.fullscreen = self.magnifier_owner = None
                await self._invalidate()
                self.key, self.auto, self.profile = target, auto, profile
                self.bus.emit({"type": "state", **self.state()})
            return self.state()

    async def patch(self, key: str, data: dict) -> dict:
        async with self.guard:
            if valid_key(key) != self.key:
                raise ContextChanged("The active game changed. Refresh the panel.")
            old = self.profile
            updated = self.profiles.update(key, data)
            if not updated.visual.enabled:
                self.fullscreen = self.magnifier_owner = None
            try:
                if self.fullscreen is None:
                    self.visual.apply(updated.visual)
                else:
                    self.visual.apply(updated.visual, fullscreen=self.fullscreen)
            except OSError:
                # The profile is already durable. Keep the API consistent with disk;
                # another PATCH (including an empty retry) reapplies the whole snapshot.
                self.profile = updated
                await self._invalidate()
                self.bus.emit({"type": "state", **self.state()})
                raise
            self.profile = updated
            if updated.reader != old.reader:
                await self._invalidate()
            self.bus.emit({"type": "state", **self.state()})
            return self.state()

    async def magnify(self, owner: object, key: str, view: FullscreenMagnifier) -> None:
        async with self.guard:
            if valid_key(key) != self.key:
                raise ContextChanged("The active game changed.")
            if not self.profile.visual.enabled:
                raise ValueError("Turn on visual filters to use full-screen zoom.")
            if self.magnifier_owner is not None and self.magnifier_owner is not owner:
                raise ContextChanged("Full-screen zoom is in use by another panel.")
            if view.zoom == 1:
                if self.magnifier_owner is owner:
                    self.visual.apply(self.profile.visual)
                    self.fullscreen = self.magnifier_owner = None
            elif self.fullscreen != view:
                self.visual.apply(self.profile.visual, fullscreen=view)
                self.fullscreen, self.magnifier_owner = view, owner

    async def release_magnifier(self, owner: object) -> None:
        async with self.guard:
            if self.magnifier_owner is owner:
                self.fullscreen = self.magnifier_owner = None
                self.visual.apply(self.profile.visual)

    async def preset(self, key: str, name: str) -> dict:
        if name not in PRESETS:
            raise ValueError("Unknown preset")
        visual = VisualFilterConfig.model_validate({"enabled": True, **PRESETS[name]})
        return await self.patch(key, {"visual": visual.model_dump()})

    async def cancel(self) -> None:
        async with self.guard:
            await self._invalidate()

    async def speak(self, text: str) -> None:
        async with self.guard:
            await self._invalidate()
            await self.speech.speak(text, self.profile.reader, True)

    async def open_panel(self, owner: object) -> None:
        async with self.guard:
            if self.panel_owner is not None:
                raise RuntimeError("The VisionDeck panel is already open.")
            self.panel_owner = owner
            await self._invalidate()

    async def narrate_panel(self, owner: object, text: str) -> None:
        async with self.guard:
            if self.panel_owner is not owner:
                raise RuntimeError("The VisionDeck panel is closed.")
            voice = self.profile.reader.model_copy(update={"language": "en"})
            await self.speech.speak(text, voice, True)

    async def close_panel(self, owner: object) -> None:
        async with self.guard:
            if self.panel_owner is owner:
                self.panel_owner = None
                await self._invalidate()

    async def read(
        self,
        manual: bool = True,
        full: bool = False,
        supplied: Image.Image | None = None,
    ) -> dict:
        async with self.guard:
            if self.panel_owner is not None and supplied is None:
                return {"text": "", "status": "panel_open"}
            if manual:
                await self._invalidate()
            ticket, config = self.generation, self.profile.reader
        async with self.read_lock:
            if ticket != self.generation:
                return {"text": "", "status": "superseded"}
            roi = ScreenRegion() if full else config.roi
            if supplied is None:
                try:
                    frame = await self.capture.capture(roi)
                finally:
                    if not self.profile.reader.continuous:
                        await self.capture.close()
            else:
                frame = supplied.crop(roi.pixels(*supplied.size))
            sample = (
                frame.convert("L").resize((128, 48), Image.Resampling.BOX).tobytes()
            )
            if not manual and not self.dedup.changed(sample):
                return {"text": "", "status": "unchanged"}
            text = (await asyncio.to_thread(self.ocr.recognize, frame)).strip()
            async with self.guard:
                if ticket != self.generation:
                    return {"text": "", "status": "superseded"}
                # Commit the fingerprint only after a successful speech submission.
                if text and (manual or self.dedup.text != normalize(text)):
                    await self.speech.speak(text[:4000], config, manual)
                    status = "queued"
                else:
                    status = "unchanged" if text else "empty"
                self.dedup.observe(sample, text)
                self.last_error = ""
                return {"text": text, "status": status}

    async def _monitor(self) -> None:
        while not self.stop.is_set():
            self.wakeup.clear()
            if self.profile.reader.continuous and self.panel_owner is None:
                try:
                    await self.read(manual=False)
                except Exception as exc:
                    self.last_error = str(exc)
                delay: float | None = self.profile.reader.interval_ms / 1000
            else:
                await self.capture.close()
                delay = None
            try:
                await asyncio.wait_for(self.wakeup.wait(), delay)
            except TimeoutError:
                pass

    async def _manual(self) -> None:
        try:
            await self.read()
        except Exception as exc:
            self.last_error = str(exc)

    async def _input(self) -> None:
        next_context = 0.0
        reading: asyncio.Task | None = None
        while not self.stop.is_set():
            try:
                if self.auto and time.monotonic() >= next_context:
                    await self.select(self.context.current(), detected=True)
                    next_context = time.monotonic() + 1
                if self.context.hotkey() and (reading is None or reading.done()):
                    reading = asyncio.create_task(self._manual())
            except Exception as exc:
                self.last_error = str(exc)
            await asyncio.sleep(0.1)
        if reading:
            await reading

    def start(self) -> None:
        self.tasks = [
            asyncio.create_task(self._input()),
            asyncio.create_task(self._monitor()),
        ]

    async def close(self) -> None:
        self.stop.set()
        self.wakeup.set()
        await self.cancel()
        await asyncio.gather(*self.tasks)
        await self.capture.close()
        await self.speech.close()
