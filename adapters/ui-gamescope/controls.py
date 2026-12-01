"""Read the built-in Deck controller without changing its Steam Input mappings."""

import fcntl
import logging
import os
import struct
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from visiondeck_core.models import FullscreenMagnifier, ScreenRegion


# Valve's Deck state report v1 as documented by hid-steam and SDL's Deck driver.
L4, L5, R4, R5 = 1 << 41, 1 << 15, 1 << 42, 1 << 16
REAR = L4 | L5 | R4 | R5
RIGHT_TOUCH = 1 << 20
A, B, X = 1 << 7, 1 << 5, 1 << 6
UP, DOWN = 1 << 8, 1 << 11
STEAM = 1 << 13
QUICK_ACCESS = 1 << 50
NAVIGATION = A | B | X | UP | DOWN | STEAM | QUICK_ACCESS
CHORD_HOLD = 0.25
EVIOCGRAB = 0x40044590
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Sample:
    rear: int
    touch: tuple[float, float] | None = None
    buttons: int = 0
    left: tuple[float, float] = (0, 0)
    right: tuple[float, float] = (0, 0)


def decode(report: bytes) -> Sample | None:
    if len(report) != 64 or report[:3] != b"\x01\x00\x09":
        return None
    buttons, = struct.unpack_from("<Q", report, 8)
    x, y = struct.unpack_from("<hh", report, 20)
    touch = (x / 65536, -y / 65536) if buttons & RIGHT_TOUCH else None
    lx, ly, rx, ry = struct.unpack_from("<hhhh", report, 48)
    return Sample(buttons & REAR, touch, buttons & NAVIGATION,
                  (lx / 32768, -ly / 32768), (rx / 32768, -ry / 32768))


class MenuButtons:
    def __init__(self) -> None:
        self.armed = False
        self.buttons = 0
        self.direction = 0
        self.repeat_at = 0.0

    def update(self, sample: Sample, now: float, *, use_stick: bool = True) -> str | None:
        buttons = sample.buttons
        y = sample.left[1] if use_stick else 0
        threshold = 16000 / 32768
        direction = int(bool(buttons & DOWN) or y > threshold) - int(
            bool(buttons & UP) or y < -threshold,
        )
        pressed, released = buttons & ~self.buttons, self.buttons & ~buttons
        self.buttons = buttons
        if pressed & (STEAM | QUICK_ACCESS):
            return "close"
        if not self.armed:
            self.armed = not (buttons or direction)
            return None
        # Commit on release so closing the panel also swallows the closing button's release.
        for button, action in ((B, "back"), (A, "select"), (X, "repeat")):
            if released & button:
                return action
        if not direction:
            self.direction = 0
        elif direction != self.direction or now >= self.repeat_at:
            self.repeat_at = now + (0.4 if direction != self.direction else 0.15)
            self.direction = direction
            return "next" if direction > 0 else "previous"
        return None


def gamepad_nodes() -> set[Path]:
    nodes = set()
    for entry in Path("/sys/class/input").glob("event*"):
        try:
            words = (entry / "device/capabilities/key").read_text().split()
            keys = int("".join(word.zfill(16) for word in words), 16)
        except (OSError, ValueError):
            continue
        if keys & (0xFFFFFFFF << 0x120):  # BTN_JOYSTICK through BTN_GAMEPAD
            nodes.add(Path("/dev/input") / entry.name)
    return nodes


class GamepadGrab:
    """Hold evdev gamepad events while the panel consumes the Deck's raw HID reports."""

    def __init__(self) -> None:
        self.handles: dict[Path, int] = {}
        self.failed: set[Path] = set()

    def refresh(self) -> None:
        nodes = gamepad_nodes()
        for node in self.handles.keys() - nodes:
            os.close(self.handles.pop(node))
        for node in nodes - self.handles.keys():
            fd = None
            try:
                fd = os.open(node, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
                fcntl.ioctl(fd, EVIOCGRAB, 1)
            except OSError as exc:
                if fd is not None:
                    os.close(fd)
                if node not in self.failed:
                    log.warning("Cannot capture gamepad input on %s: %s", node, exc)
                self.failed.add(node)
            else:
                self.handles[node] = fd
                self.failed.discard(node)

    def release(self) -> None:
        # Closing our descriptors also drops the kernel's grab on process exit.
        for fd in self.handles.values():
            os.close(fd)
        self.handles.clear()
        self.failed.clear()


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


class RegionControls:
    def __init__(self, region: ScreenRegion) -> None:
        self.region = region if region != ScreenRegion() else ScreenRegion(
            x=0.15, y=0.15, width=0.7, height=0.7,
        )

    def move(self, sample: Sample, elapsed: float) -> None:
        elapsed = max(0, min(elapsed, 0.05))

        def delta(axis: float) -> float:
            adjusted = max(0, (abs(axis) - 0.16) / 0.84)
            return (1 if axis > 0 else -1) * adjusted ** 2 * 0.65 * elapsed

        def corners(origin: float, size: float, start: float, end: float) -> tuple[float, float]:
            gap = min(0.03, size)
            lower = max(0, min(origin + size - gap, origin + delta(start)))
            upper = min(1, max(lower + gap, origin + size + delta(end)))
            return lower, upper - lower

        if not any(abs(axis) > 0.16 for axis in (*sample.left, *sample.right)):
            return
        old = self.region
        x, width = corners(old.x, old.width, sample.left[0], sample.right[0])
        y, height = corners(old.y, old.height, sample.left[1], sample.right[1])
        self.region = ScreenRegion(x=x, y=y, width=width, height=height)
