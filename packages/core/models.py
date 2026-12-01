from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Unit = Annotated[float, Field(ge=0, le=1)]
PositiveUnit = Annotated[float, Field(gt=0, le=1)]
Gain = Annotated[float, Field(ge=0, le=3)]
Curve = Annotated[float, Field(ge=0.25, le=4)]
MAX_FILTERS = 8
ProfileName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=48, pattern=r"^[^\p{Cc}]+$")]
SavedProfileId = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)


class ScreenRegion(Model):
    x: Unit = 0
    y: Unit = 0
    width: PositiveUnit = 1
    height: PositiveUnit = 1

    @model_validator(mode="after")
    def contained(self) -> Self:
        if self.x + self.width > 1.0000001 or self.y + self.height > 1.0000001:
            raise ValueError("The region extends beyond the screen")
        return self

    def pixels(self, width: int, height: int) -> tuple[int, int, int, int]:
        x = min(width - 1, int(self.x * width))
        y = min(height - 1, int(self.y * height))
        return (
            x,
            y,
            min(width, max(x + 1, round((self.x + self.width) * width))),
            min(height, max(y + 1, round((self.y + self.height) * height))),
        )


def subtitle_region() -> ScreenRegion:
    return ScreenRegion(x=0.08, y=0.72, width=0.84, height=0.24)


class Zone(Model):
    region: ScreenRegion = Field(default_factory=subtitle_region)
    contrast: Gain = 1
    saturation: Gain = 1
    invert: bool = False


class Magnifier(Model):
    enabled: bool = False
    source: ScreenRegion = Field(default_factory=subtitle_region)
    destination: ScreenRegion = Field(
        default_factory=lambda: ScreenRegion(x=0.04, y=0.03, width=0.92, height=0.28)
    )
    zoom: Annotated[float, Field(ge=1, le=6)] = 1.5


class FullscreenMagnifier(Model):
    """A temporary view into the game frame, expressed in normalized coordinates."""

    zoom: Annotated[float, Field(ge=1, le=6)] = 1
    x: Unit = 0.5
    y: Unit = 0.5

    def centered_at(self, x: float, y: float) -> Self:
        half = 0.5 / self.zoom
        return type(self)(
            zoom=self.zoom,
            x=max(half, min(1 - half, x)),
            y=max(half, min(1 - half, y)),
        )

    def source(self) -> ScreenRegion:
        center = self.centered_at(self.x, self.y)
        size = 1 / self.zoom
        return ScreenRegion(x=center.x - size / 2, y=center.y - size / 2,
                            width=size, height=size)


class RegionalFilter(Model):
    enabled: bool = True
    region: ScreenRegion = Field(default_factory=ScreenRegion)


class ToneFilter(RegionalFilter):
    kind: Literal["tone"] = "tone"
    preserve_low: Unit = 0.25
    preserve_high: Unit = 0.65
    shadow_gamma: Curve = 1.4
    highlight_gamma: Curve = 1
    shadow_contrast: Curve = 1
    highlight_contrast: Curve = 1

    @model_validator(mode="after")
    def ordered_band(self) -> Self:
        if self.preserve_low > self.preserve_high:
            raise ValueError("The lower luminance threshold must be at or below the upper threshold")
        return self


class EdgeFilter(RegionalFilter):
    kind: Literal["edge"] = "edge"
    kernel: Literal["sobel", "scharr", "laplacian"] = "sobel"
    strength: Unit = 0.75
    threshold: Annotated[float, Field(ge=0, lt=1)] = 0.08
    radius: Annotated[int, Field(ge=1, le=4)] = 1
    dark_edges: bool = False


class GlareFilter(RegionalFilter):
    kind: Literal["glare"] = "glare"
    threshold: Annotated[float, Field(ge=0.4, le=0.95)] = 0.72
    softness: Annotated[float, Field(ge=0.01, le=0.25)] = 0.12
    radius: Annotated[int, Field(ge=2, le=32)] = 8
    strength: Unit = 1
    peak: Annotated[float, Field(ge=0.2, le=1)] = 0.75


FilterInstance = Annotated[ToneFilter | EdgeFilter | GlareFilter, Field(discriminator="kind")]


class VisualFilterConfig(Model):
    enabled: bool = False
    filters: Annotated[list[FilterInstance], Field(max_length=MAX_FILTERS)] = Field(default_factory=list)
    contrast: Gain = 1
    saturation: Gain = 1
    invert: bool = False
    edges: Unit = 0
    kernel: Literal["sobel", "laplacian"] = "sobel"
    color: Literal["none", "protanopia", "deuteranopia", "tritanopia"] = "none"
    outside_dim: Unit = 0
    zones: Annotated[list[Zone], Field(max_length=3)] = Field(default_factory=list)
    magnifier: Magnifier = Field(default_factory=Magnifier)


class ScreenReaderConfig(Model):
    roi: ScreenRegion = Field(default_factory=subtitle_region)
    continuous: bool = False
    interval_ms: Annotated[int, Field(ge=250, le=5000)] = 750
    language: Literal["es", "en"] = "es"
    rate: Annotated[float, Field(ge=0.5, le=2)] = 1


class AccessibilityProfile(Model):
    schema_version: Literal[1] = 1
    visual: VisualFilterConfig = Field(default_factory=VisualFilterConfig)
    reader: ScreenReaderConfig = Field(default_factory=ScreenReaderConfig)


class SavedVisualProfile(Model):
    name: ProfileName
    visual: VisualFilterConfig


class ProfileCarousel(Model):
    members: list[SavedProfileId] = Field(default_factory=list, max_length=64)

    @model_validator(mode="after")
    def unique_members(self) -> Self:
        if len(self.members) != len(set(self.members)):
            raise ValueError("A saved profile can only appear once in a game carousel")
        return self


# Keep the original v1 command available to installed clients.
PRESETS: dict[str, dict] = {
    "contrast": {"contrast": 1.45, "zones": [Zone(contrast=1.3).model_dump()]},
    "magnifier": {"magnifier": {"enabled": True}},
    "edges": {"edges": 0.7},
    "color": {"color": "deuteranopia"},
}
