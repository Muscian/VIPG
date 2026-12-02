"""Live shader uniform layout shared by both renderers."""

import struct

from visiondeck_core import ScreenRegion, VisualFilterConfig
from visiondeck_core.models import EdgeFilter, FullscreenMagnifier, MAX_FILTERS, ToneFilter


UNIFORM_NAMES = (
    "VDMaster", "VDDetail", "VDLayout", "SourceRect", "DestRect",
    "RectA", "EffectA", "RectB", "EffectB", "RectC", "EffectC", "SelectionRect", "FilterCount",
    *(f"{name}{index}" for index in range(MAX_FILTERS) for name in ("FilterRect", "FilterA", "FilterB")),
)


def rect(region: ScreenRegion) -> list[float]:
    return [region.x, region.y, region.width, region.height]


def uniform_vectors(
    config: VisualFilterConfig, *,
    fullscreen: FullscreenMagnifier | None = None,
    selection: ScreenRegion | None = None,
) -> tuple[bytes, ...]:
    colors = ["none", "protanopia", "deuteranopia", "tritanopia"]
    magnifier = config.magnifier
    fullscreen = fullscreen if fullscreen and fullscreen.zoom > 1 else None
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
    vectors.append(rect(selection) if selection is not None else [0] * 4)
    filters = [entry for entry in config.filters if entry.enabled] if config.enabled else []
    vectors.append([len(filters), 0, 0, 0])
    for entry in filters:
        vectors.append(rect(entry.region))
        if isinstance(entry, ToneFilter):
            vectors.extend([
                [1, entry.preserve_low, entry.preserve_high, entry.shadow_gamma],
                [entry.highlight_gamma, entry.shadow_contrast, entry.highlight_contrast, 0],
            ])
        elif isinstance(entry, EdgeFilter):
            vectors.extend([
                [2, entry.strength, entry.threshold, entry.radius],
                [["sobel", "scharr", "laplacian"].index(entry.kernel), entry.dark_edges, 0, 0],
            ])
        else:
            vectors.extend([
                [3, entry.threshold, entry.softness, entry.radius],
                [entry.strength, entry.peak, 0, 0],
            ])
    vectors.extend([[0] * 4] * (3 * (MAX_FILTERS - len(filters))))
    return tuple(struct.pack("<4f", *vector) for vector in vectors)
