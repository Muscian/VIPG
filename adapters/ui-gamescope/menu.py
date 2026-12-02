from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont
from visiondeck_core.models import EdgeFilter, GlareFilter, MAX_FILTERS, RegionalFilter, ScreenRegion, ToneFilter


REGION_INSTRUCTIONS = (
    "Move the top-left corner with the left stick and the bottom-right corner with the right stick. "
    "A or R4 saves. B or R5 goes back."
)

FILTER_TYPES = {
    "tone": ("Gamma and contrast", ToneFilter),
    "edge": ("Edge enhancement", EdgeFilter),
    "glare": ("Bright background contrast (experimental)", GlareFilter),
}


@dataclass(frozen=True)
class Parameter:
    label: str
    minimum: float = 0
    maximum: float = 1
    step: float = 0.05
    choices: tuple[str, ...] = ()

    def change(self, draft: RegionalFilter, field: str, direction: int) -> None:
        value = getattr(draft, field)
        if self.choices:
            value = self.choices[(self.choices.index(value) + direction) % len(self.choices)]
        else:
            minimum = draft.preserve_low if field == "preserve_high" else self.minimum
            maximum = draft.preserve_high if field == "preserve_low" else self.maximum
            adjusted = min(maximum, max(minimum, round(value + direction * self.step, 4)))
            value = int(adjusted) if isinstance(value, int) else adjusted
        setattr(draft, field, value)


PARAMETERS = {
    "tone": {
        "preserve_low": Parameter("Preserve from"),
        "preserve_high": Parameter("Preserve through"),
        "shadow_gamma": Parameter("Shadow gamma", 0.25, 4, 0.1),
        "highlight_gamma": Parameter("Highlight gamma", 0.25, 4, 0.1),
        "shadow_contrast": Parameter("Shadow contrast", 0.25, 4, 0.1),
        "highlight_contrast": Parameter("Highlight contrast", 0.25, 4, 0.1),
    },
    "edge": {
        "kernel": Parameter("Kernel", choices=("sobel", "scharr", "laplacian")),
        "strength": Parameter("Strength"),
        "threshold": Parameter("Edge threshold", 0, 0.99),
        "radius": Parameter("Radius (pixels)", 1, 4, 1),
        "dark_edges": Parameter("Dark edges"),
    },
    "glare": {
        "threshold": Parameter("Background threshold", 0.4, 0.95),
        "softness": Parameter("Threshold transition", 0.01, 0.25, 0.01),
        "radius": Parameter("Neighborhood (pixels)", 2, 32, 1),
        "strength": Parameter("Strength"),
        "peak": Parameter("Peak output luminance", 0.2, 1),
    },
}


@dataclass(frozen=True)
class Row:
    label: str
    checked: bool | None = None


