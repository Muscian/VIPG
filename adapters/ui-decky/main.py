"""Decky bridge. Uses only Python's standard library in Loader's interpreter."""

import asyncio
import http.client
import json
import os
import pwd
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

# Loader imports main.py by filename and only adds py_modules to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from visiondeck_setup import available_revision, data_directory, install, user_environment


class UnixHTTPConnection(http.client.HTTPConnection):
    def connect(self) -> None:
        user = os.environ.get("DECKY_USER") or pwd.getpwuid(os.getuid()).pw_name
        uid = pwd.getpwnam(user).pw_uid
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(f"/run/user/{uid}/visiondeck/control.sock")


class Plugin:
    _install_task: asyncio.Task | None = None
    _install_error = ""

    async def _install_runtime(self) -> None:
        try:
            await asyncio.to_thread(install)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            self._install_error = str(exc)

    async def install_runtime(self) -> None:
        if self._install_task is None or self._install_task.done():
            self._install_error = ""
            self._install_task = asyncio.create_task(self._install_runtime())

    async def setup_status(self) -> dict[str, Any]:
        revision = available_revision()
        if not revision:
            return {"available": False}
        if self._install_task is not None and not self._install_task.done():
            return {"available": True, "installing": True}

        def status() -> dict[str, Any]:
            data = data_directory(user_environment())
            stamp = data / "revision"
            installed = stamp.read_text().strip() if stamp.is_file() else ""
            owner = data / "runtime-owner"
            managed_by_decky = owner.is_file() and owner.read_text().strip() == "decky"
            external_runtime = not managed_by_decky and (
                stamp.is_file() or (data / "venv/bin/visiondeck").is_file()
            )
            matches_package = installed == revision
            launcher = str(data / "launch").replace("\\", "\\\\").replace('"', '\\"')
            return {
                "available": not external_runtime or matches_package,
                # The panel uses the installed service's v1 API across desktop updates.
                "current": external_runtime or matches_package,
                "error": self._install_error,
                "launch_options": f'"{launcher}" %command%',
            }

        return await asyncio.to_thread(status)

    async def request(
        self, method: str, path: str, data: dict | None = None
    ) -> dict[str, Any]:
        allowed = {
            ("GET", "/v1/state"),
            ("GET", "/v1/health"),
            ("PATCH", "/v1/profile"),
            ("POST", "/v1/preset"),
            ("POST", "/v1/save-profile"),
            ("POST", "/v1/load-profile"),
            ("POST", "/v1/carousel"),
            ("POST", "/v1/read"),
            ("POST", "/v1/speak"),
            ("POST", "/v1/cancel"),
        }
        if (method, path) not in allowed:
            raise ValueError("Unknown operation")

        def send() -> dict:
            conn = UnixHTTPConnection("localhost", timeout=90 if path == "/v1/read" else 5)
            try:
                conn.request(
                    method,
                    path,
                    json.dumps(data) if data is not None else None,
                    {"Content-Type": "application/json"},
                )
                response = conn.getresponse()
                return json.loads(response.read())
            except OSError as exc:
                return {"error": f"Could not connect to VisionDeck: {exc}"}
            finally:
                conn.close()

        return await asyncio.to_thread(send)
