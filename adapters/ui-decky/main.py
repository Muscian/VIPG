"""Decky bridge. Uses only Python's standard library in Loader's interpreter."""

import asyncio
import http.client
import json
import os
import pwd
import socket
from typing import Any


class UnixHTTPConnection(http.client.HTTPConnection):
    def connect(self) -> None:
        user = os.environ.get("DECKY_USER") or pwd.getpwuid(os.getuid()).pw_name
        uid = pwd.getpwnam(user).pw_uid
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(90)
        self.sock.connect(f"/run/user/{uid}/visiondeck/control.sock")


class Plugin:
    async def request(
        self, method: str, path: str, data: dict | None = None
    ) -> dict[str, Any]:
        allowed = {
            ("GET", "/v1/state"),
            ("GET", "/v1/health"),
            ("PATCH", "/v1/profile"),
            ("POST", "/v1/preset"),
            ("POST", "/v1/read"),
            ("POST", "/v1/cancel"),
        }
        if (method, path) not in allowed:
            raise ValueError("Operación desconocida")

        def send() -> dict:
            conn = UnixHTTPConnection("localhost")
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
                return {"error": f"No se pudo conectar con VisionDeck: {exc}"}
            finally:
                conn.close()

        return await asyncio.to_thread(send)
