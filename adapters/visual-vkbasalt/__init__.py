from pathlib import Path

from visiondeck_core import ScreenRegion, VisualFilterConfig
from visiondeck_core.models import FullscreenMagnifier
from visiondeck_core.state import atomic_write

from .uniforms import uniform_vectors


class VkBasalt:
    def __init__(self, directory: Path, shaders: Path) -> None:
        self.directory = directory
        self.shaders = shaders.resolve()

    def apply(
        self, config: VisualFilterConfig, *, fullscreen: FullscreenMagnifier | None = None,
        selection: ScreenRegion | None = None,
    ) -> None:
        names = [
            "VisionDeck_SmartContrastAndEdges",
            "VisionDeck_DynamicZones",
            "VisionDeck_MagnifierPiP",
        ]
        lines = [
            "effects = " + ":".join(names),
            f'reshadeIncludePath = "{self.shaders}"',
        ]
        lines.extend(f'{name} = "{self.shaders / (name + ".fx")}"' for name in names)
        path = self.directory / "visiondeck.conf"
        content = ("\n".join(lines) + "\n").encode()
        if not path.exists() or path.read_bytes() != content:
            atomic_write(path, content)
        atomic_write(
            self.directory / "visiondeck.bin",
            b"".join(uniform_vectors(config, fullscreen=fullscreen, selection=selection)),
            durable=False,  # Rebuilt from the profile on service startup.
        )
