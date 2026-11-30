import asyncio
import ctypes as ct
import io
import json
import os
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageGrab
from visiondeck_core import ScreenRegion


class Capture:
    def __init__(self, library: Path) -> None:
        self.path = library
        self.lib: ct.CDLL | None = None
        self.stream: int | None = None
        self.lock = asyncio.Lock()
        self.backend = "idle"
        self.retry_at = 0.0
        self.pipewire_error = ""

    def _node(self) -> int:
        if explicit := os.getenv("VISIONDECK_PIPEWIRE_NODE"):
            return int(explicit)
        result = subprocess.run(["pw-dump"], check=True, capture_output=True, timeout=3)
        for node in json.loads(result.stdout):
            props = node.get("info", {}).get("props", {})
            if (
                props.get("media.class") == "Video/Source"
                and "gamescope" in str(props).lower()
            ):
                return int(node["id"])
        raise RuntimeError("Could not find the Gamescope video node")

    def _pipewire(self, region: ScreenRegion) -> Image.Image:
        if self.lib is None:
            lib = ct.CDLL(str(self.path))
            lib.vd_open.argtypes, lib.vd_open.restype = [ct.c_uint], ct.c_void_p
            lib.vd_frame.argtypes = [
                ct.c_void_p,
                *([ct.c_double] * 4),
                ct.POINTER(ct.c_int),
                ct.POINTER(ct.c_int),
            ]
            lib.vd_frame.restype = ct.c_void_p
            for name in ("vd_close", "vd_free"):
                func = getattr(lib, name)
                func.argtypes, func.restype = [ct.c_void_p], None
            self.lib = lib
        if not self.stream:
            self.stream = self.lib.vd_open(self._node())
            if not self.stream:
                raise RuntimeError("GStreamer could not open pipewiresrc")
        w, h = ct.c_int(), ct.c_int()
        data = self.lib.vd_frame(
            self.stream,
            region.x,
            region.y,
            region.width,
            region.height,
            ct.byref(w),
            ct.byref(h),
        )
        if not data:
            self._release()
            raise RuntimeError("PipeWire did not deliver a frame within two seconds")
        try:
            return Image.frombytes(
                "RGB", (w.value, h.value), ct.string_at(data, w.value * h.value * 3)
            )
        finally:
            self.lib.vd_free(data)

    def _capture(self, region: ScreenRegion) -> Image.Image:
        if time.monotonic() >= self.retry_at:
            try:
                frame = self._pipewire(region)
                self.backend = "pipewire"
                self.pipewire_error = ""
                return frame
            except (
                ValueError,
                RuntimeError,
                OSError,
                subprocess.SubprocessError,
            ) as exc:
                self.pipewire_error = str(exc)
                self.retry_at = time.monotonic() + 10
        if os.getenv("WAYLAND_DISPLAY"):
            try:
                result = subprocess.run(
                    ["grim", "-t", "ppm", "-"],
                    capture_output=True,
                    timeout=3,
                    check=True,
                )
                frame = Image.open(io.BytesIO(result.stdout))
                self.backend = "grim"
                return frame.crop(region.pixels(*frame.size)).convert("RGB")
            except (OSError, subprocess.SubprocessError):
                pass
        try:
            frame = ImageGrab.grab(xdisplay=os.getenv("DISPLAY", ":0"))
        except OSError as exc:
            self.backend = "unavailable"
            raise RuntimeError(
                f"Screen capture unavailable. PipeWire: {self.pipewire_error}. X11: {exc}"
            ) from exc
        self.backend = "x11"
        return frame.crop(region.pixels(*frame.size)).convert("RGB")

    async def capture(self, region: ScreenRegion) -> Image.Image:
        async with self.lock:
            return await asyncio.to_thread(self._capture, region)

    def _release(self) -> None:
        if self.stream and self.lib:
            self.lib.vd_close(self.stream)
            self.stream = None

    async def close(self) -> None:
        async with self.lock:
            await asyncio.to_thread(self._release)
