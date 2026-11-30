import os
import re
import time
from pathlib import Path
from typing import Any


class SteamContext:
    def __init__(self) -> None:
        self.displays: dict[str, Any] = {}
        self.next_connect = 0.0
        self.status = "Waiting for a graphical session"

    def _connect(self) -> None:
        from Xlib import XK, X, display

        if time.monotonic() < self.next_connect:
            return
        self.next_connect = time.monotonic() + 5
        # Game Mode can send input to a second Xwayland server (game vs Steam).
        primary = os.getenv("DISPLAY") or ":0"
        candidates = [primary]
        if Path("/tmp/.X11-unix/X0").exists():
            candidates.append(":0")
        if Path("/tmp/.X11-unix/X1").exists():
            candidates.append(":1")
        for name in dict.fromkeys(candidates):
            if name in self.displays:
                continue
            try:
                d = display.Display(name)
                code = d.keysym_to_keycode(XK.string_to_keysym("F8"))

                def grab_error(error: Any, request: Any) -> int:
                    self.status = "F8 is already in use on X11"
                    return 1

                self.status = "F8"
                d.screen().root.grab_key(
                    code,
                    X.AnyModifier,
                    False,
                    X.GrabModeAsync,
                    X.GrabModeAsync,
                    onerror=grab_error,
                )
                d.sync()
                self.displays[name] = d
            except Exception as exc:
                if not self.displays:
                    self.status = str(exc)

    def _drop(self, name: str) -> None:
        d = self.displays.pop(name)
        try:
            d.close()
        except OSError:
            pass

    @staticmethod
    def _prop(d: Any, window: Any, name: str) -> int:
        value = window.get_full_property(d.intern_atom(name), 0)
        return int(value.value[0]) if value and len(value.value) else 0

    def current(self) -> str:
        self._connect()
        candidate = "global"
        for name, d in list(self.displays.items()):
            try:
                root = d.screen().root
                for prop in ("GAMESCOPE_FOCUSED_APP_GFX", "GAMESCOPE_FOCUSED_APP"):
                    app = self._prop(d, root, prop)
                    if app and app != 769:
                        return f"steam-{app}"
                active = self._prop(d, root, "_NET_ACTIVE_WINDOW")
                if active:
                    win = d.create_resource_object("window", active)
                    app = self._prop(d, win, "STEAM_GAME")
                    if app and app != 769:
                        candidate = f"steam-{app}"
                    elif candidate == "global":
                        pid = self._prop(d, win, "_NET_WM_PID")
                        if pid:
                            exe = Path(os.readlink(f"/proc/{pid}/exe")).name
                            if re.fullmatch(
                                r"[a-zA-Z0-9_. +()-]{1,120}", exe
                            ) and exe not in {"steam", "steamwebhelper", "gamescope"}:
                                candidate = "exe-" + exe
            except FileNotFoundError:
                continue  # The focused process exited.
            except Exception:
                self._drop(name)
        return candidate

    def hotkey(self) -> bool:
        from Xlib import X

        self._connect()
        pressed = False
        for name, d in list(self.displays.items()):
            try:
                while d.pending_events():
                    if d.next_event().type == X.KeyPress:
                        pressed = True
            except Exception:
                self._drop(name)
        return pressed
