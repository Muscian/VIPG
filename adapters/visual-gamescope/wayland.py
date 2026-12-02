"""Client for Gamescope's version 1 ReShade uniform requests on its local Wayland socket."""

import os
import re
import select
import socket
import struct
import time
from pathlib import Path

INTERFACE = b"gamescope_reshade"
TIMEOUT = 0.2


def words(*values: int) -> bytes:
    return struct.pack(f"<{len(values)}I", *values)


def array(value: bytes) -> bytes:
    return words(len(value)) + value + bytes(-len(value) % 4)


def message(object_id: int, opcode: int, payload: bytes = b"") -> bytes:
    return words(object_id, ((8 + len(payload)) << 16) | opcode) + payload


def peer_credentials(connection: socket.socket) -> tuple[int, int, int]:
    return struct.unpack("3i", connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))


def display_candidates(runtime_dir: Path) -> list[Path]:
    paths = sorted(path for path in runtime_dir.glob("gamescope-*")
                   if re.fullmatch(r"gamescope-[0-9]+", path.name))
    configured = os.environ.get("GAMESCOPE_WAYLAND_DISPLAY")
    if configured:
        path = Path(configured)
        path = path if path.is_absolute() else runtime_dir / path
        paths = [path, *(candidate for candidate in paths if candidate != path)]
    return paths


class ReShadeConnection:
    # Object 1 is wl_display. Object 2 is its registry and object 4 is ReShade.
    def __init__(self, connection: socket.socket) -> None:
        self.socket = connection
        self.next_callback = 5
        self.socket.settimeout(TIMEOUT)
        self.socket.sendall(message(1, 1, words(2)) + message(1, 0, words(3)))
        global_name = self._dispatch_until(3, registry=True)
        if global_name is None:
            raise OSError("Gamescope does not expose the ReShade protocol.")
        bind = words(global_name) + array(INTERFACE + b"\0") + words(1, 4)
        self.socket.sendall(message(2, 0, bind))

    def _read(self, size: int, deadline: float) -> bytes:
        data = bytearray()
        while len(data) < size:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Gamescope did not answer in time.")
            self.socket.settimeout(remaining)
            chunk = self.socket.recv(size - len(data))
            if not chunk:
                raise OSError("Gamescope closed its Wayland connection.")
            data.extend(chunk)
        return bytes(data)

    def _dispatch_until(self, callback: int, *, registry: bool = False) -> int | None:
        deadline = time.monotonic() + TIMEOUT
        global_name = None
        try:
            while True:
                object_id, header = struct.unpack("<II", self._read(8, deadline))
                size, opcode = header >> 16, header & 0xffff
                if size < 8 or size % 4:
                    raise OSError("Invalid Gamescope Wayland message.")
                payload = self._read(size - 8, deadline)
                if object_id == 1 and opcode == 0:
                    raise OSError("Gamescope rejected a ReShade request.")
                if object_id == callback and opcode == 0:
                    return global_name
                if registry and object_id == 2 and opcode == 0 and len(payload) >= 12:
                    name, length = struct.unpack_from("<II", payload)
                    end = 8 + ((length + 3) & ~3)
                    if (end + 4 == len(payload)
                            and payload[8:8 + length] == INTERFACE + b"\0"
                            and struct.unpack_from("<I", payload, end)[0] >= 1):
                        global_name = name
        finally:
            self.socket.settimeout(TIMEOUT)

    def synchronize(self) -> None:
        callback = self.next_callback
        self.next_callback += 1
        self.socket.sendall(message(1, 0, words(callback)))
        self._dispatch_until(callback)

    def set_uniforms(self, updates: list[tuple[str, bytes]]) -> None:
        self.socket.sendall(b"".join(
            message(4, 3, array(name.encode("ascii") + b"\0") + array(value))
            for name, value in updates
        ))

    def alive(self) -> bool:
        poll = select.poll()
        poll.register(self.socket, select.POLLHUP | select.POLLERR)
        return not poll.poll(0)

    def close(self) -> None:
        self.socket.close()
