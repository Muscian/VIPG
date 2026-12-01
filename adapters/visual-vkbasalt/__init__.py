import struct
from pathlib import Path

from visiondeck_core import ScreenRegion, VisualFilterConfig
from visiondeck_core.models import FullscreenMagnifier
from visiondeck_core.state import atomic_write


def rect(region: ScreenRegion) -> list[float]:
    return [region.x, region.y, region.width, region.height]


class VkBasalt:
    def __init__(self, directory: Path, shaders: Path) -> None:
        self.directory = directory
        self.shaders = shaders.resolve()

    def apply(
        self, config: VisualFilterConfig, *, fullscreen: FullscreenMagnifier | None = None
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
        colors = ["none", "protanopia", "deuteranopia", "tritanopia"]
        magnifier = config.magnifier
        fullscreen = fullscreen if config.enabled and fullscreen and fullscreen.zoom > 1 else None
        vectors = [
            [config.enabled, config.contrast, config.saturation, config.invert],
            [
                config.edges,
                config.kernel == "laplacian",
                colors.index(config.color),
                config.outside_dim,
            ],
            [len(config.zones), magnifier.enabled, magnifier.zoom, fullscreen is not None],
            rect(fullscreen.source() if fullscreen else magnifier.source),
            rect(magnifier.destination),
        ]
        for index in range(3):
            if index < len(config.zones):
                zone = config.zones[index]
                vectors.extend(
                    [
                        rect(zone.region),
                        [zone.contrast, zone.saturation, zone.invert, 0],
                    ]
                )
            else:
                vectors.extend([[0] * 4, [0] * 4])
        vectors.append([0] * 4)  # Reserved for ABI v1.
        atomic_write(
            self.directory / "visiondeck.bin",
            struct.pack("<48f", *(v for row in vectors for v in row)),
            durable=False,  # Rebuilt from the profile on service startup.
        )