class Menu:
    def __init__(self) -> None:
        self.profile: dict = {}
        self.default_visual: dict = {}
        self.library: dict[str, str] = {}
        self.carousel: list[str] = []
        self.active_saved: str | None = None
        self.revision = 0
        self.zoom_available = False
        self.visual_status = ""
        self.page = "home"
        self.parents: list[tuple[str, int]] = []
        self.index = 0
        self.message = ""
        self.saved_id = ""
        self.draft: RegionalFilter | None = None
        self.draft_index: int | None = None
        self.draft_revision = 0
        self.parameter = ""
        self.original_value = None

    def update(self, state: dict) -> None:
        self.profile = state["profile"]
        self.default_visual = state.get("default_visual", self.profile.get("visual", {}))
        self.library = {saved["id"]: saved["name"] for saved in state.get("library", [])}
        self.carousel = state.get("carousel", [])
        self.active_saved = state.get("active_saved")
        self.revision = state.get("visual_revision", 0)
        self.index = min(self.index, len(self.options()) - 1)

    def push(self, page: str) -> None:
        self.parents.append((self.page, self.index))
        self.page, self.index = page, 0

    def back(self) -> None:
        self.page, self.index = self.parents.pop()
        self.index = min(self.index, len(self.options()) - 1)

    def finish_filter(self) -> None:
        while self.page != "filters":
            self.back()
        self.draft = None

    def open_filter(self, kind: str, index: int | None = None) -> None:
        model = FILTER_TYPES[kind][1]
        self.draft = model() if index is None else model.model_validate(self.default_visual["filters"][index])
        self.draft_index, self.draft_revision = index, self.revision
        self.push("edit")

    def options(self) -> dict[str, Row]:
        visual = self.default_visual
        if self.page == "home":
            return {
                "visual": Row("Enable visual filters", visual.get("enabled", False)),
                "filters": Row("Regional filters"),
                "profiles": Row("Saved profiles and carousel"),
                "read": Row("Read selected region"),
                "read_full": Row("Read full screen"),
                "reader": Row("Read subtitles automatically", self.profile.get("reader", {}).get("continuous", False)),
            }
        if self.page == "filters":
            entries = visual.get("filters", [])
            rows = {"add": Row("Add filter")} if len(entries) < MAX_FILTERS else {}
            rows.update({
                str(i): Row(f"{i + 1}. {FILTER_TYPES[f['kind']][0]}", f["enabled"])
                for i, f in enumerate(entries)
            })
            rows["pip"] = Row("Subtitle magnifier", visual.get("magnifier", {}).get("enabled", False))
            return rows
        if self.page == "types":
            return {kind: Row(label) for kind, (label, _) in FILTER_TYPES.items()}
        if self.page == "edit":
            region = "Full screen" if self.draft.region == ScreenRegion() else "Rectangle"
            rows = {
                "enabled": Row("Enable this filter", self.draft.enabled),
                "parameters": Row("Filter parameters"),
                "full": Row("Full-screen region", region == "Full screen"),
                "rectangle": Row("Select rectangle in game"),
                "save": Row("Save filter"),
            }
            if self.draft_index is not None:
                rows["remove"] = Row("Remove filter")
            return rows
        if self.page == "parameters":
            rows = {}
            for key, spec in PARAMETERS[self.draft.kind].items():
                value = getattr(self.draft, key)
                if isinstance(value, bool):
                    rows[key] = Row(spec.label, value)
                else:
                    text = value.title() if isinstance(value, str) else f"{value:g}"
                    rows[key] = Row(f"{spec.label}  ·  {text}")
            return rows
        if self.page == "parameter":
            return {self.parameter: self.parameter_row()}
        if self.page == "profiles":
            return {
                "save": Row("Save current visual profile"),
                **{identifier: Row(name, identifier in self.carousel)
                   for identifier, name in self.library.items()},
            }
        return {
            "member": Row("Include in this game's carousel", self.saved_id in self.carousel),
            "load": Row("Load as game default"),
        }

    def parameter_row(self) -> Row:
        spec = PARAMETERS[self.draft.kind][self.parameter]
        value = getattr(self.draft, self.parameter)
        text = value.title() if isinstance(value, str) else f"{value:g}"
        return Row(f"{spec.label}  ·  {text}")

    def move(self, offset: int) -> None:
        if self.page == "parameter":
            PARAMETERS[self.draft.kind][self.parameter].change(self.draft, self.parameter, offset)
        else:
            self.index = (self.index + offset) % len(self.options())

    def subtitle(self) -> str:
        if self.page == "home":
            if self.visual_status:
                return self.visual_status
            if not self.zoom_available:
                return "Full-screen zoom needs game setup"
            return "Visual edits apply to the game default" if self.active_saved else ""
        if self.page == "filters":
            return "Filters apply in list order"
        if self.page == "types":
            return "Choose filter type"
        if self.page == "edit":
            if tuple(self.options())[self.index] == "rectangle":
                return "Left stick top left  ·  Right stick bottom right  ·  A saves"
            return FILTER_TYPES[self.draft.kind][0]
        if self.page in ("parameters", "parameter"):
            return "Filter parameters"
        if self.page == "profiles":
            return "L4 / L5 switch included profiles while playing"
        return self.library.get(self.saved_id, "")

    def title(self) -> str:
        return {
            "home": "VisionDeck",
            "filters": "Regional filters",
            "types": "Add filter",
            "edit": "Edit filter",
            "profiles": "Saved profiles and carousel",
            "saved": "Saved profile",
        }.get(self.page, "Filter parameters")

    def narration(self, key: str, zoom: float, overview: bool) -> str:
        options = tuple(self.options().values())
        parts = []
        if overview:
            zoom_label = "Zoom one time" if zoom == 1 else f"Zoom {zoom:g} times"
            parts.extend((self.title(), f"Profile {key}", self.library.get(self.active_saved, "Game default"), zoom_label))
            if subtitle := self.subtitle():
                parts.append(subtitle.rstrip(".!?"))
        if self.message:
            parts.append(self.message.rstrip(".!?"))
        row = options[self.index]
        parts.append(row.label.replace("  ·  ", ". "))
        if row.checked is not None:
            parts.append("Checked" if row.checked else "Unchecked")
        parts.append(f"{self.index + 1} of {len(options)}")
        if overview:
            if self.page == "parameter":
                parts.extend(("Up to decrease, down to increase", "A to confirm", "B to cancel", "X to repeat"))
            else:
                parts.extend(("Use the D-pad or left stick to move", "A to select", "B to go back", "X to repeat"))
        return ". ".join(parts) + "."

    def render(self, size: tuple[int, int], key: str, zoom: float) -> Image.Image:
        scale = min(size[0] / 1280, size[1] / 800)

        def px(value: int) -> int:
            return round(value * scale)

        frame = Image.new("RGBA", size, "black")
        draw = ImageDraw.Draw(frame)
        title = ImageFont.load_default(size=max(1, px(62)))
        row = ImageFont.load_default(size=max(1, px(42)))
        body = ImageFont.load_default(size=max(1, px(33)))
        left = px(48)
        right = frame.width - left
        top = (frame.height - px(800)) // 2

        def label(x: int, y: int, text: str, font: ImageFont.FreeTypeFont, anchor: str = "lt") -> None:
            available = right - x if anchor == "lt" else x - left
            if draw.textlength(text, font=font) > available:
                suffix = "…" if draw.textlength("…", font=font) <= available else ""
                while text and draw.textlength(text + suffix, font=font) > available:
                    text = text[:-1]
                text += suffix
            draw.text((x, top + px(y)), text, fill="white", font=font, anchor=anchor)

        label(left, 31, self.title(), title)
        label(right, 45, f"Zoom {zoom:g}x", row, anchor="rt")
        active = self.library.get(self.active_saved, "Game default")
        label(left, 108, f"{active}  ·  {key}", body)
        label(left, 154, self.subtitle(), body)

        rows = tuple(self.options().values())
        start = min(max(0, self.index - 3), max(0, len(rows) - 5))
        for i, item in enumerate(rows[start:start + 5], start):
            y = 206 + 77 * (i - start)
            selected = i == self.index
            draw.rounded_rectangle(
                (left, top + px(y), right, top + px(y + 67)),
                radius=px(8), outline="white" if selected else "#464646",
                width=max(1, px(5 if selected else 2)),
            )
            if item.checked is not None:
                draw.rectangle((left + px(23), top + px(y + 17), left + px(54), top + px(y + 48)),
                               outline="white", width=max(1, px(3)))
                if item.checked:
                    draw.line(
                        [(left + px(x), top + px(y + dy)) for x, dy in ((29, 33), (36, 41), (50, 23))],
                        fill="white", width=max(1, px(4)),
                    )
            label(left + px(74 if item.checked is not None else 23), y + 12, item.label, row)

        if self.message:
            lines = [""]
            for word in self.message.split():
                candidate = f"{lines[-1]} {word}".strip()
                if lines[-1] and draw.textlength(candidate, font=body) > right - left:
                    lines.append(word)
                else:
                    lines[-1] = candidate
            for i, line in enumerate(lines[:2]):
                label(left, 604 + 40 * i, line + ("…" if i == 1 and len(lines) > 2 else ""), body)
        if len(rows) > 5:
            label(right, 685, f"{self.index + 1} / {len(rows)}", body, anchor="rt")
        if self.page == "parameter":
            label(left, 729, "Up / down to adjust     A Confirm     B Cancel     X Repeat", body)
        else:
            label(left, 729, "D-pad or stick to move     A Select     B Back     X Repeat", body)
        return frame


def profile_toast(size: tuple[int, int], name: str) -> Image.Image:
    scale = max(1, round(28 * min(size[0] / 1280, size[1] / 800)))
    font = ImageFont.load_default(size=scale)
    bounds = font.getbbox(name)
    width = min(size[0], bounds[2] + scale)
    frame = Image.new("RGBA", (width, 2 * scale), "#101218")
    draw = ImageDraw.Draw(frame)
    draw.rectangle((0, 0, width - 1, frame.height - 1), outline="white", width=2)
    draw.text((width // 2, scale), name, font=font, fill="white", anchor="mm")
    return frame
