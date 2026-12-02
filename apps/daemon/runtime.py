import asyncio
import time
from typing import Any

from PIL import Image
from visiondeck_core import (
    AccessibilityProfile,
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
    IVisualEnvironment,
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
        *,
        visual_environment: IVisualEnvironment | None = None,
    ) -> None:
        self.profiles, self.visual, self.capture, self.ocr = (
            profiles,
            visual,
            capture,
            ocr,
        )
        self.speech, self.context = speech, context
        self.visual_environment = visual_environment
        self.key = "global"
        self.auto = True
        self.profile = profiles.get(self.key)
        self.default_visual = self.profile.visual
        self.library = profiles.library()
        self.members = profiles.carousel(self.key)
        self.active_saved: str | None = None
        self.visual_revision = 0
        self.fullscreen: FullscreenMagnifier | None = None
        self.magnifier_owner: object | None = None
        self.selection: ScreenRegion | None = None
        self.selection_owner: object | None = None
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
        library = sorted(self.library.items(), key=lambda entry: (entry[1].name.casefold(), entry[0]))
        return {
            "key": self.key,
            "auto": self.auto,
            "profile": self.profile.model_dump(),
            "default_visual": self.default_visual.model_dump(),
            "library": [{"id": key, "name": saved.name} for key, saved in library],
            "carousel": self.available_members(),
            "active_saved": self.active_saved,
            "visual_revision": self.visual_revision,
            "visual_backend": self.visual_environment.backend if self.visual_environment else None,
            "presets": list(PRESETS),
        }

    def available_members(self) -> list[str]:
        return [member for member in self.members if member in self.library]

    def _check_edit(self, key: str, revision: int | None = None) -> None:
        if valid_key(key) != self.key:
            raise ContextChanged("The active game changed. Refresh the panel.")
        if revision is not None and revision != self.visual_revision:
            raise ContextChanged("Visual settings changed. Reopen the filter editor.")

    def _apply_visual(self, visual: VisualFilterConfig) -> None:
        if self.selection is not None:
            self.visual.apply(visual, selection=self.selection)
        elif self.fullscreen is not None:
            self.visual.apply(visual, fullscreen=self.fullscreen)
        else:
            self.visual.apply(visual)

    def _publish_state(self) -> dict:
        state = self.state()
        self.bus.emit({"type": "state", **state})
        return state

    def health(self) -> dict[str, Any]:
        return {
            "capture": getattr(self.capture, "backend", "custom"),
            "pipewire_error": getattr(self.capture, "pipewire_error", ""),
            "ocr": type(self.ocr).__name__,
            "tts": getattr(self.speech, "backend", "custom"),
            "tts_error": getattr(self.speech, "error", ""),
            "input": getattr(self.context, "status", "custom"),
            "visual": type(self.visual).__name__,
            "visual_backend": self.visual_environment.backend if self.visual_environment else None,
            "visual_error": self.visual_environment.detail if self.visual_environment else "",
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
                members = self.profiles.carousel(target)
                if self.visual_environment:
                    self.visual_environment.set_context(target)
                self.visual.apply(profile.visual)
                self.fullscreen = self.magnifier_owner = None
                self.selection = self.selection_owner = None
                self.key, self.auto, self.profile = target, auto, profile
                self.default_visual, self.members = profile.visual, members
                self.active_saved = None
                self.visual_revision += 1
                await self._invalidate()
                return self._publish_state()
            return self.state()

    async def _update_default(self, updated: AccessibilityProfile, *, visual_edit: bool) -> dict:
        old = self.profile
        if visual_edit:
            if self.active_saved is not None or updated.visual != self.default_visual:
                self.visual_revision += 1
                self.selection = self.selection_owner = None
            self.active_saved = None
            if not updated.visual.enabled:
                self.fullscreen = self.magnifier_owner = None
        self.default_visual = updated.visual
        if not visual_edit and self.active_saved is not None:
            updated = updated.model_copy(update={"visual": self.library[self.active_saved].visual})
        self.profile = updated
        try:
            self._apply_visual(updated.visual)
        finally:
            if updated.reader != old.reader:
                await self._invalidate()
            state = self._publish_state()
        return state

    async def patch(self, key: str, data: dict, revision: int | None = None) -> dict:
        async with self.guard:
            self._check_edit(key, revision)
            updated = self.profiles.update(key, data)
            return await self._update_default(updated, visual_edit="visual" in data)

    async def save_profile(self, key: str, name: str | None) -> dict:
        async with self.guard:
            self._check_edit(key)
            if name is None:
                taken = {saved.name for saved in self.library.values()}
                number = len(taken) + 1
                while f"Profile {number}" in taken:
                    number += 1
                name = f"Profile {number}"
            identifier, saved = self.profiles.save(name, self.profile.visual)
            self.library[identifier] = saved
            return {**self._publish_state(), "saved_id": identifier}

    def _saved_visual(self, identifier: str) -> VisualFilterConfig:
        if identifier not in self.library:
            raise ValueError("Unknown saved profile")
        return self.library[identifier].visual

    async def load_profile(self, key: str, identifier: str) -> dict:
        async with self.guard:
            self._check_edit(key)
            updated = self.profiles.update(key, {"visual": self._saved_visual(identifier).model_dump()})
            return await self._update_default(updated, visual_edit=True)

    def _activate(self, identifier: str | None) -> None:
        visual = self.default_visual if identifier is None else self._saved_visual(identifier)
        self.selection = self.selection_owner = None
        self._apply_visual(visual)
        self.profile = self.profile.model_copy(update={"visual": visual})
        self.active_saved = identifier
        self.visual_revision += 1

    async def edit_carousel(self, key: str, identifier: str, included: bool) -> dict:
        async with self.guard:
            self._check_edit(key)
            self._saved_visual(identifier)
            members = self.available_members()
            if included and identifier not in members:
                members.append(identifier)
            elif not included and identifier in members:
                members.remove(identifier)
            if members == self.members and (included or self.active_saved != identifier):
                return self.state()
            self.profiles.set_carousel(key, members)
            self.members = members
            if self.active_saved == identifier and not included:
                try:
                    self._activate(None)
                except OSError:
                    self.profile = self.profile.model_copy(update={"visual": self.default_visual})
                    self.active_saved = None
                    self.visual_revision += 1
                    self._publish_state()
                    raise
            return self._publish_state()

    async def cycle(self, key: str, direction: int) -> dict:
        async with self.guard:
            self._check_edit(key)
            if self.selection_owner is not None:
                raise ContextChanged("Finish selecting the filter region first.")
            slots = [None, *self.available_members()]
            index = slots.index(self.active_saved) if self.active_saved in slots else 0
            target = slots[(index + direction) % len(slots)]
            if target != self.active_saved:
                self._activate(target)
                return self._publish_state()
            return self.state()

    async def select_region(self, owner: object, key: str, revision: int, region: ScreenRegion) -> None:
        async with self.guard:
            self._check_edit(key, revision)
            if self.visual_environment and self.visual_environment.backend == "unavailable":
                raise ValueError("The game has no available VisionDeck renderer.")
            if self.selection_owner is not None and self.selection_owner is not owner:
                raise ContextChanged("Another panel is selecting a filter region.")
            if self.selection != region:
                self.visual.apply(self.profile.visual, selection=region)
                self.selection, self.selection_owner = region, owner

    async def release_selection(self, owner: object) -> None:
        async with self.guard:
            if self.selection_owner is owner:
                self.selection = self.selection_owner = None
                self._apply_visual(self.profile.visual)

    async def magnify(self, owner: object, key: str, view: FullscreenMagnifier) -> None:
        async with self.guard:
            if valid_key(key) != self.key:
                raise ContextChanged("The active game changed.")
            if view.zoom > 1 and self.visual_environment and self.visual_environment.backend == "unavailable":
                raise ValueError("The game has no available VisionDeck renderer.")
            if not self.profile.visual.enabled and self.magnifier_owner is not owner:
                raise ValueError("Turn on visual filters to use full-screen zoom.")
            if self.magnifier_owner is not None and self.magnifier_owner is not owner:
                raise ContextChanged("Full-screen zoom is in use by another panel.")
            if view.zoom == 1:
                if self.magnifier_owner is owner:
                    self.fullscreen = self.magnifier_owner = None
                    self._apply_visual(self.profile.visual)
            elif self.fullscreen != view:
                if self.selection is None:
                    self.visual.apply(self.profile.visual, fullscreen=view)
                self.fullscreen, self.magnifier_owner = view, owner

    async def release_magnifier(self, owner: object) -> None:
        async with self.guard:
            if self.magnifier_owner is owner:
                self.fullscreen = self.magnifier_owner = None
                self._apply_visual(self.profile.visual)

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
        next_visual = 0.0
        reading: asyncio.Task | None = None
        while not self.stop.is_set():
            try:
                if self.auto and time.monotonic() >= next_context:
                    await self.select(self.context.current(), detected=True)
                    next_context = time.monotonic() + 1
                if self.visual_environment and time.monotonic() >= next_visual:
                    async with self.guard:
                        previous = self.visual_environment.backend
                        self.visual_environment.refresh()
                        if self.visual_environment.backend != previous:
                            self._publish_state()
                    next_visual = time.monotonic() + 0.5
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
        if self.visual_environment:
            self.visual_environment.close()
        await self.capture.close()
        await self.speech.close()
