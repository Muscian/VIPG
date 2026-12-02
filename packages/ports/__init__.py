"""Structural contracts. Adapters need not inherit from these protocols."""

from typing import Any, Protocol

from PIL import Image
from visiondeck_core import ScreenReaderConfig, ScreenRegion, VisualFilterConfig
from visiondeck_core.models import FullscreenMagnifier


class IVisualPipelineAdapter(Protocol):
    def apply(
        self, config: VisualFilterConfig, *, fullscreen: FullscreenMagnifier | None = None,
        selection: ScreenRegion | None = None,
    ) -> None: ...


class IVisualEnvironment(Protocol):
    backend: str

    @property
    def detail(self) -> str: ...

    def set_context(self, key: str) -> None: ...
    def refresh(self) -> None: ...
    def close(self) -> None: ...


class IScreenCaptureAdapter(Protocol):
    async def capture(self, region: ScreenRegion) -> Image.Image: ...
    async def close(self) -> None: ...


class IOCREngineAdapter(Protocol):
    def recognize(self, image: Image.Image) -> str: ...


class ITTSEngineAdapter(Protocol):
    async def speak(
        self, text: str, config: ScreenReaderConfig, manual: bool
    ) -> None: ...
    async def cancel(self) -> None: ...
    async def close(self) -> None: ...


class IGameContextAdapter(Protocol):
    def current(self) -> str: ...
    def hotkey(self) -> bool: ...


class IControlUIAdapter(Protocol):
    async def request(
        self, method: str, path: str, data: dict | None = None
    ) -> dict[str, Any]: ...
