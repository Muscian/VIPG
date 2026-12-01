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

    def render(self, size: tuple[int, int], key: str, zoom: float) -> Image.Image:
        scale = min(size[0] / 1280, size[1] / 800)

        def px(value: int) -> int:
            return round(value * scale)

        frame = Image.new("RGBA", (px(904), px(692)), "#101218")
        draw = ImageDraw.Draw(frame)
        draw.rectangle((0, 0, frame.width - 1, frame.height - 1),
                       outline="white", width=max(1, px(3)))
        title = ImageFont.load_default(size=px(51))
        row = ImageFont.load_default(size=px(34))
        body = ImageFont.load_default(size=px(27))

        def label(x: int, y: int, text: str, font: ImageFont.FreeTypeFont,
                  color: str = "white", anchor: str = "lt") -> None:
            draw.text((px(x), px(y)), text, fill=color, font=font, anchor=anchor)

        label(32, 28, "VisionDeck", title)
        label(872, 40, f"{zoom:g}×", row, anchor="rt")
        label(32, 94, f"Profile {key}" if len(key) <= 46 else f"Profile {key[:43]}…", body)
        if self.presets:
            label(32, 142, "Visual presets", body)
        elif not self.zoom_available:
            label(32, 142, "Full-screen zoom needs game setup", body)

        for index, name in enumerate(self.options().values()):
            y = 190 + 67 * index
            selected = index == self.index
            draw.rounded_rectangle((px(30), px(y), px(874), px(y + 57)),
                                   radius=px(7), fill="#ffe35b" if selected else "#282d3d")
            label(49, y + 12, name, row, "#090b10" if selected else "white")

        if self.message:
            lines = [""]
            for word in self.message.split():
                line = f"{lines[-1]} {word}".strip()
                if draw.textlength(line, font=body) > px(832) and lines[-1]:
                    lines.append(word)
                else:
                    lines[-1] = line
            if len(lines) > 2:
                lines[1] += "…"
            for index, line in enumerate(lines[:2]):
                label(32, 536 + 30 * index, line, body, "#ffe35b")
        label(32, 604, "L4 Previous     L5 Next     R4 Select", body)
        label(32, 640, "R5 Back" if self.presets else "R5 Return to game", body)
        return frame
