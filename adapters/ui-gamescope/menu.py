from PIL import Image, ImageDraw, ImageFont


PRESETS = {
    "contrast": "High contrast",
    "magnifier": "Subtitle magnifier",
    "edges": "Edge enhancement",
    "color": "Color vision correction",
}


class Menu:
    def __init__(self) -> None:
        self.profile: dict = {}
        self.zoom_available = False
        self.presets = False
        self.index = 0
        self.message = ""

    def options(self) -> dict[str, str]:
        if self.presets:
            return PRESETS
        visual = self.profile.get("visual", {}).get("enabled", False)
        reader = self.profile.get("reader", {}).get("continuous", False)
        return {
            "visual": "Turn visual filters off" if visual else "Turn visual filters on",
            "presets": "Choose a visual preset",
            "read": "Read selected region",
            "read_full": "Read full screen",
            "reader": "Turn automatic reading off" if reader else "Turn automatic reading on",
        }

    def move(self, offset: int) -> None:
        self.index = (self.index + offset) % len(self.options())

    def show_presets(self, show: bool) -> None:
        self.presets = show
        self.index = 0 if show else 1

    def title(self) -> str:
        return "Visual presets" if self.presets else "VisionDeck"

    def narration(self, key: str, zoom: float, overview: bool) -> str:
        options = tuple(self.options().values())
        parts = []
        if overview:
            zoom_label = "Zoom one time" if zoom == 1 else f"Zoom {zoom:g} times"
            parts.extend((self.title(), f"Profile {key}", zoom_label))
            if not self.presets and not self.zoom_available:
                parts.append("Full-screen zoom needs game setup")
        if self.message:
            parts.append(self.message.rstrip(".!?"))
        parts.extend((options[self.index], f"{self.index + 1} of {len(options)}"))
        if overview:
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
            draw.text((x, top + px(y)), text, fill="white", font=font, anchor=anchor)

        label(left, 31, self.title(), title)
        label(right, 45, f"Zoom {zoom:g}x", row, anchor="rt")
        label(left, 108, f"Profile {key}" if len(key) <= 46 else f"Profile {key[:43]}...", body)
        if not self.presets and not self.zoom_available:
            label(left, 154, "Full-screen zoom needs game setup", body)

        for index, name in enumerate(self.options().values()):
            y = 206 + 77 * index
            selected = index == self.index
            draw.rounded_rectangle((left, top + px(y), right, top + px(y + 67)),
                                   radius=px(8), outline="white" if selected else "#464646",
                                   width=max(1, px(5 if selected else 2)))
            label(left + px(23), y + 12, name, row)

        if self.message:
            lines = [""]
            for word in self.message.split():
                line = f"{lines[-1]} {word}".strip()
                if draw.textlength(line, font=body) > right - left and lines[-1]:
                    lines.append(word)
                else:
                    lines[-1] = line
            if len(lines) > 2:
                lines[1] += "..."
            for index, line in enumerate(lines[:2]):
                label(left, 604 + 40 * index, line, body)
        label(left, 729, "D-pad or stick to move     A Select     B Back     X Repeat", body)
        return frame
