"""Read the built-in Deck controller without changing its Steam Input mappings."""

import os
import struct
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from visiondeck_core.models import FullscreenMagnifier


# Valve's Deck state report v1 as documented by hid-steam and SDL's Deck driver.
L4, L5, R4, R5 = 1 << 41, 1 << 15, 1 << 42, 1 << 16
REAR = L4 | L5 | R4 | R5
RIGHT_TOUCH = 1 << 20
CHORD_HOLD = 0.25


@dataclass(frozen=True)
class Sample:
    rear: int
    touch: tuple[float, float] | None = None


def decode(report: bytes) -> Sample | None:
    if len(report) != 64 or report[:3] != b"\x01\x00\x09":
        return None
    buttons, = struct.unpack_from("<Q", report, 8)
    x, y = struct.unpack_from("<hh", report, 20)
    touch = (x / 65536, -y / 65536) if buttons & RIGHT_TOUCH else None
    return Sample(buttons & REAR, touch)


class DeckInput:
    def __init__(self) -> None:
        self.handles: list[int] = []

    def open(self) -> None:
        for node in Path("/sys/class/hidraw").glob("hidraw*"):
            try:
                props = (node / "device/uevent").read_text().upper().splitlines()
                if "HID_ID=0003:000028DE:00001205" in props:
                    self.handles.append(os.open(
                        f"/dev/{node.name}", os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC,
                    ))
            except OSError:
                continue

    def samples(self) -> Iterator[Sample]:
        for fd in tuple(self.handles):
            if fd not in self.handles:
                break
            # A matching VID/PID can expose multiple HID interfaces. Only the
            # controller interface sends Deck state reports.
            for _ in range(128):
                try:
                    report = os.read(fd, 64)
                except BlockingIOError:
                    break
                except OSError:
                    report = b""
                if not report:
                    self.handles.remove(fd)
                    os.close(fd)
                    break
                sample = decode(report)
                if sample is not None:
                    for other in self.handles:
                        if other != fd:
                            os.close(other)
                    self.handles = [fd]
                    yield sample

    def close(self) -> None:
        for fd in self.handles:
            os.close(fd)
        self.handles.clear()


class RearButtons:
    def __init__(self) -> None:
        self.armed = False
        self.seen = 0
        self.chord_since: float | None = None
        self.fired = False

    def update(self, buttons: int, now: float) -> str | None:
        if not buttons:
            # Defer single actions until release. A staggered four-button
            # press then takes priority without a maximum time between grips.
            action = {L4: "previous", L5: "next", R4: "increase", R5: "decrease"}.get(self.seen)
            self.armed = True
            self.seen, self.chord_since, self.fired = 0, None, False
            return action
        if not self.armed:
            return None
        self.seen |= buttons
        if buttons != REAR:
            self.chord_since = None
        elif self.chord_since is None:
            self.chord_since = now
        elif not self.fired and now - self.chord_since >= CHORD_HOLD:
            self.fired = True
            return "panel"
        return None


class ZoomControls:
    def __init__(self) -> None:
        self.view = FullscreenMagnifier()
        self.touch: tuple[float, float] | None = None

    def step(self, direction: int) -> FullscreenMagnifier:
        level = min(6, max(1, self.view.zoom + direction * 0.5))
        return FullscreenMagnifier(zoom=level).centered_at(self.view.x, self.view.y)

    def swipe(self, touch: tuple[float, float] | None) -> None:
        previous, self.touch = self.touch, touch if self.view.zoom > 1 else None
        if previous is not None and self.touch is not None:
            x, y = self.touch
            self.view = self.view.centered_at(
                self.view.x + x - previous[0], self.view.y + y - previous[1],
            )
